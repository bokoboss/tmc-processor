"""Exercise operator choices through real Single and Batch Streamlit reruns."""

from datetime import time
from io import BytesIO
import os
from pathlib import Path
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook
from PIL import Image
from streamlit.testing.v1 import AppTest

from tmc_processor.excel_com_export import ExcelComStatus
from tmc_processor.ui import app_shell as app


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "samples" / "demo"
DAY_ONE = "DEMO_TMC1_FourLeg.xlsx"
DAY_TWO = "DEMO_TMC1_FourLeg_Day2.xlsx"
PRESET = "DEMO_TMC1_FourLeg.mapping.json"
V2_PRESET = "DEMO_TMC1_FourLeg_approach_v2.mapping.json"


@pytest.fixture(autouse=True)
def _without_excel_com(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        app,
        "_probe_excel_com_for_ui",
        lambda force=False: ExcelComStatus(available=False, reason="test", detail="", version=""),
    )


def _upload(name: str):
    return app._upload_record(app._StoredUpload(name, (DEMO / name).read_bytes()))


def _click(at: AppTest, key: str) -> None:
    button = at.button(key=key)
    assert not button.disabled, key
    button.click().run()
    assert not at.exception


def _stage(at: AppTest, name: str) -> None:
    _click(at, f"workflow_tab_{app.CANONICAL_WORKFLOW_STAGES.index(name)}")


def _mapping(*, batch: bool = False, preset: str = PRESET) -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    if batch:
        at.session_state[app.BATCH_SOURCE_UPLOAD_STATE_KEY] = [_upload(DAY_ONE), _upload(DAY_TWO)]
        at.session_state[app.BATCH_MAPPING_PRESET_UPLOAD_STATE_KEY] = _upload(preset)
    else:
        at.session_state[app.SINGLE_SOURCE_UPLOAD_STATE_KEY] = _upload(DAY_ONE)
    at.run()
    assert not at.exception
    if batch:
        mode = at.radio(key="work_mode")
        mode.set_value(mode.options[1]).run()
        assert not at.exception
    _click(at, "next_stage_data")
    return at


def _review(*, batch: bool = False, custom: bool = False, preset: str = PRESET) -> AppTest:
    at = _mapping(batch=batch, preset=preset)
    if not batch:
        at.file_uploader(key="mapping_preset_upload").set_value(
            (preset, (DEMO / preset).read_bytes(), "application/json")
        ).run()
        assert not at.exception
    _click(at, "next_stage_mapping")
    if custom:
        at.time_input(key="am_peak_window_start_input").set_value(time(8))
        at.time_input(key="am_peak_window_end_input").set_value(time(11))
        at.time_input(key="pm_peak_window_start_input").set_value(time(16))
        at.time_input(key="pm_peak_window_end_input").set_value(time(18))
        at.run()
        assert not at.exception
    _click(at, "analyze_batch_processing" if batch else "analyze_tmc_stage")
    assert at.session_state["active_workflow_tab"] == "Review"
    return at


def _by_prefix(widgets, prefix: str):
    return next(widget for widget in widgets if str(widget.key).startswith(prefix))


def _file_selector(at: AppTest):
    return next((w for w in at.selectbox if w.label == "เลือกไฟล์สำหรับตรวจกราฟ"), None)


def _periods(start: int, end: int) -> list[str]:
    return [f"{hour:02}:00-{hour + 1:02}:00" for hour in range(start, end)]


@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
@pytest.mark.parametrize("custom", [False, True], ids=["default", "custom"])
def test_peak_selectors_only_offer_whole_hours_inside_each_window(batch: bool, custom: bool) -> None:
    at = _review(batch=batch, custom=custom)
    choices = {
        period: _by_prefix(at.selectbox, f"batch_review_{period}_" if batch else f"{period}_peak_period_select").options
        for period in ("am", "pm")
    }
    assert choices == {
        "am": _periods(8, 11) if custom else _periods(7, 12),
        "pm": _periods(16, 18) if custom else _periods(15, 19),
    }


def test_single_review_restores_confirmed_peak_after_export_navigation() -> None:
    at = _review()
    at.selectbox(key="am_peak_period_select").select("09:00-10:00").run()
    _click(at, "confirm_single_peak_review")
    _stage(at, "Export")
    _stage(at, "Review")
    assert at.selectbox(key="am_peak_period_select").value == "09:00-10:00"


