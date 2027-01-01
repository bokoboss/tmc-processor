"""Snapshot of source observations. Reading a sheet or changing a route never reparses Excel."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from io import BytesIO
import math
import re
from typing import Any

from ..batch import derive_survey_date_text_from_filename
from ..importer import ParsedSheet, load_detected_sheet_details
from ..time_utils import time_to_minutes


# Public inputs end up in Excel text cells as well as in the browser. Reject
# explicit formulas and illegal XML characters instead of silently changing data.
def text(value: object, limit: int = 512) -> str:
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("ข้อความไม่ถูกต้องหรือยาวเกินกำหนด")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", value):
        raise ValueError("พบอักขระที่ไม่รองรับใน Excel")
    if re.match(r"^[=+@-]", value.lstrip()) and value.strip() != "-":
        raise ValueError("กรุณาใส่ข้อความที่ไม่ขึ้นต้นด้วยเครื่องหมายสูตร Excel")
    return value


_MONTHS = (
    ("มค", "มกราคม"), ("กพ", "กุมภาพันธ์"), ("มีค", "มีนาคม"), ("เมย", "เมษายน"),
    ("พค", "พฤษภาคม"), ("มิย", "มิถุนายน"), ("กค", "กรกฎาคม"), ("สค", "สิงหาคม"),
    ("กย", "กันยายน"), ("ตค", "ตุลาคม"), ("พย", "พฤศจิกายน"), ("ธค", "ธันวาคม"),
)
_MONTH_INDEX = {name: index for index, row in enumerate(_MONTHS, 1) for name in row}
_THAI_DATE = re.compile(r"(?<!\d)(\d{1,2})\s*(" + "|".join(_MONTH_INDEX) + r")\s*(\d{4}|\d{2})(?!\d)")


def survey_date(value: object) -> str:
    """Read common Thai and ISO survey forms, keeping impossible dates unknown."""
    if isinstance(value, date):
        return date(value.year, value.month, value.day).isoformat()
    candidate = derive_survey_date_text_from_filename(str(value))
    try:
        if candidate:
            return date.fromisoformat(candidate).isoformat()
        numeric = re.search(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})[/.-]((?:20|25)\d{2})(?!\d)", str(value))
        if numeric:
            day, month, year = map(int, numeric.groups())
            return date(year - 543 if year >= 2400 else year, month, day).isoformat()
        match = _THAI_DATE.search(str(value).replace(".", ""))
        if match:
            day, month, year = match.groups()
            year = int(year) + (2500 if len(year) == 2 else 0)
            return date(year - 543 if year >= 2400 else year, _MONTH_INDEX[month], int(day)).isoformat()
    except ValueError:
        return ""
    return ""


def _heading(parsed: ParsedSheet) -> tuple[str, str]:
    rows = parsed.raw.iloc[: min((parsed.debug.first_data_row or 1) - 1, 24), :30]
    point, observed = "", ""
    for _, row in rows.iterrows():
        values = row.dropna().tolist()
        for index, label in enumerate(values):
            if "วันที่สำรวจ" in str(label) or "survey date" in str(label).lower():
                for item in values[index:index + 2]:
                    observed = survey_date(item) or observed
            if "จุดสำรวจ" in str(label) and len(values) > index + 1:
                try:
                    point = text(str(values[index + 1]))
                except ValueError:
                    pass  # Optional hint. Never import a formula as an editable default.
    return point, observed


def _overlaps(details: dict[str, ParsedSheet]) -> list[dict]:
    """Check declared sums at the original interval and vehicle-class grain.

    Similar totals alone do not establish a parent/child relationship. A
    declared sum with different components is still unsafe to add twice.
    """
    directions = {name: info.debug.raw_direction for name, info in details.items()}
    values: dict[str, Counter] = {}
    for name, info in details.items():
        cells = Counter()
        for row in info.data.itertuples(index=False):
            cells[(row.time_start, row.time_end, row.vehicle_class)] += float(row.count)
        values[name] = cells

    findings = []
    aggregates = {}
    for name, direction in directions.items():
        if "+" not in direction:
            continue
        parts = set(direction.split("+"))
        # A workbook may contain only subtotals, without any component sheets.
        # Their shared direction is a conflict, never proof of a removable sum.
        for other, included in aggregates.items():
            shared = parts & included
            if shared:
                findings.append({"aggregate": other, "children": [name],
                                 "matched": False, "shared": sorted(shared)})
        aggregates[name] = parts
        children = [sheet for sheet, d in directions.items() if d in parts]
        if not children:
            continue
        combined = Counter()
        for sheet in children:
            combined.update(values[sheet])
        matched = len(parts) == len(children) and combined.keys() == values[name].keys() and combined == values[name]
        findings.append({"aggregate": name, "children": children, "matched": matched})
    return findings


def _raw_table(parsed: ParsedSheet) -> dict:
    """Show original values including zeros, blank cells and invalid text."""
    columns = [v["vehicle_class"] for v in parsed.debug.vehicle_class_columns]
    rows: dict[int, list] = {}
    for row in parsed.data.itertuples(index=False):
        raw = row.source_count_raw
        if row.source_count_status == "blank":
            value = None
        elif row.source_count_status == "invalid" or isinstance(raw, str):
            value = str(raw)
        else:
            value = float(row.count)
        cells = rows.setdefault(row.source_row, [row.time_start.strftime("%H:%M"), row.time_end.strftime("%H:%M")])
        cells.append(value)
    return {"columns": ["เริ่ม", "สิ้นสุด", *columns], "rows": list(rows.values())}


class Observations:
    def __init__(self, filename: str, data: bytes):
        try:
            details = load_detected_sheet_details(BytesIO(data))
        except Exception as exc:
            raise ValueError("อ่านสมุดงานไม่ได้ ตรวจไฟล์ Excel และการป้องกันด้วยรหัสผ่าน") from exc
        if not details or not any(not parsed.data.empty for parsed in details.values()):
            raise ValueError("ไม่พบข้อมูลนับรถในชีตทิศทาง ตรวจชื่อชีต เวลา และหัวตารางประเภทรถ")
        self.raw = {k: info.data for k, info in details.items()}
        self.sheets: list[dict] = []
        self.hourly: dict[str, dict[int, float]] = {}
        self.dates: dict[str, str] = {}
        self.missing: dict[str, list[list]] = {}
        self.tables: dict[str, dict] = {}
        self.overlaps = _overlaps(details)
        self.point = ""
        for name, parsed in details.items():
            frame = parsed.data
            point, observed = _heading(parsed)
            self.point = self.point or point
            if observed:
                self.dates[name] = observed
            blank, invalid = [], 0
            hourly: dict[int, float] = defaultdict(float)
            for row in frame.itertuples(index=False):
                if not math.isfinite(row.count):
                    raise ValueError(f"{name} มีจำนวนรถนอกช่วงที่คำนวณได้")
                if row.source_count_status == "blank":
                    blank.append([time_to_minutes(row.time_start), row.vehicle_class])
                if row.source_count_status == "invalid":
                    invalid += 1
                hourly[row.time_start.hour] += float(row.count)
            if not math.isfinite(sum(hourly.values())):
                raise ValueError(f"{name} มียอดรวมที่คำนวณไม่ได้")
            self.hourly[name] = dict(hourly)
            self.missing[name] = blank
            self.tables[name] = _raw_table(parsed)
            warning = ""
            if frame.empty:
                warning = "ไม่พบเวลาและข้อมูลประเภทรถ"
            elif invalid:
                warning = f"มีข้อมูลที่อ่านเป็นจำนวนไม่ได้ {invalid} ช่อง"
            self.sheets.append({
                "name": name, "date": observed, "total": sum(hourly.values()) if hourly else None,
                "rows": len(self.tables[name]["rows"]),
                "start": "" if frame.empty else frame["time_start"].min().strftime("%H:%M"),
                "end": "" if frame.empty else frame["time_end"].iloc[-1].strftime("%H:%M"),
                "warning": warning, "blank_values": len(blank), "invalid_values": invalid,
                "aggregate": "+" in parsed.debug.raw_direction,
                "vehicles": self.tables[name]["columns"][2:],
            })
        self.filename_date = survey_date(filename)
        observed_dates = set(self.dates.values())
        self.date = next(iter(observed_dates)) if len(observed_dates) == 1 else self.filename_date
        first = min(sheet["start"] for sheet in self.sheets if sheet["rows"])
        last = max(sheet["end"] for sheet in self.sheets if sheet["rows"])
        self.period = f"{first}-{last}"

    def conflicts(self, included: list[str]) -> list[str]:
        problems = []
        selected = set(included)
        for group in self.overlaps:
            if group["aggregate"] in selected and selected.intersection(group["children"]):
                if group.get("shared"):
                    problems.append(f"{group['aggregate']} กับ {group['children'][0]} มีทิศ {', '.join(group['shared'])} ซ้ำกัน เลือกเพียงชีตเดียว")
                else:
                    problems.append(f"เลือกชีตรวม {group['aggregate']} หรือชีตย่อย {', '.join(group['children'])} อย่างใดอย่างหนึ่ง")
        return problems

    def warnings(self, included: list[str], chosen_date: str) -> list[str]:
        messages = []
        dates = {self.dates[s] for s in included if s in self.dates}
        dates.update(filter(None, (self.filename_date, survey_date(chosen_date))))
        if len(dates) > 1:
            messages.append("วันที่ในชีต ชื่อไฟล์ หรือข้อมูลโครงการต่างกัน ตรวจวันที่ใช้ในรายงาน " + ", ".join(sorted(dates)))
        for group in self.overlaps:
            if not group["matched"] and not group.get("shared"):
                messages.append(f"{group['aggregate']} มียอดตามช่วงเวลาและประเภทรถไม่ตรงกับชีตย่อย หรือมีชีตย่อยไม่ครบ")
        return messages

    def preview(self, included: list[str], hourly=None) -> list[dict]:
        hourly = self.hourly if hourly is None else hourly
        if self.conflicts(included) or any(not hourly[k] for k in included):
            return []
        totals: Counter = Counter()
        for name in included:
            totals.update(hourly[name])
        return [{"hour": f"{hour:02}:00", "count": total} for hour, total in sorted(totals.items())]
