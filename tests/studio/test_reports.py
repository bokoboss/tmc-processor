"""PAGE, VIEW and DRAW gates using public synthetic data and real service outputs."""

from __future__ import annotations

import itertools
import math
from copy import copy, deepcopy
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd
import pytest
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

from tmc_processor.peaks import confirmed_peak_phf
from tmc_processor.studio import report_flow
from tmc_processor.studio.core import Survey
from tmc_processor.studio.report import build_report
from tmc_processor.studio.report_art import number
from tmc_processor.studio.report_data import Report
from tmc_processor.studio.report_page import figure, page

DEMO = Path(__file__).resolve().parents[2] / "samples" / "demo"
FIRST = DEMO / "DEMO_TMC1_FourLeg.xlsx"
CHOSEN = {"AM": ["09:00", "10:00"], "PM": ["16:00", "17:00"]}


def confirmed(variant="", *, batch=False):
    item = Survey(FIRST.name, FIRST.read_bytes(), batch=batch)
    preset = DEMO / f"DEMO_TMC1_FourLeg{variant}.mapping.json"
    item.restore(preset.name, preset.read_bytes())
    item.configure({"setup": {
        "project_name": "ทดสอบ", "survey_point": "<x>&", "survey_date": "17 กรกฎาคม 2569",
        "tmc_name": "สี่แยกทดสอบ", "north_label": "ชื่อสถานที่และถนนที่ยาวมาก" * 2,
        "north_road": "ทล. 304", "note": "ตัวอย่างสำหรับทดสอบ",
    }})
    item.analyze()
    assert item.suggested != CHOSEN
    item.confirm(CHOSEN)
    return item.snapshot(), item.result


@pytest.fixture(scope="module")
def survey():
    return confirmed()


def test_page_images_a4_pdf_and_editable_workbook_use_the_same_facts(survey):
    state, result = survey
    # Exercise the writer defensively even if handed a non-UI source.
    state = {**state, "setup": {**state["setup"], "project_name": "=2+2"}}
    files = build_report(state, result, {})
    assert set(files) == {"report.xlsx", "report.pdf", "a4.png", "flow.png", "hourly.png", "vehicles.png"}
    for name in ("a4.png", "flow.png", "hourly.png", "vehicles.png"):
        with Image.open(BytesIO(files[name])) as check:
            check.verify()
        with Image.open(BytesIO(files[name])) as pic:
            if name == "a4.png":
                assert pic.size == (3564, 2520)
            else:
                assert pic.width == 3360
            top = pic.crop((0, 0, pic.width, 20)).convert("RGB")
            assert top.getextrema() == ((255, 255),) * 3, name
    pdf = PdfReader(BytesIO(files["report.pdf"]))
    assert len(pdf.pages) == 1
    box = pdf.pages[0].mediabox
    assert (float(box.width), float(box.height)) == pytest.approx((297 * 72 / 25.4, 210 * 72 / 25.4))
    with ZipFile(BytesIO(files["report.xlsx"])) as archive:
        assert archive.read("xl/media/image1.png") == files["a4.png"]
        assert not any(name.startswith("xl/externalLinks/") for name in archive.namelist())
    book = load_workbook(BytesIO(files["report.xlsx"]))
    a4 = book["A4"]
    assert a4.page_setup.orientation == "landscape"
    assert str(a4.page_setup.paperSize) == "9"
    assert a4.sheet_properties.pageSetUpPr.fitToPage
    assert (a4.page_setup.fitToWidth, a4.page_setup.fitToHeight) == (1, 1)
    assert len(a4._images) == 1
    assert len(book["Charts"]._charts) == 2
    assert all(c.data_type != "f" for ws in book for row in ws for c in row)
    assert ("project_name", "=2+2") in list(book["Survey"].values)
    assert list(book["Directions"].values)[0] == ("เวลา", "NSF", "NSM", "EWM", "WEM", "รวมคัน", "รวม PCU")
    for name in ("Vehicles", "Directions"):
        rows = list(book[name].values)
        assert [row[0] for row in rows[1:-1]] == [f"{h:02}–{h + 1:02}" for h in range(7, 19)]
        assert rows[-1][-2:] == pytest.approx((25801, 23959.041))
        assert [row[-1] for row in rows[1:-1]] == pytest.approx(result.hourly["pcu"].tolist())
    assert sum(row[-1] for row in list(book["Intervals"].values)[1:]) == pytest.approx(23959.041)
    db = book["Normalized_Data"]
    assert db.max_row == 2305 and db.tables["TrafficData"].ref == db.dimensions
    assert db.tables["TrafficData"].autoFilter.ref == db.dimensions
    rows = db.values
    fields = next(rows)
    observations = [dict(zip(fields, row)) for row in rows]
    assert {row["project"] for row in observations} == {"=2+2"}
    assert {row["source_file"] for row in observations} == {FIRST.name}
    assert {row["time_start"].hour for row in observations if row["peak_period"] == "AM"} == {9}
    assert {row["time_start"].hour for row in observations if row["peak_period"] == "PM"} == {16}
    assert sum(row["count"] for row in observations) == 25801
    assert math.fsum(row["pcu"] for row in observations) == pytest.approx(23959.041)
    assert sum(row[-1] for row in list(book["Composition"].values)[1:]) == pytest.approx(1)
    for i, row in enumerate(list(book["Peak"].values)[1:]):
        assert list(row[1:3]) == CHOSEN[row[0]]
        assert row[3] == pytest.approx(result.peaks.iloc[i].hourly_pcu)
        assert row[5] == pytest.approx(result.peaks.iloc[i].phf)