def test_one_of_four_mapped_rows_cannot_advertise_analysis_as_ready() -> None:
    at = _mapping()
    _by_prefix(at.selectbox, "mapping_basic_physical_approach_").select("N").run()
    _by_prefix(at.selectbox, "mapping_basic_physical_movement_").select("Through").run()
    assert not at.exception
    state = at.session_state[app.WORKFLOW_STATE_KEY][app.WORKFLOW_SINGLE_MODE]
    status = " ".join(caption.value for caption in at.caption)
    progress = " ".join(m.value for m in at.markdown)
    can_continue = any(button.key == "next_stage_mapping" and not button.disabled for button in at.button)
    _stage(at, "Analyze")
    assert at.button(key="analyze_tmc_stage").disabled
    assert not state.readiness.mapping
    assert not can_continue
    assert "Mapping: พร้อม" not in status and "พร้อมวิเคราะห์" not in status
    assert "1/4" in progress and "ทิศ 2" in progress
    _click(at, "return_to_mapping")
    assert _by_prefix(at.selectbox, "mapping_basic_physical_approach_").value == "N"
    assert all(widget.proto.label_visibility.value == 0 for widget in at.checkbox if str(widget.key).startswith("mapping_basic_"))


@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
def test_compact_navigation_tracks_the_active_stage_and_saved_windows(batch):
    at = _mapping(batch=batch)

    def stage_picker():
        return next(widget for widget in at.selectbox if widget.label == "เปลี่ยนขั้นตอน")

    assert stage_picker().value == "Mapping"
    stage_picker().select("Analyze").run()
    assert not at.exception and at.session_state["active_workflow_tab"] == "Analyze"
    at.time_input(key="am_peak_window_start_input").set_value(time(8)).run()
    _stage(at, "Mapping")
    assert stage_picker().value == at.session_state["active_workflow_tab"] == "Mapping"
    assert not at.time_input
    stage_picker().select("Analyze").run()
    assert not at.exception and stage_picker().value == "Analyze"
    assert at.time_input(key="am_peak_window_start_input").value == time(8)


def test_batch_bulk_acceptance_closes_queue_without_a_stale_chart():
    at = _review(batch=True)
    assert "ไม่มีข้อมูล PCU" not in " ".join(m.value for m in at.markdown)
    _click(at, _by_prefix(at.button, "batch_confirm_peak_review_").key)
    assert "1 ไฟล์" in at.button(key="tmc_batch_bulk_accept_clean").label
    _click(at, "tmc_batch_bulk_accept_clean")
    assert _file_selector(at) is None
    assert "ตรวจครบ 2 ไฟล์แล้ว" in " ".join(m.value for m in at.markdown)
    _click(at, "next_stage_review")
    assert "2 ไฟล์" in at.button(key="generate_batch_zip").label


def test_batch_confirmation_advances_queue_and_all_files_reopens_first_file() -> None:
    at = _review(batch=True)
    assert at.radio(key="tmc_batch_review_filter").value == "Needs review"
    initial = _file_selector(at)
    first = initial.value
    assert DAY_ONE in first
    _by_prefix(at.selectbox, "batch_review_am_").select("09:00-10:00").run()
    _click(at, _by_prefix(at.button, "batch_confirm_peak_review_").key)
    remaining = _file_selector(at)
    assert DAY_TWO in remaining.value and remaining.options == [remaining.value]
    # A reused widget can retain the first filename in the browser after its options shrink.
    assert remaining.id != initial.id
    assert any(remaining.value in text.value for text in at.text)
    at.radio(key="tmc_batch_review_filter").set_value("All files").run()
    assert not at.exception
    _file_selector(at).select(first).run()
    assert not at.exception
    am = _by_prefix(at.selectbox, "batch_review_am_")
    assert am.value == "09:00-10:00" and not am.disabled


def test_confirmation_boundary_rejects_cross_window_and_old_session(monkeypatch):
    from tmc_processor.session import apply_session_to_state

    state = {}
    monkeypatch.setattr(app.st, "session_state", state)
    app.initialize_setup_state_once()
    assert not app._confirm_single_peak_review(("16:00", "17:00"), ("17:00", "18:00"))
    assert not app._confirm_batch_peak_review("day1", "08:00-09:00", "09:00-10:00")
    assert not app._confirmed_peaks_from_state()
    assert not state.get(app.BATCH_CONFIRMED_PEAKS_STATE_KEY)
    state["tmc_output"] = {"workbook_bytes": b"old"}
    apply_session_to_state({"peaks": {
        "am_peak_start": "16:00", "am_peak_end": "17:00",
        "pm_peak_start": "17:00", "pm_peak_end": "18:00",
    }}, state)
    assert not state.get("tmc_loaded_confirmed_peaks")
    assert not state.get("tmc_output")


