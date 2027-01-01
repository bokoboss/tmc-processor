"""Read-only projection of a confirmed survey for A4 and individual figures.

Route identities come from the mapping, never the filename, a worksheet number
or a rounded cell. All quantities stay unrounded until the last drawing step.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

import pandas as pd

from ..constants import VEHICLE_CLASSES
from ..movement_scheme import MOVEMENT_SCHEME_V1, MOVEMENT_SCHEME_V2
from ..peaks import PEAK_SELECTION_USER_CONFIRMED, PEAK_SELECTION_USER_CONFIRMED_BATCH
from ..time_utils import is_supported_peak_period, time_to_minutes
from .core_mapping import frontage_legs, physical


LEGS = "NESW"
ARM = dict(zip(LEGS, ("north", "east", "south", "west")))
THAI = dict(zip(LEGS, ("ทิศเหนือ", "ทิศตะวันออก", "ทิศใต้", "ทิศตะวันตก")))
PERIODS = {"AM": "เช้า", "PM": "เย็น"}
Number = float | None


def clock(minutes: int) -> str:
    return f"{minutes // 60:02}:{minutes % 60:02}"


def hour_label(hour: int) -> str:
    return f"{hour // 60:02}–{hour // 60 + 1:02}"


def total(values) -> Number:
    values = [v for v in values if v is not None]
    return math.fsum(values) if values else None


@dataclass(frozen=True)
class Peak:
    start: int
    volume: float
    phf: Number
    max_15: float

    @property
    def label(self) -> str:
        return f"{clock(self.start)}–{clock(self.start + 60)}"


@dataclass(frozen=True)
class Route:
    code: str
    origin: str
    destination: str
    turn: str
    entry: str
    exit: str
    opening: str = ""

    @property
    def label(self) -> str:
        pair = self.entry if not self.exit or self.entry == self.exit else f" {self.entry or '?'}→{self.exit}"
        return self.code + pair + (f" · {self.opening}" if self.opening else "")

    def merged(self) -> Route:
        return Route(self.code, self.origin, self.destination, self.turn, "", "")


@dataclass
class Series:
    route: Route
    sheets: tuple[str, ...]
    values: dict[int, Number]
    label: str

    def volume(self, hours: list[int]) -> Number:
        return total(self.values.get(h) for h in hours)


def _physical(row: dict, v2: bool) -> Route:
    """V2's first letter is the travel heading, opposite to the incoming arm."""
    code = row["movement_code"]
    origin, destination, turn = physical(code, MOVEMENT_SCHEME_V2 if v2 else MOVEMENT_SCHEME_V1)
    if not origin:
        raise ValueError("ตรวจรหัสทิศก่อนสร้างรายงาน")
    # Guard against stale UI metadata. Legacy normalized V2 "from_leg" is a
    # travel heading, so only compare *physical* values from the Studio mapping.
    if (row.get("from_leg") or origin, row.get("to_leg") or destination) != (origin, destination):
        raise ValueError("ทิศทางในผังไม่ตรงกับการจับคู่ กรุณาตรวจสอบขาเข้าและขาออก")
    entry = row.get("from_stream")
    exit_stream = row.get("to_stream")
    return Route(
        code, origin, destination, turn,
        entry if entry in ("M", "F") else "", exit_stream if exit_stream in ("M", "F") else "",
        str(row.get("opening_id") or ""),
    )


def _confirmed(snapshot: dict, result, frame: pd.DataFrame) -> dict[str, Peak]:
    """Reuse effective values including PHF from the calculation engine."""
    chosen = snapshot.get("periods", {})
    peaks = {}
    timed = frame.loc[frame["include_in_peak"], ["minute", "time_end"]].drop_duplicates()
    slots = {(start, time_to_minutes(end)) for start, end in timed.itertuples(index=False, name=None)}
    for item in result.peaks.itertuples():
        p = item.period
        start = time_to_minutes(item.peak_start)
        if (p not in PERIODS or p in peaks or start is None
                or not is_supported_peak_period(item.peak_start, item.peak_end)
                or tuple(chosen.get(p, ())) != (clock(start), clock(start + 60))
                or item.peak_selection_source not in (
                    PEAK_SELECTION_USER_CONFIRMED, PEAK_SELECTION_USER_CONFIRMED_BATCH
                )):
            raise ValueError("ผลวิเคราะห์ไม่ตรงกับช่วงเวลาที่ผู้ใช้ยืนยัน")
        if not all((t, t + 15) in slots for t in range(start, start + 60, 15)):
            raise ValueError("ช่วงเร่งด่วนที่ยืนยันมีข้อมูล 15 นาทีไม่ครบ 4 ช่วง")
        peaks[p] = Peak(start, item.hourly_pcu, item.phf if pd.notna(item.phf) else None, item.max_15min_pcu)
    if not peaks or peaks.keys() != chosen.keys():
        raise ValueError("กรุณายืนยันชั่วโมงเร่งด่วนก่อนส่งออก")
    return peaks


