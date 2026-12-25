"""Application entry point: `python -m app.main`."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from urllib.parse import urlparse

import anyio.to_thread
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import analysis, auth, config, engine, games, importer, learn, openings, review, stats, studies, system, training, ws
from .db import db, get_setting, migrate, now, set_setting
from .lan import lobby

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("chess.engine").setLevel(logging.INFO)
log = logging.getLogger("chess")


async def janitor():
    while True:
        try:
            lobby.sweep()
            if now() - (get_setting("last_backup") or 0) > 86400:
                p = await asyncio.to_thread(system.make_backup)
                set_setting("last_backup", now())
                await asyncio.to_thread(auth.purge_guests)
                db().execute("DELETE FROM eval_cache WHERE created_at<?", (now() - 180 * 86400,))
                log.info("daily backup written: %s", p.name)
        except Exception:
            log.exception("housekeeping failed")
        await asyncio.sleep(60)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    # Few worker threads: each holds a database connection, and there are only four cores.
    anyio.to_thread.current_default_thread_limiter().total_tokens = 10
    engine.manager = engine.Manager()
    review.reviewer = review.Reviewer()
    await engine.manager.start()
    lobby.restore()
    tasks = [asyncio.create_task(review.reviewer.run()), asyncio.create_task(janitor())]
    yield
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await engine.manager.stop()


app = FastAPI(title="Chess", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1200, compresslevel=5)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):  # CSRF: browsers always send Origin on cross-site writes
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request refused."}, 403)
        if int(request.headers.get("content-length") or 0) > 16_000_000:
            return JSONResponse({"detail": "That file is too large (limit 12 MB)."}, 413)
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "SAMEORIGIN"
    res.headers["Referrer-Policy"] = "same-origin"
    res.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                                              "connect-src 'self' ws: wss:; font-src 'self' data:; frame-src https://www.youtube-nocookie.com; frame-ancestors 'self'")
    if request.url.path.startswith("/api"):
        res.headers["Cache-Control"] = "no-store"
    return res


@app.exception_handler(Exception)
async def unexpected(request: Request, exc: Exception):
    log.error("%s %s failed", request.method, request.url.path, exc_info=exc)
    return JSONResponse({"detail": "Something went wrong on the server. The error has been logged."}, 500)


for m in (auth, games, studies, analysis, openings, training, learn, stats, importer, system, ws):
    app.include_router(m.router)
app.include_router(games.shared)


@app.get("/api/health")
def health():
    db().execute("SELECT 1")
    return {"ok": True, "engine": engine.manager.version}


@app.get("/{path:path}")
def spa(path: str):
    """Static files, with the app shell for client-side routes."""
    if path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    base = config.STATIC.resolve()
    f = (base / path).resolve()
    if path and f.is_relative_to(base) and f.is_file():
        cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "public, max-age=86400" if path.startswith(("pieces/", "boards/", "sounds/")) else "no-cache"
        return FileResponse(f, headers={"Cache-Control": cache})
    if "." in path.rsplit("/", 1)[-1] or not (base / "index.html").exists():
        raise HTTPException(404, "Not found.")
    return FileResponse(base / "index.html", headers={"Cache-Control": "no-cache"})


def run():
    import uvicorn
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning", ws_ping_interval=15, ws_ping_timeout=20,
                timeout_graceful_shutdown=5)


if __name__ == "__main__":
    run()