def test_exclusion_advances_and_restore_reopens_review():
    at = _review(batch=True)
    reason = _by_prefix(at.text_input, "batch_exclusion_reason_")
    assert _by_prefix(at.button, "exclude_batch_file_").disabled
    reason.set_value("duplicate observation").run()
    _click(at, _by_prefix(at.button, "exclude_batch_file_").key)
    assert DAY_TWO in _file_selector(at).value
    _click(at, _by_prefix(at.button, "batch_confirm_peak_review_").key)
    assert _file_selector(at) is None
    assert not at.button(key="next_stage_review").disabled
    at.radio(key="tmc_batch_review_filter").set_value("All files").run()
    selector = _file_selector(at)
    selector.select(next(name for name in selector.options if DAY_ONE in name)).run()
    assert not any(str(button.key).startswith("batch_confirm_peak_review_") for button in at.button)
    _click(at, _by_prefix(at.button, "restore_batch_file_").key)
    assert not any(button.key == "next_stage_review" for button in at.button)
    assert not _by_prefix(at.button, "batch_confirm_peak_review_").disabled


def _check_report(content: bytes, am: str, pm: str, preset: str) -> None:
    book = load_workbook(BytesIO(content), read_only=True, data_only=True)
    try:
        setup = dict(book["Setup"].iter_rows(max_col=2, values_only=True))
        if preset == PRESET:
            assert f"AM {am}; PM {pm}" in book["Summary"]["A3"].value
        else:
            assert setup["movement_code_scheme"] == "approach_movement"
        metadata = dict(book["Export_Metadata"].iter_rows(max_col=2, values_only=True))
        assert (metadata["effective_am_peak"], metadata["effective_pm_peak"]) == (am, pm)
        header, row = book["Peak_PHF"].iter_rows(max_row=2, values_only=True)
        phf = dict(zip(header, row))
        for prefix, period in (("am", am), ("pm", pm)):
            for data in (setup, phf):
                assert f"{data[prefix + '_peak_start']}-{data[prefix + '_peak_end']}" == period
    finally:
        book.close()


def _check_report_charts(charts, *, sample, preset):
    # Only the public demo reports in these tests can supply CI previews.
    preview_dir = os.environ.get("TMC_CHART_PREVIEW_DIR")
    scheme = "v1" if preset == PRESET else "v2"
    for name in ("hourly_pcu", "vehicle_composition"):
        with Image.open(BytesIO(charts[name])) as image:
            assert image.format == "PNG"
            low, high = image.convert("L").getextrema()
            assert low < 128 < high  # Visible content on white.
        if preview_dir:
            path = Path(preview_dir) / f"{sample}-{scheme}-{name}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(charts[name])


@pytest.mark.parametrize("preset", [PRESET, V2_PRESET], ids=["v1", "v2"])
def test_single_download_uses_confirmed_values_until_explicit_reconfirmation(preset):
    at = _review(preset=preset)
    _stage(at, "Export")
    assert next(b for b in at.button if b.label == "สร้างรายงาน Excel").disabled
    _click(at, "return_to_review")
    at.selectbox(key="am_peak_period_select").select("09:00-10:00").run()
    _click(at, "confirm_single_peak_review")
    at.selectbox(key="am_peak_period_select").select("10:00-11:00").run()
    _stage(at, "Export")
    next(b for b in at.button if b.label == "สร้างรายงาน Excel").click().run()
    assert not at.exception and not at.error
    output = at.session_state["tmc_output"]
    _check_report_charts(output["chart_pngs"], sample="single", preset=preset)
    _check_report(output["workbook_bytes"], "09:00-10:00", "17:00-18:00", preset)
    _stage(at, "Review")
    at.selectbox(key="am_peak_period_select").select("10:00-11:00").run()
    _click(at, "confirm_single_peak_review")
    assert "tmc_output" not in at.session_state


