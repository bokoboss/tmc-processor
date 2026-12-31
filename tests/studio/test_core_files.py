"""Compatibility and lossless migration boundaries for Studio artifacts."""
from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
import pytest

from tmc_processor import mapping, mapping_preset, session
from tmc_processor.application import services
from tmc_processor.studio.core import Survey


DEMO = Path(__file__).resolve().parents[2] / "samples" / "demo"
FIRST = DEMO / "DEMO_TMC1_FourLeg.xlsx"
SECOND = DEMO / "DEMO_TMC1_FourLeg_Day2.xlsx"
V1 = FIRST.with_suffix(".mapping.json")
V2 = DEMO / "DEMO_TMC1_FourLeg_approach_v2.mapping.json"
PROJECT = DEMO / "DEMO_TMC1_FourLeg_session.tmcproj.json"


def survey(preset=V1, source=FIRST, *, batch=False):
    item = Survey(source.name, source.read_bytes(), batch=batch)
    if preset:
        item.restore(preset.name, preset.read_bytes())
    return item


@pytest.mark.parametrize("preset", [V1, V2])
def test_partial_frontage_round_trip_and_invalidation(preset):
    item = survey(preset)
    codes = ["WE", "EW", "NS", "NU"] if preset == V1 else ["ET", "WT", "ST", "SU"]
    rows = [dict(row, movement_code=code, from_stream=road, to_stream=road)
            for row, code, road in zip(item.mapping, codes, ("M", "F", "", ""))]
    item.configure({"site": {**item.site, "frontageLegs": ["W", "E"]}, "mapping": rows})
    assert not item.issues and item.site["frontageLegs"] == ["E", "W"]
    for kind in ("mapping", "preset", "project"):
        name, data = item.save(kind)
        if kind != "mapping":
            assert json.loads(data)["schema_version"] == 3
        other = survey(None, batch=kind != "project")
        other.restore(name, data)
        assert other.site == item.site and other.mapping == item.mapping
        assert not other.issues
    item.analyze()
    item.confirm(item.suggested)
    item.mark_exported({})
    saved = item.snapshot()["mapping"]
    item.configure({"site": {**item.site, "frontageLegs": ["E"]}})
    assert item.mapping == saved
    assert any("ทางออกขา W" in issue for issue in item.issues)
    assert item.result is None and not item.workflow.readiness.export and not item.periods
    item.configure({"site": {**item.site, "frontageLegs": ["W"]}})
    assert any("ทางเข้าขา E" in issue for issue in item.issues)
    with pytest.raises(ValueError):
        item.analyze()


def test_frontage_on_a_single_leg_without_adding_a_facility_on_the_other_side():
    item = survey(None)
    rows = [dict(row, movement_code=code, from_stream=f, to_stream=t) for row, (code, f, t) in
            zip(item.mapping, [("WE", "F", ""), ("EW", "", ""), ("WU", "F", "M"), ("EU", "", "")])]
    site = {"type": "uturn", "legs": ["E", "W"], "frontageLegs": ["W"]}
    item.configure({"mapping": rows, "site": site})
    assert item.site["frontage"] and not item.issues
    for invalid in (["W", "W"], ["S"], ["E", "N"], "W"):
        with pytest.raises(ValueError):
            item.configure({"site": {**site, "frontageLegs": invalid}})
    item.configure({"site": {**site, "frontageLegs": ["E", "W"]}})
    assert any("ทางเข้าและออก" in m for m in item.issues)


@pytest.mark.parametrize("legacy", [
    V1, V2, DEMO / "DEMO_TMC1_FourLeg_mapping.xlsx",
    DEMO / "DEMO_TMC1_FourLeg_approach_v2_mapping.xlsx", PROJECT,
])
def test_legacy_files_round_trip_in_both_applications(legacy):
    old = survey(legacy)
    assert not old.issues
    assert [r["from_stream"] for r in old.mapping] == ["M", "F", "M", "M"]
    assert all(not r["to_stream"] for r in old.mapping)
    for kind in ("mapping", "preset", "project"):
        name, data = old.save(kind)
        if kind == "mapping":
            assert mapping.read_mapping_excel_with_metadata(BytesIO(data)).movement_code_scheme == old.scheme
        elif kind == "preset":
            assert mapping_preset.detect_mapping_preset_scheme(mapping_preset.load_mapping_preset(data)) == old.scheme
        else:
            assert session.session_from_json(data).session["mapping"]["movement_code_scheme"] == old.scheme
        restored = survey(None)
        restored.restore(name, data)
        assert restored.mapping == old.mapping and restored.scheme == old.scheme
        assert restored.site == old.site and not restored.issues
        if kind == "project":
            assert restored.setup == old.setup
            assert not restored.snapshot()["confirmed"]


