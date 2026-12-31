"""Bounded anonymous sessions. Only the HTTP event loop publishes job results."""
from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

from fastapi import HTTPException

from .workspace import Workspace, message, token


@dataclass
class Session:
    last: float
    key: str = field(default_factory=token)
    revision: int = 0
    work: Workspace = field(default_factory=Workspace)
    view: dict = field(default_factory=lambda: Workspace().snapshot())
    started: float | None = None
    progress: str = ""
    error: str = ""
    closed: bool = False

    def state(self, mode: str, ttl: float) -> dict:
        return {
            **self.view, "mode": mode, "revision": self.revision, "error": self.error,
            "busy": self.started is not None, "progress": self.progress,
            "expiresAt": int((time.time() + ttl) * 1000), "idleSeconds": int(ttl),
        }


class Sessions:
    def __init__(self, ttl: float, *, limit=24, workers=2, timeout=600, clock: Callable = time.monotonic):
        self.ttl, self.timeout, self.limit = ttl, timeout, limit
        self._clock = clock
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="studio")
        self._workers = workers
        self._pending = set()
        self._live: dict[str, Session] = {}

    def close(self):
        for session in self._live.values():
            session.closed = True
        self._live.clear()
        self._pool.shutdown(wait=False, cancel_futures=True)

    def sweep(self):
        now = self._clock()
        for key, session in list(self._live.items()):
            if (now - session.last >= self.ttl or
                    (session.started is not None and now - session.started >= self.timeout)):
                session.closed = True
                del self._live[key]

    def open(self, key: str | None, *, create=False) -> Session:
        self.sweep()
        now = self._clock()
        if key in self._live:
            session = self._live[key]
            session.last = now
            return session
        if not create:
            raise HTTPException(410, "รอบใช้งานสิ้นสุดแล้ว กรุณาเริ่มใหม่")
        if len(self._live) >= self.limit:
            raise HTTPException(503, "พื้นที่ทำงานเต็มชั่วคราว กรุณาลองใหม่ภายหลัง")
        session = Session(now)
        if key:
            session.error = "รอบทำงานก่อนหน้าสิ้นสุดแล้ว กรุณาเลือกไฟล์ใหม่"
        self._live[session.key] = session
        return session

    def submit(self, session: Session, revision: str, request: dict) -> Session:
        # Recheck after uploads finish: another tab may have committed in the meantime.
        self.open(session.key)
        if str(session.revision) != revision:
            raise HTTPException(409, "ข้อมูลเปลี่ยนไปแล้ว กรุณาตรวจสถานะล่าสุด")
        if request["op"] == "clear":
            session.closed = True
            del self._live[session.key]
            new = self.open(None, create=True)
            new.revision = session.revision + 1
            return new
        if session.started is not None:
            raise HTTPException(409, "มีงานกำลังประมวลผล")
        if len(self._pending) >= self._workers * 3:
            raise HTTPException(429, "คิวเต็มชั่วคราว กรุณาลองใหม่")
        session.revision += 1
        session.started = self._clock()
        session.progress, session.error = "รอประมวลผล", ""
        task = asyncio.create_task(self._run(session, request))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)
        return session

    async def _run(self, session: Session, request: dict):
        # While working, clients see the last complete immutable snapshot. No reads
        # of the mutable workspace (including downloads) are allowed until commit.
        def tick(status):
            if session.closed:
                raise InterruptedError()
            session.progress = status

        def worker():
            tick("กำลังประมวลผล")
            err = ""
            try:
                session.work.run(request, tick)
            except Exception as exc:
                err = message(exc)
            return session.work.snapshot(), err

        try:
            view, error = await asyncio.get_running_loop().run_in_executor(self._pool, worker)
        except Exception:
            # If even snapshot construction failed, invalidate everything.
            session.work = Workspace()
            view, error = session.work.snapshot(), "ไม่สามารถอ่านสถานะงานได้ กรุณาเปิดไฟล์ใหม่"
        self.sweep()
        if not session.closed:
            session.view, session.error = view, error
            session.revision += 1
            session.started, session.progress = None, ""