@pytest.mark.parametrize("preset", [PRESET, V2_PRESET], ids=["v1", "v2"])
def test_batch_zip_contains_two_distinct_reviewed_reports(preset):
    at = _review(batch=True, preset=preset)
    _by_prefix(at.selectbox, "batch_review_am_").select("09:00-10:00").run()
    _click(at, _by_prefix(at.button, "batch_confirm_peak_review_").key)
    _by_prefix(at.selectbox, "batch_review_am_").select("10:00-11:00").run()
    _by_prefix(at.selectbox, "batch_review_pm_").select("16:00-17:00").run()
    _click(at, _by_prefix(at.button, "batch_confirm_peak_review_").key)
    _click(at, "next_stage_review")
    _click(at, "generate_batch_zip")
    result = at.session_state["tmc_batch_export_result"]
    assert not at.error
    with ZipFile(BytesIO(result.package_bytes)) as package:
        assert "batch_summary.xlsx" in package.namelist()
        reports = sorted(path for path in package.namelist() if path.endswith("_report.xlsx"))
        assert len(reports) == 2
        for day, report in enumerate(reports, start=1):
            folder = report.rsplit("/", 1)[0]
            charts = {
                name: package.read(f"{folder}/charts/{name}.png")
                for name in ("hourly_pcu", "vehicle_composition")
            }
            _check_report_charts(charts, sample=f"batch-day{day}", preset=preset)
        _check_report(package.read(reports[0]), "09:00-10:00", "17:00-18:00", preset)
        _check_report(package.read(reports[1]), "10:00-11:00", "16:00-17:00", preset)


def test_legacy_confirmations_in_session_state_cannot_unlock_export():
    at = _review()
    at.session_state["tmc_loaded_confirmed_peaks"] = {
        "am_peak_start": "16:00", "am_peak_end": "17:00", "pm_peak_start": "17:00", "pm_peak_end": "18:00",
    }
    _stage(at, "Export")
    assert next(b for b in at.button if b.label == "สร้างรายงาน Excel").disabled
    assert not at.session_state[app.WORKFLOW_STATE_KEY][app.WORKFLOW_SINGLE_MODE].readiness.review
    assert not any("Peak ที่จะใช้ส่งออก" in info.value for info in at.info)


def test_batch_reanalysis_resets_previous_exclusion():
    at = _review(batch=True)
    _by_prefix(at.text_input, "batch_exclusion_reason_").set_value("recheck later").run()
    _click(at, _by_prefix(at.button, "exclude_batch_file_").key)
    _stage(at, "Analyze")
    _click(at, "analyze_batch_processing")
    assert len(_file_selector(at).options) == 2


def test_misaligned_windows_use_only_available_hours_and_never_round():
    from tmc_processor.time_utils import peak_options_by_window

    labels = ["07:00-08:00", "07:15-08:15", "08:00-09:00", "09:00-10:00", "Total", "16:00-17:00"]
    windows = {"AM": ("07:15", "09:45"), "PM": ("16:15", "17:00")}
    assert peak_options_by_window(labels, windows) == {"AM": ["08:00-09:00"], "PM": []}


@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
def test_window_without_a_whole_hour_requires_correction(batch):
    at = _mapping(batch=batch)
    if not batch:
        at.file_uploader(key="mapping_preset_upload").set_value(
            (PRESET, (DEMO / PRESET).read_bytes(), "application/json")
        ).run()
    _click(at, "next_stage_mapping")
    at.time_input(key="am_peak_window_start_input").set_value(time(8, 15))
    at.time_input(key="am_peak_window_end_input").set_value(time(9, 30)).run()
    assert not at.exception
    assert at.button(key="analyze_batch_processing" if batch else "analyze_tmc_stage").disabled
    assert any("AM" in m.value and "เต็มชั่วโมง" in m.value for m in at.warning)


def test_stale_batch_does_not_offer_previous_review_after_window_change():
    at = _review(batch=True)
    _stage(at, "Analyze")
    at.time_input(key="am_peak_window_start_input").set_value(time(9)).run()
    _stage(at, "Review")
    assert at.session_state["tmc_batch_stale"]
    assert not any(str(w.key).startswith("batch_confirm_peak_review_") for w in at.button)
    assert not any(w.key == "tmc_batch_bulk_accept_clean" for w in at.button)
    _click(at, "batch_review_to_analyze")


def test_batch_failed_file_stays_visible_but_never_gets_a_peak_selector():
    at = _review(batch=True)
    analysis = at.session_state["tmc_batch_analysis_result"]
    first = analysis.items[0]
    first.status = "failed"
    first.notes = "Example analysis failure"
    at.run()
    assert not at.exception
    selector = _file_selector(at)
    assert len(selector.options) == 1 and DAY_TWO in selector.value
    assert DAY_ONE in at.dataframe[0].value["ไฟล์สำรวจ"].values
    _click(at, "tmc_batch_bulk_accept_clean")
    assert _file_selector(at) is None
    assert list(at.dataframe[0].value["ไฟล์สำรวจ"]) == [DAY_ONE]
    _click(at, "next_stage_review")
    assert "1 ไฟล์" in at.button(key="generate_batch_zip").label
