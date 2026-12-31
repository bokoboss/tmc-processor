"""HTTP contract using real synthetic TMC workbooks. No browser or external host needed."""
import json
import time
from io import BytesIO
from pathlib import Path
from threading import Event
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader

from tmc_processor.studio.api import create_app
from tmc_processor.studio.sessions import Sessions
from tmc_processor.studio.workspace import Workspace

DEMO = Path(__file__).resolve().parents[2] / "samples/demo"
BOOK = "DEMO_TMC1_FourLeg"
ORIGIN = "https://localhost"


class Driver:
    def __init__(self, client):
        self.client = client
        self.state = client.get("/api/state").json()

    def headers(self):
        return {"X-Studio": "1", "X-Revision": str(self.state["revision"])}

    def submit(self, path, **kwargs):
        res = self.client.post("/api/" + path, headers=self.headers(), **kwargs)
        assert res.status_code == 200, res.text[:500]
        self.state = res.json()
        return self.state

    def await_idle(self, *, ok=True):
        end = time.monotonic() + 180
        while self.state["busy"]:
            assert time.monotonic() < end
            time.sleep(.08)
            self.state = self.client.get("/api/state").json()
        if ok:
            assert not self.state["error"], self.state["error"]
        return self.state["items"]

    def load(self, *files, batch=False):
        self.submit("import", files=[("files", (k, v)) for k, v in files],
                    data={"batch": str(batch).lower()})
        return self.await_idle()

    def restore(self, name=BOOK + ".mapping.json", target=None):
        self.submit("restore", files={"file": (name, (DEMO / name).read_bytes())},
                    data={"id": target or self.state["items"][0]["id"]})
        return self.await_idle()

    def act(self, op, *, target=None, ok=True, **kwargs):
        self.submit("action", json={"op": op, "id": target or self.state["items"][0]["id"], **kwargs})
        return self.await_idle(ok=ok)

    def get(self, url):
        res = self.client.get(url)
        assert res.status_code == 200, res.text[:300]
        assert res.headers["cache-control"] == "no-store"
        return res.content


def sample(day=""):
    name = BOOK + day + ".xlsx"
    return name, (DEMO / name).read_bytes()


