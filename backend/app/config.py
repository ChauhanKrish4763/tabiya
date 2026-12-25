"""Static configuration. Everything here can be overridden in config.toml (kept outside the code).

Values an admin may change at runtime (engine threads, hash...) live in the `settings` table,
with these as defaults; see `runtime()`.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_cfg_path = Path(os.environ.get("CHESS_CONFIG", ROOT / "config.toml"))
_cfg = tomllib.loads(_cfg_path.read_text()) if _cfg_path.exists() else {}


def _get(section: str, key: str, default):
    return _cfg.get(section, {}).get(key, default)


DATA = Path(os.environ.get("CHESS_DATA", _get("server", "data_dir", str(ROOT / "data"))))
HOST = _get("server", "host", "0.0.0.0")
PORT = int(os.environ.get("CHESS_PORT", _get("server", "port", 8800)))
SESSION_DAYS = int(_get("auth", "session_days", 60))
GUESTS = bool(_get("auth", "allow_guests", True))
REGISTRATION = bool(_get("auth", "allow_registration", True))
STOCKFISH = _get("engine", "path", str(ROOT / "runtime/stockfish/stockfish/stockfish-linux-arm64-universal"))
STATIC = ROOT / "frontend/dist"
BACKUP_KEEP = int(_get("backup", "keep", 14))

APP_DB = DATA / "app.db"          # user data: the only file that must be backed up
OPENINGS_DB = DATA / "openings.db"  # reference data, rebuildable
PUZZLES_DB = DATA / "puzzles.db"    # reference data, rebuildable

ENGINE_DEFAULTS = {
    "interactive_slots": int(_get("engine", "interactive_slots", 1)),
    "interactive_threads": int(_get("engine", "interactive_threads", 2)),
    "interactive_hash": int(_get("engine", "interactive_hash", 128)),
    "background_threads": int(_get("engine", "background_threads", 2)),
    "background_hash": int(_get("engine", "background_hash", 64)),
    "live_max_depth": int(_get("engine", "live_max_depth", 32)),
    "live_max_seconds": int(_get("engine", "live_max_seconds", 60)),
    "pause_temp": int(_get("engine", "pause_temp", 76)),
    "resume_temp": int(_get("engine", "resume_temp", 70)),
    "min_free_mb": int(_get("engine", "min_free_mb", 450)),
}
ENGINE_LIMITS = {  # hard bounds, so a bad setting cannot take down a 4 GB Pi
    "interactive_slots": (1, 2), "interactive_threads": (1, 4), "interactive_hash": (16, 512),
    "background_threads": (1, 3), "background_hash": (16, 256), "live_max_depth": (10, 60),
    "live_max_seconds": (5, 600), "pause_temp": (60, 82), "resume_temp": (50, 80), "min_free_mb": (200, 1500),
}
