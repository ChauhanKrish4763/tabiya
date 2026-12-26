"""Saved analyses, positions and repertoires. All are variation trees owned by one user."""
from __future__ import annotations

import json
import secrets

import chess
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from . import pgn_io
from .auth import current_user
from .chessutil import START, make_board, zkey
from .db import db, dicts, now, one, tx
from .training import sync_repertoire

router = APIRouter(prefix="/api/studies")


class Study(BaseModel):
    kind: str = Field(pattern="^(analysis|position|repertoire)$")
    title: str = Field(min_length=1, max_length=120)
    folder: str = Field("", max_length=60)
    color: str | None = Field(None, pattern="^(w|b)$")
    game_id: str | None = None
    note: str = Field("", max_length=5000)
    tree: dict


class PgnBody(BaseModel):
    tree: dict
    fen: str = START
    variant: str = "standard"
    headers: dict = {}


class PgnText(BaseModel):
    pgn: str = Field(max_length=2_000_000)


def _validate(tree: dict) -> str:
    """Reject anything that is not a legal tree, so later code can trust stored data."""
    text = json.dumps(tree)
    if len(text) > 3_000_000:
        raise HTTPException(413, "This study is too large. Split it into smaller ones.")
    try:
        board = make_board(tree.get("fen"), tree.get("variant", "standard"))
        stack = [(tree, board)]
        while stack:
            node, b = stack.pop()
            for k in node.get("k", []):
                nb = b.copy(stack=False)
                nb.push(nb.parse_uci(k["u"]))
                stack.append((k, nb))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(422, "This study contains an illegal move.")
    return text


def _own(sid, user):
    r = one("SELECT * FROM studies WHERE id=? AND user_id=?", sid, user["id"])
    if not r:
        raise HTTPException(404, "Study not found.")
    return r


def _out(r):
    return {**dict(r), "tree": json.loads(r["tree"])}


@router.get("")
def listing(kind: str = "", user=Depends(current_user)):
    rows = dicts("SELECT * FROM studies WHERE user_id=? AND (?='' OR kind=?) ORDER BY folder, updated_at DESC", user["id"], kind, kind)
    due = {r["s"]: r for r in dicts("""SELECT CAST(substr(ref,1,instr(ref,':')-1) AS INTEGER) s, COUNT(*) total, SUM(due<=?) due, SUM(interval>=21) mastered
        FROM cards WHERE user_id=? AND kind='repertoire' GROUP BY s""", now(), user["id"])}
    out = []
    for r in rows:
        t = json.loads(r.pop("tree"))
        r["fen"] = t.get("fen") or START
        n, stack = 0, [t]
        while stack:
            x = stack.pop()
            n += len(x.get("k", []))
            stack.extend(x.get("k", []))
        r["size"] = n
        r["cards"] = due.get(r["id"])
        out.append(r)
    return out