@pytest.mark.parametrize("online", [False, True])
@pytest.mark.parametrize("batch", [False, True])
def test_four_routes(online, batch):
    base = ORIGIN if online else "http://localhost"
    with TestClient(create_app(online=online), base_url=base) as client:
        d = Driver(client)
        assert d.state["mode"] == ("online" if online else "local")
        assert d.state["items"] == []
        files = [sample()]
        if batch:
            files += [sample("_Day2"), ("error.xlsx", b"broken"), sample()]
        first = d.load(*files, batch=batch)[0]
        assert len(first["sheets"]) > 0, first["error"]
        raw = client.get(f"/api/items/{first['id']}/sheet", params={"name": first["sheets"][0]["name"]})
        assert raw.status_code == 200 and raw.json()["rows"]
        target = "*" if batch else first["id"]
        d.restore(target=target)
        if batch:
            assert d.state["items"][2]["error"]
            fourth = d.state["items"][3]["id"]
            assert d.act("exclude", target=fourth, reason="ตรวจอีกครั้ง")[3]["excluded"]
            assert not d.act("exclude", target=fourth, reason="")[3]["excluded"]
            d.act("exclude", target=fourth, reason="ตรวจอีกครั้ง")
            d.act("configure", target=d.state["items"][1]["id"],
                  config={"setup": {"note": "วันที่สอง", "output_name": "วันที่สอง", "survey_date": "2026-01-02"}})
            pairs = d.act("configure", target="*", config={"setup": {"project_name": "โครงการ", "note": "ignore"}})
            assert pairs[1]["setup"]["note"] == "วันที่สอง"
            assert pairs[0]["setup"]["note"] != "วันที่สอง"
        before = d.act("analyze", target=target)
        assert not before[0]["confirmed"]
        if batch:
            confirmed = d.act("confirm", target="*")
            for item in confirmed[:2]:
                if item["warnings"] or any(r["severity"] != "info" for r in item["qc"]):
                    assert not item["confirmed"]
                    d.act("confirm", target=item["id"], periods=item["suggested"])
                else:
                    assert item["confirmed"]
        else:
            d.act("confirm", periods=before[0]["suggested"])
        item = d.state["items"][0]
        assert item["confirmed"]
        assert item["total"]["pcu"] == pytest.approx(23959.041)
        assert item["total"]["count"] == 25801
        if batch:
            assert round(d.state["items"][1]["total"]["pcu"]) == 23590
        exported = d.act("zip", target=target)
        data = d.get(d.state["zip"])
        with ZipFile(BytesIO(data)) as archive:
            assert not archive.testzip()
            names = archive.namelist()
            assert not any(m.endswith(BOOK + ".xlsx") for m in names)
            summaries = [archive.read(n).decode("utf-8") for n in names if n.endswith("export_summary.txt")]
            assert summaries and all("Mapping rows: 4" in summary for summary in summaries)
            assert len([m for m in names if m.endswith("_report.xlsx")]) == (2 if batch else 1)
            assert len([m for m in names if m.endswith(".tmcproj.json")]) == (0 if batch else 1)
            assert ("Traffic_Database.xlsx" in names) == batch
            if batch:
                assert "Output workbook name: วันที่สอง_report.xlsx" in summaries[1]
                wb = load_workbook(BytesIO(archive.read("batch_summary.xlsx")), read_only=True)
                rows = list(wb["Batch_Summary"].values)
                assert [row[rows[0].index("status")] for row in rows[1:]] == [
                    "success", "success", "failed", "excluded",
                ]
                assert rows[4][rows[0].index("disposition_reason")] == "ตรวจอีกครั้ง"
                wb.close()
                combined = load_workbook(BytesIO(archive.read("Traffic_Database.xlsx")), read_only=True)
                assert combined.sheetnames == ["Normalized_Data"]
                database = combined.active.values
                header = next(database)
                assert header[-1] == "batch_folder"
                for j, path in enumerate(n for n in names if n.endswith("_report.xlsx")):
                    daily = load_workbook(BytesIO(archive.read(path)), read_only=True)
                    details = daily["Normalized_Data"].values
                    assert next(details) == header[:-1]
                    for row in details:
                        assert next(database) == (*row, path.split("/")[0])
                        assert row[header.index("project")] == "โครงการ"
                        assert row[header.index("source_file")] == files[j][0]
                        if j == 1:
                            assert row[header.index("survey_date")] == "2026-01-02"
                    daily.close()
                assert next(database, None) is None
                combined.close()
        downloads = exported[0]["downloads"]
        active_zip = d.state["zip"]
        d.act("configure", config={"setup": {"tmc_name": exported[0]["setup"]["tmc_name"]}})
        assert active_zip == d.state["zip"] and d.state["items"][0]["downloads"] == downloads
        pdf = PdfReader(BytesIO(d.get(downloads["report.pdf"])))
        assert len(pdf.pages) == 1 and pdf.pages[0].mediabox.width > pdf.pages[0].mediabox.height
        for key in ("flow.png", "hourly.png", "vehicles.png", "a4.png"):
            assert d.get(downloads[key]).startswith(b"\x89PNG")
        changed = d.act("configure", config={"pce": {**item["pce"], "MC": .5}})[0]
        assert not changed["analyzed"] and not changed["downloads"] and not d.state["zip"]
        assert client.get(downloads["a4.png"]).status_code == 404


