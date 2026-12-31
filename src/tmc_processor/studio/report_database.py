"""Full-day, source-level observations for Studio workbooks and batch archives."""
from __future__ import annotations

from collections.abc import Iterable
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.filters import AutoFilter
from openpyxl.worksheet.table import Table, TableColumn, TableStyleInfo

from .report_art import INK, clean
from .report_data import Report
from .uploads import InputError

SHEET = "Normalized_Data"
MAX_OBSERVATIONS = 1_048_575  # One Excel row is reserved for the table header.
COLUMNS = (
    "tmc_id", "survey_date", "raw_sheet", "route", "time_start", "time_end",
    "vehicle_class", "count", "pce_factor", "pcu", "source_count_status",
    "from_leg", "from_stream", "to_leg", "to_stream", "turn_type", "opening_id",
    "movement_code", "movement_code_scheme", "include_in_report", "include_in_peak",
    "peak_period", "project", "tmc_name", "survey_point", "source_file",
    "raw_direction", "source_stream", "facility_type", "raw_movement_label",
    "source_direction", "output_movement_code", "approach_direction", "movement_type",
)
WIDTHS = {"project": 36, "tmc_name": 32, "survey_point": 30, "survey_date": 24,
          "source_file": 40, "batch_folder": 42, "raw_sheet": 24, "route": 24,
          "raw_movement_label": 32, "movement_code_scheme": 29}


def check_capacity(count: int):
    if count > MAX_OBSERVATIONS:
        raise InputError("ข้อมูลเกินจำนวนแถวของ Excel กรุณาแยกงานเป็นชุดเล็กลง")


def observations(report: Report):
    """Preserve measured values and physical route identity independently of display options."""
    setup = report.setup
    paths = {m["raw_sheet"]: m for m in report.mapping}
    statuses = {s: iter(values) for s, values in report.source.attrs.get("count_status", {}).items()}
    for v in report.source.itertuples(index=False):
        route = report.routes[v.raw_sheet]
        mapping = paths[v.raw_sheet]
        # V2 codes start with a heading. The physical approach is the opposite arm.
        status = "blank" if not v.observed else "zero" if v.count == 0 else "numeric"
        if v.raw_sheet in statuses:
            status = next(statuses[v.raw_sheet], None)
            if status is None:
                raise InputError("จำนวนรายการฐานข้อมูลไม่ตรงกับชีตต้นทาง")
        recorded = status in ("numeric", "zero")
        peak = "+".join(p for p, slot in report.peaks.items()
                        if v.include_in_peak and slot.start <= v.minute < slot.start + 60)
        yield (
            setup.get("tmc_id"), setup.get("survey_date"), v.raw_sheet, route.label,
            v.time_start, v.time_end, v.vehicle_class, v.count if recorded else None,
            v.pce_factor, v.pcu if recorded else None, status,
            route.origin, mapping.get("from_stream"), route.destination, mapping.get("to_stream"),
            route.turn, route.opening, route.code, report.scheme, True, bool(v.include_in_peak),
            peak, setup.get("project_name"), setup.get("tmc_name"), setup.get("survey_point"),
            report.filename, v.raw_direction, v.source_stream, v.facility_type, v.raw_movement_label,
            v.source_direction, v.output_movement_code, getattr(v, "approach_direction", ""),
            getattr(v, "movement_type", ""),
        )


def _literal(ws, value):
    # User-entered names, dates and sheet labels must never become Excel formulas or errors.
    if isinstance(value, str):
        value = clean(value)
        if value.startswith(("=", "#")):
            cell = WriteOnlyCell(ws, value=value)
            cell.data_type = "s"
            return cell
    return value


def add_database(book: Workbook, reports: Iterable[tuple[str, Report]], *, batch=False):
    """Write a single filterable Excel table with no subtotals or rounded display values."""
    ws = book.create_sheet(SHEET)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "D2"
    ws.sheet_properties.tabColor = "075F94"
    labels = COLUMNS + (("batch_folder",) if batch else ())
    ws.row_dimensions[1].height = 25
    header = []
    for i, label in enumerate(labels, 1):
        dim = ws.column_dimensions[get_column_letter(i)]
        dim.width = WIDTHS.get(label, max(14, len(label) + 5))
        cell = WriteOnlyCell(ws, value=label)
        cell.font = Font(name="Sarabun", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=INK[1:])
        cell.alignment = Alignment(vertical="center")
        header.append(cell)
    ws.append(header)
    n = 0
    for folder, report in reports:
        check_capacity(n + len(report.source))
        for values in observations(report):
            row = [_literal(ws, x) for x in values]
            if batch:
                row.append(_literal(ws, folder))
            ws.append(row)
            n += 1
    if not n:
        raise InputError("ไม่มีข้อมูลที่ยืนยันแล้วสำหรับฐานข้อมูล")
    ref = f"A1:{get_column_letter(len(labels))}{n + 1}"
    table = Table(displayName="TrafficData", ref=ref, autoFilter=AutoFilter(ref=ref),
                  tableColumns=[TableColumn(id=i, name=label) for i, label in enumerate(labels, 1)])
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    # Column names are explicit because streamed worksheets have no readable header cells.
    ws.tables.add(table)


def batch_database(reports: Iterable[tuple[str, Report]]) -> bytes:
    book = Workbook(write_only=True)
    book.properties.creator = "TMC Processor"
    try:
        add_database(book, reports, batch=True)
    except Exception:
        # Finalize openpyxl's temporary streams on an interrupted export too.
        # No partially written workbook is returned to the workspace.
        if book.worksheets:
            book.save(BytesIO())
        raise
    output = BytesIO()
    book.save(output)
    return output.getvalue()