def test_studio_carries_four_uturn_pairs_and_one_opening_without_losing_codes_or_geometry():
    item = survey()
    roads = {"type": "uturn", "legs": ["W", "E"], "frontage": True, "uturns": ["W"],
             "angles": {"W": 256, "E": 102}, "rotation": 30}
    pairs = [("M", "M"), ("M", "F"), ("F", "M"), ("F", "F")]
    rows = [{**row, "movement_code": "WU", "from_stream": a, "to_stream": b, "opening_id": "West"}
            for row, (a, b) in zip(item.mapping, pairs)]
    item.configure({"mapping": rows, "site": roads, "setup": {"note": "งานทดสอบ", "output_name": "Report 1"}})
    assert not item.issues and not item.duplicates
    for kind in ("mapping", "preset", "project"):
        name, data = item.save(kind)
        other = survey(None)
        other.restore(name, data)
        assert item.site == other.site and item.mapping == other.mapping
        if kind == "mapping":
            with pytest.raises(ValueError, match="studio_mapping_v2"):
                mapping.read_mapping_excel_with_metadata(BytesIO(data))
        elif kind == "preset":
            with pytest.raises(ValueError):
                mapping_preset.load_mapping_preset(data)
        else:
            assert item.setup == other.setup


def test_mixed_dates_and_files_do_not_turn_a_project_into_a_shared_preset():
    single = survey(PROJECT)
    project_name, project = single.save("project")
    other = survey(None, SECOND)
    with pytest.raises(ValueError, match="Excel"):
        other.restore(project_name, project)
    # Fingerprint catches same-name/content-length changes for Studio-created sessions.
    obj = json.loads(project)
    obj["source_file_name"], obj["source_file_size"] = SECOND.name, SECOND.stat().st_size
    with pytest.raises(ValueError, match="Excel"):
        other.restore(project_name, json.dumps(obj).encode())
    before = survey(None, SECOND, batch=True)
    with pytest.raises(ValueError, match="งานไฟล์เดียว"):
        before.restore("pretend.mapping.json", project)
    with pytest.raises(ValueError, match="งานไฟล์เดียว"):
        before.save("project")
    before.restore(*single.save("preset"))
    before.analyze()
    before.confirm(before.suggested)
    assert before.workflow.mode == "batch"
    assert set(before.result.peaks.peak_selection_source) == {"user_confirmed_batch"}
    assert round(before.snapshot()["total"]["pcu"]) == 23590
    assert before.setup["project_name"] == ""


def test_presets_align_by_name_warn_for_missing_extra_reorder_and_reject_duplicate_sheet():
    item = survey(None)
    obj = json.loads(V1.read_bytes())
    obj["mapping_rows"].reverse()
    item.restore("mapping.json", json.dumps(obj).encode())
    assert item.mapping[0]["movement_code"] == "NS" and "ลำดับชีต" in item.snapshot()["warnings"][0]
    obj["mapping_rows"][0]["raw_sheet"] = "ทิศ 7"
    item.restore("mapping.json", json.dumps(obj).encode())
    assert not item.mapping[-1]["movement_code"]
    assert len(item.snapshot()["warnings"]) == 2
    assert item.issues
    obj["mapping_rows"][0]["raw_sheet"] = "ทิศ 3"
    with pytest.raises(ValueError, match="ซ้ำ"):
        item.restore("mapping.json", json.dumps(obj).encode())


def test_legacy_absent_source_does_not_create_a_mainline_and_never_guesses_uturn_exit():
    obj = json.loads(V1.read_bytes())
    obj["mapping_rows"][0].pop("source_stream")
    obj["mapping_rows"][0]["output_movement_code"] = "NU"
    item = survey(None)
    item.restore("legacy.mapping.json", json.dumps(obj).encode())
    assert item.mapping[0]["source_stream"] == "other"
    assert item.mapping[0]["from_stream"] == item.mapping[0]["to_stream"] == ""
    assert any("ทางเข้า" in issue for issue in item.issues)


def test_old_rolling_session_restores_settings_only_cannot_force_a_template_path():
    obj = json.loads(PROJECT.read_bytes())
    obj["peaks"].update(peak_mode="rolling_60min", am_peak_start="08:15", am_peak_end="09:15")
    obj["pce_factors"]["MC"] = 0.5
    obj["export"]["template_path"] = "untrusted.xlsx"
    item = survey()
    item.analyze()
    item.confirm(item.suggested)
    item.restore(PROJECT.name, json.dumps(obj).encode())
    assert not item.workflow.readiness.analysis and not item.workflow.readiness.review
    assert item.pce["MC"] == 0.5 and item.windows["AM"] == ["07:00", "12:00"]
    assert "untrusted.xlsx" not in str(item.snapshot()) and not item.periods
    assert any("rolling" in warning for warning in item.snapshot()["warnings"])
    item.analyze()
    assert not item.workflow.readiness.review
    with pytest.raises(ValueError):
        item.legacy("standard")