@router.post("")
def create(body: Study, user=Depends(current_user)):
    text = _validate(body.tree)
    if body.kind == "repertoire" and (not body.color or body.tree.get("fen") not in (None, START)):
        raise HTTPException(422, "A repertoire needs a colour and starts from the normal starting position.")
    if body.game_id and not one("SELECT 1 FROM game_players WHERE user_id=? AND game_id=?", user["id"], body.game_id):
        raise HTTPException(404, "Game not found.")
    with tx() as c:
        sid = c.execute("INSERT INTO studies(user_id,kind,title,folder,color,game_id,tree,note,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (user["id"], body.kind, body.title, body.folder.strip(), body.color, body.game_id, text, body.note, now(), now())).lastrowid
        r = c.execute("SELECT * FROM studies WHERE id=?", (sid,)).fetchone()
        if body.kind == "repertoire":
            sync_repertoire(c, user["id"], dict(r))
    return _out(r)


@router.get("/{sid}")
def get(sid: int, user=Depends(current_user)):
    return _out(_own(sid, user))


@router.put("/{sid}")
def update(sid: int, body: Study, user=Depends(current_user)):
    r = _own(sid, user)
    text = _validate(body.tree)
    with tx() as c:
        c.execute("UPDATE studies SET title=?,folder=?,note=?,tree=?,updated_at=? WHERE id=?", (body.title, body.folder.strip(), body.note, text, now(), sid))
        r = c.execute("SELECT * FROM studies WHERE id=?", (sid,)).fetchone()
        if r["kind"] == "repertoire":
            sync_repertoire(c, user["id"], dict(r))
    return _out(r)


@router.delete("/{sid}")
def delete(sid: int, user=Depends(current_user)):
    _own(sid, user)
    with tx() as c:
        c.execute("DELETE FROM studies WHERE id=?", (sid,))
        c.execute("DELETE FROM cards WHERE user_id=? AND kind='repertoire' AND ref LIKE ?", (user["id"], f"{sid}:%"))
    return {"ok": True}


@router.post("/{sid}/share")
def share(sid: int, on: bool = True, user=Depends(current_user)):
    r = _own(sid, user)
    token = (r["share_token"] or secrets.token_urlsafe(9)) if on else None
    db().execute("UPDATE studies SET share_token=? WHERE id=?", (token, sid))
    return {"token": token}


@router.post("/pgn/export")
def export(body: PgnBody, user=Depends(current_user)):
    try:
        return PlainTextResponse(pgn_io.tree_to_pgn(body.tree, body.fen, body.headers, body.variant) + "\n", media_type="application/x-chess-pgn")
    except (ValueError, KeyError):
        raise HTTPException(422, "This analysis contains an illegal move.")


@router.post("/pgn/parse")
def parse(body: PgnText, user=Depends(current_user)):
    """Open a PGN on the analysis board without storing it. Several games are merged only if they share a start."""
    games = [g for g, err in pgn_io.read_games(body.pgn, 200, positions=True) if g]
    if not games:
        raise HTTPException(422, "No playable games were found in that PGN.")
    return [{**g, "tree": g["tree"] or pgn_io.line_tree(g["moves"], g["initial_fen"], g["variant"])} for g in games]


@router.get("/{sid}/deviations")
def deviations(sid: int, user=Depends(current_user)):
    """Where the user's own games left this repertoire, and who left first."""
    r = _own(sid, user)
    if r["kind"] != "repertoire":
        raise HTTPException(409, "Only repertoires can be compared with your games.")
    book, stack = {}, [(json.loads(r["tree"]), chess.Board())]
    while stack:
        node, b = stack.pop()
        if node.get("k"):
            book.setdefault(zkey(b), (b.fen(), {}))[1].update({k["u"]: k["s"] for k in node["k"]})
        for k in node.get("k", []):
            nb = b.copy(stack=False)
            nb.push(chess.Move.from_uci(k["u"]))
            stack.append((k, nb))
    games = dicts("""SELECT g.id,g.white,g.black,g.result,g.played_at,g.moves FROM games g JOIN game_players p ON p.game_id=g.id
        WHERE p.user_id=? AND p.color=? AND g.initial_fen=? AND g.status='finished' ORDER BY g.played_at DESC LIMIT 1000""", user["id"], r["color"], START)
    mine, theirs, followed, score = {}, {}, 0, [0, 0, 0]
    us = r["color"] == "w"
    for g in games:
        b, depth = chess.Board(), 0
        for u in g["moves"].split()[:40]:
            entry = book.get(zkey(b))
            if not entry:
                break
            m = chess.Move.from_uci(u)
            if u not in entry[1]:
                if depth >= 1 or b.turn == us:
                    bucket = mine if b.turn == us else theirs
                    d = bucket.setdefault((entry[0], u), {"fen": entry[0], "played": b.san(m), "uci": u, "book": list(entry[1].values()), "book_uci": list(entry[1]), "games": []})
                    d["games"].append({k: g[k] for k in ("id", "white", "black", "result", "played_at")})
                break
            depth += 1
            b.push(m)
        if depth >= 2:
            followed += 1
            win = g["result"] == ("1-0" if us else "0-1")
            score[0 if win else 1 if g["result"] == "1/2-1/2" else 2] += g["result"] != "*"
    rank = lambda d: sorted(({**x, "count": len(x["games"]), "games": x["games"][:5]} for x in d.values()), key=lambda x: -x["count"])[:20]
    return {"games": followed, "score": score, "mine": rank(mine), "gaps": rank(theirs)}
