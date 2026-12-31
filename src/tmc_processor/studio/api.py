"""Same-origin API and compiled Studio UI; one process per deployment."""
from __future__ import annotations

import asyncio
import mimetypes
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile

from .sessions import Session, Sessions
from .uploads import MAX_CONFIG, MAX_FILE, MAX_FILES, MAX_TOTAL, MB, InputError, filename, read_json

ROOT = Path(__file__).resolve().parents[3]
OPERATIONS = {"configure", "analyze", "confirm", "exclude", "save", "report", "legacy", "zip", "clear"}


async def _read_form(request: Request, restore: bool) -> dict:
    key = "file" if restore else "files"
    async with request.form(max_files=1 if restore else MAX_FILES, max_fields=2,
                            max_part_size=1024) as fields:
        items = fields.getlist(key)
        batch = fields.get("batch") == "true"
        if not items or not (batch or len(items) == 1):
            raise InputError("กรุณาเลือกไฟล์เดียวหรือเปิดโหมดหลายไฟล์")
        files, size = [], 0
        for item in items:
            if not isinstance(item, UploadFile):
                raise InputError("ไม่พบไฟล์ที่ต้องการนำเข้า")
            if item.size is None or item.size > MAX_FILE or item.size + size > MAX_TOTAL:
                raise InputError("จำกัด 24 MB ต่อไฟล์ รวมไม่เกิน 96 MB")
            size += item.size
            files.append((filename(item.filename or ""), await item.read()))
        if restore:
            return {"op": "restore", "id": fields.get("id"), "attachment": files[0]}
        return {"op": "import", "files": files, "batch": batch}


def create_app(*, online: bool = False, hosts: tuple[str, ...] = ("127.0.0.1", "localhost"),
               static_dir: Path = ROOT / "studio-web/dist", ttl: int | None = None,
               qr: Path = ROOT / "assets/support_qr.png", sessions: Sessions | None = None) -> FastAPI:
    mode = "online" if online else "local"
    store = sessions or Sessions(ttl or (1800 if online else 8*3600), limit=24 if online else 4)

    @asynccontextmanager
    async def lifespan(_app):
        async def reap():
            while True:
                await asyncio.sleep(min(30, store.ttl))
                store.sweep()

        reaper = asyncio.create_task(reap())
        try:
            yield
        finally:
            reaper.cancel()
            with suppress(asyncio.CancelledError):
                await reaper
            store.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.sessions = store
    allowed = {h.lower() for h in hosts}

    @app.middleware("http")
    async def boundary(req: Request, call_next):
        authority = req.headers.get("host", "").lower()
        host, _, port = authority.partition(":")
        if host not in allowed or (port and not port.isdigit()):
            return JSONResponse({"detail": "ที่อยู่ไม่ถูกต้อง"}, status_code=400)
        if online and req.url.scheme != "https":
            return JSONResponse({"detail": "ต้องเชื่อมต่อผ่าน HTTPS"}, status_code=403)
        req.state.cookie_name = "__Host-studio" if online else "tmc_studio_" + (port or "local")
        origin = req.headers.get("origin")
        if (origin and origin.lower() != f"{req.url.scheme}://{authority}") or (
            req.headers.get("sec-fetch-site") not in (None, "none", "same-origin") and req.url.path != "/"
        ):
            return JSONResponse({"detail": "กรุณาใช้หน้าเว็บของโปรแกรม"}, status_code=403)
        if req.method == "POST":
            if req.headers.get("x-studio") != "1":
                return JSONResponse({"detail": "คำขอไม่ถูกต้อง"}, status_code=403)
            limit = MAX_CONFIG if req.url.path == "/api/action" else MAX_TOTAL + MB
            size = req.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 10 or int(size) > limit:
                return JSONResponse({"detail": "คำขอมีขนาดเกินกำหนด"}, status_code=413)
        try:
            response = await call_next(req)
        except Exception:
            # Avoid logging uploaded names or contents through framework tracebacks.
            return JSONResponse({"detail": "ไม่สามารถดำเนินการได้ กรุณาตรวจสถานะงานอีกครั้ง"}, status_code=500)
        response.headers.update({
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; "
                "img-src 'self' data: blob:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        })
        return response

    def current(req: Request, create=False) -> Session:
        return store.open(req.cookies.get(req.state.cookie_name), create=create)

    def state_response(req: Request, session: Session):
        result = JSONResponse(session.state(mode, store.ttl))
        if req.cookies.get(req.state.cookie_name) != session.key:
            result.set_cookie(req.state.cookie_name, session.key, httponly=True, samesite="strict", secure=online)
        return result

    @app.exception_handler(InputError)
    async def invalid_input(_req, exc):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.get("/api/state")
    async def state(req: Request):
        return state_response(req, current(req, True))

    @app.post("/api/import")
    @app.post("/api/restore")
    @app.post("/api/action")
    async def mutate(req: Request):
        session = current(req)
        revision = req.headers.get("x-revision")
        if revision != str(session.revision):
            raise HTTPException(409, "กรุณาตรวจสถานะงานล่าสุด")
        try:
            if req.url.path == "/api/action":
                command = read_json(await asyncio.wait_for(req.body(), timeout=20))
                if not isinstance(command.get("op"), str) or command["op"] not in OPERATIONS:
                    raise InputError("ไม่รู้จักคำสั่งนี้")
            else:
                command = await asyncio.wait_for(_read_form(req, req.url.path == "/api/restore"), timeout=120)
        except asyncio.TimeoutError as err:
            raise HTTPException(408, "หมดเวลานำเข้า กรุณาลองอีกครั้ง") from err
        return state_response(req, store.submit(session, revision, command))

    def idle(req: Request):
        session = current(req)
        if session.started is not None:
            raise HTTPException(409, "กรุณารอประมวลผล")
        return session.work

    @app.get("/api/items/{item_id}/sheet")
    async def sheet(req: Request, item_id: str, name: str):
        item = idle(req).select(item_id)
        if not item.survey:
            raise HTTPException(404, "ไม่พบข้อมูล")
        try:
            return JSONResponse(item.survey.detail(name))
        except ValueError as err:
            raise HTTPException(404, "ไม่พบชีต") from err

    @app.get("/api/download/{key}")
    async def download(req: Request, key: str):
        artifact = idle(req).download(key)
        if not artifact:
            raise HTTPException(404, "ไฟล์หมดอายุหรือไม่อยู่ในรอบนี้")
        mime = mimetypes.guess_type(artifact.name)[0] or "application/octet-stream"
        disposition = "inline" if mime == "image/png" else "attachment"
        return Response(content=artifact.data, media_type=mime, headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(artifact.name, safe='')}",
        })

    @app.get("/api/qr")
    async def support():
        if not qr.is_file():
            raise HTTPException(404, "ไม่มีรูป QR")
        return FileResponse(qr, media_type="image/png")

    @app.get("/health")
    async def health():
        return {"ok": (static_dir / "index.html").is_file(), "mode": mode}

    if static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True))
    return app
