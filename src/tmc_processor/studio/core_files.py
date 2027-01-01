"""Lossless Studio interchange and read-only use of the validated Standard/Safe PNG backends."""
from __future__ import annotations

from io import BytesIO
import json
from typing import TYPE_CHECKING

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd

from .. import exporter, mapping, mapping_preset, session
from ..application import services
from ..constants import VEHICLE_CLASSES, AM_WINDOW, PM_WINDOW
from ..movement_scheme import MOVEMENT_SCHEME_V2
from .core_mapping import initial_rows, processor_frame, site_settings
from .uploads import read_json

if TYPE_CHECKING:
    from .core import Survey

STUDIO = "TMC Studio"
VERSION = 2
PER_LEG_VERSION = 3
VEHICLE_VERSION = 4
SHEET = "Studio Mapping v2"
PER_LEG_SHEET = "Studio Mapping v3"


def _site_version(site: dict) -> int:
    # Prevent a v2-only reader from silently enabling frontage on every arm.
    return PER_LEG_VERSION if "frontageLegs" in site else VERSION


def _check_site_version(site: dict, version: int) -> None:
    if not isinstance(site, dict) or version != _site_version(site):
        raise ValueError("รุ่นผังไม่ตรงกับข้อมูลทางขนานรายขา")


FIELDS = (
    "raw_sheet", "movement_code", "from_stream", "to_stream", "include_in_report", "include_in_peak",
    "raw_direction", "raw_movement_label", "facility_type", "source_stream", "opening_id", "note", "remark",
)
ALIASES = {"tmc_title": "tmc_name", "survey_date_text": "survey_date",
           "responsible_party": "surveyor", "show_u_turn": "show_uturn"}


def _legacy_site(rows: list[dict]) -> dict:
    return site_settings({"frontage": any(r.get("from_stream") == "F" for r in rows)})


def _studio_needed(survey: Survey, kind: str) -> bool:
    if survey.site != _legacy_site(survey.mapping):
        return True
    if kind == "project" and (survey.setup["note"] or survey.setup["output_name"]):
        return True
    return any(
        row["to_stream"] or row["from_stream"] == "combined" or row.get("opening_id")
        or (kind != "preset" and (row.get("note") or row.get("remark")))
        for row in survey.mapping
    )


