"""One private workspace. Jobs run serially per workspace, outside the HTTP loop."""
from __future__ import annotations

import re
import secrets
import threading
from dataclasses import dataclass, field
from typing import Any, Callable

from .uploads import MAX_BATCH_EXPANDED, MAX_DOWNLOADS, InputError, check_file

# Existing matplotlib chart generation uses process-wide state.
_LEGACY_RENDER = threading.Lock()
BULK = {"restore", "configure", "analyze", "confirm", "report", "legacy", "zip"}
PER_FILE = {"survey_date", "survey_date_text", "note", "output_name"}
FIGURES = {"a4.png", "flow.png", "hourly.png", "vehicles.png", "report.xlsx", "report.pdf"}


def token() -> str:
    return secrets.token_urlsafe(24)


def safe_label(value: str) -> str:
    # Thai vowels and tone marks above/below a consonant are combining
    # characters, so a Unicode word-character regex alone drops them.
    label = re.sub(r"[^\w\u0e31\u0e34-\u0e3a\u0e47-\u0e4e .()-]", "_", str(value))
    label = label.strip(" ._")[:70].rstrip(" .")
    if not label or re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", label):
        return "TMC"
    return label


def message(err: Exception) -> str:
    # Never expose a traceback, the server's file layout or the bytes of an upload.
    if isinstance(err, ValueError):
        text = str(err)
        if "\\" not in text and re.search("[ก-๙]", text) and not re.search(r"[a-zA-Z]:/|/\w+/|Traceback", text):
            return text[:450]
    return "ทำรายการไม่สำเร็จ โปรดตรวจรูปแบบไฟล์ ข้อมูล และการจับคู่ แล้วลองอีกครั้ง"


def options(value: Any) -> dict:
    base = {"hideZero": False, "splitDiagram": True, "splitTable": True, "period": "all"}
    if not isinstance(value, dict) or set(value) - base.keys():
        raise InputError("ตัวเลือกรายงานไม่ถูกต้อง")
    result = {**base, **value}
    if result["period"] not in ("all", "AM", "PM") or any(
        not isinstance(result[key], bool) for key in ("splitDiagram", "splitTable", "hideZero")
    ):
        raise InputError("ช่วงเวลาหรือการแสดงทางขนานไม่ถูกต้อง")
    return result


@dataclass(frozen=True)
class Download:
    name: str
    data: bytes
    key: str = field(default_factory=token)

    @property
    def url(self) -> str:
        return f"/api/download/{self.key}"


@dataclass
class Item:
    filename: str
    id: str = field(default_factory=token)
    survey: Any = None
    error: str = ""
    export_error: str = ""
    excluded: str = ""
    downloads: dict[str, Download] = field(default_factory=dict)
    report_options: dict | None = None

    def state(self) -> dict:
        view = self.survey.snapshot() if self.survey else {"filename": self.filename, "sheets": []}
        return {**view, "id": self.id, "error": self.error or self.export_error,
                "exportError": self.export_error, "excluded": self.excluded,
                "downloads": {k: d.url for k, d in self.downloads.items()},
                "reportOptions": self.report_options}

    @property
    def stem(self) -> str:
        setup = self.survey.snapshot()["setup"]
        return safe_label(setup.get("output_name") or self.filename.rsplit(".", 1)[0])

    def invalidate(self) -> None:
        self.downloads.clear()
        self.report_options = None
        self.export_error = ""

    def report(self, opts: dict) -> None:
        if self.report_options == opts and FIGURES <= self.downloads.keys():
            return
        from .report import build_report

        parts = build_report(self.survey.snapshot(), self.survey.result, opts)
        if not FIGURES <= parts.keys():
            raise InputError("สร้างรายงานได้ไม่ครบ กรุณาลองอีกครั้ง")
        stem = self.stem
        self.survey.mark_exported(opts)
        self.downloads.update({k: Download(f"{stem}_{k}", parts[k]) for k in FIGURES})
        self.report_options = opts

    def legacy(self, mode: str) -> None:
        if mode not in ("standard", "safe"):
            raise InputError("เลือกรูปแบบ Standard หรือ Safe PNG")
        if mode in self.downloads:
            return
        with _LEGACY_RENDER:
            data = self.survey.legacy(mode)
        # The actual mode and fallback notice belong to the last request.
        # Never serve a differently requested artifact with that notice.
        self.downloads.pop("standard" if mode == "safe" else "safe", None)
        actual = safe_label(getattr(self.survey, "legacy_mode", "") or mode)
        self.downloads[mode] = Download(f"{self.stem}_{actual}.xlsx", data)

    def save(self, kind: str, batch: bool) -> None:
        if kind not in ("preset", "mapping", "project") or (kind == "project" and batch):
            raise InputError("บันทึกโครงการได้เฉพาะงานไฟล์เดียว")
        name, data = self.survey.save(kind)
        self.downloads[kind] = Download(name, data)


def _clean_for_group(state: dict) -> bool:
    return bool(state.get("analyzed") and not state.get("confirmed")
                and not state.get("warnings") and not state.get("issues")
                and not any(str(row.get("severity", "")).lower() not in ("info", "")
                            for row in state.get("qc", [])))


