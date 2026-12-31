"""A1 road and volume panels. Draw movement geometry in each arm's frame.

In the north frame traffic enters on the right of the drawing, travels down
and leaves on the left (left-hand driving). Rotating the whole frame preserves
this convention for every arm, including the outgoing head of a U-turn.
"""

from __future__ import annotations

import math
from collections import defaultdict

from .report_art import BLUE, INK, LINE, ORANGE, PALE, SUB, WHITE, Art, number
from .report_data import Report, Route, Series, total


ASPHALT = "#edf2f5"
ARROW = "#455e71"
LANE = {"M": "#dceefa", "F": "#ffebd5", "": WHITE}
COLOR = {"M": BLUE, "F": ORANGE, "": ARROW}


def _tip(a: Art, x, y, angle, size, color):
    with a.group(x, y, angle, size):
        a.path("M0 0 L-0.5 1 L0 0.84 L0.5 1 Z", WHITE, 0.15, color)
        a.path("M0 0 L-0.5 1 L0 0.84 L0.5 1 Z", fill=color)


def _arrow(a: Art, d, width, color):
    a.path(d, WHITE, width + 2.8)
    a.path(d, color, width)


def _glyph(a, r: Route, angle, color):
    with a.group(rotate=angle, scale=0.72):
        path = {
            "L": "M-5 -9 V2 Q-5 7 0 7 H10 M4 1 L10 7 L4 13",
            "T": "M0 -10 V10 M-6 4 L0 10 L6 4",
            "R": "M5 -9 V2 Q5 7 0 7 H-10 M-4 1 L-10 7 L-4 13",
            "U": "M7 -9 V2 A7 7 0 0 1 -7 2 V-8 M-13 -2 L-7 -8 L-1 -2",
        }[r.turn]
        a.path(path, color, 3.0)


def _pavement(a, length, striped, section, junction):
    """Paint the longitudinal median, separated frontage and stop line."""
    start = 0 if section else junction
    for side in (-1, 1):
        if striped:
            lanes = ((5, 46, LANE["M"]), (51, 6, "url(#median)"), (57, 26, LANE["F"]))
            for x, width, paint in lanes:
                a.rect(x if side == 1 else -x - width, -length, width, length - start - 2, paint)
        for x in ((30, 77) if striped else (43,)):
            a.line(side * x, -length, side * x, -start, WHITE, 1.7, "10 6")
        if not section:
            a.line(4 * side, -start - 4, 80 * side, -start - 4, WHITE, 3)
    a.rect(-3, -length, 6, length - start, "#a8bcb6", 2)
    a.rect(-2, -length, 4, length - start - 1, "#fffdf2", 2)


