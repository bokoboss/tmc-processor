"""Headless Studio integration with the protected processor, no network or Excel application."""
from __future__ import annotations

from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

from openpyxl import load_workbook
import pandas as pd
import pytest

from tmc_processor import importer, mapping_preset, pipeline
from tmc_processor.application import services
from tmc_processor.studio.core import Survey
from tmc_processor.studio.core_mapping import physical
from tmc_processor.workflow_state import WorkflowState


DEMO = Path(__file__).resolve().parents[2] / "samples" / "demo"
FIRST = DEMO / "DEMO_TMC1_FourLeg.xlsx"
SECOND = DEMO / "DEMO_TMC1_FourLeg_Day2.xlsx"
V1 = FIRST.with_suffix(".mapping.json")
V2 = DEMO / "DEMO_TMC1_FourLeg_approach_v2.mapping.json"
PROJECT = DEMO / "DEMO_TMC1_FourLeg_session.tmcproj.json"
PEAK = {"AM": ["08:00", "09:00"], "PM": ["17:00", "18:00"]}


def survey(preset=V1, source=FIRST, *, batch=False):
    item = Survey(source.name, source.read_bytes(), batch=batch)
    if preset:
        item.restore(preset.name, preset.read_bytes())
    return item


def xlsx(workbook):
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def test_headless_import_and_v1_v2_calculation_and_peak_review_without_streamlit():
    subprocess.run([sys.executable, "-c", """
import sys
sys.modules['streamlit'] = None
from pathlib import Path
from tmc_processor.studio.core import Survey
demo = Path(sys.argv[1])
s = Survey(demo.name, demo.read_bytes())
for filename in sys.argv[2:]:
    s.restore(filename, Path(filename).read_bytes())
    s.analyze()
    s.confirm(s.suggested)
    assert s.snapshot()['confirmed'] and s.save('project')[1]
""", str(FIRST), str(V1), str(V2)], check=True)


@pytest.mark.parametrize("preset,source", [(V1, FIRST), (V2, FIRST), (V1, SECOND), (V2, SECOND)])
def test_unrounded_frames_match_original_processor_for_both_days_and_schemes(preset, source):
    item = survey(preset, source)
    raw = importer.load_detected_sheets(source)
    rows = mapping_preset.apply_mapping_preset_to_detected_sheets(
        mapping_preset.load_mapping_preset(preset.read_bytes()), list(raw),
    ).mapping
    baseline = (
        pipeline.process_tmc(raw, rows, item._legacy_setup({}), generate_workbook=False)
        if preset == V1 else pipeline.process_tmc_dry_run_v2(raw, rows, item._legacy_setup({}))
    )
    item.analyze()
    assert isinstance(item.workflow, WorkflowState)
    assert item.workflow.readiness.analysis and not item.workflow.readiness.review
    for key in ("normalized", "hourly", "vehicle", "movement", "peaks", "qc"):
        pd.testing.assert_frame_equal(getattr(item.result, key), getattr(baseline, key), check_exact=True)
    state = item.snapshot()
    json.dumps(state, allow_nan=False)
    assert round(state["total"]["pcu"]) == (23959 if source == FIRST else 23590)
    if source == FIRST:
        assert state["suggested"] == PEAK
        assert state["total"]["count"] == 25801
    item.confirm(item.suggested)
    assert item.workflow.readiness.review
    assert item.snapshot()["periods"] == state["suggested"]
    assert set(item.result.peaks.peak_selection_source) == {"user_confirmed"}


def test_analysis_failure_and_invalid_user_update_do_not_leave_an_old_artifact(monkeypatch):
    item = survey()
    item.analyze()
    item.confirm(PEAK)
    item.mark_exported({"period": "PM"})
    assert item.workflow.readiness.export
    before = item.snapshot()
    with pytest.raises(ValueError):
        item.configure({"setup": {"tmc_name": "new"}, "pce": {"MC": -0.25}})
    assert item.snapshot() == before

    def fail(*args, **kwargs):
        raise RuntimeError("analysis failure")

    monkeypatch.setattr(services, "analyze_single", fail)
    with pytest.raises(RuntimeError):
        item.analyze()
    assert not item.workflow.readiness.analysis and not item.workflow.readiness.review
    assert not item.workflow.readiness.export
    assert item.result is None and item.workflow.revisions.review_decision is None
    assert item.workflow.revisions.analysis_result is None
    with pytest.raises(ValueError):
        item.legacy("standard")