@pytest.mark.parametrize("diagram,table", list(itertools.product([True, False], repeat=2)))
def test_view_switches_are_independent_and_do_not_round_or_change_peak(survey, diagram, table):
    state, result = survey
    r = Report(state, result, {"splitDiagram": diagram, "splitTable": table})
    assert [x.route.label for x in r.diagram] == (["NSF", "NSM", "EWM", "WEM"] if diagram else ["NS", "EW", "WE"])
    assert len(r.table) == (4 if table else 3)
    for series in (r.diagram, r.table):
        assert sum(s.volume(r.hours) for s in series) == pytest.approx(23959.041)
        assert {name for s in series for name in s.sheets} == set(result.normalized.raw_sheet)
    assert r.peaks["AM"].label == "09:00–10:00"
    assert r.peaks["PM"].label == "16:00–17:00"
    assert number(r.pcu) == "23,959"
    assert number(0.5) == "1"
    assert number(0.333) == "<1"
    assert number(1.4999999999) == "1"


def test_selected_period_uses_confirmed_observations_and_safe_labels(survey):
    state, result = survey
    r = Report(state, result, {"period": "AM"})
    assert r.pcu == pytest.approx(r.peaks["AM"].volume)
    assert r.hours == [540]
    for image in [page(r), *(figure(r, kind) for kind in ("flow", "hourly", "vehicles"))]:
        svg = image.svg()
        ET.fromstring(svg)
        assert "สี่แยกทดสอบ" in svg and "17 กรกฎาคม 2569" in svg
        assert "09:00–10:00" in svg and "&lt;x&gt;&amp;" in svg
    assert "ทล. 304" in page(r).svg()
    assert "ทล. 304" in figure(r, "flow").svg()


def test_v2_groups_by_physical_inbound_arm_and_preserves_travel_code():
    state, result = confirmed("_approach_v2", batch=True)
    r = Report(state, result, {})
    route = next(s.route for s in r.table if s.route.code == "NT")
    assert (route.origin, route.destination, route.turn, route.exit) == ("S", "N", "T", "")
    assert sum(s.volume(r.hours) for s in r.table) == pytest.approx(result.normalized.pcu.sum())
    assert "V2" in page(r).svg()
    assert "NTF" in figure(r, "flow").svg()


