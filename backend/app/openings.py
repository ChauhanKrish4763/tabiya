"""Opening names, the offline explorer, and the bundled master-game library."""
from __future__ import annotations

import json
import math
import random
from functools import lru_cache

import chess
from fastapi import APIRouter, Depends, HTTPException, Query

from . import config
from .auth import current_user
from .chessutil import START, make_board, zkey
from .db import dicts, ref_db

router = APIRouter(prefix="/api/openings")
BANDS = {1: "under 1400", 2: "1400-1799", 3: "1800-2199", 4: "2200+"}


def _con():
    return ref_db(config.OPENINGS_DB)


@lru_cache(maxsize=20000)
def _name(key: int):
    con = _con()
    r = con.execute("SELECT eco,name FROM names WHERE key=?", (key,)).fetchone() if con else None
    return (r["eco"], r["name"]) if r else None


@lru_cache(maxsize=20000)
def _known(key: int) -> int:
    """How many master games reached this position."""
    con = _con()
    return con.execute("SELECT COALESCE(SUM(w+d+b),0) FROM moves WHERE key=? AND src=0", (key,)).fetchone()[0] if con else 0


def lookup(board: chess.Board):
    return _name(zkey(board))


def book_name(board: chess.Board) -> str | None:
    """Truthy when a position is theory: it has a name, or masters reached it repeatedly."""
    k = zkey(board)
    n = _name(k)
    if n:
        return n[1]
    return "known theory" if _known(k) >= 20 else None


def identify(initial_fen: str, moves: list[str]) -> tuple[str | None, str | None]:
    if initial_fen != START:
        return None, None
    b, found = chess.Board(), (None, None)
    for u in moves[:36]:
        b.push(chess.Move.from_uci(u))
        found = lookup(b) or found
    return found


BOOK_BELOW = 2000   # stronger bots find sound openings on their own


def book_move(board: chess.Board, elo: int, recent: list[str] = (), rng=random) -> str | None:
    """An opening move for a weaker bot, as masters and good club players choose it, or None to let the engine think.

    Popular moves are likelier, but less so than in real life, and a move the bot chose in `recent` games (their moves,
    space-separated) after the same start is much less likely, so that openings rarely repeat. The weaker the bot, the sooner it is on its own.
    """
    con, own = _con(), board.ply() // 2
    if not con or board.chess960 or elo >= BOOK_BELOW or own >= 4 + (elo - 400) / 1600 * 5 + rng.random():
        return None
    for srcs, share in (("0,3,4", .01 if own == 0 else .05), ("1,2", .1)):      # lines rare among strong players: what the others play
        rows = con.execute(f"SELECT uci,SUM(w+d+b) n FROM moves WHERE key=? AND src IN ({srcs}) GROUP BY uci", (zkey(board),)).fetchall()
        total = sum(r["n"] for r in rows)
        rows = [r for r in rows if r["n"] >= max(15, total * share) and _legal(board, r["uci"])]
        if rows:
            break
    else:
        return None
    line = [m.uci() for m in board.move_stack]
    before = [g[len(line)] for g in (x.split() for x in recent) if len(g) > len(line) and g[:len(line)] == line]
    weights = [math.sqrt(r["n"]) * .3 ** before.count(r["uci"]) for r in rows]
    return rng.choices([r["uci"] for r in rows], weights)[0]


def _legal(board: chess.Board, uci: str) -> bool:
    try:
        return bool(board.parse_uci(uci))
    except ValueError:
        return False


