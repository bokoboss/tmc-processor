"""DATA-01 and DATA-02 coverage using synthetic survey workbooks."""
from __future__ import annotations

import math
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from tmc_processor.studio import report_database as db
from tmc_processor.studio.core import Survey
from tmc_processor.studio.package import make_package
from tmc_processor.studio.report_data import Report
from tmc_processor.studio.workspace import Item, Workspace

FIRST = Path(__file__).resolve().parents[2] / "samples/demo/DEMO_TMC1_FourLeg.xlsx"


def survey(suffix="", data=None):
    item = Survey("งาน.xlsx", data or FIRST.read_bytes(), batch=True)
    preset = FIRST.with_name(FIRST.stem + suffix + ".mapping.json")
    item.restore(preset.name, preset.read_bytes())
    return item


def confirm(item):
    item.analyze()
    item.confirm(item.suggested)
    return Report(item.snapshot(), item.result, {"period": "AM", "splitDiagram": False, "splitTable": False})


def test_streaming_excel_keeps_zero_missing_invalid_and_full_precision_separate():
    source = load_workbook(FIRST)
    source["ทิศ 1"]["C5"] = None
    source["ทิศ 1"]["D5"] = 0
    source["ทิศ 1"]["E5"] = "อ่านไม่ได้"
    stream = BytesIO()
    source.save(stream)
    item = survey(data=stream.getvalue())
    item.configure({"setup": {"tmc_name": "#N/A", "tmc_id": "001"},
                    "pce": {**item.pce, "MC": .512345}})
    r = confirm(item)
    # Force an untrusted string past the normal input validator to exercise the XLSX writer.
    r.setup["project_name"] = "=1+1"
    data = db.batch_database([("01_A", r)])
    book = load_workbook(BytesIO(data))
    sheet = book[db.SHEET]
    assert sheet.tables["TrafficData"].ref == sheet.dimensions
    assert sheet.freeze_panes == "D2"
    assert all(c.data_type not in ("f", "e") for row in sheet for c in row)
    values = sheet.values
    fields = next(values)
    rows = [dict(zip(fields, row)) for row in values]
    assert len(rows) == 2304
    assert (rows[0]["tmc_name"], rows[0]["tmc_id"], rows[0]["project"]) == ("#N/A", "001", "=1+1")
    assert [(x["source_count_status"], x["count"], x["pcu"]) for x in rows[:3]] == [
        ("blank", None, None), ("zero", 0, 0), ("invalid", None, None)]
    assert rows[1]["pce_factor"] == .512345
    assert math.fsum(x["pcu"] or 0 for x in rows) == pytest.approx(item.snapshot()["total"]["pcu"])
    book.close()


def test_mixed_v1_v2_preserve_physical_arms_and_input_identity_across_files():
    a = survey()
    rows = a.snapshot()["mapping"]
    rows[0].update(movement_code="WU", from_stream="M", to_stream="F", opening_id="01")
    rows[1].update(movement_code="WU", from_stream="F", to_stream="M", opening_id="02")
    rows[2].update(include_in_report=False, include_in_peak=False)
    rows[3].update(include_in_peak=False)
    a.configure({"mapping": rows, "site": {**a.site, "frontageLegs": ["E","W"]}})
    first = confirm(a)
    other = survey("_approach_v2")
    second = confirm(other)
    assert first.hours != first.all_hours
    book = load_workbook(BytesIO(db.batch_database([("01_A", first), ("02_A", second)])), read_only=True)
    values = book.active.values
    columns = next(values)
    assert len(set(columns)) == len(columns)
    rows = [dict(zip(columns, row)) for row in values]
    assert {row["source_file"] for row in rows} == {"งาน.xlsx"}
    v1 = [row for row in rows if row["batch_folder"] == "01_A"]
    assert len(v1) == 3 * 48 * 12
    assert {x["raw_sheet"] for x in v1} == {"ทิศ 1", "ทิศ 2", "ทิศ 4"}
    assert {(x["from_stream"], x["to_stream"], x["opening_id"]) for x in v1 if x["movement_code"] == "WU"} == {
        ("M", "F", "01"), ("F", "M", "02")}
    assert all(not x["include_in_peak"] and not x["peak_period"] for x in v1 if x["raw_sheet"] == "ทิศ 4")
    assert {x["time_start"].hour for x in v1} == set(range(7, 19))
    v2 = [row for row in rows if row["batch_folder"] == "02_A"]
    assert len(v2) == 4 * 48 * 12
    assert {(x["from_leg"], x["to_leg"]) for x in v2 if x["movement_code"] == "NT"} == {("S", "N")}
    assert {x["movement_code_scheme"] for x in v2} == {"approach_movement"}
    assert {x["movement_code_scheme"] for x in v1} == {"from_to"}
    book.close()


def test_failed_export_omitted_on_partial_success_and_returned_once_after_retry(monkeypatch):
    good, retry = survey(), survey()
    for source in (good, retry):
        confirm(source)
    work = Workspace(batch=True, items=[Item(source.filename, survey=source) for source in (good, retry)])
    opts = {"period": "AM", "splitDiagram": False, "splitTable": True}
    original = retry.save

    def fail(kind):
        raise ValueError("จำลองปัญหาไฟล์ประกอบ")

    monkeypatch.setattr(retry, "save", fail)
    for expected in (1, 2):
        package = make_package(work, opts, None, lambda _: None)
        with ZipFile(BytesIO(package.data)) as archive:
            book = load_workbook(BytesIO(archive.read("Traffic_Database.xlsx")), read_only=True)
            rows = list(book.active.values)[1:]
            assert len(rows) == expected * 2304
            assert len({row[-1] for row in rows}) == expected
            book.close()
        monkeypatch.setattr(retry, "save", original)
    monkeypatch.setattr(db, "MAX_OBSERVATIONS", 2304)
    with pytest.raises(db.InputError, match="แยกงานเป็นชุดเล็กลง"):
        make_package(work, opts, None, lambda _: None)
