"""Page A and its standalone panels, all drawn from the same projection."""

from __future__ import annotations

import math
from itertools import groupby

from ..constants import VEHICLE_CLASSES
from .report_art import ACCENT, BLUE, INK, LINE, MID, PALE, SIDE, SUB, WASH, WHITE, Art, number
from .report_data import PERIODS, Report, hour_label, total
from .report_flow import flow

VEHICLE_NAMES = dict(zip(VEHICLE_CLASSES, (
    "จักรยาน", "จยย./สามล้อ", "รถนั่ง ≤ 7 คน", "รถนั่ง > 7 คน", "โดยสารเล็ก", "โดยสารกลาง",
    "โดยสารใหญ่", "บรรทุก 4 ล้อ", "บรรทุก 6 ล้อ", "บรรทุก 10 ล้อ", "พ่วง", "กึ่งพ่วง",
)))


def _join(*parts):
    return "   •   ".join(str(value) for value in parts if value)


def _header(a: Art, r: Report):
    s = r.setup
    a.text(46, 34, s.get("project_name") or "ผลสำรวจปริมาณจราจร", 17.5, False, SUB, width=1120)
    a.rect(46, 50, 131, 40, INK)
    a.text(111, 78, s.get("tmc_id") or "TMC", 23, True, WHITE, "middle", 117)
    point = s.get("survey_point")
    point = point if point and point != r.name else ""
    a.text(195, 82, r.name, 33, True, width=610 if point else 963)
    a.text(1165, 80, point, 23, True, BLUE, "end", 340)
    info = _join(r.date, r.time, s.get("weather"), s.get("surveyor") or s.get("responsible_party"))
    a.text(46, 117, info, 20, False, SUB, width=1120)
    for x, name, value, unit in ((1187, "จำนวนรถ", r.count, "คัน"), (1472, "ปริมาณจราจร", r.pcu, "PCU")):
        a.line(x, 35, x, 115)
        a.text(x + 33, 56, f"{name} {r.duration}", 18, False, SUB)
        a.text(x + 33, 107, number(value), 41, True, width=155)
        a.text(x + 200, 106, unit, 19, True, BLUE)
    a.line(46, 135, 1736, 135, INK, 1.7)


def _columns(r, by_route):
    if by_route:
        return [(s.label, s.values) for s in r.table]
    return [(v, {h: r.by_class.get((v, h)) for h in r.all_hours}) for v in r.visible_classes]


def _grid(a: Art, r: Report, width, height, by_route):
    """Time is always the row axis. Missing observations keep a dash."""
    cols = _columns(r, by_route)
    if by_route:
        label = "แยกทางขนาน" if r.split_table else "รวมทางขนาน"
        warning = "ต้นฉบับรวม M/F" if r.combined and r.split_table else ""
        a.title(width, "ปริมาณจราจรจำแนกตามทิศทาง",
                _join(label if r.has_frontage else "", warning, f"{len(cols)} ทิศทาง", "PCU"))
    else:
        a.title(width, "ปริมาณจราจรจำแนกตามประเภทรถ", "จำนวนคันและยอดรวม PCU")
    time_w, sum_w = 65, 75
    end = width - sum_w * (1 if by_route else 2)
    cell_w = (end - time_w) / len(cols)
    header = 52 if by_route else 32
    top = 35
    body = top + header
    rh = (height - body) / (len(r.all_hours) + 1)
    fs = min(17, rh * 0.77)
    a.rect(0, top, width, header, INK)
    baseline = top + header * 0.5 + 6
    a.text(time_w / 2, baseline, "เวลา", 16.5, True, WHITE, "middle")
    dividers = [time_w]
    if by_route:
        a.text(width - sum_w / 2, baseline, "รวม", 17, True, WHITE, "middle")
        left = time_w
        for leg, group in groupby(r.table, lambda s: s.route.origin):
            span = cell_w * len(list(group))
            a.rect(left, top, span, 26, SIDE[leg])
            a.text(left + span / 2, top + 19, f"{leg}  จาก{r.label(leg)}" if span > 55 else leg,
                   16, True, WHITE, "middle", span - 6)
            a.rect(left, top + 26, span, 26, PALE)
            left += span
            dividers.append(left)
    else:
        dividers += [end, end + sum_w]
        a.text(end + sum_w / 2, baseline, "รวมคัน", 16.5, True, WHITE, "middle")
        a.text(end + 1.5 * sum_w, baseline, "PCU", 16.5, True, WHITE, "middle")
    for j, (label, _) in enumerate(cols):
        x = time_w + j * cell_w
        color = WHITE
        if by_route:
            color = {"M": BLUE, "F": "#ad420b"}.get(r.table[j].route.entry, INK)
            if color != INK:
                a.rect(x + 1, top + 27, cell_w - 2, 24, "#dfedf6" if color == BLUE else "#ffebd7")
        a.text(x + cell_w * 0.5, body - 7 if by_route else baseline, label, 16.5, True, color, "middle", cell_w - 4)
    for row, hour in enumerate([*r.all_hours, None]):
        y = body + rh * row
        baseline = y + rh * 0.5 + fs * 0.35
        summary = hour is None
        period = r.highlight(hour)
        color = ACCENT[period]
        selected = not period or r.period in ("all", period)
        fill = PALE if summary else WASH[period] if period and selected else "#f3f6f8" if row % 2 else WHITE
        a.rect(0, y, width, rh, fill)
        if summary:
            a.line(0, y, width, y, INK, 1.6)
        if period and selected:
            a.rect(0, y, 4, rh, color)
        a.text(time_w / 2, baseline, "รวม" if summary else hour_label(hour),
               fs, bool(period) or summary, color, "middle", time_w - 11)
        for j, (_, values) in enumerate(cols):
            value = total(values.values()) if summary else values.get(hour)
            a.text(time_w + cell_w * (j + 1) - 3, baseline, number(value), fs, summary,
                   INK, "end", cell_w - 5)
        for offset, values in enumerate([r.by_hour] if by_route else [r.by_hour, r.counts]):
            value = total(values.values()) if summary else values.get(hour)
            a.text(width - sum_w * offset - 7, baseline, number(value), fs, True, color, "end", sum_w - 12)
    for line in dividers:
        a.line(line, top + 26 if by_route else body, line, height)
    a.line(0, height, width, height)