def test_draft_legacy_project_without_mapping_never_reuses_the_last_selection():
    obj = json.loads(PROJECT.read_bytes())
    obj["mapping"]["rows"] = []
    item = survey()
    item.restore(PROJECT.name, json.dumps(obj).encode())
    assert all(row["movement_code"] == "" and row["from_stream"] == "" for row in item.mapping)
    assert item.setup["project_name"] == obj["metadata"]["project_name"]
    assert not item.workflow.readiness.mapping


def test_studio_same_name_wrong_source_and_metadata_preserved_on_roundtrip():
    item = survey()
    details = {"north_road": "ทล. 1", "show_uturn": False, "surveyor": "ผู้ทดสอบ", "survey_date": "17/07/2567"}
    item.configure({"setup": details})
    name, data = item.save("project")
    same_name = Survey(FIRST.name, SECOND.read_bytes())
    with pytest.raises(ValueError, match="ไฟล์ต้นฉบับ"):
        same_name.restore(name, data)
    obj = json.loads(data)
    obj["source_file_size"] = SECOND.stat().st_size
    with pytest.raises(ValueError, match="ไฟล์ต้นฉบับ"):
        same_name.restore(name, json.dumps(obj).encode())
    restored = survey(None)
    restored.restore(name, data)
    assert all(restored.setup[k] == v for k, v in details.items())


def test_unversioned_inbound_and_outbound_details_never_silently_collapse():
    obj = json.loads(V1.read_bytes())
    obj["mapping_rows"][0].update(from_stream="M", to_stream="F")
    with pytest.raises(ValueError, match="Studio"):
        survey(None).restore(V1.name, json.dumps(obj).encode())


def test_studio_export_notice_and_previous_report_state_survive_legacy_download(monkeypatch):
    item = survey()
    item.configure({"site": {**item.site, "rotation": 45}})
    item.analyze()
    item.confirm(item.suggested)
    item.mark_exported({"period": "PM"})
    monkeypatch.setattr("tmc_processor.studio.core_files.legacy_workbook",
                        lambda *_: (b"export", "standard", ""))
    item.legacy("standard")
    assert "Studio" in item.snapshot()["legacyNotice"]
    assert item.workflow.readiness.export and item.workflow.readiness.review
    assert item._export_options["report"] == {"period": "PM"}


@pytest.mark.parametrize("preset,requested,expected", [
    (V1, "standard", "standard"), (V1, "safe", "safe"), (V2, "standard", "standard"),
    (V1, "standard", "safe"),
])
def test_legacy_workbooks_bind_to_exact_confirmed_periods(monkeypatch, preset, requested, expected):
    item = survey(preset)
    item.analyze()
    item.confirm({"AM": ["09:00", "10:00"], "PM": ["16:00", "17:00"]})
    item.mark_exported({"period": "AM"})
    if expected == "safe" and requested == "standard":
        monkeypatch.setattr(services, "assess_standard_peak_binding", lambda setup: ())
    data = item.legacy(requested)
    assert item.legacy_mode == expected
    assert item.workflow.readiness.export and item.workflow.readiness.review
    assert item.periods["AM"] == ["09:00", "10:00"]
    assert item.suggested["AM"] == ["08:00", "09:00"]
    assert bool(item.legacy_notice) == (requested != expected)
    wb = load_workbook(BytesIO(data), data_only=True, read_only=True)
    try:
        details = {r[0]: r[1] for r in wb["Export_Metadata"].values}
        assert details["effective_am_peak"] == "09:00-10:00"
        assert details["effective_pm_peak"] == "16:00-17:00"
        assert details["effective_peak_source"] == "user_confirmed"
        assert ("Summary" in wb.sheetnames) == (expected == "standard")
        assert ("TMC_Report" in wb.sheetnames) == (expected == "safe")
    finally:
        wb.close()
    with ZipFile(BytesIO(data)) as archive:
        assert archive.testzip() is None
        # Safe PNG retains editable supplementary charts as well as the report images.
        assert any(name.startswith("xl/charts/") for name in archive.namelist())
        if expected == "safe":
            assert any(name.startswith("xl/media/") for name in archive.namelist())
    if preset == V2:
        with pytest.raises(ValueError, match="V2"):
            item.legacy("safe")