@dataclass
class Workspace:
    batch: bool = False
    items: list[Item] = field(default_factory=list)
    package: Download | None = None
    zip_options: dict | None = None
    zip_mode: str | None = None

    def select(self, item_id: str) -> Item:
        for item in self.items:
            if item.id == item_id:
                return item
        raise InputError("ไม่พบไฟล์ในรอบนี้")

    def snapshot(self) -> dict:
        return {"batch": self.batch, "items": [i.state() for i in self.items],
                "zip": self.package.url if self.package else None, "zipOptions": self.zip_options,
                "zipMode": self.zip_mode if self.package else None}

    def download(self, key: str) -> Download | None:
        if self.package and self.package.key == key:
            return self.package
        return next((d for i in self.items for d in i.downloads.values() if d.key == key), None)

    def _limit(self) -> None:
        size = sum(len(d.data) for i in self.items for d in i.downloads.values())
        if size + (len(self.package.data) if self.package else 0) > MAX_DOWNLOADS:
            self.package = None
            for item in self.items:
                item.invalidate()
            raise InputError("ผลส่งออกเกินพื้นที่ชั่วคราว กรุณาแยกเป็นชุดเล็กลง")

    def load(self, files: list[tuple[str, bytes]], batch: bool, tick: Callable) -> None:
        from .core import Survey

        expanded = 0
        items = []
        for index, (name, raw) in enumerate(files, 1):
            tick(f"อ่านสมุดงาน {index} / {len(files)}")
            item = Item(name)
            items.append(item)
            try:
                expanded += check_file(name, raw)
                if expanded > MAX_BATCH_EXPANDED:
                    raise InputError("ขนาดรวมหลังเปิดไฟล์เกินกำหนด กรุณาแบ่งชุดข้อมูล")
                item.survey = Survey(name, raw, batch=batch)
            except Exception as exc:
                item.error = message(exc)
        self.items, self.batch = items, batch
        self.package = self.zip_options = None

    def _apply(self, item: Item, request: dict, bulk: bool) -> None:
        op = request["op"]
        survey = item.survey
        if op == "exclude":
            reason = request.get("reason")
            if not self.batch or not isinstance(reason, str) or len(reason) > 500 or (reason and not reason.strip()):
                raise InputError("กรุณาระบุเหตุผลที่พักไฟล์")
            item.excluded = reason.strip()
            item.invalidate()
            return
        if item.excluded or survey is None:
            raise InputError("ไฟล์ถูกพักหรืออ่านไม่ได้")
        if op == "confirm" and bulk:
            if item.error or not _clean_for_group(survey.snapshot()):
                return
        if op == "restore":
            name, data = request["attachment"]
            if self.batch and name.lower().endswith(".tmcproj.json"):
                raise InputError("เปิดไฟล์โครงการได้เฉพาะงานไฟล์เดียว")
            survey.restore(name, data)
            item.invalidate()
        elif op in ("configure", "analyze"):
            config = request.get("config", {})
            if not isinstance(config, dict):
                raise InputError("ตรวจสอบการตั้งค่าก่อนวิเคราะห์")
            if bulk and "setup" in config:
                shared = {k: v for k, v in config["setup"].items() if k not in PER_FILE}
                config = {**config, "setup": shared}
            if config:
                before = survey.workflow.revisions
                survey.configure(config)
                if before != survey.workflow.revisions:
                    item.invalidate()
            if op == "analyze":
                item.invalidate()
                survey.analyze()
        elif op == "confirm":
            periods = survey.snapshot()["suggested"] if bulk else request.get("periods")
            if not periods:
                raise InputError("เลือกชั่วโมงเร่งด่วนเช้าและเย็นก่อนยืนยัน")
            survey.confirm(periods)
            item.invalidate()
        elif op == "save":
            item.save(request.get("kind"), self.batch)
        elif op in ("report", "legacy"):
            if not survey.snapshot()["confirmed"]:
                raise InputError("กรุณายืนยัน Peak ก่อนส่งออก")
            if op == "report":
                item.report(options(request.get("options", {})))
            else:
                item.legacy(request.get("mode"))
        else:
            raise InputError("คำสั่งไม่ถูกต้อง")
        if op in ("report", "legacy", "save"):
            item.export_error = ""
        else:
            item.error = ""

    def run(self, request: dict, tick: Callable) -> None:
        op = request["op"]
        if op == "import":
            self.load(request["files"], request["batch"], tick)
            return
        if op == "restore":
            check_file(*request["attachment"], restore=True)
        if op == "zip":
            from .package import make_package

            self.package = self.zip_options = None
            opts = options(request.get("options", {}))
            self.package = make_package(self, opts, request.get("mode"), tick)
            self.zip_options = opts
            self.zip_mode = request.get("mode") or "studio"
            self._limit()
            return
        bulk = request.get("id") == "*"
        if bulk and (not self.batch or op not in BULK):
            raise InputError("ใช้คำสั่งนี้กับทั้งชุดไม่ได้")
        targets = (self.items if bulk else [self.select(request.get("id"))])
        if op not in ("save", "configure"):
            self.package = self.zip_options = None
        failures = []
        for index, item in enumerate(targets, 1):
            tick(f"กำลังประมวลผล {index} / {len(targets)}")
            if bulk and (item.excluded or item.survey is None):
                continue
            before = item.survey.workflow.revisions if item.survey else None
            try:
                self._apply(item, request, bulk)
            except Exception as exc:
                error = message(exc)
                if item.survey:
                    if op in ("report", "legacy", "save"):
                        item.export_error = error
                    else:
                        item.error = error
                failures.append(error)
            if op == "configure" and item.survey and before != item.survey.workflow.revisions:
                self.package = self.zip_options = None
            self._limit()
        if failures:
            raise InputError(f"ตรวจสอบอีกครั้ง {len(failures)} ไฟล์ · {failures[0]}" if bulk else failures[0])