def _studio_excel(survey: Survey) -> bytes:
    """Keep editable route pairs. Older readers must reject an unsupported format."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = PER_LEG_SHEET if "frontageLegs" in survey.site else SHEET
    sheet.append(FIELDS)
    for row in survey.mapping:
        sheet.append([row.get(key, "") for key in FIELDS])
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions
    for i, col in enumerate(sheet.columns, 1):
        sheet.column_dimensions[get_column_letter(i)].width = min(50, max(len(str(c.value)) for c in col) + 5)
        col[0].fill = PatternFill("solid", fgColor="193559")
        col[0].font = Font(name="Calibri", color="FFFFFF", bold=True)
    meta = workbook.create_sheet("Metadata")
    meta.append(("field", "value"))
    # Old read_mapping_excel_with_metadata rejects an unknown scheme explicitly.
    meta.append(("movement_code_scheme", f"studio_mapping_v{_site_version(survey.site)}"))
    meta.append(("scheme", survey.scheme))
    meta.append(("site", json.dumps(survey.site, ensure_ascii=False)))
    meta.append(("application", STUDIO))
    meta.column_dimensions["A"].width = 28
    meta.column_dimensions["B"].width = 85
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def save_config(survey: Survey, kind: str) -> tuple[str, bytes]:
    if kind not in ("mapping", "preset", "project"):
        raise ValueError("ไม่รู้จักชนิดการบันทึก")
    if kind == "project" and survey.batch:
        raise ValueError("บันทึกโครงการได้เฉพาะงานไฟล์เดียว")
    if _studio_needed(survey, kind) or (kind != "mapping" and survey.classes != VEHICLE_CLASSES):
        if kind == "mapping":
            return "studio_mapping.xlsx", _studio_excel(survey)
        obj = {
            "application": STUDIO, "schema_version": _site_version(survey.site), "kind": kind,
            "scheme": survey.scheme, "site": survey.site, "mapping": survey.mapping,
        }
        if survey.classes != VEHICLE_CLASSES:
            obj.update(schema_version=VEHICLE_VERSION, vehicleClasses=survey.classes)
        if kind == "project":
            obj.update(setup=survey.setup, pce=survey.pce, windows=survey.windows,
                       source_file_name=survey.filename, source_sha256=survey.source_revision)
        name = "studio.tmcproj.json" if kind == "project" else "studio.mapping.json"
        return name, json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")

    frame = processor_frame(survey.mapping, survey.scheme)
    if kind == "mapping":
        return "tmc_mapping.xlsx", mapping.mapping_to_excel_bytes(frame, survey.scheme)
    if kind == "preset":
        for field in ("note", "remark"):
            if any(row.get(field) for row in survey.mapping):
                frame[field] = [row.get(field, "") for row in survey.mapping]
        preset = mapping_preset.build_mapping_preset(frame, movement_code_scheme=survey.scheme)
        return "tmc.mapping.json", mapping_preset.serialize_mapping_preset(preset)

    setup = survey._legacy_setup(survey.periods)
    project = session.build_project_session(
        metadata=setup, directions=setup, mapping=frame, movement_code_scheme=survey.scheme,
        detected_sheet_names=list(survey.source.raw), peak_settings=setup, pce_factors=survey.pce,
        source_file_name=survey.filename, source_file_size=survey.source_size,
    )
    # Unknown fields are ignored by the legacy Single reader.
    project["source_sha256"] = survey.source_revision
    return "tmc.tmcproj.json", session.session_to_json_bytes(project)


def _check_source(survey: Survey, obj: dict) -> None:
    if survey.batch:
        raise ValueError("เปิดไฟล์โครงการได้เฉพาะงานไฟล์เดียว")
    digest = obj.get("source_sha256")
    if (obj.get("source_file_name") not in (None, "", survey.filename)
            or obj.get("source_file_size") not in (None, "", survey.source_size)
            or (digest is not None and digest != survey.source_revision)):
        raise ValueError("โครงการนี้ใช้ไฟล์ต้นฉบับอื่น กรุณาเลือก Excel ที่ใช้บันทึกโครงการ")


def _legacy_json(survey: Survey, obj: dict, original: bytes, project: bool) -> tuple[dict, list]:
    config = {}
    if obj.get("schema_version", 1) != 1:
        raise ValueError("รุ่นไฟล์ที่นำเข้าไม่รองรับ ห้ามแปลงโดยทิ้งข้อมูลการจับคู่")
    raw_rows = obj.get("mapping", {}).get("rows", []) if project else obj.get("mapping_rows", [])
    if not isinstance(raw_rows, list) or len(raw_rows) > 1000 or not all(isinstance(r, dict) for r in raw_rows):
        raise ValueError("จำนวนหรือรูปแบบแถวจับคู่ไม่ถูกต้อง")
    if any({"from_stream", "to_stream", "opening_id"}.intersection(r) for r in raw_rows):
        raise ValueError("พบคู่ทางเข้าออกในไฟล์รุ่นเก่า โปรดใช้ไฟล์ Studio ต้นฉบับเพื่อรักษาข้อมูล")
    if project:
        _check_source(survey, obj)
        if not isinstance(obj.get("mapping"), dict):
            raise ValueError("ไม่พบข้อมูลโครงการที่อ่านได้")
        loaded = session.session_from_json(original)
        fields = loaded.session
        setup = {ALIASES.get(k, k): v for k, v in {**fields["metadata"], **fields["directions"]}.items()}
        peaks = fields["peaks"]
        windows = {
            key: [peaks.get(f"{key.lower()}_peak_window_start") or defaults[0],
                  peaks.get(f"{key.lower()}_peak_window_end") or defaults[1]]
            for key, defaults in (("AM", AM_WINDOW), ("PM", PM_WINDOW))
        }
        declared = fields["mapping"]["detected_sheet_names"]
        if declared and set(declared) != set(survey.source.raw):
            raise ValueError("ชีตของโครงการเดิมไม่ตรงกับสมุดงานนี้")
        config.update(setup=setup, pce=fields["pce_factors"], windows=windows)
        scheme = fields["mapping"]["movement_code_scheme"]
        rows = fields["mapping"]["rows"]
        if not rows and (declared or fields["source_file_name"]):
            rows = initial_rows(list(survey.source.raw))
    else:
        loaded = mapping_preset.load_mapping_preset(original)
        scheme = mapping_preset.detect_mapping_preset_scheme(loaded)
        # Keep extra and missing names available for explicit reconciliation.
        names = [row["raw_sheet"] for row in raw_rows]
        rows = mapping_preset.apply_mapping_preset_to_detected_sheets(loaded, names).mapping.to_dict("records")
    streams = {row["raw_sheet"]: row.get("source_stream") for row in raw_rows}
    config["mapping"] = _legacy_rows(rows, streams)
    config["scheme"] = scheme
    config["site"] = _legacy_site(config["mapping"])
    return config, list(loaded.warnings)


def _legacy_rows(rows: list[dict], streams: dict) -> list[dict]:
    for row in rows:
        # The legacy cleaner defaults blank streams to mainline, although a
        # missing source is not a recorded mainline observation.
        source = row["source_stream"] if str(streams.get(row["raw_sheet"]) or "").strip() else "other"
        row.update(source_stream=source, from_stream={"mainline": "M", "frontage": "F"}.get(source, ""), to_stream="")
    return rows


def _read_excel(data: bytes) -> tuple[dict, list]:
    with pd.ExcelFile(BytesIO(data)) as workbook:
        if SHEET in workbook.sheet_names or PER_LEG_SHEET in workbook.sheet_names:
            metadata = pd.read_excel(workbook, sheet_name="Metadata", keep_default_na=False)
            values = dict(zip(metadata.field, metadata.value))
            versions = {f"studio_mapping_v{v}": v for v in (VERSION, PER_LEG_VERSION)}
            version = versions.get(values.get("movement_code_scheme"))
            if values.get("application") != STUDIO or version is None:
                raise ValueError("รุ่นไฟล์จับคู่ไม่ตรงกับ TMC Studio")
            site = read_json(values["site"].encode("utf-8"))
            _check_site_version(site, version)
            sheet = PER_LEG_SHEET if version == PER_LEG_VERSION else SHEET
            frame = pd.read_excel(workbook, sheet_name=sheet, keep_default_na=False, dtype=object)
            if not set(FIELDS[:6]).issubset(frame.columns):
                raise ValueError("ไฟล์จับคู่ขาดคอลัมน์หลักของ Studio")
            return {
                "site": site, "scheme": values["scheme"],
                "mapping": frame.to_dict("records"),
            }, []
        name = "Mapping" if "Mapping" in workbook.sheet_names else workbook.sheet_names[0]
        frame = pd.read_excel(workbook, sheet_name=name, keep_default_na=False, dtype=object)
        if {"from_stream", "to_stream"}.intersection(frame.columns):
            raise ValueError("พบข้อมูลทางเข้าออกโดยไม่มีรุ่นผัง โปรดใช้ไฟล์ Studio ต้นฉบับ")
        if "raw_sheet" not in frame:
            raise ValueError("ไม่พบชีตจับคู่ Mapping")
        streams = {row["raw_sheet"]: row.get("source_stream") for row in frame.to_dict("records")}
    loaded = mapping.read_mapping_excel_with_metadata(BytesIO(data))
    rows = _legacy_rows(loaded.mapping.to_dict("records"), streams)
    return {"mapping": rows, "scheme": loaded.movement_code_scheme, "site": _legacy_site(rows)}, list(loaded.warnings)


def _read_json(survey: Survey, data: bytes, filename: str) -> tuple[dict, list, bool]:
    obj = read_json(data)
    project = filename.lower().endswith(".tmcproj.json")
    if obj.get("application") == STUDIO:
        if obj.get("schema_version") not in (VERSION, PER_LEG_VERSION, VEHICLE_VERSION) or obj.get("kind") not in ("project", "preset"):
            raise ValueError("ไม่รองรับรุ่นไฟล์ Studio นี้")
        scoped = obj["schema_version"] == VEHICLE_VERSION
        if not scoped:
            _check_site_version(obj.get("site"), obj["schema_version"])
        project = obj["kind"] == "project"
        keys = ("site", "mapping", "scheme") + (("vehicleClasses",) if scoped else ())
        if project:
            _check_source(survey, obj)
            if not obj.get("source_sha256"):
                raise ValueError("ไม่พบข้อมูลอ้างอิง Excel ต้นฉบับ")
            keys += ("setup", "windows", "pce")
        return {k: obj[k] for k in keys}, [], project
    project = project or "mapping" in obj
    config, notices = _legacy_json(survey, obj, data.decode("utf-8-sig").encode(), project)
    return config, notices, project


def restore_config(survey: Survey, filename: str, data: bytes) -> tuple[dict, list]:
    try:
        if filename.lower().endswith((".xlsx", ".xlsm")):
            config, notices = _read_excel(data)
            project = False
        elif filename.lower().endswith(".json"):
            config, notices, project = _read_json(survey, data, filename)
        else:
            raise ValueError("เลือกไฟล์ Mapping Excel, Preset หรือโครงการ")
        if project:
            config.setdefault("vehicleClasses", list(VEHICLE_CLASSES))
        rows = config["mapping"]
        if not isinstance(rows, list) or len(rows) > 1000:
            raise ValueError("จำนวนแถวในตารางจับคู่ไม่ถูกต้อง")
        by_name = {row["raw_sheet"]: row for row in rows}
        source = list(survey.source.raw)
        if len(by_name) != len(rows):
            raise ValueError("ไฟล์มีแถวจับคู่ซ้ำในชีตเดียวกัน ตรวจข้อมูลก่อนเลือก")
        present = set(source).intersection(by_name)
        if not present or (project and set(source) != set(by_name)):
            raise ValueError("ไม่พบรายการชีตที่ตรงกับไฟล์ต้นฉบับ")
        missing = [name for name in source if name not in present]
        extra = [name for name in by_name if name not in present]
        if missing:
            notices.append("ชีตที่ยังไม่มีในชุดจับคู่ " + ", ".join(missing))
        if extra:
            notices.append("ชีตในชุดจับคู่ที่ไม่มีในไฟล์นี้ " + ", ".join(extra))
        if not missing and not extra and source != list(by_name):
            notices.append("ลำดับชีตเปลี่ยนไป จับคู่ตามชื่อชีต กรุณาตรวจทาน")
        if project:
            notices.append("เปิดการตั้งค่าจากไฟล์โครงการ โดยไม่นำค่า Peak ที่เคยยืนยันมาใช้")
        config["mapping"] = [by_name.get(row["raw_sheet"], row) for row in initial_rows(source)]
        config["reviewed"] = False
        return config, notices
    except (KeyError, AttributeError, TypeError, IndexError, OverflowError) as exc:
        raise ValueError("รูปแบบไฟล์ตั้งค่าหรือชุดจับคู่ไม่ถูกต้อง") from exc


def legacy_workbook(survey: Survey, mode: str) -> tuple[bytes, str, str]:
    if mode not in ("standard", "safe"):
        raise ValueError("เลือกรูปแบบ Standard หรือ Safe PNG")
    result = survey.result
    frame = processor_frame(survey.mapping, survey.scheme)
    setup = survey._legacy_setup(survey.periods)
    if survey.scheme == MOVEMENT_SCHEME_V2:
        if mode == "safe":
            raise ValueError("ระบบรหัส V2 รองรับ Standard และภาพรายงาน A4")
        data = services.export_single_generated(
            result, setup=setup, mapping=frame, export_mode=exporter.V2_TEMPLATE_EXPORT_MODE,
            source_file_name=survey.filename,
        )
        return data, "standard", ""

    native = mode == "standard"
    notice = ""
    if native:
        try:
            binding = services.assess_standard_peak_binding(setup)
            native = bool(binding) and all(entry.matched for entry in binding)
        except (OSError, ValueError, RuntimeError, KeyError):
            native = False
        if not native:
            notice = "แม่แบบเดิมไม่พร้อมหรือไม่รองรับ Peak ที่ยืนยัน ใช้ Safe PNG พร้อมชั่วโมงเดิม"
    requested = exporter.STANDARD_REPORT_EXPORT_MODE if mode == "standard" else exporter.SAFE_PNG_EXPORT_MODE
    used = exporter.EXCEL_TEMPLATE_EXPORT_MODE if native else exporter.SAFE_PNG_EXPORT_MODE
    data = exporter.export_workbook(
        setup, frame, result.normalized, result.qc, result.hourly, result.movement, result.vehicle, result.peaks,
        pce_factors=survey.pce, use_template_report_layout=native, use_ooxml_native_template=native,
        export_mode=used, export_mode_requested=requested, export_mode_used=used,
        fallback_notice=notice, source_file_name=survey.filename,
    )
    # The native writer can fall back at runtime. Read the actual decision
    # from the bytes rather than sharing process-global warnings across jobs.
    if native:
        check = load_workbook(BytesIO(data), read_only=True, data_only=True)
        try:
            metadata = {r[0]: r[1] for r in check["Export_Metadata"].values if len(r) >= 2}
            if metadata.get("export_mode_used") == exporter.SAFE_PNG_EXPORT_MODE:
                native = False
                notice = "สร้างแม่แบบ Excel ไม่สำเร็จ ใช้ Safe PNG พร้อม Peak ที่ยืนยัน"
        finally:
            check.close()
    return data, "standard" if native else "safe", notice
