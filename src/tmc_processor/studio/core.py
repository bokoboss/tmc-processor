"""One Studio survey. An adapter around the existing Streamlit-free application services."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import time
import math
import ntpath
import re
from typing import Any

from ..application import services
from ..application.workflow import single_workflow_revisions, synchronize_workflow
from ..constants import VEHICLE_CLASSES, AM_WINDOW, DEFAULT_PEAK_MODE, PM_WINDOW
from ..metadata import setup_with_metadata
from ..movement_scheme import MOVEMENT_SCHEMES, MOVEMENT_SCHEME_V1, MOVEMENT_SCHEME_V2
from ..pcu import get_default_pce_factors, validate_pce_factors
from ..peaks import PEAK_SELECTION_USER_CONFIRMED, PEAK_SELECTION_USER_CONFIRMED_BATCH, PEAK_SETUP_KEYS
from ..pipeline import ProcessingResult, V2DryRunResult
from ..time_utils import peak_in_window, time_to_minutes
from ..workflow_state import WorkflowReadiness, WorkflowState, source_fingerprint
from .core_input import Observations, text
from .core_mapping import align_rows, flag, initial_rows, inspect_routes, processor_frame, site_settings

SETUP_TEXT = (
    "project_name", "tmc_id", "tmc_name", "survey_point", "survey_date", "survey_period",
    "north_label", "north_road", "east_label", "east_road", "south_label", "south_road",
    "west_label", "west_road", "caption_text", "weather", "surveyor", "note", "output_name",
)
Result = ProcessingResult | V2DryRunResult


def _periods(values: dict) -> dict[str, list[str]]:
    if not isinstance(values, dict) or set(values) != set(PEAK_SETUP_KEYS):
        raise ValueError("ระบุช่วงเวลาทั้งเช้าและเย็น")
    output = {}
    for period, pair in values.items():
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(
            isinstance(t, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", t) for t in pair
        ):
            raise ValueError(f"ตรวจเวลา {period} ให้เป็นรูปแบบ HH:MM")
        if pair[0] >= pair[1]:
            raise ValueError(f"เวลาเริ่ม {period} ต้องมาก่อนเวลาสิ้นสุด")
        output[period] = list(pair)
    return output


def _peak_fields(periods: dict) -> dict:
    return {key: value for period, pair in periods.items() for key, value in zip(PEAK_SETUP_KEYS[period], pair)}


def _clock(t: time) -> str:
    return t.strftime("%H:%M")


def _candidates(result: Result, windows: dict) -> dict:
    """A complete hour consists of all four quarter-hour observations used by Peak."""
    rows = result.normalized
    clock = rows.loc[rows["include_in_peak"], ["time_start", "time_end"]].drop_duplicates()
    slots = {(time_to_minutes(a), time_to_minutes(b)) for a, b in clock.itertuples(index=False, name=None)}
    available = []
    for hour in range(23):
        start = hour * 60
        if all((m, m + 15) in slots for m in range(start, start + 60, 15)):
            available.append([f"{hour:02}:00", f"{hour + 1:02}:00"])
    return {
        period: [pair for pair in available if peak_in_window(*pair, window)]
        for period, window in windows.items()
    }


def _result_summary(result: Result) -> dict:
    return {
        "hourly": [{"hour": _clock(r.hour_start), "count": r.count, "pcu": r.pcu}
                   for r in result.hourly.itertuples(index=False)],
        "peaks": [{"period": r.period, "start": _clock(r.peak_start), "end": _clock(r.peak_end),
                   "pcu": r.hourly_pcu, "phf": r.phf}
                  for r in result.peaks.itertuples(index=False)],
        "vehicles": result.vehicle[["vehicle_class", "count", "pcu"]].to_dict("records"),
        "total": {k: float(result.normalized[k].sum()) for k in ("count", "pcu")},
        "qc": result.qc.fillna("").to_dict("records"),
    }


class Survey:
    """One immutable input identity. Mutable settings follow the WorkflowState transition contract.

    Batch owns a separate instance per workbook. Input changes clear affected
    artifacts. Descriptive labels invalidate only exports. UI draft Peaks have
    no effect until the caller explicitly invokes confirm().
    """

    def __init__(self, filename: str, data: bytes, *, batch: bool = False):
        self.filename = text(ntpath.basename(filename), 255)
        if not self.filename:
            raise ValueError("กรุณาระบุชื่อไฟล์")
        self.batch = batch
        self.source_revision = source_fingerprint(data)
        self.source_size = len(data)
        self.source = Observations(self.filename, data)
        self.setup: dict[str, Any] = dict.fromkeys(SETUP_TEXT, "")
        self.setup.update(
            survey_date=self.source.date, survey_point=self.source.point,
            tmc_name=self.source.point, survey_period=self.source.period, show_uturn=True,
        )
        self.scheme = MOVEMENT_SCHEME_V1
        self.site = site_settings({})
        self.mapping = initial_rows(list(self.source.raw))
        self.classes = list(VEHICLE_CLASSES)
        self.pce = get_default_pce_factors()
        self.windows = {"AM": list(AM_WINDOW), "PM": list(PM_WINDOW)}
        self.reviewed = False
        self.workflow: WorkflowState | None = None
        self.result: Result | None = None
        self.suggested: dict = {}
        self.periods: dict = {}
        self.candidates: dict = {}
        self.legacy_notice = ""
        self.legacy_mode = ""
        self._export_options: dict = {}
        self._import_warnings: list[str] = []
        self._summary: dict = {}
        self.configure({})

    @property
    def included(self) -> list[str]:
        return [row["raw_sheet"] for row in self.mapping if row["include_in_report"]]

    def detail(self, sheet: str) -> dict:
        if not isinstance(sheet, str) or sheet not in self.source.tables:
            raise ValueError("ไม่พบชีตนี้ในไฟล์ที่นำเข้า")
        return deepcopy(self.source.tables[sheet])

    def _sync(self) -> None:
        # Geometry & report labels affect export, changes to allowed routes affect Mapping.
        network = {k: self.site[k] for k in ("type", "legs", "frontage", "uturns")}
        if "frontageLegs" in self.site:
            network["frontageLegs"] = self.site["frontageLegs"]
        revisions = single_workflow_revisions(
            source_revision=self.source_revision,
            mapping={"rows": self.mapping, "classes": self.classes, "site": network, "review": bool(self.duplicates and self.reviewed)},
            pce_factors=self.pce, peak_mode=DEFAULT_PEAK_MODE, peak_windows=self.windows,
            movement_code_scheme=self.scheme,
            export_config={"setup": self.setup, "site": self.site, "options": self._export_options},
            confirmed_peaks=_peak_fields(self.periods), analysis_present=self.result is not None,
        )
        decision = synchronize_workflow(
            self.workflow, mode="batch" if self.batch else "single", revisions=revisions,
            readiness=WorkflowReadiness(
                source=True, mapping=not self.issues, analysis=self.result is not None,
                review=bool(self.periods), export=bool(self.workflow and self.workflow.readiness.export),
            ),
        )
        self.workflow = decision.state
        if not self.workflow.readiness.analysis:
            self.result = None
            self.suggested = {}
            self.candidates = {}
            self._summary = {}
        if not self.workflow.readiness.review:
            self.periods = {}
            if self.workflow.revisions.review_decision is not None:
                self.workflow = replace(
                    self.workflow, revisions=self.workflow.revisions.with_updates(review_decision=None),
                )
        if decision.transition.export_invalidated:
            self.legacy_notice = self.legacy_mode = ""

    def mark_exported(self, options: dict) -> None:
        """Record a finished artifact, never a queued request or a failed export."""
        if not self.workflow.readiness.review:
            raise ValueError("กรุณายืนยัน Peak ก่อนส่งออก")
        notice, mode = self.legacy_notice, self.legacy_mode
        kind = "legacy" if "legacy" in options else "report"
        self._export_options = {**self._export_options, kind: deepcopy(options)}
        self._sync()
        self.workflow = replace(self.workflow, readiness=replace(self.workflow.readiness, export=True))
        self.legacy_notice, self.legacy_mode = notice, mode

    def configure(self, config: dict) -> None:
        """Validate the entire change before applying it, allowing an incomplete mapping draft."""
        if not isinstance(config, dict) or set(config) - {"setup", "mapping", "pce", "windows", "scheme", "site", "reviewed", "vehicleClasses"}:
            raise ValueError("ตั้งค่าโครงการไม่ถูกต้อง")
        selected = config.get("vehicleClasses", self.classes)
        if (not isinstance(selected, list) or not selected
                or any(v not in VEHICLE_CLASSES for v in selected) or len(set(selected)) != len(selected)):
            raise ValueError("เลือกประเภทรถอย่างน้อยหนึ่งประเภทจากรายการโดยไม่ซ้ำกัน")
        classes = [v for v in VEHICLE_CLASSES if v in selected]
        changes = config.get("setup", {})
        if not isinstance(changes, dict) or set(changes) - self.setup.keys():
            raise ValueError("ตรวจชื่อช่องข้อมูลโครงการ")
        setup = {**self.setup, **{k: flag(v) if k == "show_uturn" else text(v) for k, v in changes.items()}}
        scheme = config.get("scheme", self.scheme)
        if scheme not in MOVEMENT_SCHEMES:
            raise ValueError("เลือกระบบรหัส V1 หรือ V2")
        site = site_settings(config.get("site", self.site))
        raw_rows = config.get("mapping", self.mapping)
        if scheme != self.scheme and "mapping" not in config:
            raw_rows = initial_rows(list(self.source.raw))  # codes like NU mean different things
        mapping = align_rows(raw_rows, list(self.source.raw), scheme)
        windows = _periods(config.get("windows", self.windows))
        factors = config.get("pce", self.pce)
        if not isinstance(factors, dict) or any(type(v) not in (int, float, str) for v in factors.values()):
            raise ValueError("ตรวจค่าเทียบเท่ารถยนต์นั่ง PCE")
        validation = validate_pce_factors(factors)
        if validation.issues or any(not math.isfinite(v) for v in validation.factors.values()):
            raise ValueError("ตรวจค่า PCE ของประเภทรถ ใช้จำนวนบวกหรือค่าเริ่มต้น")
        changed = mapping != self.mapping or scheme != self.scheme
        reviewed = flag(config.get("reviewed", False if changed else self.reviewed))
        issues, duplicates = inspect_routes(mapping, site, {s["name"] for s in self.source.sheets if not s["rows"]})
        if self.workflow is None or self.classes != classes:
            self._select_classes(classes)
        self.mapping, self.pce, self.windows = mapping, validation.factors, windows
        self.setup, self.site, self.scheme, self.reviewed = setup, site, scheme, reviewed
        self.duplicates = duplicates
        self.issues = self.source.conflicts(self.included) + issues
        for sheet in self.source.sheets:
            if sheet["name"] in self.included and not set(classes).intersection(sheet["vehicles"]):
                self.issues.append(f'{sheet["name"]} ไม่มีประเภทรถที่เลือก')
        if duplicates and not reviewed:
            self.issues.append("ตรวจและยืนยันกลุ่มชีตที่จับคู่เส้นทางซ้ำก่อนวิเคราะห์")
        self._sync()
        if changes and self.result is not None:
            # Output metadata is deliberately outside the calculation fingerprint.
            self.result.normalized = self.result.normalized.assign(
                project=setup["project_name"], tmc_id=setup["tmc_id"],
                tmc_name=setup["tmc_name"], survey_date=setup["survey_date"],
            )

    def _select_classes(self, classes: list[str]) -> None:
        """Keep mapping counts and previews aligned without changing the raw sheet viewer."""
        self.classes = classes
        self.scope_sheets = []
        self.scope_hours = {}
        self.scope_warnings = {}
        for sheet in self.source.sheets:
            name = sheet["name"]
            messages = []
            absent = [v for v in classes if v not in sheet["vehicles"]]
            if absent:
                messages.append(f"ขาดคอลัมน์ที่เลือก {', '.join(absent)}")
            hours = self.source.hourly[name]
            if classes != VEHICLE_CLASSES:
                hours = {}
                excluded = set()
                for row in self.source.raw[name].itertuples(index=False):
                    if row.vehicle_class in classes:
                        hour = row.time_start.hour
                        hours[hour] = hours.get(hour, 0.0) + row.count
                    elif row.count != 0:
                        excluded.add(row.vehicle_class)
                if excluded:
                    codes = ", ".join(v for v in VEHICLE_CLASSES if v in excluded)
                    messages.append(f"มียอดนอกขอบเขต {codes} ซึ่งจะไม่รวมในการคำนวณ")
            if messages:
                self.scope_warnings[name] = name + " " + " · ".join(messages)
            self.scope_hours[name] = hours
            self.scope_sheets.append({**sheet, "total": sum(hours.values()) if hours else None})

    def _legacy_setup(self, periods: dict) -> dict:
        options = setup_with_metadata({
            **self.setup, "responsible_party": self.setup["surveyor"], "show_u_turn": self.setup["show_uturn"],
            "movement_code_scheme": self.scheme, "peak_mode": DEFAULT_PEAK_MODE,
            **_peak_fields(periods),
        })
        for period, (start, end) in self.windows.items():
            options[f"{period.lower()}_peak_window_start"] = start
            options[f"{period.lower()}_peak_window_end"] = end
        if periods:
            options["peak_selection_source"] = (
                PEAK_SELECTION_USER_CONFIRMED_BATCH if self.batch else PEAK_SELECTION_USER_CONFIRMED
            )
        return options

    def _process(self, periods: dict) -> Result:
        source = self.source.raw
        if self.classes != VEHICLE_CLASSES:
            source = {name: frame.loc[frame.vehicle_class.isin(self.classes)].copy()
                      for name, frame in source.items()}
        args = dict(
            source=source, mapping=processor_frame(self.mapping, self.scheme),
            setup=self._legacy_setup(periods), pce_factors=self.pce, peak_mode=DEFAULT_PEAK_MODE,
            peak_windows={p: tuple(v) for p, v in self.windows.items()},
            confirmed_peak_periods={p: tuple(v) for p, v in periods.items()} or None,
        )
        if self.scheme == MOVEMENT_SCHEME_V2:
            # V2 requires a mapping for every detected sheet, so the analysis input
            # is the explicitly selected set. Retain the full exclusion audit in Mapping.
            result = services.analyze_single_dry_run(**args, detected_sheets=self.included)
        else:
            result = services.analyze_single(**args, generate_workbook=False)
        if result.normalized.empty or not all(math.isfinite(result.normalized[k].sum()) for k in ("count", "pcu")):
            raise ValueError("ไม่มียอดสำหรับวิเคราะห์ หรือมีค่าตัวเลขนอกช่วงคำนวณ")
        result.normalized.attrs["missing_counts"] = {
            name: [pair for pair in self.source.missing[name] if pair[1] in self.classes]
            for name in self.included
        }
        # The processor maps non-numeric cells to zero. Keep source status
        # separate from its calculation columns, in original per-sheet order.
        result.normalized.attrs["count_status"] = {
            name: tuple(source[name]["source_count_status"]) for name in self.included
        }
        return result

    def analyze(self) -> None:
        if not self.workflow.readiness.mapping:
            raise ValueError(self.issues[0])
        # On failure invalidate previous calculations, even for an explicit rerun.
        self.result = None
        self._sync()
        result = self._process({})
        summary = _result_summary(result)
        candidates = _candidates(result, self.windows)
        self.result, self._summary, self.candidates = result, summary, candidates
        self.suggested = {
            peak["period"]: [peak["start"], peak["end"]]
            for peak in summary["peaks"]
            if [peak["start"], peak["end"]] in candidates[peak["period"]]
        }
        self._sync()

    def confirm(self, periods: dict) -> None:
        if not self.workflow.readiness.analysis:
            raise ValueError("กรุณาวิเคราะห์ข้อมูลก่อนยืนยัน Peak")
        selection = _periods(periods)
        for period, pair in selection.items():
            if pair not in self.candidates[period]:
                raise ValueError(f"Peak {period} ต้องเป็นชั่วโมงเต็มที่มี 4 ช่วงย่อยในช่วงค้นหา")
        result = self._process(selection)
        summary = _result_summary(result)
        self.result, self._summary, self.periods = result, summary, selection
        self._sync()

    def snapshot(self) -> dict:
        included = self.included
        warnings = self._import_warnings + self.source.warnings(included, self.setup["survey_date"])
        warnings.extend(self.scope_warnings[name] for name in included if name in self.scope_warnings)
        preview = self.source.preview(included, self.scope_hours)
        if any(row["include_in_report"] and "combined" in (row["from_stream"], row["to_stream"])
               for row in self.mapping):
            warnings.append("ต้นฉบับมีรายการที่นับรวมทางหลักและทางขนาน แยกยอดย่อยของรายการนั้นไม่ได้")
        if self.workflow.readiness.analysis and not all(self.candidates.values()):
            warnings.append("ช่วงค้นหามีข้อมูลไม่ครบ 4 ช่วงย่อยของชั่วโมง โปรดตรวจช่วงค้นหา Peak")
        if self.legacy_notice:
            warnings.append(self.legacy_notice)
        return deepcopy({
            "filename": self.filename, "sheets": self.scope_sheets, "setup": self.setup,
            "vehicleClasses": self.classes,
            "scheme": self.scheme, "site": self.site, "mapping": self.mapping, "pce": self.pce,
            "defaults": {"pce": get_default_pce_factors(), "windows": {"AM": list(AM_WINDOW), "PM": list(PM_WINDOW)}},
            "windows": self.windows, "reviewed": self.reviewed, "issues": self.issues,
            "overlaps": self.source.overlaps, "duplicates": self.duplicates,
            "warnings": warnings, "preview": preview, "previewSheets": included if preview else [],
            "analyzed": self.workflow.readiness.analysis, "confirmed": self.workflow.readiness.review,
            "suggested": self.suggested, "periods": self.periods, "peakCandidates": self.candidates,
            "legacyMode": self.legacy_mode, "legacyNotice": self.legacy_notice,
            "qc": [], "hourly": [], "peaks": [], "total": {}, "vehicles": [], **self._summary,
        })

    def restore(self, filename: str, data: bytes) -> None:
        from .core_files import restore_config

        config, warnings = restore_config(self, filename, data)
        self.configure(config)
        self._import_warnings = warnings
        self.result = None
        self._sync()

    def save(self, kind: str) -> tuple[str, bytes]:
        from .core_files import save_config

        return save_config(self, kind)

    def legacy(self, mode: str) -> bytes:
        from .core_files import legacy_workbook

        if not self.workflow.readiness.review:
            raise ValueError("กรุณายืนยัน Peak เช้าและเย็นก่อนส่งออก")
        data, self.legacy_mode, self.legacy_notice = legacy_workbook(self, mode)
        if (self.site["type"] != "four_leg" or self.site["rotation"] or "frontageLegs" in self.site or
                self.site["angles"] != site_settings({})["angles"] or
                any(row["to_stream"] or row.get("opening_id") or row["from_stream"] == "combined"
                    for row in self.mapping if row["include_in_report"])):
            self.legacy_notice = (
                self.legacy_notice + " แม่แบบเดิมใช้รหัสพื้นฐานและผังสี่แยก "
                "ดูคู่ทางเข้าออกและผังที่เลือกในรายงาน A4 และตารางจับคู่ Studio"
            ).strip()
        self.mark_exported({"legacy": self.legacy_mode, "requested": mode})
        return data