def test_reject_stale_or_missing_confirmation_and_unavailable_slots(survey):
    state, result = survey
    with pytest.raises(ValueError):
        build_report({**state, "confirmed": False}, result, {})
    with pytest.raises(ValueError):
        Report({**state, "periods": {**CHOSEN, "AM": ["08:00", "09:00"]}}, result, {})
    incomplete = copy(result)
    incomplete.normalized = result.normalized.loc[result.normalized.time_start.map(str) != "09:15:00"]
    with pytest.raises(ValueError, match="15 นาที"):
        Report(state, incomplete, {})


def _scenario(survey, road, legs, routes, openings=(), *, rotation=0):
    """Exercise geometry with copied demo observations under named routes."""
    state, result = survey
    state, result = deepcopy(state), copy(result)
    state["site"].update(type=road, legs=list(legs), uturns=list(openings), rotation=rotation)
    rows = []
    state["mapping"] = []
    for j, label in enumerate(routes):
        code = label[:2]
        sheet = f"ทิศ {j + 1}"
        entry, exit_stream = label[2:3], label[3:4] or label[2:3]
        row = {"raw_sheet": sheet, "movement_code": code, "from_stream": entry, "to_stream": exit_stream,
               "include_in_report": True, "include_in_peak": True}
        state["mapping"].append(row)
        obs = result.normalized.loc[result.normalized.raw_sheet == f"ทิศ {j % 4 + 1}"].copy()
        rows.append(obs.assign(raw_sheet=sheet, movement_code=code, output_movement_code=code))
    result.normalized = pd.concat(rows, ignore_index=True)
    result.normalized.attrs["missing_counts"] = {}
    result.peaks = confirmed_peak_phf(result.normalized, CHOSEN)
    return state, result


def test_unavailable_and_source_combined_are_not_measured_zero_or_mainline(survey):
    state, result = _scenario(survey, "segment", "WE", ["WE", "EW"])
    state["mapping"][0].update(from_stream="combined", to_stream="combined")
    data = result.normalized
    domain = data.loc[data.time_start.map(lambda v: v.hour == 7)]
    data.loc[domain.index, ["pcu", "count"]] = 0
    data.attrs["missing_counts"] = {"ทิศ 1": [[v.time_start.hour * 60 + v.time_start.minute, v.vehicle_class]
                                            for v in domain.loc[domain.raw_sheet == "ทิศ 1"].itertuples()]}
    r = Report(state, result, {})
    by_code = {s.route.label: s for s in r.diagram}
    assert set(by_code) == {"WE", "EW"}
    assert by_code["WE"].values[420] is None
    assert by_code["EW"].values[420] == 0
    assert "แยกยอดไม่ได้" in figure(r, "flow").svg()


@pytest.mark.parametrize("diagram,table", list(itertools.product([True, False], repeat=2)))
def test_frontage_only_on_ew_preserves_unsplit_ns_and_totals(survey, diagram, table, monkeypatch):
    state, result = _scenario(survey, "four_leg", "NESW", ["WEF", "WEM", "EWF", "EWM", "NS", "SN"])
    state["site"]["frontageLegs"] = ["E", "W"]
    r = Report(state, result, {"splitDiagram": diagram, "splitTable": table})
    striped = []
    paint = report_flow._pavement

    def record(a, length, separated, section, junction):
        striped.append(separated)
        paint(a, length, separated, section, junction)

    monkeypatch.setattr(report_flow, "_pavement", record)
    figure(r, "flow")
    assert striped == [False, diagram, False, diagram]
    for series, split in [(r.diagram, diagram), (r.table, table)]:
        labels = {s.route.label for s in series}
        assert labels == ({"NS", "SN", "WEF", "WEM", "EWF", "EWM"} if split else {"NS", "SN", "WE", "EW"})
        assert sum(s.volume(r.hours) for s in series) == pytest.approx(r.pcu)
    state["site"]["frontageLegs"] = ["W"]
    with pytest.raises(ValueError, match="ทางขนาน"):
        Report(state, result, {})