def test_setup_and_angles_invalidate_exports_not_analysis_or_review():
    item = survey()
    item.analyze()
    item.confirm(PEAK)
    item.mark_exported({"period": "AM"})
    revision = item.workflow.revisions
    assert item.workflow.readiness.export
    item.configure({"setup": {"tmc_name": "แยก ก", "project_name": "โครงการ"},
                    "site": {**item.site, "rotation": 45}})
    assert item.workflow.readiness.review and not item.workflow.readiness.export
    assert item.workflow.revisions.analysis_result == revision.analysis_result
    assert item.workflow.revisions.review_decision == revision.review_decision
    assert item.workflow.revisions.export_config != revision.export_config
    assert set(item.result.normalized.tmc_name) == {"แยก ก"}
    item.mark_exported({"period": "all"})
    item.confirm({"AM": ["09:00", "10:00"], "PM": PEAK["PM"]})
    assert item.workflow.readiness.analysis and item.workflow.readiness.review
    assert item.workflow.revisions.analysis_result == revision.analysis_result
    assert item.workflow.revisions.review_decision != revision.review_decision
    assert not item.workflow.readiness.export and item.suggested == PEAK


@pytest.mark.parametrize("field", ["pce", "windows", "mapping", "network"])
def test_relevant_changes_invalidate_workflow(field):
    item = survey()
    item.analyze()
    item.confirm(PEAK)
    item.mark_exported({"period": "AM"})
    change = {
        "pce": {"pce": {**item.pce, "MC": 0.42}},
        "windows": {"windows": {**item.windows, "AM": ["09:00", "12:00"]}},
        "mapping": {"mapping": [{**item.mapping[0], "to_stream": "F"}, *item.mapping[1:]]},
        "network": {"site": {**item.site, "legs": ["N", "E", "S"], "type": "three_leg"}},
    }[field]
    item.configure(change)
    assert not item.workflow.readiness.analysis and not item.workflow.readiness.review
    assert not item.workflow.readiness.export
    assert not item.suggested and not item.periods and not item.snapshot()["hourly"]
    with pytest.raises(ValueError):
        item.confirm(PEAK)


def test_review_rejects_unavailable_rolling_and_incomplete_periods_and_keeps_existing_selection():
    item = survey()
    item.analyze()
    item.confirm(PEAK)
    for invalid in ({"AM": PEAK["AM"]}, {**PEAK, "AM": ["08:15", "09:15"]},
                    {**PEAK, "PM": ["14:00", "15:00"]}, {**PEAK, "PM": ["16:00", "18:00"]}):
        with pytest.raises(ValueError):
            item.confirm(invalid)
        assert item.snapshot()["confirmed"] and item.periods == PEAK
    item.configure({"windows": {"AM": ["05:00", "06:00"], "PM": ["15:00", "19:00"]}})
    item.analyze()
    assert not item.candidates["AM"] and "AM" not in item.suggested
    with pytest.raises(ValueError):
        item.confirm({**PEAK, "AM": ["05:00", "06:00"]})


def test_identifier_role_is_explicit_in_both_schemes():
    assert physical("WN", "from_to") == ("W", "N", "L")
    assert physical("NW", "from_to") == ("N", "W", "R")
    assert physical("NT", "approach_movement") == ("S", "N", "T")
    assert physical("NL", "approach_movement") == ("S", "W", "L")
    for a, b in zip("NESW", "SWNE"):
        assert physical(a + "U", "from_to") == (a, a, "U")
        assert physical(a + "U", "approach_movement") == (b, b, "U")
    item = survey(V2)
    item.analyze()
    assert item.snapshot()["mapping"][0]["from_leg"] == "S"
    assert item.result.normalized.iloc[0]["from_leg"] == "N"  # processor convention remains unchanged


def test_duplicate_is_a_full_route_and_explicit_review_precedes_analysis():
    item = survey()
    assert not item.issues  # same base movement but different source roads
    rows = [{**r, "movement_code": "WU", "from_stream": a, "to_stream": b} for r, (a, b) in
            zip(item.mapping, [("M", "F"), ("F", "M"), ("F", "M"), ("M", "F")])]
    item.configure({"mapping": rows})
    assert item.duplicates == [["ทิศ 1", "ทิศ 4"], ["ทิศ 2", "ทิศ 3"]]
    with pytest.raises(ValueError, match="ซ้ำ"):
        item.analyze()
    item.configure({"reviewed": True})
    item.analyze()
    assert item.snapshot()["total"]["count"] == 25801
    item.configure({"mapping": [*rows[:3], {**rows[3], "movement_code": "NS"}]})
    assert not item.reviewed and item.issues


def test_incomplete_exit_and_closed_opening_block_without_erasing_rows():
    item = survey()
    roads = {"type": "uturn", "legs": ["W", "E"], "frontage": True, "uturns": ["W"]}
    rows = [{**r, "movement_code": c} for r, c in zip(item.mapping, ("WU", "EU", "WE", "EW"))]
    item.configure({"site": roads, "mapping": rows})
    assert any("ทางเข้า" in m for m in item.issues)
    assert any("กลับรถจาก E" in m for m in item.issues)
    assert item.snapshot()["mapping"][1]["movement_code"] == "EU"
    with pytest.raises(ValueError):
        item.analyze()
    rows[0].update(to_stream="F")
    rows[1].update(movement_code="WU", to_stream="M")
    item.configure({"mapping": rows})
    assert not item.issues
    item.configure({"site": {**roads, "type": "segment", "uturns": []}})
    assert item.issues


