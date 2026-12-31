"""Build Studio distributions from an allowlist and the installed Python runtime.

Run after the Vite build. A fresh destination prevents stale output or user
data from entering an update. No changes to PATH or the original launcher.
"""
from __future__ import annotations

import argparse
import shutil
import struct
import sys
from importlib import metadata
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
WEB = Path("studio-web/dist")
SRC = Path("src/tmc_processor")
NAME = "TMC-Studio"
IGNORE = {"__pycache__", ".git", "test", "tests", "testing"}


def app_files():
    if not (ROOT / WEB / "index.html").is_file():
        raise RuntimeError("Run npm --prefix studio-web run build first")
    for name in ("LICENSE", "pyproject.toml", "assets/support_qr.png", "docs/STUDIO.md"):
        yield Path(name)
    for variant in ("", "_approach_v2"):
        for suffix in (".xlsx", "_map.json"):
            yield Path(f"templates/four_leg_tmc_report_template{variant}{suffix}")
    for p in sorted((ROOT / SRC).rglob("*")):
        rel = p.relative_to(ROOT)
        if "ui" not in rel.parts and p.suffix in {".py", ".ttf", ".txt"}:
            yield rel
    for p in sorted((ROOT / WEB).rglob("*")):
        if p.is_file() and p.suffix in {".js", ".html", ".svg", ".css", ".woff2", ".ttf", ".txt", ".png"}:
            yield p.relative_to(ROOT)


def dependencies():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return [x for x in project["dependencies"] if Requirement(x).name not in {"streamlit", "altair"}] + \
        project["optional-dependencies"]["studio"]


def distributions():
    pending = list(dependencies())
    seen = set()
    while pending:
        spec = Requirement(pending.pop())
        if spec.marker and not spec.marker.evaluate({"extra": ""}):
            continue
        dist = metadata.distribution(spec.name)
        name = canonicalize_name(spec.name)
        if not spec.specifier.contains(dist.version):
            raise RuntimeError(f"Unmet requirement {spec}")
        if name not in seen:
            seen.add(name)
            pending.extend(dist.requires or ())
            yield dist


def runtime_files():
    base = Path(sys.base_prefix)
    version = f"{sys.version_info.major}{sys.version_info.minor}"
    for file in ("LICENSE.txt", "python.exe", "python3.dll", f"python{version}.dll",
                 "vcruntime140.dll", "vcruntime140_1.dll"):
        yield base / file, Path(file)
    for p in (base / "DLLs").glob("*"):
        if p.suffix in {".dll", ".pyd"} and not p.name.startswith(("_test", "_ctypes_test", "tcl", "tk", "_tk")):
            yield p, p.relative_to(base)
    for p in (base / "Lib").rglob("*.py"):
        relative = p.relative_to(base)
        if not set(relative.parts).intersection(IGNORE | {"site-packages", "idlelib", "ensurepip", "tkinter", "turtledemo"}):
            yield p, relative
    for dist in distributions():
        for rel in dist.files or ():
            if (rel.is_absolute() or ".." in rel.parts or set(rel.parts) & {"__pycache__", "test", "tests"}
                    or rel.suffix in {".pyc", ".pyo"} or rel.name == "direct_url.json"):
                continue
            path = Path(dist.locate_file(rel))
            if path.is_file():
                yield path, Path("Lib/site-packages") / rel


def copy_file(src: Path, dest: Path):
    if src.is_symlink() or not src.is_file():
        raise ValueError(f"Unexpected input: {src}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


def studio_icon() -> bytes:
    """Wrap one 256 px rendering of the app's SVG in a Windows icon directory."""
    import resvg_py

    image = resvg_py.svg_to_bytes(svg_string=(ROOT / WEB / "tmc.svg").read_text(encoding="utf-8"),
                                  width=256, height=256, skip_system_fonts=True)
    return struct.pack("<HHHBBBBHHII", 0, 1, 1, 0, 0, 0, 0, 1, 32, len(image), 22) + image


def build(dest: Path, windows: bool):
    target = dest / (NAME if windows else NAME + "-HTTPS")
    target.mkdir(parents=True, exist_ok=False)
    for name in app_files():
        copy_file(ROOT / name, target / name)
    if windows:
        if sys.platform != "win32":
            raise RuntimeError("Build the portable Windows package on Windows")
        copy_file(ROOT / "start_tmc_studio.bat", target / "start_tmc_studio.bat")
        for entry in ("setup_studio.bat", "install.ps1"):
            copy_file(ROOT / "deploy/studio" / entry, target / entry)
        (target / "studio.ico").write_bytes(studio_icon())
        runtime = target / "runtime"
        for source, path in runtime_files():
            copy_file(source, runtime / path)
        version = f"{sys.version_info.major}{sys.version_info.minor}"
        (runtime / f"python{version}._pth").write_text(
            ".\nDLLs\nLib\nLib/site-packages\n../src\n", encoding="ascii")
        (target / "versions.txt").write_text(
            "\n".join(sorted(f"{d.name}=={d.version}" for d in distributions())) + "\n", encoding="utf-8")
    else:
        copy_file(ROOT / "deploy/studio/Dockerfile", target / "Dockerfile")
        (target / "requirements.txt").write_text("\n".join(dependencies()) + "\n", encoding="utf-8")
    archive = target.with_suffix(".zip")
    with ZipFile(archive, "x", compression=ZIP_DEFLATED, compresslevel=5) as out:
        for p in sorted(target.rglob("*")):
            if p.is_file():
                out.write(p, p.relative_to(dest))
    print(archive, archive.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--platform", choices=("windows", "https", "both"), default="both")
    args = parser.parse_args()
    if args.platform != "windows":
        build(args.dest, False)
    if args.platform != "https":
        build(args.dest, True)