@pytest.mark.parametrize("road,legs,routes,openings", [
    ("three_leg", "WES", ["WEM", "WEF", "WS", "EWM", "EWF", "ES", "SW", "SE"], ""),
    ("segment", "WE", ["WEM", "WEF", "EWM", "EWF"], ""),
    ("uturn", "WE", ["WUMM", "WUFM", "WUMF", "WUFF", "EW"], "W"),
    ("uturn", "WE", ["EUFM", "WE"], "E"),
    ("uturn", "WE", ["WUMF", "EUFM"], "WE"),
    ("four_leg", "NESW", ["NE", "NSF", "NSM", "NW", "NU", "ES", "EWF", "EWM", "EN", "EU",
                             "SW", "SNF", "SNM", "SE", "SU", "WN", "WEF", "WEM", "WS", "WU"], "NESW"),
])
def test_a1_one_short_arrow_per_movement_real_arms_and_streams(survey, road, legs, routes, openings, monkeypatch):
    state, result = _scenario(survey, road, legs, routes, openings)
    r = Report(state, result, {})
    calls = []
    original_tip = report_flow._tip

    def record(a, x, y, angle, size, color):
        calls.append((x, y, angle))
        original_tip(a, x, y, angle, size, color)

    monkeypatch.setattr(report_flow, "_tip", record)
    image = figure(r, "flow")
    ET.fromstring(image.svg())
    assert len(calls) == len(routes)
    assert set(r.legs) == set(legs)
    for (x, y, angle), series in zip(calls, r.diagram):
        route = series.route
        if route.turn == "U":
            assert route.origin in openings
            assert x < 0 and angle == 0
            if route.exit == "F":
                assert x < -46
            if route.entry != route.exit:
                assert route.entry + "→" + route.exit in image.svg()
        elif route.turn == "T":
            assert y < 0 and angle == 180
    if openings:
        state["site"]["uturns"] = []
        with pytest.raises(ValueError, match="กลับรถ"):
            Report(state, result, {})


def test_a1_physical_origin_rotation_and_inbound_totals(survey):
    state, result = _scenario(survey, "four_leg", "NESW", ["WN", "NW", "WU", "NU", "EU", "SU"], "WNES")
    state["site"]["angles"]["N"] = -12
    state["site"]["rotation"] = 67
    r = Report(state, result, {})
    assert r.angle("N") == 55 and r.angle("W") == 337
    by_code = {row.route.code: row for row in r.diagram}
    assert by_code["WN"].route.origin == "W"
    assert by_code["NW"].route.origin == "N"
    assert math.isclose(sum(v.volume(r.hours) for v in r.diagram), r.pcu)
    svg = figure(r, "flow").svg()
    assert "rotate(337" in svg and "rotate(55" in svg


def test_per_arm_summary_is_independent_of_peak_filter_and_hiding_uturn_arrows(survey):
    state, result = _scenario(survey, "uturn", "WE", ["WUMF", "WUFM", "WE", "EW"], "W")
    result.normalized.loc[result.normalized.raw_sheet == "ทิศ 1", "include_in_peak"] = False
    result.peaks = confirmed_peak_phf(result.normalized, CHOSEN)
    state["mapping"][0]["include_in_peak"] = False
    r = Report(state, result, {"period": "PM"})
    assert r.partial_peak and r.pcu > r.peaks["PM"].volume
    assert "Peak เฉพาะชีตที่เลือก" in page(r).svg()
    state["setup"]["show_uturn"] = False
    hidden = Report(state, result, {"period": "PM"})
    assert hidden.diagram == r.diagram
    svg = figure(hidden, "flow").svg()
    assert "ซ่อนเฉพาะลูกศรกลับรถ" in svg
    assert "WU M→F" in svg and "WU F→M" in svg


def test_separate_unknown_exit_and_same_road_when_both_enter_main(survey):
    state, result = _scenario(survey, "segment", "WE", ["WEM", "WEM", "WEF", "EW"])
    state["mapping"][0]["to_stream"] = ""
    r = Report(state, result, {"splitTable": False})
    assert {s.label for s in r.diagram} == {"WEM→?", "WEM", "WEF", "EW"}
    assert {s.label for s in r.table} == {"WE", "EW"}
    assert total_traffic(r.diagram, r) == pytest.approx(total_traffic(r.table, r))


def total_traffic(series, report):
    return sum(row.volume(report.hours) for row in series)
