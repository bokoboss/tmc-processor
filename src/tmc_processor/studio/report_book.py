"""Single-image print sheet plus filterable audit data and editable Excel charts."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.cell import get_column_letter
from openpyxl.worksheet.page import PageMargins

from ..constants import VEHICLE_CLASSES
from ..summaries import THAI_VEHICLE_LABELS
from .report_art import INK, PALE, clean
from .report_data import Report, clock, hour_label, total
from .report_database import add_database


def _print_page(ws, png: bytes):
    ws.title = "A4"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.print_options.horizontalCentered = True
    ws.print_options.verticalCentered = True
    ws.page_margins = PageMargins(left=0.1, right=0.1, top=0.1, bottom=0.1, header=0, footer=0)
    for column in range(1, 29):
        ws.column_dimensions[get_column_letter(column)].width = 5.75
    for row in range(1, 21):
        ws.row_dimensions[row].height = 30
    ws.print_area = "A1:AB20"
    image = Image(BytesIO(png))
    image.width = 1120
    image.height = 1120 * 210 / 297
    ws.add_image(image, "A1")


def _sheet(book, name, labels, rows, widths=(), summary=False):
    ws = book.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "B2"
    header = PatternFill("solid", fgColor=INK[1:])
    shaded = PatternFill("solid", fgColor=PALE[1:])
    bold = Font(name="Sarabun", bold=True, color=INK[1:])
    title = Font(name="Sarabun", bold=True, color="FFFFFF")
    ws.row_dimensions[1].height = 25

    def write(row, values):
        for j, v in enumerate(values, 1):
            cell = ws.cell(row, j)
            if isinstance(v, str):
                # Text stays text even when a project name starts with '='.
                cell.value = clean(v)
                cell.data_type = "s"
            else:
                cell.value = v
            if row == 1:
                cell.font = title
                cell.fill = header
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif isinstance(v, float):
                cell.number_format = "#,##0.000" if v % 1 else "#,##0"

    write(1, labels)
    for i, row in enumerate(rows, 2):
        write(i, row)
    if summary:
        for cell in ws[ws.max_row]:
            cell.fill = shaded
            cell.font = bold
    end = ws.max_row - int(summary)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(labels))}{end}"
    for i, label in enumerate(labels):
        ws.column_dimensions[get_column_letter(i + 1)].width = widths[i] if i < len(widths) else max(14, len(label) + 4)
    return ws


def _hour_rows(r, directions):
    for h in [*r.all_hours, None]:
        scope = r.all_hours if h is None else [h]
        values = ([s.volume(scope) for s in r.table] if directions else
                  [total(r.by_class.get((v, t)) for t in scope) for v in r.visible_classes])
        yield [
            hour_label(h) if h is not None else "รวม", *values, total(r.counts.get(t) for t in scope),
            total(r.by_hour.get(t) for t in scope),
        ]


def _trace(r):
    selected = {s: col for col in r.diagram for s in col.sheets}
    table = {s: col for col in r.table for s in col.sheets}
    for row in r.mapping:
        sheet = row["raw_sheet"]
        record = [
            sheet, row.get("movement_code"), row.get("from_leg"), row.get("from_stream"),
            row.get("to_leg"), row.get("to_stream"), row.get("include_in_report", True),
            row.get("include_in_peak", True),
        ]
        if sheet in selected:
            record.extend([selected[sheet].label, table[sheet].label,
                           total(r.by_sheet.get((sheet, h)) for h in r.all_hours)])
        yield record


def _intervals(r):
    # Keep a compact row per source interval for tracing direction and vehicle
    # totals. An explicitly measured 0 remains a number. Missing cells stay blank.
    rows = {}
    for v in r.source.itertuples():
        key = (v.raw_sheet, v.minute)
        if key not in rows:
            rows[key] = ({}, [], v.include_in_peak)
        counts, pcu, _ = rows[key]
        if v.observed:
            counts[v.vehicle_class] = counts.get(v.vehicle_class, 0) + v.count
            pcu.append(v.pcu)
    for (sheet, minute), (counts, pcu, peak) in rows.items():
        yield [
            sheet, r.routes[sheet].label, clock(minute), clock(minute + 15), bool(peak),
            *[counts.get(v) for v in r.classes], total(counts.values()), total(pcu),
        ]


def _charts(book, r, by_hour, shares):
    ws = book.create_sheet("Charts")
    ws.sheet_view.showGridLines = False
    trend = LineChart()
    trend.title = "ปริมาณจราจรรายชั่วโมง (PCU/ชม.)"
    trend.height, trend.width = 10, 22
    trend.legend = None
    n = len(r.all_hours)
    trend.add_data(Reference(by_hour, min_col=by_hour.max_column, min_row=1, max_row=n + 1), titles_from_data=True)
    trend.set_categories(Reference(by_hour, min_col=1, min_row=2, max_row=n + 1))
    trend.series[0].graphicalProperties.line.solidFill = "285188"
    ws.add_chart(trend, "B2")
    composition = BarChart()
    composition.type = "bar"
    composition.title = "สัดส่วนประเภทรถตามจำนวนคัน"
    composition.height, composition.width = 11, 22
    composition.legend = None
    composition.y_axis.numFmt = "0%"
    composition.add_data(Reference(shares, min_col=5, min_row=1, max_row=shares.max_row), titles_from_data=True)
    composition.set_categories(Reference(shares, min_col=1, min_row=2, max_row=shares.max_row))
    composition.series[0].graphicalProperties.solidFill = "075F94"
    ws.add_chart(composition, "B23")


def workbook(r: Report, png: bytes) -> bytes:
    book = Workbook()
    book.properties.creator = "TMC Processor"
    _print_page(book.active, png)
    by_hour = _sheet(
        book, "Directions", ["เวลา", *(s.label for s in r.table), "รวมคัน", "รวม PCU"],
        _hour_rows(r, True), summary=True,
    )
    _sheet(book, "Vehicles", ["เวลา", *r.visible_classes, "รวมคัน", "รวม PCU"],
           _hour_rows(r, False), summary=True)
    _sheet(book, "Peak", ["ช่วง", "เริ่ม", "สิ้นสุด", "PCU/ชม.", "PCU สูงสุด 15 นาที", "PHF"],
           ([p, clock(pk.start), clock(pk.start + 60), pk.volume, pk.max_15, pk.phf]
            for p, pk in r.peaks.items()))
    shares = _sheet(
        book, "Composition", ["รหัส", "ประเภทรถ", "PCE", "จำนวนคัน", "สัดส่วน"],
        ([v, THAI_VEHICLE_LABELS[v], r.pce[v], r.class_counts[v],
          r.class_counts[v] / r.count if r.count and r.class_counts[v] is not None else None]
         for v in r.visible_classes), widths=(14, 44),
    )
    for row in shares.iter_rows(min_row=2, min_col=5, max_col=5):
        row[0].number_format = "0.00%"
    _sheet(
        book, "Mapping",
        ["ชีต", "รหัส", "มาจาก", "ทางเข้า", "ไปทาง", "ทางออก", "รายงาน", "หา Peak", "ในผัง", "ในตาราง", "PCU ทั้งช่วง"],
        _trace(r), widths=(31,),
    )
    _sheet(
        book, "Intervals",
        ["ชีต", "เส้นทาง", "เริ่ม", "สิ้นสุด", "หา Peak", *r.classes, "รวมคัน", "รวม PCU"],
        _intervals(r), widths=(31, 19),
    )
    _sheet(
        book, "Survey", ["รายการ", "ข้อมูล"],
        [*r.setup.items(), ("scheme", "approach_movement" if r.v2 else "from_to"), ("site", r.site["type"]),
         *([("frontageLegs", ",".join(k for k in r.legs if k in r.frontage_legs))] if "frontageLegs" in r.site else []),
         *([("vehicle_classes", ", ".join(r.classes))] if r.classes != VEHICLE_CLASSES else []),
         ("period", r.period), ("splitDiagram", r.split_diagram), ("splitTable", r.split_table),
         ("blank_values", r.blanks), ("selected_count", r.count), ("selected_pcu", r.pcu),
         *((f"angle_{k}", r.angle(k)) for k in r.legs)], widths=(34, 90),
    )
    _charts(book, r, by_hour, shares)
    add_database(book, [("", r)])
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