class Report:
    """One survey day, shared by all six outputs. Minutes mark hour starts."""

    def __init__(self, snapshot: dict, result: Any, options: dict):
        if not snapshot.get("confirmed") or result is None or result.normalized.empty:
            raise ValueError("กรุณาวิเคราะห์และยืนยันชั่วโมงเร่งด่วนก่อนส่งออก")
        self.setup = snapshot["setup"]
        self.filename = snapshot.get("filename", "")
        self.scheme = snapshot["scheme"]
        self.site = snapshot["site"]
        self.legs = [k for k in LEGS if k in self.site["legs"]]
        self.frontage_legs = set(frontage_legs(self.site))
        self.v2 = snapshot["scheme"] == MOVEMENT_SCHEME_V2
        self.period = options.get("period", "all")
        self.split_diagram = options.get("splitDiagram", True)
        self.split_table = options.get("splitTable", True)
        if not isinstance(self.split_diagram, bool) or not isinstance(self.split_table, bool):
            raise ValueError("กรุณาเลือกรูปแบบการแสดงทางขนาน")
        self.mapping = snapshot["mapping"]
        self.routes = {}
        self.combined = set()
        for row in self.mapping:
            if not row.get("include_in_report", True):
                continue
            route = _physical(row, self.v2)
            if route.origin not in self.legs or route.destination not in self.legs:
                raise ValueError("มีทิศทางที่ไม่อยู่ในผังถนน")
            if ((route.entry == "F" and route.origin not in self.frontage_legs) or
                    (route.exit == "F" and route.destination not in self.frontage_legs)):
                raise ValueError("ทางขนานไม่ตรงกับขาถนนที่เลือก")
            if route.turn == "U" and route.origin not in self.site.get("uturns", self.legs):
                raise ValueError("มีการจับคู่กลับรถในทิศที่ไม่ได้เปิดใช้งาน")
            if row.get("from_stream") == "combined" or row.get("to_stream") == "combined":
                self.combined.add(route.code)
            sheet = row["raw_sheet"]
            if sheet in self.routes:
                raise ValueError("พบชื่อชีตซ้ำในชุดจับคู่")
            self.routes[sheet] = route
        normalized = result.normalized
        raw = normalized.loc[normalized["include_in_report"]].copy()
        if raw.empty or not raw["raw_sheet"].isin(self.routes).all():
            raise ValueError("ไม่พบข้อมูลที่ตรงกับการจับคู่ล่าสุด")
        actual = raw["output_movement_code"] if "output_movement_code" in raw else raw["movement_code"]
        if not actual.eq(raw["raw_sheet"].map({s: r.code for s, r in self.routes.items()})).all():
            raise ValueError("รหัสในผลวิเคราะห์ไม่ตรงกับการจับคู่ล่าสุด")
        raw["minute"] = raw["time_start"].map(time_to_minutes)
        if raw["minute"].isna().any() or not all(raw[col].map(math.isfinite).all() for col in ("count", "pcu")):
            raise ValueError("พบเวลาหรือค่าปริมาณจราจรที่ไม่ถูกต้อง")
        raw["hour"] = raw["minute"] // 60 * 60
        self.peaks = _confirmed(snapshot, result, raw)
        self.partial_peak = not raw["include_in_peak"].all()
        self.all_hours = sorted(int(h) for h in raw["hour"].unique())
        if self.period == "all":
            self.hours = self.all_hours
            self.time = f"{clock(int(raw.minute.min()))}–{clock(int(raw.minute.max()) + 15)} น."
        elif self.period in self.peaks:
            self.hours = [self.peaks[self.period].start]
            self.time = f"เร่งด่วน{PERIODS[self.period]} {self.peaks[self.period].label} น."
        else:
            raise ValueError("ไม่พบชั่วโมงเร่งด่วนที่เลือก")
        self.duration = f"{len(self.hours)} ชม."
        self.day_time = f"{clock(int(raw.minute.min()))}–{clock(int(raw.minute.max()) + 15)} น."
        self.pce = result.pce_factors
        # Preserve observed zeroes. Legacy count conversion maps blank source
        # cells to zero. Blank observations must not create measured zeroes.
        missing = normalized.attrs.get("missing_counts", {})
        blanks = {(s, minute, v) for s, rows in missing.items() for minute, v in rows}
        self.blanks = len(blanks)
        raw["observed"] = [
            key not in blanks for key in zip(raw.raw_sheet, raw.minute, raw.vehicle_class)
        ]
        self.source = raw
        measured = raw.loc[raw.observed]
        self.by_sheet = measured.groupby(["raw_sheet", "hour"])["pcu"].sum().to_dict()
        self.by_class = measured.groupby(["vehicle_class", "hour"])["count"].sum().to_dict()
        self.by_hour = measured.groupby("hour")["pcu"].sum().to_dict()
        self.counts = measured.groupby("hour")["count"].sum().to_dict()
        self.pcu = total(self.by_hour.get(h) for h in self.hours)
        self.count = total(self.counts.get(h) for h in self.hours)
        self.class_counts = {
            v: total(self.by_class.get((v, h)) for h in self.hours) for v in VEHICLE_CLASSES
        }
        self.classes = snapshot.get("vehicleClasses", VEHICLE_CLASSES)
        self.visible_classes = self.classes
        if options.get("hideZero"):
            # The hourly table spans the full day even in a Peak-only view.
            intervals = len(raw[["raw_sheet", "minute"]].drop_duplicates())
            statuses = normalized.attrs.get("count_status", {})
            measured_zero = pd.Series(False, index=raw.index)
            for sheet, rows in raw.groupby("raw_sheet"):
                values = statuses.get(sheet, ())
                if len(values) == len(rows):
                    measured_zero.loc[rows.index] = [value == "zero" for value in values]
            zero = {code for code, rows in raw.groupby("vehicle_class")
                    if len(rows) == intervals and measured_zero.loc[rows.index].all()}
            self.visible_classes = [v for v in self.classes if v not in zero] or self.classes
        self.diagram = self._group(self.split_diagram)
        self.table = self._group(self.split_table)
        self.has_frontage = bool(self.frontage_legs)

    def _group(self, split: bool) -> list[Series]:
        groups = defaultdict(list)
        for sheet, route in self.routes.items():
            key = route if split and route.code not in self.combined else route.merged()
            groups[key].append(sheet)

        def order(r: Route):
            return (LEGS.index(r.origin), "LTRU".index(r.turn), r.entry, r.exit, r.opening)

        labels = Counter(route.label for route in groups)
        # Old entry-only and explicit same-stream records can coexist. Retain
        # their different exit semantics even when their short codes coincide.
        return [
            Series(r, tuple(groups[r]), {
                h: total(self.by_sheet.get((sheet, h)) for sheet in groups[r]) for h in self.all_hours
            }, r.label + ("→?" if not r.exit and labels[r.label] > 1 else ""))
            for r in sorted(groups, key=order)
        ]

    def label(self, leg: str, field: str = "label") -> str:
        return str(self.setup.get(f"{ARM[leg]}_{field}") or (THAI[leg] if field == "label" else ""))

    def angle(self, leg: str) -> float:
        angle = self.site.get("angles", {}).get(leg, LEGS.index(leg) * 90)
        return (float(angle) + float(self.site.get("rotation", 0))) % 360

    def highlight(self, hour: int) -> str:
        return next((p for p, peak in self.peaks.items() if peak.start == hour), "")

    @property
    def date(self) -> str:
        return str(self.setup.get("survey_date") or self.setup.get("survey_date_text") or "ไม่ระบุวันที่")

    @property
    def name(self) -> str:
        return str(self.setup.get("tmc_name") or self.setup.get("tmc_title")
                   or self.setup.get("survey_point") or "จุดสำรวจปริมาณจราจร")
