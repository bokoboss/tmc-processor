"""Adapt a single tab to the existing synchronous RC4 Workspace contract."""
import json
import sys
import types
import js
from tmc_processor.studio.uploads import filename, read_json, InputError, MAX_FILES, MAX_TOTAL
from tmc_processor.studio.workspace import Workspace, message


def svg_to_bytes(*, svg_string, width, background, **kwargs):
    return bytes(js.raster(svg_string, width, background).to_py())


renderer = types.ModuleType("resvg_py")
renderer.svg_to_bytes = svg_to_bytes
sys.modules["resvg_py"] = renderer
work = Workspace()
revision = 0


def dispatch(payload, buffers):
    global work, revision
    req = read_json(payload.encode())
    if req["op"] == "detail":
        return json.dumps(work.select(req["id"]).survey.detail(req["name"]))
    error = ""
    if req["op"] != "state":
        if req.pop("revision") != revision:
            return '{"conflict":true}'
        revision += 1
        try:
            if req["op"] == "clear":
                work = Workspace()
            else:
                if req["op"] in ("import", "restore"):
                    files = [(filename(n), bytes(b)) for n, b in zip(req.pop("names"), buffers.to_py(), strict=True)]
                    if not 1 <= len(files) <= MAX_FILES or sum(len(b) for _, b in files) > MAX_TOTAL:
                        raise InputError("โปรดแบ่งชุดไฟล์ให้เล็กลง")
                    if req["op"] == "import":
                        req["files"] = files
                    else:
                        req["attachment"], = files
                work.run(req, lambda _: None)
        except Exception as exc:
            error = message(exc)
    return json.dumps(dict(work.snapshot(), revision=revision, mode="local", busy=False,
                           progress="", error=error), allow_nan=False)


def artifact(key):
    part = work.download(key)
    js.attach(key, part.name, part.data)
