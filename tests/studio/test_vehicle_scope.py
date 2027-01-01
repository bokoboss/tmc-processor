from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
import pytest

from tmc_processor.constants import VEHICLE_CLASSES
from tmc_processor.studio.core import Survey
from tmc_processor.studio.report_data import Report
from tmc_processor.studio.report import build_report
from tmc_processor.studio.report_page import page

DEMO = Path(__file__).parents[2] / "samples/demo/DEMO_TMC1_FourLeg.xlsx"
FIVE = VEHICLE_CLASSES[:5]


def survey(data=None, v2=False):
    item = Survey(DEMO.name, data or DEMO.read_bytes())
    preset = DEMO.with_name(DEMO.stem + ("_approach_v2" if v2 else "") + ".mapping.json")
    item.restore(preset.name, preset.read_bytes())
    return item


def reduced(blank=False):
    book = load_workbook(DEMO)
    for sheet in book:
        sheet.delete_cols(8, 7)
        if blank:
            for row in range(5, sheet.max_row + 1):
                sheet.cell(row, 3).value = 0
                sheet.cell(row, 4).value = 0
            sheet.cell(5, 4).value = None
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()


@pytest.mark.parametrize("v2", [False, True])
def test_five_matches_physical_columns_and_invalidates(v2):
    full = survey(v2=v2)
    full.analyze()
    full.confirm(full.suggested)
    baseline = full.snapshot()
    assert baseline["vehicleClasses"] == VEHICLE_CLASSES
    assert baseline["total"]["count"] == 25801
    full.mark_exported({})
    full.configure({"vehicleClasses": FIVE})
    assert full.result is None and not full.periods and not full.workflow.readiness.export
    assert any("นอกขอบเขต" in msg for msg in full.snapshot()["warnings"])
    five = survey(reduced(), v2)
    assert any("ขาดคอลัมน์" in msg for msg in five.snapshot()["warnings"])
    five.configure({"vehicleClasses": FIVE})
    for item in (five, full):
        item.analyze()
        item.confirm(item.suggested)
        state = item.snapshot()
        assert sum(s["total"] for s in state["sheets"]) == state["total"]["count"]
        assert sum(v["count"] for v in state["preview"]) == state["total"]["count"] == 21605
        assert state["total"]["pcu"] == pytest.approx(16638.141)
        assert set(item.result.normalized.vehicle_class) == set(FIVE)
        assert len(item.result.normalized) == 960
    for key in ("hourly", "peaks", "periods", "total", "vehicles"):
        assert five.snapshot()[key] == full.snapshot()[key]
    for kind in ("preset", "project"):
        other = survey()
        other.restore(*full.save(kind))
        assert other.classes == FIVE
    full.configure({"vehicleClasses": VEHICLE_CLASSES})
    full.analyze()
    full.confirm(full.suggested)
    assert full.snapshot()["peaks"] == baseline["peaks"]
    assert full.snapshot()["total"] == baseline["total"]


def test_zero_visibility_preserves_missing_and_audit_tables():
    item = survey(reduced(blank=True))
    item.configure({"vehicleClasses": FIVE})
    item.analyze()
    item.confirm(item.suggested)
    state = item.snapshot()
    assert Report(state, item.result, {}).visible_classes == FIVE
    opts = {"hideZero": True}
    assert Report(state, item.result, opts).visible_classes == FIVE[1:]
    book = load_workbook(BytesIO(build_report(state, item.result, opts)["report.xlsx"]))
    assert list(next(book["Vehicles"].values))[1:-2] == FIVE[1:]
    assert list(next(book["Intervals"].values))[5:-2] == FIVE
    assert book["Normalized_Data"].max_row == 961
    assert book["Composition"].max_row == 5
    assert item.snapshot()["peaks"] == state["peaks"]


def test_invalid_scope_is_atomic():
    item = survey()
    for invalid in ([], ["MC", "MC"], ["other"], "MC", None):
        with pytest.raises(ValueError):
            item.configure({"vehicleClasses": invalid})
        assert item.classes == VEHICLE_CLASSES


def test_nonadjacent_classes_recalculate_peak():
    item = survey()
    item.configure({"vehicleClasses": ["STR", "HB", "LT", "HT", "MC"]})
    item.analyze()
    assert item.classes == ["MC", "HB", "LT", "HT", "STR"]
    assert item.snapshot()["total"] == pytest.approx({"count": 9619, "pcu": 6448.341})
    assert item.suggested == {"AM": ["08:00", "09:00"], "PM": ["17:00", "18:00"]}
    item.configure({"vehicleClasses": ["STR"]})
    item.analyze()
    assert item.suggested == {"AM": ["07:00", "08:00"], "PM": ["16:00", "17:00"]}


def test_two_directions_centered_in_report():
    item = survey()
    rows = [dict(row, include_in_report=i in (0, 2), include_in_peak=i in (0, 2))
            for i, row in enumerate(item.mapping)]
    item.configure({"mapping": rows, "vehicleClasses": FIVE})
    item.analyze()
    item.confirm(item.suggested)
    report = Report(item.snapshot(), item.result, {})
    assert len(report.table) == 2
    assert "translate(951.0 156)" in page(report).svg()


def test_one_class_and_missing_class_guard():
    item = survey(reduced())
    item.configure({"vehicleClasses": ["STR"]})
    assert item.issues
    with pytest.raises(ValueError):
        item.analyze()
    item.configure({"vehicleClasses": ["MC"]})
    item.analyze()
    item.confirm(item.suggested)
    assert len(item.result.normalized) == 192
    assert len(item.detail(item.included[0])["columns"]) == 7
    assert item.snapshot()["total"]["count"] == 7077
    assert Report(item.snapshot(), item.result, {}).visible_classes == ["MC"]