def _movement(a, report, route, length, index, n, striped, section, two_arm):
    """Finish through arrows before the center and bend turns near the mouth."""
    r = route
    offset = (index - (n - 1) / 2) * 8
    angle = report.angle(r.origin)
    tint = COLOR[r.entry]
    width = 3.7 if n <= 2 else 3
    if r.turn == "T":
        lanes = {"F": 75 if two_arm else 70, "M": 40 if two_arm else 37, "": 39}
        x = (lanes[r.entry] if striped else 44) + offset
        stop = 15 if section else 55 if not two_arm else length * 0.43
        _arrow(a, f"M{x} {-length + 8} V{-stop - 10}", 6 if n == 1 else 4.2, tint)
        _tip(a, x, -stop, 180, 15, tint)
        if r.entry:
            a.badge(x, -length + 25, r.entry, 8 if n == 1 else 6, -angle)
    elif r.turn == "U":
        # Each transfer begins in its own channel, then exits in the channel
        # actually recorded. An unknown exit receives a neutral lane and head.
        lanes = {"M": 23 if two_arm else 11, "F": 61, "": 10}
        spread = (index % 2 - 0.5) * 8 if n > 1 else 0
        x = lanes[r.entry] + spread
        end = -(lanes[r.exit] + ((index // 2 - 0.5) * 8 if n > 2 else offset / 2))
        reach = 32 if two_arm else 95
        y = -(reach + index * min(20, (length - reach - 60) / n))
        head = min(y - 30, -length + 56 + index * 7)
        radius = min(25, (x - end) / 2)
        path = (
            f"M{x} {-length + 8} V{y - radius} Q{x} {y} {x - radius} {y} "
            f"H{end + radius} Q{end} {y} {end} {y - radius} V{head + 8}"
        )
        _arrow(a, path, width, tint)
        a.circle(x, -length + 11, 3.8, tint)
        if r.exit != r.entry:
            a.line(end, y - radius, end, head + 8, COLOR[r.exit], width)
        _tip(a, end, head, 0, 11, COLOR[r.exit])
    else:
        left = r.turn == "L"
        x = {"F": 80 if left else 63, "M": 48 if left else 23, "": 80 if left else 21}[r.entry] + offset
        tip = (report.angle(r.destination) - angle) % 360
        # Terminal tangent points toward the selected exit even on skew arms.
        dx = math.sin(math.radians(tip))
        dy = -math.cos(math.radians(tip))
        if left:
            # Aim for a point on the outgoing road, not the axis-aligned
            # corner of the page. This matters when either arm is skew.
            lane = {"M": 45, "F": 72, "": 79}[r.exit] + offset
            tx, ty = dx * 158 + dy * lane, dy * 158 - dx * lane
            start, bend = max(-length + 9, min(-149, ty - 42)), 48
        else:
            tx, ty = -19, -34 - offset
            start, bend = -95, 36
        d = (f"M{x} {-length + 7} V{start} C{x} {start + bend} "
             f"{tx - dx * bend} {ty - dy * bend} {tx - dx * 9} {ty - dy * 9}")
        _arrow(a, d, width, tint)
        _tip(a, tx, ty, tip, 11, COLOR[r.exit] if r.exit else tint)


def _plan(a: Art, report: Report, cx, cy, half_width, half_height, skew):
    two_arm = len(report.legs) == 2
    section = report.site.get("type") == "segment"
    junction = 0 if section else 64 if two_arm else 87
    striped_legs = report.frontage_legs if report.split_diagram else set()
    legs = report.legs
    angles = {k: report.angle(k) for k in legs}
    lengths = {k: 247 if skew else (half_width if round(angles[k]) in (90, 270) else half_height)
               for k in legs}
    by_lane = defaultdict(list)
    for m in report.diagram:
        r = m.route
        if r.turn == "U" and report.setup.get("show_uturn") is False:
            continue
        by_lane[(r.origin, r.turn, r.entry if r.turn != "U" else "")].append(r)
    with a.group(cx, cy, scale=0.59 if skew else 1):
        # Outlines first, then road fill. This keeps intersections open.
        for k in legs:
            with a.group(rotate=angles[k]):
                a.rect(-86, -lengths[k] - 1, 172, lengths[k] + 1, "#adbfc9")
        for k in legs:
            with a.group(rotate=angles[k]):
                a.rect(-84.5, -lengths[k], 169, lengths[k], ASPHALT)
        if not two_arm:
            a.rect(-84.5, -84.5, 169, 169, ASPHALT)
        for k in legs:
            with a.group(rotate=angles[k]):
                _pavement(a, lengths[k], k in striped_legs, section, junction)
                a.badge(0, -lengths[k] - 20, k, 12 if not skew else 18, -angles[k])
        if section:
            with a.group(rotate=angles[legs[0]]):
                a.line(-95, 0, 95, 0, SUB, 2.5, "6 5")
                a.circle(-95, 0, 3, SUB)
                a.circle(95, 0, 3, SUB)
        for (k, _, _), routes in by_lane.items():
            with a.group(rotate=angles[k]):
                for i, route in enumerate(routes):
                    _movement(a, report, route, lengths[k], i, len(routes), k in striped_legs, section, two_arm)


def _arm(a: Art, report: Report, leg: str, w: int, height: int):
    series = [s for s in report.diagram if s.route.origin == leg]
    a.rect(0, 0, w, height, WHITE)
    a.badge(11, 12, leg)
    road = report.label(leg, "road")
    a.text(30, 18, report.label(leg), 18, True, width=w * 0.61 - 32 if road else w - 31)
    a.text(w - 1, 18, road, 16, False, SUB, "end", w * 0.38)
    a.line(0, 26, w, 26, INK, 1.3)
    a.text(4, 43, "รหัสทิศ", 15, False, SUB)
    right = (w * 0.51, w * 0.73, w - 5)
    hours = [[p.start] if (p := report.peaks.get(k)) else [] for k in ("AM", "PM")]
    hours.append(report.all_hours)
    captions = ["เช้า", "เย็น", f"{len(report.all_hours)} ชม."]
    for x, label in zip(right, captions):
        a.text(x, 43, label, 15, True, SUB, "end")
    n = len(series)
    rh = min(26, (height - 47) / (n + 1))
    fs = min(17, rh * 0.75)
    for i in range(n + 1):
        y = 47 + i * rh
        base = y + rh / 2 + fs * 0.36
        if i < n:
            item = series[i]
            route = item.route
            color = COLOR[route.entry]
            if route.entry:
                a.rect(0, y, w, rh, LANE[route.entry])
                a.rect(0, y, 3, rh, color)
            with a.group(13, y + rh / 2, scale=fs / 17):
                _glyph(a, route, report.angle(leg), color)
            a.text(26, base, item.label, fs, True, color, width=w * 0.32 - 27)
            group = [item]
        else:
            a.rect(0, y, w, rh, PALE)
            a.line(0, y, w, y)
            a.text(4, base, "รวมเข้า" if n else "ไม่มีข้อมูล", fs - 0.5, True, width=w * 0.31)
            group = series
            color = INK
        for j, (x, subset) in enumerate(zip(right, hours)):
            value = total(s.volume(subset) for s in group)
            a.text(x, base, number(value), fs, i == n or color not in (INK, ARROW), color, "end",
                   w * (0.19, 0.20, 0.225)[j])


def _section_summary(a: Art, report: Report):
    section = report.site["type"] == "segment"
    groups: dict[str, list[Series]] = defaultdict(list)
    for s in report.diagram:
        if section:
            k = {"M": "M  ทางหลัก", "F": "F  ทางขนาน", "": "ไม่แยกประเภททาง"}[s.route.entry]
        else:
            k = "กลับรถ" if s.route.turn == "U" else "รถตรง"
        groups[k].append(s)
    a.line(0, 0, 688, 0, INK)
    for x, label in [(0, "ปริมาณผ่านแนวนับ" if section else "ปริมาณที่จุดกลับรถ"),
                     (220, "เช้า"), (308, "เย็น"), (406, "ทั้งช่วง"), (680, "สัดส่วน PCU ทั้งช่วง")]:
        a.text(x, 21, label, 17, True, SUB, "end" if x else "start")
    for i, (label, series) in enumerate([*groups.items(), ("รวม", report.diagram)]):
        y = 27 + i * 28
        a.rect(0, y, 688, 28, PALE if label == "รวม" else "#f3f6f7" if i % 2 == 0 else WHITE)
        a.text(5, y + 20, label, 17, label == "รวม")
        hours = [[p.start] if (p := report.peaks.get(k)) else [] for k in ("AM", "PM")]
        for x, subset in zip([220, 308, 406], [*hours, report.all_hours]):
            volume = total(s.volume(subset) for s in series)
            a.text(x, y + 20, number(volume), 17, True, INK, "end", 76)
        base = total(report.by_hour.values())
        ratio = (volume or 0) / base if base else None
        a.rect(432, y + 8, 174, 12, LINE)
        if ratio is not None:
            a.rect(432, y + 8, max(0, min(1, ratio)) * 174, 12, BLUE)
        a.text(680, y + 20, f"{ratio:.1%}" if ratio is not None else "—", 17, True, INK, "end", 68)


def _turn_summary(a: Art, report: Report, width):
    """The vacant corner of a T-junction holds totals, never a fourth arm."""
    groups = defaultdict(list)
    for series in report.diagram:
        groups[{"L": "เลี้ยวซ้าย", "T": "ตรง", "R": "เลี้ยวขวา", "U": "กลับรถ"}[series.route.turn]].append(series)
    a.text(0, 18, "รวมทุกทิศทาง", 18, True)
    a.line(0, 26, width, 26, INK, 1.3)
    a.text(3, 43, "การเดินรถ", 14, False, SUB)
    columns = (width * 0.54, width * 0.75, width - 3)
    scopes = [[report.peaks[k].start] if k in report.peaks else [] for k in ("AM", "PM")]
    scopes.append(report.all_hours)
    for x, title in zip(columns, ("เช้า", "เย็น", "ทั้งช่วง")):
        a.text(x, 43, title, 14, True, SUB, "end")
    for i, (label, rows) in enumerate([*groups.items(), ("รวม", report.diagram)]):
        y = 47 + 26 * i
        final = label == "รวม"
        a.rect(0, y, width, 26, PALE if final else "#f4f7f9" if i % 2 == 0 else WHITE)
        a.text(3, y + 19, label, 16, final, width=width * 0.3)
        for x, scope in zip(columns, scopes):
            value = total(row.volume(scope) for row in rows)
            a.text(x, y + 19, number(value), 16, final, INK, "end", width * 0.19)


def flow(a: Art, report: Report):
    """A 688 by 648 panel shared by the single figure and A4 composition."""
    a.title(688, "ผังปริมาณจราจร")
    if report.split_diagram and report.has_frontage:
        a.badge(285, 13, "M", 11)
        a.text(304, 19, "ทางหลัก (Main)", 17, True, BLUE)
        a.badge(473, 13, "F", 11)
        a.text(492, 19, "ทางขนาน (Frontage)", 17, True, ORANGE)
    else:
        wording = "รวมทางหลักและทางขนาน" if report.has_frontage else "รวมทุกทิศทาง"
        a.text(688, 21, f"{wording}   /   {len(report.diagram)} ทิศทาง", 16, False, SUB, "end")
    a.line(0, 34, 688, 34)
    skew = any(report.angle(k) % 90 for k in report.legs)
    cardinal = {int(report.angle(k) // 90): k for k in report.legs}
    if not skew and len(report.legs) == 2 and set(cardinal) == {1, 3}:
        _plan(a, report, 344, 351, 311, 250, False)
        for i, k in enumerate([cardinal[3], cardinal[1]]):
            with a.group(i * 384, 43):
                _arm(a, report, k, 304, 195)
        with a.group(0, 463):
            _section_summary(a, report)
    else:
        _plan(a, report, 344, 325, 311, 248, skew)
        panel_width = 196 if skew else 239
        keys = sorted(report.legs, key=report.angle) if skew else [cardinal.get(i) for i in range(4)]
        keys.extend([None] * (4 - len(keys)))
        summarized = False
        for j, k in enumerate(keys):
            with a.group(688 - panel_width if j in (0, 1) else 0, 43 if j in (3, 0) else 420):
                if k:
                    _arm(a, report, k, panel_width, 190)
                elif not summarized:
                    _turn_summary(a, report, panel_width)
                    summarized = True
    a.line(0, 616, 688, 616)
    legend = "รหัสตามทิศเดินรถและการเลี้ยว" if report.v2 else "รหัสอ่านจากต้นทางไปปลายทาง"
    if report.combined:
        legend = "ต้นฉบับรวม M/F จึงแยกยอดไม่ได้ (" + ", ".join(sorted(report.combined)) + ")"
    elif report.setup.get("show_uturn") is False:
        legend = "ซ่อนเฉพาะลูกศรกลับรถ ยอดยังรวมทิศกลับรถ"
    elif report.site.get("type") == "segment":
        legend = "เส้นประกลางผังคือแนวนับรถ"
    a.text(0, 638, legend, 15.5, False, SUB, width=330)
    a.text(688, 638, "เช้าและเย็นใช้ PCU/ชม.   •   ทั้งช่วงใช้ PCU", 15.5, False, SUB, "end", 335)
