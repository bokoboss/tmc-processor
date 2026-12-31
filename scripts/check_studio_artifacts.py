"""Verify downloaded Studio demo products from check_studio.py and both archives."""
from __future__ import annotations

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

from build_studio import ROOT, app_files


def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()


def package(path: Path):
    with ZipFile(path) as bundle:
        assert bundle.testzip() is None
        assert len(bundle.namelist()) == len(set(bundle.namelist()))
        for name in bundle.namelist():
            item = Path(name)
            assert not item.is_absolute() and item.parts[0] == path.stem
            assert not {"..", "outputs", ".git", ".venv", "node_modules", "raw"}.intersection(item.parts)
            if "samples" in item.parts:
                assert item.parts[1:7] == ("runtime", "Lib", "site-packages", "reportlab", "graphics", "samples")
            assert not name.endswith((".key", ".env", ".tmcproj.json", ".xls", ".xlsm", ".pem", ".pfx"))
            if name.endswith(".xlsx"):
                assert item.parts[1] == "templates"
        for rel in app_files():
            assert bundle.read(f"{path.stem}/{rel.as_posix()}") == (ROOT / rel).read_bytes(), rel
        return {"sha256": sha(path.read_bytes()), "count": len(bundle.namelist()), "bytes": path.stat().st_size}


def sheets(archive, name, titles):
    wb = load_workbook(BytesIO(archive.read(name)), read_only=True, data_only=True)
    try:
        return {title: list(wb[title].values) for title in titles}
    finally:
        wb.close()


def check_pair(root: Path, case: str):
    evidence = []
    with ZipFile(root / f"local-{case}.zip") as local, ZipFile(root / f"https-{case}.zip") as web:
        names = local.namelist()
        assert sorted(names) == sorted(web.namelist()) and len(names) == len(set(names))
        assert not any(n.endswith(".xlsx") and not n.endswith(
            ("_report.xlsx", "batch_summary.xlsx", "mapping_table.xlsx", "Traffic_Database.xlsx")) for n in names)
        assert ("session.tmcproj.json" in names) == (case == "single")
        assert ("Traffic_Database.xlsx" in names) == (case != "single")
        reports = [s.removesuffix("_report.xlsx") for s in names if s.endswith("_report.xlsx")]
        assert len(reports) == (2 if case == "batch" else 1)
        for archive in (local, web):
            assert archive.testzip() is None
            if case != "single":
                combined = sheets(archive, "Traffic_Database.xlsx", ["Normalized_Data"])["Normalized_Data"]
                assert combined[0][-1] == "batch_folder"
                detail = iter(combined[1:])
                for report in reports:
                    folder = report.split("/")[0]
                    daily = sheets(archive, report + "_report.xlsx", ["Normalized_Data"])["Normalized_Data"]
                    assert daily[0] == combined[0][:-1]
                    for row in daily[1:]:
                        assert next(detail) == (*row, folder)
                assert next(detail, None) is None
                summary = sheets(archive, "batch_summary.xlsx", ["Batch_Summary"])["Batch_Summary"][1:]
                expected = ["success", "success"] if case == "batch" else ["success", "failed", "excluded"]
                assert [r[6] for r in summary] == expected
                if case == "mixed":
                    assert summary[1][8] and summary[2][8] == "ตรวจวันที่"
        for day, prefix in enumerate(reports):
            name = prefix + "_report.xlsx"
            if case == "single":
                for mode, archive in (("local", local), ("https", web)):
                    assert (root / f"{mode}-single.xlsx").read_bytes() == archive.read(name)
            titles = ["Directions", "Vehicles", "Peak", "Composition", "Mapping", "Intervals", "Survey", "Normalized_Data"]
            data = sheets(local, name, titles)
            other = sheets(web, name, titles)
            max_diff = 0.0
            for title in titles:
                for row, (left, right) in enumerate(zip(data[title], other[title], strict=True)):
                    for col, (a, b) in enumerate(zip(left, right, strict=True)):
                        if a == b:
                            continue
                        # Different numpy/pandas builds can sum fractions in a different order.
                        # Allow only machine precision on hourly, per-direction PCU cells.
                        assert title == "Directions" and 1 <= row <= 12 and 1 <= col <= 4, (name, title, row, col)
                        assert isinstance(a, float) and isinstance(b, float) and abs(a - b) < 1e-12
                        max_diff = max(max_diff, abs(a - b))
            total = data["Directions"][-1][-2:]
            assert total == data["Vehicles"][-1][-2:] == [(25801, 23959.041), (24809, 23590.054)][day]
            fields, *observations = data["Normalized_Data"]
            assert len(observations) == 4 * 48 * 12
            assert sum(r[fields.index("count")] for r in observations) == total[0]
            assert abs(sum(r[fields.index("pcu")] for r in observations) - total[1]) < 1e-8
            hashes = {}
            for i, kind in enumerate(("flow", "hourly", "vehicles", "a4")):
                figure = prefix + "_" + kind + ".png"
                raw = local.read(figure)
                assert raw == web.read(figure), figure
                hashes[kind] = sha(raw)
                with Image.open(BytesIO(raw)) as img:
                    assert img.size == (3564, 2520) if kind == "a4" else img.width == 3360
                    img.verify()
                with Image.open(BytesIO(raw)) as img:
                    top = img.crop((0, 0, img.width, 20)).convert("RGB")
                    assert top.getextrema() == ((255, 255),) * 3, figure
                if case == "single" and i < 3:
                    for mode in ("local", "https"):
                        assert (root / f"{mode}-figure-{i}.png").read_bytes() == raw
            for archive in (local, web):
                folder = prefix.rpartition("/")[0]
                folder = folder + "/" if folder else ""
                assert archive.read(folder + "mapping.mapping.json")
                assert archive.read(folder + "mapping_table.xlsx")
                with ZipFile(BytesIO(archive.read(name))) as excel:
                    assert excel.read("xl/media/image1.png") == archive.read(prefix + "_a4.png")
                    assert len([s for s in excel.namelist() if s.startswith("xl/charts/chart")]) == 2
                pages = PdfReader(BytesIO(archive.read(prefix + "_report.pdf"))).pages
                assert len(pages) == 1
                assert len(pages[0].images) == 1
                with Image.open(BytesIO(archive.read(prefix + "_a4.png"))) as a4:
                    embedded = pages[0].images[0].image
                    assert embedded.size == a4.size
                    assert embedded.convert("RGB").tobytes() == a4.convert("RGB").tobytes()
                box = pages[0].mediabox
                assert abs(float(box.width) - 841.89) < 0.1 and abs(float(box.height) - 595.28) < 0.1
            evidence.append({"name": name, "total": total, "peak": data["Peak"][1:], "png": hashes,
                             "normalized_rows": len(observations),
                             "max_hourly_direction_pcu_difference": max_diff})
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundles", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Directory of browser downloads")
    args = parser.parse_args()
    checks = {p: package(args.bundles / p) for p in ("TMC-Studio-HTTPS.zip", "TMC-Studio.zip")}
    checks.update({case: check_pair(args.output, case) for case in ("single", "batch", "mixed")})
    path = args.output / "parity.json"
    path.write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Packages and local/HTTPS artifacts match. Details in {path}")
