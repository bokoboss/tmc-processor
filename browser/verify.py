"""Local comparison of Playwright downloads with the RC4 Python implementation."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json
import runpy
import sys

from openpyxl import load_workbook
from PIL import Image, ImageChops
from pypdf import PdfReader
from tmc_processor.studio.core import Survey
from tmc_processor.studio.report import build_report
from tmc_processor.studio.report_book import workbook
from tmc_processor.studio.report_data import Report

base = Path("outputs/browser-check")


def prepare():
    # Private reference script verifies the input digest before deriving the routes.
    data = runpy.run_path("outputs/tmc-run/rc4-reference.py")
    out = base / "reference"
    out.mkdir(parents=True, exist_ok=True)
    (out / "preset.json").write_bytes(data["item"].save("preset")[1])
    (out / "rc4.json").write_text(json.dumps(data["state"]))
    for name, blob in data["art"].items():
        (out / ("rc4-" + name)).write_bytes(blob)


def compare_books(a, b, sheets=None):
    left, right = (load_workbook(path, read_only=True) for path in (a, b))
    assert left.sheetnames == right.sheetnames
    for name in sheets or left.sheetnames:
        x = list(left[name].values)
        y = list(right[name].values)
        if x != y:
            print(name, "different rows", sum(i != j for i, j in zip(x, y)), len(x), len(y))
            raise AssertionError(name)
        if name in ("Normalized_Data", "Intervals"):
            print(name, len(x)-1)
    left.close()
    right.close()


def single(mode):
    out = base / mode
    actual = json.loads((out / "state.json").read_bytes())
    if mode == "reference":
        expected = json.loads((out / "rc4.json").read_bytes())
        assert len(actual["sheets"]) == 24 and len(actual["previewSheets"]) == 20
        assert not actual["duplicates"] and not actual["reviewed"] and expected["reviewed"]
        raw, = Path("samples/raw").glob("*กบินทร์บุรี*.xlsx")
        preset = out / "preset.json"
    else:
        raw = Path("samples/demo/DEMO_TMC1_FourLeg.xlsx")
        preset = raw.with_name(raw.stem + ("_approach_v2" if mode == "v2" else "") + ".mapping.json")
    item = Survey(raw.name, raw.read_bytes())
    item.restore(preset.name, preset.read_bytes())
    item.analyze()
    item.confirm(item.suggested)
    state = json.loads(json.dumps(item.snapshot()))
    if mode == "reference":
        assert {key for key in expected if expected[key] != state[key]} == {"reviewed"}
    else:
        for name, blob in build_report(state, item.result, {}).items():
            (out / ("rc4-" + name)).write_bytes(blob)
    diff = [key for key in state if actual[key] != state[key]]
    assert not diff, diff
    print(mode, "snapshot matched", len(state), "fields")
    compare_books(out / "rc4-report.xlsx", out / "report.xlsx")
    with ZipFile(out / "report.xlsx") as book:
        assert book.read("xl/media/image1.png") == (out / "a4.png").read_bytes()
    pdf = PdfReader(out / "report.pdf")
    assert len(pdf.pages) == 1 and pdf.pages[0].mediabox.width > pdf.pages[0].mediabox.height
    for name in ("a4.png", "flow.png", "hourly.png", "vehicles.png"):
        image = Image.open(out / name).convert("RGB")
        ref = Image.open(out / ("rc4-" + name)).convert("RGB")
        assert image.size == ref.size, (name, image.size, ref.size)
        assert image.crop((0, 0, image.width, 20)).getextrema() == ((255, 255),) * 3
        if name == "a4.png":
            assert pdf.pages[0].images[0].image.convert("RGB").tobytes() == image.tobytes()
        delta = ImageChops.difference(image, ref)
        rgb = delta.split()
        hist = ImageChops.lighter(ImageChops.lighter(*rgb[:2]), rgb[2]).histogram()
        print(name, image.size, "pixels changed %", round(100*(1-hist[0]/sum(hist)), 3))
    for kind in (["standard"] if mode == "v2" else ["standard", "safe"]):
        native = item.legacy(kind)
        assert item.legacy_mode == kind
        sheets = ["Normalized_Data", "Peak_PHF", "PHF_15min", "Movement_Summary", "Hourly_Summary"]
        if kind == "standard":
            sheets.append("Summary")
        compare_books(BytesIO(native), out / (kind + ".xlsx"), sheets)
        print(mode, kind, "matched")


def matrix():
    out = base / "matrix"
    raw, = Path("samples/raw").glob("*กบินทร์บุรี*.xlsx")
    item = Survey(raw.name, raw.read_bytes())
    item.restore("preset.json", (base / "reference/preset.json").read_bytes())
    item.analyze()
    item.confirm(item.suggested)
    for tag in ("01", "00", "10", "am", "pm"):
        diagram, table = tag if tag.isnumeric() else "10"
        opts = dict(splitDiagram=diagram == "1", splitTable=table == "1",
                    period="all" if tag.isnumeric() else tag.upper())
        report = Report(item.snapshot(), item.result, opts)
        assert len(report.diagram) == 16 + 4 * opts["splitDiagram"]
        assert len(report.table) == 16 + 4 * opts["splitTable"]
        expected = workbook(report, (out / "a4.png").read_bytes())
        compare_books(BytesIO(expected), out / (tag + ".xlsx"))
        print("matrix", tag, "matched")


def batch(mode):
    with ZipFile(base / mode / "batch.zip") as z:
        assert "batch_summary.xlsx" in z.namelist()
        if mode == "mixed":
            summary = load_workbook(BytesIO(z.read("batch_summary.xlsx")), read_only=True)
            header, *records = summary["Batch_Summary"].values
            assert [r[header.index("status")] for r in records] == ["success", "success", "excluded", "failed"]
            assert sum(n.endswith("_standard.xlsx") for n in z.namelist()) == 2
            summary.close()

        def rows(name):
            book = load_workbook(BytesIO(z.read(name)), read_only=True)
            values = list(book["Normalized_Data"].values)
            book.close()
            return values
        combined = rows("Traffic_Database.xlsx")
        reports = sorted(n for n in z.namelist() if n.endswith("_report.xlsx"))
        assert len(reports) == 2
        expected = []
        for name in reports:
            daily = rows(name)
            assert combined[0][:-1] == daily[0]
            expected.extend(row + (name.split("/")[0],) for row in daily[1:])
        assert combined[1:] == expected
        print("batch matched", len(expected))


if __name__ == "__main__":
    for case in sys.argv[1:]:
        if case == "prepare":
            prepare()
        elif case in ("batch", "mixed"):
            batch(case)
        elif case == "matrix":
            matrix()
        else:
            single(case)
