"""Games against Stockfish, pass-and-play, history, imports, exports, reviews and sharing."""
from __future__ import annotations

import datetime as dt
import json
import random
import secrets

import chess
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from . import engine, pgn_io, ratings, review
from .auth import current_user
from .chessutil import START, make_board, outcome_of, replay, tc_category, zkey
from .db import db, dicts, now, one, tx
from .xp import award
from .openings import book_move, identify
from .pacing import DEFAULT_SPEED, MAX_SPEED, think_time

router = APIRouter(prefix="/api/games")
ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"


def new_id(n=8) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


class NewGame(BaseModel):
    kind: str = Field(pattern="^(engine|local)$")
    variant: str = Field("standard", pattern="^(standard|chess960)$")
    fen: str | None = Field(None, max_length=120)
    color: str = Field("random", pattern="^(white|black|random)$")
    elo: int = Field(1500, ge=400, le=3190)
    initial: int | None = Field(None, ge=10, le=36000)
    increment: int = Field(0, ge=0, le=600)
    assistance: int = Field(1, ge=1, le=3)
    white: str = Field("White", max_length=40)
    black: str = Field("Black", max_length=40)
    practice: bool = False
    speed: int = Field(DEFAULT_SPEED, ge=0, le=MAX_SPEED)      # how long the bot seems to think, in seconds; 0 = at once
    depth: int | None = Field(None, ge=1, le=20)               # None: the rating decides


class State(BaseModel):
    moves: list[str] = Field(max_length=1200)
    clocks: list[float | None] | None = Field(None, max_length=1200)
    undone: bool = False


class Finish(State):
    result: str = Field(pattern=r"^(1-0|0-1|1/2-1/2|\*)$")
    termination: str = Field(max_length=60)


class ImportBody(BaseModel):
    pgn: str = Field(max_length=12_000_000)
    names: list[str] = Field([], max_length=10)
    source: str = Field("pgn", max_length=20)


class ReviewBody(BaseModel):
    level: str = Field("standard", pattern="^(quick|standard|deep)$")


def out(g, user_id=None) -> dict:
    d = dict(g)
    d["moves"] = d["moves"].split()
    for k in ("clocks", "tree"):
        d[k] = json.loads(d[k]) if d.get(k) else None
    d["extra"] = json.loads(d.get("extra") or "{}")
    if user_id is not None:
        p = one("SELECT color FROM game_players WHERE game_id=? AND user_id=?", d["id"], user_id)
        d["my_color"] = p["color"] if p else None
        if not p:
            d.pop("share_token", None)
    return d


def owned(game_id: str, user, write=False):
    g = one("SELECT g.*, p.color my FROM games g JOIN game_players p ON p.game_id=g.id AND p.user_id=? WHERE g.id=?", user["id"], game_id)
    if not g:
        raise HTTPException(404, "Game not found.")
    if write and (g["status"] != "active" or g["kind"] not in ("engine", "local")):
        raise HTTPException(409, "This game is already over.")
    return g