@pytest.mark.parametrize("preset", [V1, V2])
def test_excluded_rows_and_peak_flags_are_independent_and_preserved(preset):
    item = survey(preset)
    rows = item.snapshot()["mapping"]
    rows[0].update(include_in_report=False, movement_code="")
    rows[1].update(include_in_peak=False)
    item.configure({"mapping": rows})
    item.analyze()
    assert item.snapshot()["total"]["count"] == 25801 - 9209
    included = item.result.normalized
    assert set(included.raw_sheet) == {"ทิศ 2", "ทิศ 3", "ทิศ 4"}
    assert set(included.loc[included.include_in_peak, "raw_sheet"]) == {"ทิศ 3", "ทิศ 4"}


def test_aggregate_and_children_checked_per_interval_and_vehicle_before_preview():
    original = load_workbook(FIRST)
    combined = original.copy_worksheet(original["ทิศ 1"])
    combined.title = "ทิศ 1+2"
    for row in range(5, 53):
        for col in range(3, 15):
            combined.cell(row, col).value += original["ทิศ 2"].cell(row, col).value
    item = Survey("synthetic.xlsx", xlsx(original))
    state = item.snapshot()
    assert state["overlaps"] == [{"aggregate": "ทิศ 1+2", "children": ["ทิศ 1", "ทิศ 2"], "matched": True}]
    assert not state["preview"] and not state["previewSheets"]
    item.configure({"mapping": [{**r, "include_in_report": "+" not in r["raw_sheet"]} for r in item.mapping]})
    assert sum(h["count"] for h in item.snapshot()["preview"]) == 25801
    combined["C5"].value += 1
    combined["D5"].value -= 1
    different = Survey("changed.xlsx", xlsx(original))
    assert not different.snapshot()["overlaps"][0]["matched"]
    assert different.snapshot()["warnings"]


@pytest.mark.parametrize("names", [("1+2", "2+3"), ("1+2+3", "1+2")])
def test_overlapping_subtotals_without_leaf_sheets_require_a_choice(names):
    wb = load_workbook(FIRST)
    for sheet in wb.worksheets[2:]:
        wb.remove(sheet)
    for sheet, name in zip(wb.worksheets, names):
        sheet.title = "ทิศ " + name
    item = Survey("sums.xlsx", xlsx(wb))
    rows = [{**row, "movement_code": code} for row, code in zip(item.mapping, ("WE", "NS"))]
    item.configure({"mapping": rows})
    assert "2" in item.snapshot()["overlaps"][0]["shared"]
    assert not item.snapshot()["preview"]
    with pytest.raises(ValueError, match="ซ้ำกัน"):
        item.analyze()
    rows[1]["include_in_report"] = False
    item.configure({"mapping": rows})
    assert item.snapshot()["preview"]
    assert not item.issues
    item.analyze()


def test_sheet_detail_preserves_zero_blank_invalid_and_date_conflict():
    original = load_workbook(FIRST)
    raw = original["ทิศ 1"]
    raw["A1"] = "วันที่สำรวจ 17 ก.ค. 2567"
    raw["C5"], raw["D5"], raw["E5"] = 0, None, "n/a"
    item = Survey("synthetic 14 กค67.xlsx", xlsx(original))
    snap = item.snapshot()
    assert item.detail("ทิศ 1")["rows"][0][2:5] == [0, None, "n/a"]
    assert snap["sheets"][0]["blank_values"] == 1
    assert snap["sheets"][0]["invalid_values"] == 1
    assert snap["setup"]["survey_date"] == "2024-07-17"
    assert any("2024-07-14" in w for w in snap["warnings"])
    with pytest.raises(ValueError):
        item.detail("unknown")
    with pytest.raises(ValueError):
        Survey("bad.xlsx", b"bad workbook")


def test_input_identities_cannot_be_mutated_or_replaced_by_a_snapshot():
    item = survey()
    rows = deepcopy(item.mapping)
    rows[1]["raw_sheet"] = rows[0]["raw_sheet"]
    with pytest.raises(ValueError, match="รายชื่อชีต"):
        item.configure({"mapping": rows})
    state = item.snapshot()
    state["mapping"][0]["movement_code"] = "WU"
    state["site"]["legs"].clear()
    assert item.mapping[0]["movement_code"] == "NS" and item.site["legs"]
    for key, value in (("project_name", "=1+1"), ("note", "\x00bad"), ("template_path", "local.xlsx")):
        with pytest.raises(ValueError):
            item.configure({"setup": {key: value}})