def _peak_cards(a: Art, r: Report):
    for i, (p, name) in enumerate(PERIODS.items()):
        peak = r.peaks.get(p)
        color = ACCENT[p]
        with a.group(i * 353, 0):
            a.rect(0, 0, 335, 94, WASH[p])
            a.rect(0, 0, 5, 94, color)
            a.text(15, 29, "เร่งด่วน" + name, 19, True, color)
            a.text(319, 29, peak.label + " น." if peak else "ไม่มีข้อมูล", 17.5, False, INK, "end")
            a.text(15, 78, number(peak.volume) if peak else "—", 34, True, color, width=116)
            a.text(137, 77, "PCU/ชม.", 15.5, False, SUB)
            phf = f"{peak.phf:.3f}" if peak and peak.phf is not None else "—"
            a.text(319, 77, "PHF " + phf, 17, True, INK, "end", 100)


def _trend(a: Art, r: Report, width, height):
    a.title(width, "ปริมาณจราจรรายชั่วโมง", "รวมทุกทิศทาง • PCU/ชม.")
    hours = r.all_hours
    values = [v for v in r.by_hour.values() if v is not None]
    high = max([1, *values])
    low = min([0, *values])
    power = 10 ** math.floor(math.log10((high - low) / 3))
    step = math.ceil((high - low) * 1.07 / 3 / power * 2) * power / 2
    floor = math.floor(low / step) * step
    limit = math.ceil((high * 1.07 - floor) / step)
    left, top, bottom = 62, 60, height - 31
    dx = (width - left) / len(hours)
    size = min(16.5, dx * 0.36)

    def ordinate(value):
        return bottom - (value - floor) / (limit * step) * (bottom - top)

    for i in range(limit + 1):
        value = floor + step * i
        y = ordinate(value)
        a.text(left - 8, y + 5, f"{value:,.0f}" if step >= 1 else f"{value:.1f}",
               15, False, SUB, "end", left - 10)
        a.line(left, y, width, y, LINE, 1, "3 4")
    points = []
    for i, h in enumerate(hours):
        x = left + (i + 0.5) * dx
        period = r.highlight(h)
        a.text(x, bottom + 23, hour_label(h), size, bool(period), ACCENT[period], "middle", dx - 3)
        v = r.by_hour.get(h)
        if v is not None:
            points.append((h, x, ordinate(v), v))
    for _, block in groupby(enumerate(points), key=lambda pair: pair[1][0] - pair[0] * 60):
        segment = [v for _, v in block]
        d = "M" + " L".join(f"{x} {y}" for _, x, y, _ in segment)
        a.path(d + f" V{ordinate(0)} H{segment[0][1]} Z", fill="#e8f2f7")
        a.path(d, MID, 3)
    for h, x, y, v in points:
        p = r.highlight(h)
        radius = 6.5 if p else 4.3
        a.circle(x, y, radius + 1.5, WHITE)
        a.circle(x, y, radius, ACCENT[p] if p else MID)
        a.text(x, y - 12, number(v), size, bool(p), ACCENT[p], "middle", dx - 2)
    a.line(left, bottom, width, bottom, SUB)


