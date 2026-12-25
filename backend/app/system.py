"""Server status, engine settings, and database backup."""
from __future__ import annotations

import contextlib
import datetime as dt
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from . import config, engine
from .auth import admin, current_user
from .db import db, dicts, one

router = APIRouter(prefix="/api/system")
BACKUPS = config.DATA / "backups"


def make_backup(tag="auto") -> Path:
    """Consistent online copy, verified before it counts. Old automatic backups are pruned."""
    BACKUPS.mkdir(mode=0o700, exist_ok=True)
    path = BACKUPS / f"chess-{dt.datetime.now():%Y%m%d-%H%M%S}-{tag}.db"
    src, dst = sqlite3.connect(config.APP_DB), sqlite3.connect(path)
    try:
        src.backup(dst, pages=500, sleep=.005)
        dst.execute("PRAGMA journal_mode=DELETE")
        if dst.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("backup failed its integrity check")
    except BaseException:
        dst.close()
        path.unlink(missing_ok=True)
        raise
    finally:
        src.close()
        dst.close()
    path.chmod(0o600)
    for old in sorted(BACKUPS.glob("chess-*-auto.db"))[:-config.BACKUP_KEEP]:
        old.unlink()
    return path


def _throttled():
    with contextlib.suppress(Exception):
        v = int(subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2).stdout.split("=")[1], 16)
        return {"now": bool(v & 0xF), "since_boot": bool(v & 0xF0000)}
    return None


@router.get("/status")
def status(user=Depends(current_user)):
    m = {l.split(":")[0]: int(l.split()[1]) // 1024 for l in Path("/proc/meminfo").read_text().splitlines()[:5]}
    q = one("SELECT SUM(status='queued') q, SUM(status='running') r FROM reviews")
    return {"engine": engine.manager.status(), "config": engine.runtime(), "limits": config.ENGINE_LIMITS, "temp": engine.cpu_temp(), "throttled": _throttled(),
            "memory": {"total": m["MemTotal"], "available": m["MemAvailable"]}, "load": os.getloadavg(), "cores": os.cpu_count(),
            "disk_free_gb": round(shutil.disk_usage(config.DATA).free / 1e9, 1), "reviews": {"queued": q["q"] or 0, "running": q["r"] or 0},
            "datasets": {"openings": config.OPENINGS_DB.exists(), "puzzles": config.PUZZLES_DB.exists()},
            "db_mb": round(config.APP_DB.stat().st_size / 1e6, 1)}


@router.put("/engine")
def set_engine(values: dict, user=Depends(admin)):
    try:
        return engine.save_runtime(values)
    except (TypeError, ValueError):
        raise HTTPException(422, "Engine settings must be numbers.")


@router.post("/background")
def background(paused: bool, user=Depends(admin)):
    engine.manager.bg_paused = paused
    return {"paused": paused}


@router.get("/backups")
def backups(user=Depends(admin)):
    return [{"name": p.name, "mb": round(p.stat().st_size / 1e6, 1), "ts": p.stat().st_mtime} for p in sorted(BACKUPS.glob("chess-*.db"), reverse=True)] if BACKUPS.exists() else []


@router.post("/backups")
def backup_now(user=Depends(admin)):
    return {"name": make_backup("manual").name}


@router.get("/backups/{name}")
def download(name: str, user=Depends(admin)):
    p = BACKUPS / Path(name).name
    if not p.is_file() or not p.name.startswith("chess-"):
        raise HTTPException(404, "Backup not found.")
    return FileResponse(p, filename=p.name)


@router.get("/users")
def users(user=Depends(admin)):
    return dicts("""SELECT u.id,u.username,u.is_guest guest,u.is_admin admin,u.created_at,(SELECT MAX(last_seen) FROM sessions s WHERE s.user_id=u.id) last_seen,
        (SELECT COUNT(*) FROM game_players p WHERE p.user_id=u.id) games FROM users u ORDER BY u.is_guest,u.username""")


@router.post("/users/{uid}/reset-password")
def reset_password(uid: int, user=Depends(admin)):
    """There is no email here, so an administrator hands out a temporary password."""
    import secrets
    from .auth import hasher
    pw = secrets.token_urlsafe(9)
    if db().execute("UPDATE users SET password_hash=? WHERE id=? AND is_guest=0", (hasher.hash(pw), uid)).rowcount == 0:
        raise HTTPException(404, "User not found.")
    db().execute("DELETE FROM sessions WHERE user_id=? AND user_id<>?", (uid, user["id"]))
    return {"password": pw}


@router.delete("/users/{uid}")
def delete_user(uid: int, user=Depends(admin)):
    if uid == user["id"]:
        raise HTTPException(409, "You cannot delete your own account here.")
    make_backup("before-user-delete")
    db().execute("DELETE FROM users WHERE id=?", (uid,))
    db().execute("DELETE FROM games WHERE id NOT IN (SELECT game_id FROM game_players)")
    return {"ok": True}