def finish(game_id: str, result: str, termination: str):
    """Close a game: name the opening, index positions, and rate it when eligible. Runs once per game."""
    with tx() as c:
        if c.execute("UPDATE games SET status='finished', result=?, termination=?, updated_at=? WHERE id=? AND status='active'",
                     (result, termination, now(), game_id)).rowcount == 0:
            return None
        g = c.execute("SELECT * FROM games WHERE id=?", (game_id,)).fetchone()
        index_game(c, g["id"], g["initial_fen"], g["variant"], g["moves"].split())
        extra = json.loads(g["extra"])
        changes = {}
        if g["rated"] and not extra.get("undone") and g["ply_count"] >= 2 and result != "*":
            white_score = {"1-0": 1.0, "0-1": 0.0}.get(result, .5)
            players = c.execute("SELECT * FROM game_players WHERE game_id=?", (game_id,)).fetchall()
            old = {p["color"]: ratings.get(p["user_id"], g["tc_category"]) for p in players}
            for p in players:
                opp = {"rating": g["engine_elo"], "rd": 60} if g["kind"] == "engine" else old.get("b" if p["color"] == "w" else "w")
                if opp and p["color"] in "wb":
                    changes[p["color"]] = ratings.update(p["user_id"], g["tc_category"], opp["rating"], opp["rd"],
                                                         white_score if p["color"] == "w" else 1 - white_score, game_id)
        extra["rating"] = changes
        if g["kind"] in ("engine", "lan") and g["ply_count"] >= 16:
            for p in c.execute("SELECT * FROM game_players WHERE game_id=? AND user_id IS NOT NULL", (game_id,)).fetchall():
                award(p["user_id"], "game", game_id, once=True)
                if result == ("1-0" if p["color"] == "w" else "0-1"):
                    award(p["user_id"], "win", game_id, once=True)
        c.execute("UPDATE games SET extra=? WHERE id=?", (json.dumps(extra), game_id))
    return changes


def index_game(c, gid: str, fen: str, variant: str, moves: list[str]):
    eco, name = identify(fen, moves) if variant == "standard" else (None, None)
    c.execute("UPDATE games SET eco=COALESCE(?,eco), opening=COALESCE(?,opening) WHERE id=?", (eco, name, gid))
    if variant == "standard" and fen == START:
        b, rows = chess.Board(), []
        for i, u in enumerate(moves[:30]):
            rows.append((zkey(b), gid, i, u))
            b.push(chess.Move.from_uci(u))
        c.executemany("INSERT OR IGNORE INTO game_positions VALUES(?,?,?,?)", rows)