def test_export_retry_and_legacy_trace(monkeypatch):
    """Check the archive routing separately from tests of the legacy OOXML writer."""
    from tmc_processor.studio import core_files

    calls = []
    def create_copy(survey, mode):
        calls.append(mode)
        if len(calls) == 1:
            raise ValueError("จำลองการสร้างไฟล์ไม่สำเร็จ")
        return mode.encode(), mode, ""
    monkeypatch.setattr(core_files, "legacy_workbook", create_copy)
    with TestClient(create_app(), base_url="http://localhost") as client:
        d = Driver(client)
        d.load(sample(), batch=True)
        d.restore()
        state = d.act("analyze")[0]
        d.act("confirm", periods=state["suggested"])
        failed = d.act("zip", mode="standard", ok=False)[0]
        assert failed["confirmed"] and failed["exportError"] and not d.state["zip"]
        for mode in ("standard", "safe", "standard", None):
            item = d.act("zip", mode=mode)[0]
            assert not item["error"]
            assert d.state["zipMode"] == (mode or "studio")
            with ZipFile(BytesIO(d.get(d.state["zip"]))) as archive:
                wb = load_workbook(BytesIO(archive.read("batch_summary.xlsx")), read_only=True)
                rows = list(wb["Batch_Summary"].values)
                assert rows[1][rows[0].index("export_mode_used")] == (mode or "Studio")
                wb.close()
                parts = [n for n in archive.namelist() if n.endswith(("_standard.xlsx", "_safe.xlsx"))]
                assert [archive.read(p).decode() for p in parts] == ([mode] if mode else [])
        assert calls == ["standard", "standard", "safe", "standard"]


def test_anonymous_expiry_isolation_and_revisions():
    now = [1.]
    sessions = Sessions(ttl=60, clock=lambda: now[0])
    app = create_app(online=True, sessions=sessions)
    with TestClient(app, base_url=ORIGIN) as client:
        a = Driver(client)
        assert all(c.secure for c in client.cookies.jar)
        old_headers = a.headers()
        first = a.load(sample())[0]
        assert first["sheets"], first["error"]
        assert client.post("/api/action", headers=old_headers, json={"op": "clear"}).status_code == 409
        a.restore()
        url = a.act("save", kind="preset")[0]["downloads"]["preset"]
        assert json.loads(a.get(url))
        cookies = dict(client.cookies)
        client.cookies.clear()
        b = Driver(client)
        assert not b.state["items"]
        b.load((sample()[0], sample("_Day2")[1]))
        assert b.state["items"][0]["sheets"] != first["sheets"]
        assert client.get(url).status_code == 404
        assert client.get(f"/api/items/{first['id']}/sheet?name=1").status_code == 422
        now[0] += 40
        client.get("/api/state")
        client.cookies.clear()
        client.cookies.update(cookies)
        assert a.get(url)
        now[0] += 61
        assert client.get(url).status_code == 410
        assert client.get("/api/state").json()["items"] == []
        assert client.get(url).status_code == 404


def test_clear_while_busy_cannot_restore_output(monkeypatch):
    entered, release = Event(), Event()
    def slow(work, request, tick):
        entered.set()
        release.wait(3)
        work.batch = True
    monkeypatch.setattr(Workspace, "run", slow)
    with TestClient(create_app(), base_url="http://localhost") as client:
        d = Driver(client)
        d.submit("action", json={"op": "analyze", "id": "*"})
        assert d.state["busy"] and entered.wait(3)
        assert client.post("/api/action", headers=d.headers(), json={"op": "analyze"}).status_code == 409
        d.submit("action", json={"op": "clear"})
        release.set()
        time.sleep(.15)
        assert client.get("/api/state").json()["batch"] is False


def test_ingress_and_no_qr(tmp_path):
    with TestClient(create_app(qr=tmp_path / "missing"), base_url="http://localhost") as client:
        assert client.get("/api/qr").status_code == 404
        d = Driver(client)
        assert client.post("/api/action", json={"op": "clear"}).status_code == 403
        assert client.get("/api/state", headers={"host": "unknown.invalid"}).status_code == 400
        headers = {**d.headers(), "origin": "https://other.invalid"}
        assert client.post("/api/action", headers=headers, json={"op": "clear"}).status_code == 403
        assert client.post("/api/action", headers=d.headers(), content=b"[").status_code == 422
        assert client.post("/api/action", headers=d.headers(), json={"op": "import"}).status_code == 422
        assert client.post("/api/import", headers=d.headers(), files=[
            ("files", sample()), ("files", sample()),
        ]).status_code == 422
