"""Translate display routes to the validated V1/V2 processor mapping without changing either scheme."""
from __future__ import annotations

from collections import defaultdict
import math

import pandas as pd

from ..constants import FACILITY_TYPE_OPTIONS, SOURCE_STREAM_OPTIONS
from ..importer import extract_raw_direction
from ..mapping import (
    default_mapping_for_sheets, normalize_mapping_for_scheme,
    normalize_physical_movement, physical_mapping_from_code,
)
from ..movement_scheme import MOVEMENT_SCHEME_V1, MOVEMENT_SCHEME_V2
from .core_input import text

ARMS = ("N", "E", "S", "W")
SOURCE = {"M": "mainline", "F": "frontage", "combined": "other", "": "other"}
TURN = {"L": "left", "T": "through", "R": "right", "U": "u_turn", "": ""}
TYPES = {"four_leg": 4, "three_leg": 3, "segment": 2, "uturn": 2}


def flag(value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError("ตัวเลือกต้องระบุเปิดหรือปิด")
    return value


def _angle(value: float) -> float:
    if type(value) not in (int, float) or not -360 <= value <= 360 or not math.isfinite(value):
        raise ValueError("ระบุมุมเป็นองศาระหว่าง −360 และ 360")
    return value


def _arms(value: list) -> list[str]:
    if not isinstance(value, list) or any(v not in ARMS for v in value) or len(set(value)) != len(value):
        raise ValueError("ขาถนนไม่ถูกต้อง")
    return list(value)


def frontage_legs(site: dict) -> list[str]:
    """Legacy sites use one switch. An explicit subset refers to physical arms."""
    if "frontageLegs" in site:
        return site["frontageLegs"]
    return site["legs"] if site.get("frontage") else []


def site_settings(site: dict) -> dict:
    if not isinstance(site, dict):
        raise ValueError("กรุณาตรวจผังถนน")
    kind = text(site.get("type", "four_leg"))
    if kind not in TYPES:
        raise ValueError("ไม่พบรูปแบบจุดสำรวจนี้")
    legs = _arms(site.get("legs", list(ARMS)))
    if len(legs) != TYPES[kind]:
        raise ValueError("เลือกจำนวนขาถนนให้ตรงกับผัง")
    if len(legs) == 2 and abs(ARMS.index(legs[0]) - ARMS.index(legs[1])) != 2:
        raise ValueError("กรุณาเลือกปลายทางตรงข้ามกัน")
    openings = _arms(site.get("uturns", [] if kind == "segment" else legs))
    angles = site.get("angles", {})
    if not isinstance(angles, dict):
        raise ValueError("ตรวจสอบมุมขาถนน")
    angles = {leg: _angle(angles.get(leg, 90 * i)) for i, leg in enumerate(ARMS)}
    active_angles = sorted(angles[leg] % 360 for leg in legs)
    if any((b - a) % 360 < 35 for a, b in zip(active_angles, active_angles[1:] + active_angles[:1])):
        raise ValueError("มุมขาถนนต้องห่างกันอย่างน้อย 35 องศา")
    if kind == "uturn" and not set(openings).intersection(legs):
        raise ValueError("เลือกช่องเปิดกลับรถอย่างน้อยหนึ่งด้าน")
    active = flag(site.get("frontage", False))
    selected = _arms(site.get("frontageLegs", legs if active else []))
    if not set(selected).issubset(legs):
        raise ValueError("เลือกทางขนานเฉพาะขาที่มีอยู่ในผัง")
    if "frontage" in site and active != bool(selected):
        raise ValueError("การเปิดทางขนานไม่ตรงกับขาถนนที่เลือก")
    # Retain the older all/none representation and canonicalize the subset order.
    partial = 0 < len(selected) < len(legs)
    return {
        "type": kind, "legs": legs, "frontage": bool(selected), "uturns": openings,
        **({"frontageLegs": [k for k in ARMS if k in selected]} if partial else {}),
        "angles": angles,
        "rotation": _angle(site.get("rotation", 0)),
    }


def physical(code: str, scheme: str) -> tuple[str, str, str]:
    """V2's operator-facing travel heading differs from its legacy processor leg token."""
    parsed = physical_mapping_from_code(code, scheme)
    if parsed is None:
        return "", "", ""
    turn = normalize_physical_movement(parsed.movement)
    if scheme == MOVEMENT_SCHEME_V1:
        return code[0], code[0] if turn == "U" else code[1], turn
    heading = ARMS.index(parsed.approach)
    offset = {"L": -1, "T": 0, "R": 1, "U": 2}[turn]
    return ARMS[(heading + 2) % 4], ARMS[(heading + offset) % 4], turn


def initial_rows(names: list[str]) -> list[dict]:
    rows = default_mapping_for_sheets(names).to_dict("records")
    for row in rows:
        row.update(source_stream="other", from_stream="", to_stream="")
    return rows


def align_rows(rows: list, names: list[str], scheme: str) -> list[dict]:
    """Require the exact sheet set on mutation. Presets are reconciled separately by sheet name."""
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("ตารางจับคู่ไม่ถูกต้อง")
    by_name = {text(row.get("raw_sheet")): row for row in rows}
    if set(by_name) != set(names) or len(rows) != len(names):
        raise ValueError("รายชื่อชีตไม่ตรงกับไฟล์ที่นำเข้า หรือมีชีตซ้ำในตารางจับคู่")
    output = []
    for name in names:
        row = by_name[name]
        code = text(row.get("movement_code"), 16).strip().upper()
        origin, destination, turn = physical(code, scheme)
        start = text(row.get("from_stream"), 16)
        end = text(row.get("to_stream"), 16)
        if start not in SOURCE or end not in SOURCE:
            raise ValueError("ประเภททางหลักหรือทางขนานไม่ถูกต้อง")
        raw_direction = text(row.get("raw_direction")) or extract_raw_direction(name) or ""
        source = text(row.get("source_stream"))
        if start or source not in {"service_road", "other", "ramp"}:
            source = SOURCE[start]
        facility = text(row.get("facility_type")) or ("frontage" if start == "F" else "at_grade")
        if facility not in FACILITY_TYPE_OPTIONS or source not in SOURCE_STREAM_OPTIONS:
            raise ValueError("ตรวจสอบประเภททางในตารางจับคู่")
        item = {
            "raw_sheet": name, "raw_direction": raw_direction,
            "raw_movement_label": text(row.get("raw_movement_label")) or raw_direction,
            "movement_code": code, "from_stream": start, "to_stream": end,
            "from_leg": origin, "to_leg": destination, "turn_type": turn,
            "include_in_report": flag(row.get("include_in_report", True)),
            "include_in_peak": flag(row.get("include_in_peak", True)),
            "source_stream": source, "facility_type": facility, "aggregation_method": "sum",
        }
        for key in ("note", "remark", "opening_id"):
            if row.get(key):
                item[key] = text(row[key])
        if not item["include_in_report"]:
            item["exclusion_reason"] = (
                "พักชีตยอดรวมตามที่เลือก" if "+" in raw_direction else "ผู้ใช้พักชีตจากรายงาน"
            )
        output.append(item)
    return output


def processor_frame(rows: list[dict], scheme: str) -> pd.DataFrame:
    """Use original processor fields for pipeline and legacy files, never display geometry."""
    frame = pd.DataFrame(rows)
    if scheme == MOVEMENT_SCHEME_V2:
        frame["turn_type"] = frame["turn_type"].map(TURN)
    return normalize_mapping_for_scheme(frame, scheme)


def inspect_routes(rows: list[dict], site: dict, empty_sheets: set[str]) -> tuple[list[str], list[list[str]]]:
    issues = []
    frontage = frontage_legs(site)
    groups: dict[tuple, list] = defaultdict(list)
    included = [row for row in rows if row["include_in_report"]]
    if not included:
        issues.append("เลือกชีตสำหรับรายงานอย่างน้อยหนึ่งชีต")
    elif not any(row["include_in_peak"] for row in included):
        issues.append("เลือกชีตสำหรับหา Peak อย่างน้อยหนึ่งชีตที่รวมในรายงาน")
    for row in included:
        name = row["raw_sheet"]
        if name in empty_sheets:
            issues.append(f"{name} ไม่มีข้อมูลนับรถ ตรวจไฟล์หรือพักชีตนี้")
        if not row["from_leg"]:
            issues.append(f"{name} ยังไม่ได้ระบุรหัสทิศที่ถูกต้อง")
            continue
        a, b, turn = row["from_leg"], row["to_leg"], row["turn_type"]
        pair = row["from_stream"], row["to_stream"]
        if a not in site["legs"] or b not in site["legs"]:
            issues.append(f"{name} เส้นทางนี้ไม่มีในผังที่เลือก")
        if turn == "U":
            if a not in site["uturns"] or site["type"] == "segment":
                issues.append(f"{name} ผังนี้ไม่อนุญาตให้กลับรถจาก {a}")
            if a in frontage and "" in pair:
                issues.append(f"{name} ระบุทั้งทางเข้าและออกสำหรับการกลับรถ หรือระบุว่าต้นฉบับรวมทาง")
        if pair[0] == "F" and a not in frontage:
            issues.append(f"{name} ทางเข้าขา {a} ไม่มีทางขนาน")
        if pair[1] == "F" and b not in frontage:
            issues.append(f"{name} ทางออกขา {b} ไม่มีทางขนาน")
        if "combined" in pair and any(stream in {"F", "M"} for stream in pair):
            issues.append(f"{name} เมื่อแหล่งข้อมูลรวมทางแล้ว แยกประเภททางจากยอดรวมไม่ได้")
        groups[(a, b, *pair, row.get("opening_id", ""))].append(name)
    return issues, [group for group in groups.values() if len(group) > 1]
