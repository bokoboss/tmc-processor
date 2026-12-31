"""Studio reports generated in memory from one confirmed analysis."""

from __future__ import annotations

from io import BytesIO

from .report_book import workbook
from .report_data import Report
from .report_page import figure, page


def _pdf(png: bytes) -> bytes:
    """Embed the exact page composition once without lossy JPEG conversion."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    buffer = BytesIO()
    size = landscape(A4)
    canvas = Canvas(buffer, pagesize=size, pageCompression=1, invariant=1)
    canvas.setTitle("TMC · A4")
    canvas.setCreator("TMC Processor")
    canvas.drawImage(ImageReader(BytesIO(png)), 0, 0, *size)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def build_report(snapshot: dict, result, options: dict) -> dict[str, bytes]:
    """Create the A4 page, three figures, print PDF and editable audit workbook."""
    report = Report(snapshot, result, options)
    full_page = page(report).png(3564)
    return {
        "a4.png": full_page,
        "flow.png": figure(report, "flow").png(3360),
        "hourly.png": figure(report, "hourly").png(3360),
        "vehicles.png": figure(report, "vehicles").png(3360),
        "report.xlsx": workbook(report, full_page),
        "report.pdf": _pdf(full_page),
    }