def _composition(a: Art, r: Report, width, height):
    a.title(width, "สัดส่วนยานพาหนะ", f"คิดจากจำนวนรถ {number(r.count)} คัน")
    half = width / 2
    ordered = sorted(r.visible_classes, key=lambda v: -(r.class_counts[v] or 0))
    rows = len(ordered)
    if rows > 6:
        rows = (rows + 1) // 2
        a.line(half, 38, half, height)
    else:
        half = width
    ry = (height - 36) / rows
    for i, code in enumerate(ordered):
        x = (half + 18) * (i // rows)
        y = 36 + ry * (i % rows) + ry * 0.5
        count = r.class_counts[code]
        share = count / r.count if r.count and count is not None else None
        bw = half - 270
        a.text(x, y + 6, code, 16.5, True, BLUE, width=47)
        a.text(x + 54, y + 6, VEHICLE_NAMES[code], 16.5, width=111)
        a.rect(x + 172, y - 6, bw, 12, PALE)
        if share is not None:
            a.rect(x + 172, y - 6, max(0, min(1, share)) * bw, 12, BLUE if i < 3 else MID)
        a.text(x + half - 19, y + 6, "—" if share is None else f"{share:.2%}", 17, True, INK, "end", 74)


def _notes(r: Report):
    sources = {s.route.origin for s in r.diagram}
    scope = f"สำรวจ {len(r.classes)} ประเภท" if len(r.classes) < len(VEHICLE_CLASSES) else ""
    missing = "— ไม่มีข้อมูล" if r.blanks or set(r.legs) - sources else ""
    return _join(scope, "คำนวณยอดรวมก่อนปัดเศษ", "Peak เฉพาะชีตที่เลือก" if r.partial_peak else "", missing)


def page(r: Report) -> Art:
    a = Art(1782, 1260)
    _header(a, r)
    a.line(749, 157, 749, 1165)
    with a.group(46, 156):
        flow(a, r)
    with a.group(46, 821):
        _peak_cards(a, r)
    for by_route, y, height in ((True, 156, 377), (False, 554, 361)):
        columns = len(_columns(r, by_route))
        fixed = 140 if by_route else 215
        width = min(970, max(600, fixed + columns * 170))
        with a.group(766 + (970 - width) / 2, y):
            _grid(a, r, width, height, by_route)
    with a.group(46, 945):
        _trend(a, r, 688, 220)
    with a.group(766, 945):
        _composition(a, r, 970, 220)
    a.line(46, 1188, 1736, 1188, INK, 1.6)
    code_key = ("V2 ทิศเดินรถ ตามด้วย L ซ้าย T ตรง R ขวา U กลับรถ" if r.v2 else
                "V1 มาจาก / ไปทาง   N เหนือ   E ตะวันออก   S ใต้   W ตะวันตก   U กลับรถ")
    a.text(46, 1214, code_key + "   •   M ทางหลัก   F ทางขนาน", 15.5, True, width=963)
    a.text(1736, 1214, _notes(r), 15.5, False, SUB, "end", 707)
    period = r.setup.get("survey_period")
    custom_period = period if period and period.replace("-", "–") != r.day_time.split()[0] else ""
    caption = _join(r.setup.get("caption_text"), custom_period, r.setup.get("note"))
    a.text(46, 1238, caption, 15.5, False, SUB, width=1120)
    a.text(1736, 1238, _join("ผังสังเขป ไม่อิงมาตราส่วน", f"ตารางทั้งวัน {r.day_time}"), 15.5,
           False, SUB, "end", 540)
    return a


def figure(r: Report, kind: str) -> Art:
    width, height = {"flow": (688, 648), "hourly": (920, 304), "vehicles": (970, 308)}[kind]
    a = Art(width + 52, height + 148)
    point = r.setup.get("survey_point")
    place = _join(r.setup.get("tmc_id"), r.name, point if point != r.name else "")
    a.text(26, 35, place, 21, True, width=width)
    a.text(26, 60, _join(r.date, r.time if kind != "hourly" else r.day_time), 16.5,
           False, SUB, width=width * 0.67)
    if kind != "vehicles":
        selected = "ทั้งช่วง" if r.period == "all" else "เร่งด่วน" + PERIODS[r.period]
        a.text(a.width - 26, 60, f"{selected}   {number(r.pcu)} PCU", 16, True, BLUE, "end", width * 0.31)
    a.line(26, 73, a.width - 26, 73)
    with a.group(26, 91):
        if kind == "flow":
            flow(a, r)
        elif kind == "hourly":
            _trend(a, r, width, height)
        else:
            _composition(a, r, width, height)
    a.line(26, a.height - 43, a.width - 26, a.height - 43)
    for i, (p, peak) in enumerate(r.peaks.items()):
        a.text(26 + 175 * i, a.height - 16, PERIODS[p] + " " + peak.label + " น.", 16,
               True, ACCENT[p], width=168)
    note = "ร้อยละของจำนวนรถ" if kind == "vehicles" else _notes(r)
    a.text(a.width - 26, a.height - 16, note, 15, False, SUB, "end", width - 355)
    return a