@router.post("")
def create(body: NewGame, user=Depends(current_user)):
    fen = body.fen or START
    if body.variant == "chess960" and not body.fen:
        fen = chess.Board.from_chess960_pos(random.randrange(960)).fen()
    try:
        board = make_board(fen, body.variant)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if board.is_game_over():
        raise HTTPException(422, "The game is already over in that position.")
    color = random.choice(["white", "black"]) if body.color == "random" else body.color
    if body.kind == "engine":
        body.initial, body.increment = None, 0    # only people race a clock
    cat = tc_category(body.initial, body.increment)
    names, elos = {"white": body.white or "White", "black": body.black or "Black"}, {"white": None, "black": None}
    if body.kind == "engine":
        bot = "black" if color == "white" else "white"
        names[bot], elos[bot] = f"Stockfish ({body.elo})", body.elo
        names[color], elos[color] = user["username"], round(ratings.get(user["id"], cat)["rating"])
    rated = body.kind == "engine" and body.assistance == 1 and not body.fen and not body.practice and body.depth is None  # a set depth changes the strength
    gid = new_id()
    with tx() as c:
        c.execute("""INSERT INTO games(id,kind,status,variant,initial_fen,white,black,white_elo,black_elo,tc_initial,tc_increment,tc_category,
            assistance,rated,engine_elo,event,played_at,extra,created_at,updated_at) VALUES(?,?,'active',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (gid, body.kind, body.variant, board.fen(), names["white"], names["black"], elos["white"], elos["black"], body.initial,
                   body.increment if body.initial else None, cat, body.assistance, rated, body.elo if body.kind == "engine" else None,
                   "Game vs Stockfish" if body.kind == "engine" else "Pass and play", now(), json.dumps({"practice": body.practice, **({"speed": body.speed, "depth": body.depth} if body.kind == "engine" else {})}), now(), now()))
        c.execute("INSERT INTO game_players(user_id,game_id,color,played_at) VALUES(?,?,?,?)",
                  (user["id"], gid, color[0] if body.kind == "engine" else "n", now()))
    return out(one("SELECT * FROM games WHERE id=?", gid), user["id"])


def _save(g, body: State) -> chess.Board:
    try:
        board = replay(g["initial_fen"], g["variant"], body.moves)
    except ValueError:
        raise HTTPException(422, "That is not a legal move.")
    extra = json.loads(g["extra"])
    if body.undone:
        if g["rated"]:
            raise HTTPException(409, "Moves cannot be taken back in a rated game.")
        extra["undone"] = True
    # Without the flag, the stored moves must be a prefix of the new ones: rated games cannot be rewritten.
    if g["rated"] and not " ".join(body.moves).startswith(g["moves"]):
        raise HTTPException(409, "This game was changed on another device. Reload to continue.")
    moves = [m.uci() for m in board.move_stack]
    db().execute("UPDATE games SET moves=?, clocks=?, ply_count=?, extra=?, updated_at=? WHERE id=? AND status='active'",
                 (" ".join(moves), json.dumps(body.clocks) if body.clocks else None, len(moves), json.dumps(extra), now(), g["id"]))
    return board


def _maybe_finish(gid: str, board: chess.Board):
    o = outcome_of(board)
    if o:
        finish(gid, *o)
    return o


@router.put("/{gid}/state")
def save_state(gid: str, body: State, user=Depends(current_user)):
    g = owned(gid, user, write=True)
    _maybe_finish(gid, _save(g, body))
    return out(one("SELECT * FROM games WHERE id=?", gid), user["id"])


@router.post("/{gid}/engine-move")
async def engine_move(gid: str, body: State, user=Depends(current_user)):
    g = owned(gid, user, write=True)
    if g["kind"] != "engine":
        raise HTTPException(409, "There is no engine in this game.")
    board = _save(g, body)
    if _maybe_finish(gid, board):
        return {"uci": None, "game": out(one("SELECT * FROM games WHERE id=?", gid), user["id"])}
    if ("w" if board.turn else "b") == g["my"]:
        raise HTTPException(409, "It is your move.")
    extra = json.loads(g["extra"])
    try:
        # The browser shows the move once `think` seconds have passed since it asked.
        recent = [r["moves"] for r in dicts("""SELECT g.moves FROM games g JOIN game_players p ON p.game_id=g.id WHERE p.user_id=? AND p.color=? AND g.kind='engine'
            AND g.initial_fen=? AND g.id<>? ORDER BY g.played_at DESC LIMIT 12""", user["id"], g["my"], g["initial_fen"], gid)]
        return {"uci": book_move(board, g["engine_elo"], recent) or await engine.manager.play(board, g["engine_elo"], extra.get("depth")),
                "think": think_time(board, extra.get("speed", DEFAULT_SPEED))}
    except Exception as e:
        raise HTTPException(503, "Stockfish did not answer. Try again in a moment.") from e


@router.post("/{gid}/finish")
def finish_game(gid: str, body: Finish, user=Depends(current_user)):
    g = owned(gid, user, write=True)
    board = _save(g, body)
    if not _maybe_finish(gid, board):
        me = g["my"]
        if g["rated"] and body.result != "*" and body.termination not in ("resignation", "time forfeit"):
            raise HTTPException(422, "A rated game can only end by the rules, by resignation or on time.")
        if g["rated"] and body.termination == "resignation" and body.result != ("0-1" if me == "w" else "1-0"):
            raise HTTPException(422, "Only you can resign this game.")
        if body.termination == "time forfeit":
            winner = body.result == "1-0"
            result = body.result if not board.has_insufficient_material(winner) else "1/2-1/2"
            finish(gid, result, "time forfeit" if result != "1/2-1/2" else "time out with insufficient material")
        elif body.termination == "aborted" and len(body.moves) < 2:
            db().execute("DELETE FROM games WHERE id=?", (gid,))
            return {"deleted": True}
        else:
            finish(gid, body.result, body.termination)
    return out(one("SELECT * FROM games WHERE id=?", gid), user["id"])


@router.get("")
def listing(page: int = 0, kind: str = "", result: str = "", tc: str = "", color: str = "", q: str = Query("", max_length=60), reviewed: str = "",
            status: str = "finished", user=Depends(current_user)):
    where, args = "p.user_id=? AND g.status=?", [user["id"], status]
    for col, v in (("g.kind", kind), ("g.tc_category", tc), ("p.color", color)):
        if v:
            where += f" AND {col}=?"
            args.append(v)
    if result == "draw":
        where += " AND g.result='1/2-1/2'"
    elif result in ("win", "loss"):
        where += " AND ((g.result='1-0' AND p.color=?) OR (g.result='0-1' AND p.color=?))"
        args += ["w", "b"] if result == "win" else ["b", "w"]
    if reviewed:
        where += " AND r.status='done'" if reviewed == "yes" else " AND (r.status IS NULL OR r.status<>'done')"
    for w in q.split()[:5]:
        where += " AND (g.white LIKE ? OR g.black LIKE ? OR g.opening LIKE ? OR g.eco LIKE ? OR g.event LIKE ?)"
        args += [f"%{w}%"] * 5
    base = f"FROM game_players p JOIN games g ON g.id=p.game_id LEFT JOIN reviews r ON r.game_id=g.id WHERE {where}"
    total = one(f"SELECT COUNT(*) n {base}", *args)["n"]
    rows = dicts(f"""SELECT g.id,g.kind,g.status,g.variant,g.white,g.black,g.white_elo,g.black_elo,g.result,g.termination,g.tc_initial,g.tc_increment,
        g.tc_category,g.ply_count,g.eco,g.opening,g.played_at,g.rated,g.assistance,p.color my_color,r.status review_status,r.progress review_progress,
        r.summary {base} ORDER BY g.played_at DESC LIMIT 25 OFFSET ?""", *args, max(0, page) * 25)
    for r in rows:
        s = json.loads(r.pop("summary") or "null")
        r["accuracy"] = {c: s["players"][c]["accuracy"] for c in "wb"} if s else None
    return {"games": rows, "total": total}


def _headers(g) -> dict:
    d = dt.datetime.fromtimestamp(g["played_at"], dt.timezone.utc)
    return {"Event": g["event"] or "Casual game", "Site": g["site"] or "Local", "Date": d.strftime("%Y.%m.%d"), "White": g["white"], "Black": g["black"],
            "Result": g["result"], "WhiteElo": g["white_elo"], "BlackElo": g["black_elo"], "ECO": g["eco"], "Opening": g["opening"],
            "TimeControl": f"{g['tc_initial']}+{g['tc_increment'] or 0}" if g["tc_initial"] else "-", "Termination": g["termination"],
            "Variant": "Chess960" if g["variant"] == "chess960" else None}


GLYPH = {"brilliant": 3, "great": 1, "inaccuracy": 6, "mistake": 2, "miss": 2, "blunder": 4}


def game_pgn(g, annotated=False) -> str:
    moves = g["moves"].split()
    tree = json.loads(g["tree"]) if g["tree"] else pgn_io.line_tree(moves, g["initial_fen"], g["variant"])
    if annotated and not g["tree"]:
        node = tree
        for r in dicts("SELECT cls,detail FROM review_moves WHERE game_id=? ORDER BY ply", g["id"]):
            if not node["k"]:
                break
            node = node["k"][0]
            if r["cls"] in GLYPH:
                e = json.loads(r["detail"])["explain"]
                node["n"] = [GLYPH[r["cls"]]]
                node["c"] = " ".join([e["headline"] + "."] + [x["text"] for x in e["intermediate"][:3]])
    return pgn_io.tree_to_pgn(tree, g["initial_fen"], _headers(g), g["variant"], json.loads(g["clocks"]) if g["clocks"] else None)


@router.get("/export.pgn")
def export_all(user=Depends(current_user)):
    rows = dicts("SELECT g.* FROM games g JOIN game_players p ON p.game_id=g.id WHERE p.user_id=? AND g.status='finished' ORDER BY g.played_at", user["id"])
    return PlainTextResponse("\n\n".join(game_pgn(g) for g in rows) + "\n", media_type="application/x-chess-pgn",
                             headers={"Content-Disposition": 'attachment; filename="games.pgn"'})


def import_pgn(user, text: str, names: list[str], source: str = "pgn", limit=5000) -> dict:
    """Store every readable game. Re-importing the same game is a no-op."""
    import hashlib
    mine = {n.strip().lower() for n in [*names, user["username"]] if n.strip()}
    res = {"added": 0, "duplicates": 0, "errors": [], "ids": []}
    batch = []

    def flush():
        with tx() as c:
            for g, key, color in batch:
                if c.execute("SELECT 1 FROM game_players WHERE user_id=? AND source_key=?", (user["id"], key)).fetchone():
                    res["duplicates"] += 1
                    continue
                gid, played = new_id(), g["played_at"] or now()
                c.execute("""INSERT INTO games(id,kind,variant,initial_fen,moves,clocks,ply_count,white,black,white_elo,black_elo,result,termination,
                    tc_initial,tc_increment,tc_category,event,site,played_at,tree,created_at,updated_at)
                    VALUES(?,'import',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (gid, g["variant"], g["initial_fen"], " ".join(g["moves"]), json.dumps(g["clocks"]) if g["clocks"] else None, len(g["moves"]),
                           g["white"][:60], g["black"][:60], g["white_elo"], g["black_elo"],
                           g["result"] if g["result"] in ("1-0", "0-1", "1/2-1/2") else "*", g["termination"],
                           g["tc_initial"], g["tc_increment"], tc_category(g["tc_initial"], g["tc_increment"]), g["event"], g["link"] or g["site"], played,
                           json.dumps(g["tree"]) if g["tree"] else None, now(), now()))
                c.execute("INSERT INTO game_players VALUES(?,?,?,?,?)", (user["id"], gid, color, key, played))
                index_game(c, gid, g["initial_fen"], g["variant"], g["moves"])
                res["added"] += 1
                res["ids"].append(gid)
        batch.clear()

    for g, err in pgn_io.read_games(text, limit):
        if err:
            if len(res["errors"]) < 20:
                res["errors"].append(err)
            continue
        color = "w" if g["white"].lower() in mine else "b" if g["black"].lower() in mine else "n"
        key = g["link"] or hashlib.sha1(f"{g['white']}|{g['black']}|{g['played_at']}|{g['initial_fen']}|{' '.join(g['moves'])}".encode()).hexdigest()
        batch.append((g, key, color))
        if len(batch) >= 50:
            flush()
    flush()
    res["ids"] = res["ids"][:50]
    return res


@router.post("/import")
def import_games(body: ImportBody, user=Depends(current_user)):
    res = import_pgn(user, body.pgn, body.names, "pgn")
    if not res["added"] and not res["duplicates"]:
        raise HTTPException(422, "No playable games were found in that PGN." + (f" First problem: {res['errors'][0]}" if res["errors"] else ""))
    return res


@router.get("/{gid}")
def get_game(gid: str, user=Depends(current_user)):
    return out(owned(gid, user), user["id"])


@router.delete("/{gid}")
def delete_game(gid: str, user=Depends(current_user)):
    owned(gid, user)
    with tx() as c:  # the other player keeps a shared LAN game
        c.execute("DELETE FROM game_players WHERE user_id=? AND game_id=?", (user["id"], gid))
        c.execute("DELETE FROM games WHERE id=? AND NOT EXISTS(SELECT 1 FROM game_players WHERE game_id=?)", (gid, gid))
    return {"ok": True}


@router.get("/{gid}/pgn")
def get_pgn(gid: str, annotated: bool = False, user=Depends(current_user)):
    return PlainTextResponse(game_pgn(owned(gid, user), annotated) + "\n", media_type="application/x-chess-pgn",
                             headers={"Content-Disposition": f'attachment; filename="game-{gid}.pgn"'})


@router.post("/{gid}/side")
def set_side(gid: str, color: str = Query(pattern="^(w|b|n)$"), user=Depends(current_user)):
    """Tell the app which side of an imported game was yours."""
    g = owned(gid, user)
    if g["kind"] != "import":
        raise HTTPException(409, "Only imported games can be reassigned.")
    db().execute("UPDATE game_players SET color=? WHERE user_id=? AND game_id=?", (color, user["id"], gid))
    return {"ok": True}


@router.post("/{gid}/review")
async def start_review(gid: str, body: ReviewBody, user=Depends(current_user)):
    g = owned(gid, user)
    if g["status"] == "active":
        raise HTTPException(409, "Finish the game before reviewing it.")
    if g["ply_count"] < 2:
        raise HTTPException(422, "This game is too short to review.")
    waiting = one("SELECT COUNT(*) n FROM reviews WHERE status='queued' AND requested_by=?", user["id"])["n"]
    if waiting >= 25:
        raise HTTPException(429, "You already have 25 reviews waiting.")
    review.reviewer.request(gid, user["id"], body.level)
    review.reviewer.wake.set()
    return {"ok": True}


def review_out(gid: str) -> dict:
    r = one("SELECT * FROM reviews WHERE game_id=?", gid)
    if not r:
        return {"status": "none"}
    d = dict(r)
    d["summary"] = json.loads(d["summary"]) if d["summary"] else None
    if d["status"] == "queued":
        d["position"] = one("SELECT COUNT(*) n FROM reviews WHERE status IN ('queued','running') AND created_at<?", d["created_at"])["n"]
    d["moves"] = [{**m, "motifs": json.loads(m["motifs"]), "detail": json.loads(m["detail"])}
                  for m in dicts("SELECT * FROM review_moves WHERE game_id=? ORDER BY ply", gid)] if d["summary"] else []
    if d["summary"]:      # worked out here, so that earlier reviews have it too
        for c in "wb":
            d["summary"]["players"][c]["rating"] = review.game_rating(d["moves"], c, d["level"])
    return d


@router.get("/{gid}/review")
def get_review(gid: str, user=Depends(current_user)):
    owned(gid, user)
    return review_out(gid)


@router.delete("/{gid}/review")
def cancel_review(gid: str, user=Depends(current_user)):
    owned(gid, user)
    if review.reviewer.current == gid:
        review.reviewer.cancelled.add(gid)
    else:
        db().execute("DELETE FROM reviews WHERE game_id=? AND status IN ('queued','failed') AND summary IS NULL", (gid,))
        db().execute("UPDATE reviews SET status='done' WHERE game_id=? AND status='queued'", (gid,))
    return {"ok": True}


@router.post("/{gid}/share")
def share(gid: str, on: bool = True, user=Depends(current_user)):
    g = owned(gid, user)
    token = (g["share_token"] or secrets.token_urlsafe(9)) if on else None
    db().execute("UPDATE games SET share_token=? WHERE id=?", (token, gid))
    return {"token": token}


shared = APIRouter(prefix="/api/shared")


@shared.get("/{token}")
def view_shared(token: str, request: Request):
    """Read-only, without an account: possession of the link is the permission."""
    g = one("SELECT * FROM games WHERE share_token=? AND status='finished'", token)
    if g:
        d = out(g)
        d.pop("share_token")
        return {"type": "game", "game": d, "review": review_out(g["id"])}
    s = one("SELECT id,title,kind,tree,color,note FROM studies WHERE share_token=?", token)
    if s:
        return {"type": "study", "study": {**dict(s), "tree": json.loads(s["tree"])}}
    raise HTTPException(404, "This link is no longer shared.")
