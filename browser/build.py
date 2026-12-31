"""Build a standalone Pages directory. Run from the repo with the RC4 venv."""
import shutil
import subprocess
import hashlib
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from fetch import closure, packages, runtime, wheels

out = Path("dist/browser")
subprocess.run(["node", "node_modules/vite/bin/vite.js", "build", "--config",
                "../browser/vite.mjs", "--mode", "browser"], cwd="studio-web", check=True)
for name in ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"):
    shutil.copy(runtime / name, out)
for entry in closure(packages):
    wheel = wheels / entry["file_name"]
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError(wheel)
    shutil.copy(wheel, out)
for name in ("index.mjs", "index_bg.wasm"):
    shutil.copy(runtime.parent / "@resvg/resvg-wasm" / name, out)
for name in ("worker.js", "_headers"):
    shutil.copy(Path("browser") / name, out)
shutil.copy("assets/support_qr.png", out)
with ZipFile(out / "studio.zip", "w", ZIP_DEFLATED) as z:
    for file in Path("src/tmc_processor").rglob("*"):
        if "ui" not in file.parts and file.suffix in (".py", ".ttf", ".txt"):
            z.write(file)
    for variant in ("", "_approach_v2"):
        for end in (".xlsx", "_map.json"):
            z.write(f"templates/four_leg_tmc_report_template{variant}{end}")
    for file in ("pyproject.toml", "LICENSE", "browser/bridge.py"):
        z.write(file)
    for package in ("openpyxl", "et-xmlfile", "defusedxml", "xlrd", "reportlab"):
        dist = distribution(package)
        for file in dist.files:
            if ".." not in file.parts and file.suffix not in (".pyc", ".pyd"):
                z.write(dist.locate_file(file), Path("src") / file)
assets = sorted(p for p in out.rglob("*") if p.is_file())
sizes = [p.stat().st_size for p in assets]
print(len(sizes), sum(sizes), max(sizes))
if len(sizes) > 20000 or max(sizes) > 25 * 1024**2:
    raise ValueError("Pages asset limit exceeded")
with ZipFile(out.with_name("tmc-browser-pages.zip"), "w", ZIP_DEFLATED) as archive:
    for asset in assets:
        archive.write(asset, asset.relative_to(out))