@router.get("/explore")
def explore(fen: str = START, src: str = Query("masters", pattern="^(masters|players|mine)$"), bands: str = "1,2,3,4",
            color: str = "", user=Depends(current_user)):
    try:
        board = make_board(fen)
    except ValueError as e:
        raise HTTPException(422, str(e))
    con, key = _con(), zkey(board)
    out = {"available": con is not None, "opening": None, "moves": [], "games": [], "total": 0, "src": src}
    n = lookup(board)
    out["opening"] = {"eco": n[0], "name": n[1]} if n else None
    if src == "mine":
        rows = dicts("""SELECT p.uci, SUM(g.result='1-0') w, SUM(g.result='1/2-1/2') d, SUM(g.result='0-1') b
            FROM game_positions p JOIN game_players gp ON gp.game_id=p.game_id AND gp.user_id=? JOIN games g ON g.id=p.game_id
            WHERE p.key=? AND g.result<>'*' AND (?='' OR gp.color=?) GROUP BY p.uci""", user["id"], key, color, color)
        out["games"] = dicts("""SELECT g.id,g.white,g.black,g.white_elo,g.black_elo,g.result,g.played_at FROM game_positions p
            JOIN game_players gp ON gp.game_id=p.game_id AND gp.user_id=? JOIN games g ON g.id=p.game_id
            WHERE p.key=? AND (?='' OR gp.color=?) GROUP BY g.id ORDER BY g.played_at DESC LIMIT 8""", user["id"], key, color, color)
    elif con is None:
        return out
    else:
        srcs = [0] if src == "masters" else [int(x) for x in bands.split(",") if x in "1234" and x] or [1, 2, 3, 4]
        q = ",".join("?" * len(srcs))
        rows = [dict(r) for r in con.execute(
            f"SELECT uci,SUM(w) w,SUM(d) d,SUM(b) b FROM moves WHERE key=? AND src IN ({q}) GROUP BY uci", (key, *srcs))]
        if src == "masters":
            out["games"] = [dict(r) for r in con.execute(
                """SELECT m.id,m.white,m.black,m.white_elo,m.black_elo,m.result,m.year FROM library_positions p
                   JOIN library m ON m.id=p.game_id WHERE p.key=? ORDER BY m.white_elo+m.black_elo DESC LIMIT 8""", (key,))]
    for r in rows:
        try:
            m = board.parse_uci(r["uci"])
        except ValueError:
            continue
        r["san"], r["total"] = board.san(m), r["w"] + r["d"] + r["b"]
        board.push(m)
        nm = lookup(board)
        r["name"] = f"{nm[0]} {nm[1]}" if nm else None
        board.pop()
        out["moves"].append(r)
    out["moves"].sort(key=lambda r: -r["total"])
    out["total"] = sum(r["total"] for r in out["moves"])
    return out


@router.get("/search")
def search_names(q: str = Query(min_length=2, max_length=60), user=Depends(current_user)):
    con = _con()
    if not con:
        return []
    words = [f"%{w}%" for w in q.split()][:6]
    cond = " AND ".join("(name LIKE ? OR eco LIKE ?)" for _ in words)
    args = [x for w in words for x in (w, w)]
    return [dict(r) for r in con.execute(f"SELECT eco,name,moves FROM names WHERE {cond} ORDER BY length(moves) LIMIT 40", args)]


@router.get("/meta")
def meta(user=Depends(current_user)):
    con = _con()
    return {r["k"]: json.loads(r["v"]) for r in con.execute("SELECT * FROM meta")} if con else {}


@router.get("/library")
def library(q: str = "", famous: bool = False, page: int = 0, user=Depends(current_user)):
    con = _con()
    if not con:
        return {"games": [], "total": 0}
    where, args = "1=1", []
    if famous:
        where += " AND famous IS NOT NULL"
    for w in q.split()[:5]:
        where += " AND (white LIKE ? OR black LIKE ? OR event LIKE ? OR opening LIKE ? OR eco LIKE ? OR famous LIKE ? OR year LIKE ?)"
        args += [f"%{w}%"] * 7
    total = con.execute(f"SELECT COUNT(*) FROM library WHERE {where}", args).fetchone()[0]
    rows = con.execute(f"""SELECT id,white,black,white_elo,black_elo,result,year,event,eco,opening,famous,plies FROM library
        WHERE {where} ORDER BY famous IS NULL, white_elo+black_elo DESC LIMIT 30 OFFSET ?""", (*args, max(0, page) * 30)).fetchall()
    return {"games": [dict(r) for r in rows], "total": total}


@router.get("/library/{gid}")
def library_game(gid: int, user=Depends(current_user)):
    con = _con()
    r = con.execute("SELECT * FROM library WHERE id=?", (gid,)).fetchone() if con else None
    if not r:
        raise HTTPException(404, "Game not found.")
    return {**dict(r), "initial_fen": START, "variant": "standard"}
