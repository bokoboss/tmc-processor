"""Build-time only. Fetch the transitive wheel set pinned by Pyodide."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

deps = Path("outputs/browser-deps")
runtime = deps / "node_modules/pyodide"
lock = json.loads((runtime / "pyodide-lock.json").read_bytes())
wheels = deps / "wheels"
packages = ["pandas", "matplotlib"]


def closure(names):
    found = {}
    todo = list(names)
    while todo:
        key = todo.pop()
        if key not in found:
            found[key] = lock["packages"][key]
            todo.extend(found[key]["depends"])
    return found.values()


def fetch(spec):
    name = spec["file_name"]
    dest = wheels / name
    if not dest.exists():
        url = f"https://cdn.jsdelivr.net/pyodide/v0.29.3/full/{name}"
        with urlopen(url, timeout=100) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != spec["sha256"]:
            raise ValueError(name)
        dest.write_bytes(data)
    assert hashlib.sha256(dest.read_bytes()).hexdigest() == spec["sha256"]
    print(name, dest.stat().st_size)


if __name__ == "__main__":
    wheels.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, closure(packages)))
