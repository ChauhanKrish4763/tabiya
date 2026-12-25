"""SQLite access: one connection per thread, WAL mode, explicit write transactions."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager

from . import config

_local = threading.local()

MIGRATIONS = ["""
CREATE TABLE users(
  id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT,
  is_guest INTEGER NOT NULL DEFAULT 0, is_admin INTEGER NOT NULL DEFAULT 0,
  prefs TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL);
CREATE TABLE sessions(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  created_at REAL NOT NULL, last_seen REAL NOT NULL, expires_at REAL NOT NULL, user_agent TEXT);
CREATE INDEX sessions_user ON sessions(user_id);
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE ratings(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, kind TEXT NOT NULL,
  rating REAL NOT NULL, rd REAL NOT NULL, vol REAL NOT NULL, games INTEGER NOT NULL, updated_at REAL NOT NULL,
  PRIMARY KEY(user_id, kind)) WITHOUT ROWID;
CREATE TABLE rating_history(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  kind TEXT NOT NULL, rating REAL NOT NULL, ts REAL NOT NULL, ref TEXT);
CREATE INDEX rating_history_user ON rating_history(user_id, kind, ts);

CREATE TABLE games(
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'finished',
  variant TEXT NOT NULL DEFAULT 'standard', initial_fen TEXT NOT NULL,
  moves TEXT NOT NULL DEFAULT '', clocks TEXT, ply_count INTEGER NOT NULL DEFAULT 0,
  white TEXT NOT NULL, black TEXT NOT NULL, white_elo INTEGER, black_elo INTEGER,
  result TEXT NOT NULL DEFAULT '*', termination TEXT,
  tc_initial INTEGER, tc_increment INTEGER, tc_category TEXT NOT NULL DEFAULT 'unlimited',
  assistance INTEGER NOT NULL DEFAULT 1, rated INTEGER NOT NULL DEFAULT 0, engine_elo INTEGER,
  event TEXT, site TEXT, played_at REAL NOT NULL, eco TEXT, opening TEXT,
  tree TEXT, extra TEXT NOT NULL DEFAULT '{}', share_token TEXT UNIQUE,
  created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE INDEX games_status ON games(status, kind);
CREATE TABLE game_players(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  game_id TEXT NOT NULL REFERENCES games ON DELETE CASCADE,
  color TEXT NOT NULL, source_key TEXT, played_at REAL NOT NULL,
  PRIMARY KEY(user_id, game_id)) WITHOUT ROWID;
CREATE INDEX game_players_time ON game_players(user_id, played_at DESC);
CREATE INDEX game_players_game ON game_players(game_id);
CREATE UNIQUE INDEX game_players_source ON game_players(user_id, source_key) WHERE source_key IS NOT NULL;

CREATE TABLE game_positions(
  key INTEGER NOT NULL, game_id TEXT NOT NULL REFERENCES games ON DELETE CASCADE, ply INTEGER NOT NULL, uci TEXT NOT NULL,
  PRIMARY KEY(key, game_id, ply)) WITHOUT ROWID;
CREATE INDEX game_positions_game ON game_positions(game_id);

CREATE TABLE reviews(
  game_id TEXT PRIMARY KEY REFERENCES games ON DELETE CASCADE, status TEXT NOT NULL,
  progress REAL NOT NULL DEFAULT 0, level TEXT NOT NULL, requested_by INTEGER, error TEXT,
  summary TEXT, created_at REAL NOT NULL, finished_at REAL);
CREATE INDEX reviews_status ON reviews(status, created_at);
CREATE TABLE review_moves(
  game_id TEXT NOT NULL REFERENCES games ON DELETE CASCADE, ply INTEGER NOT NULL,
  color TEXT NOT NULL, san TEXT NOT NULL, uci TEXT NOT NULL, cls TEXT NOT NULL, phase TEXT NOT NULL,
  win_before REAL NOT NULL, win_after REAL NOT NULL, win_loss REAL NOT NULL,
  accuracy REAL NOT NULL, cpl REAL NOT NULL, clock REAL, spent REAL,
  motifs TEXT NOT NULL DEFAULT '[]', detail TEXT NOT NULL,
  PRIMARY KEY(game_id, ply)) WITHOUT ROWID;
CREATE INDEX review_moves_cls ON review_moves(cls);
CREATE TABLE eval_cache(
  key TEXT PRIMARY KEY, depth INTEGER NOT NULL, multipv INTEGER NOT NULL,
  lines TEXT NOT NULL, engine TEXT NOT NULL, created_at REAL NOT NULL) WITHOUT ROWID;

CREATE TABLE studies(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  kind TEXT NOT NULL, title TEXT NOT NULL, folder TEXT NOT NULL DEFAULT '', color TEXT,
  game_id TEXT REFERENCES games ON DELETE SET NULL, tree TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  share_token TEXT UNIQUE, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE INDEX studies_user ON studies(user_id, kind, folder);

CREATE TABLE cards(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  kind TEXT NOT NULL, ref TEXT NOT NULL, fen TEXT NOT NULL, data TEXT NOT NULL,
  motif TEXT, phase TEXT, game_id TEXT REFERENCES games ON DELETE SET NULL,
  interval REAL NOT NULL DEFAULT 0, ease REAL NOT NULL DEFAULT 2.3, due REAL NOT NULL,
  reps INTEGER NOT NULL DEFAULT 0, lapses INTEGER NOT NULL DEFAULT 0, streak INTEGER NOT NULL DEFAULT 0,
  suspended INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, UNIQUE(user_id, kind, ref));
CREATE INDEX cards_due ON cards(user_id, kind, suspended, due);
CREATE TABLE attempts(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  kind TEXT NOT NULL, ref TEXT NOT NULL, themes TEXT NOT NULL DEFAULT '', correct INTEGER NOT NULL,
  ms INTEGER, rating INTEGER, mode TEXT, ts REAL NOT NULL);
CREATE INDEX attempts_user ON attempts(user_id, kind, ts);
CREATE INDEX attempts_ref ON attempts(user_id, kind, ref);
CREATE TABLE runs(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  mode TEXT NOT NULL, score INTEGER NOT NULL, ts REAL NOT NULL);
CREATE INDEX runs_user ON runs(user_id, mode, score DESC);
""", """
-- Games against Stockfish no longer have a clock.
UPDATE games SET tc_initial=NULL, tc_increment=NULL, clocks=NULL, tc_category='unlimited' WHERE kind='engine' AND status='active'
""", """
CREATE TABLE learners(
  user_id INTEGER PRIMARY KEY REFERENCES users ON DELETE CASCADE, goal INTEGER NOT NULL DEFAULT 40,
  open_rank INTEGER NOT NULL DEFAULT 2, placed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE lesson_progress(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, lesson TEXT NOT NULL, stars INTEGER NOT NULL,
  times INTEGER NOT NULL, first_at REAL NOT NULL, last_at REAL NOT NULL, PRIMARY KEY(user_id, lesson)) WITHOUT ROWID;
CREATE TABLE xp(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  amount INTEGER NOT NULL, source TEXT NOT NULL, ref TEXT NOT NULL DEFAULT '', day TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX xp_user ON xp(user_id, day, source);
CREATE TABLE goals(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, title TEXT NOT NULL,
  metric TEXT NOT NULL, target INTEGER NOT NULL, deadline TEXT, created_at REAL NOT NULL, done_at REAL);
CREATE INDEX goals_user ON goals(user_id);
CREATE TABLE badges(
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, badge TEXT NOT NULL, ts REAL NOT NULL,
  PRIMARY KEY(user_id, badge)) WITHOUT ROWID
"""]


def connect(path=None, readonly=False) -> sqlite3.Connection:
    path = path or config.APP_DB
    if readonly:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, isolation_level=None, check_same_thread=False)
    else:
        con = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=8000")
    con.execute("PRAGMA cache_size=-4000")
    con.row_factory = sqlite3.Row
    return con


def db() -> sqlite3.Connection:
    con = getattr(_local, "con", None)
    if con is None:
        con = _local.con = connect()
    return con


def ref_db(path) -> sqlite3.Connection | None:
    """Read-only connection to a reference database, or None if it has not been built."""
    cache = _local.__dict__.setdefault("refs", {})
    if path not in cache:
        if not path.exists():
            return None
        cache[path] = connect(path, readonly=True)
    return cache[path]


@contextmanager
def tx():
    con = db()
    if con.in_transaction:  # nested use joins the outer transaction
        yield con
        return
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def one(sql, *args):
    return db().execute(sql, args).fetchone()


def rows(sql, *args):
    return db().execute(sql, args).fetchall()


def dicts(sql, *args):
    return [dict(r) for r in rows(sql, *args)]


def migrate():
    config.DATA.mkdir(parents=True, exist_ok=True)
    con = db()
    version = con.execute("PRAGMA user_version").fetchone()[0]
    for i, script in enumerate(MIGRATIONS[version:], start=version + 1):
        con.executescript(f"BEGIN;{script};PRAGMA user_version={i};COMMIT;")
    config.APP_DB.chmod(0o600)


def get_setting(key, default=None):
    r = one("SELECT value FROM settings WHERE key=?", key)
    return json.loads(r["value"]) if r else default


def set_setting(key, value):
    db().execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (key, json.dumps(value)))


def now() -> float:
    return time.time()
