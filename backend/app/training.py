"""Puzzles, spaced repetition, personalised exercises, repertoire drills, endgames and positional exercises."""
from __future__ import annotations

import datetime as dt
import json
import random
import sqlite3
from pathlib import Path

import chess
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from . import config, ratings, tactics
from .auth import current_user
from .chessutil import make_board, numbered, win_pct
from .db import db, dicts, now, one, ref_db, tx
from .xp import award

router = APIRouter(prefix="/api/training")
ENDGAMES = json.loads((Path(__file__).parent / "content/endgames.json").read_text()) if (Path(__file__).parent / "content/endgames.json").exists() else []
THEMES = {  # our name: (label, Lichess theme tags, group)
    "mix": ("Mixed", ["mix"], "Mixed"),
    "fork": ("Forks", ["fork"], "Tactics"), "pin": ("Pins", ["pin"], "Tactics"), "skewer": ("Skewers", ["skewer"], "Tactics"),
    "discovered": ("Discovered attacks", ["discoveredAttack", "discoveredCheck"], "Tactics"), "double": ("Double check", ["doubleCheck"], "Tactics"),
    "deflection": ("Deflection", ["deflection"], "Tactics"), "decoy": ("Decoys", ["attraction"], "Tactics"),
    "clearance": ("Clearance", ["clearance"], "Tactics"), "sacrifice": ("Sacrifices", ["sacrifice"], "Tactics"),
    "hanging": ("Hanging pieces", ["hangingPiece"], "Tactics"), "trapped": ("Trapped pieces", ["trappedPiece"], "Tactics"),
    "defender": ("Removing the defender", ["capturingDefender"], "Tactics"), "intermezzo": ("In-between moves", ["intermezzo"], "Tactics"),
    "mate1": ("Mate in 1", ["mateIn1"], "Mates"), "mate2": ("Mate in 2", ["mateIn2"], "Mates"), "mate3": ("Mate in 3", ["mateIn3"], "Mates"),
    "backrank": ("Back-rank mates", ["backRankMate"], "Mates"), "smothered": ("Smothered mates", ["smotheredMate"], "Mates"),
    "defence": ("Defensive moves", ["defensiveMove"], "Middlegame"), "quiet": ("Quiet moves", ["quietMove"], "Middlegame"),
    "attack": ("Kingside attacks", ["kingsideAttack"], "Middlegame"), "exposed": ("Exposed king", ["exposedKing"], "Middlegame"),
    "middlegame": ("Middlegame mix", ["middlegame"], "Middlegame"),
    "pawnEnd": ("Pawn endgames", ["pawnEndgame"], "Endgames"), "rookEnd": ("Rook endgames", ["rookEndgame"], "Endgames"),
    "queenEnd": ("Queen endgames", ["queenEndgame"], "Endgames"), "minorEnd": ("Minor-piece endgames", ["bishopEndgame", "knightEndgame"], "Endgames"),
    "promotion": ("Promotion", ["promotion", "advancedPawn"], "Endgames"), "zugzwang": ("Zugzwang", ["zugzwang"], "Endgames"),
}
# How a weakness tag from a game review maps to a puzzle theme.
TAG_THEME = {"fork": "fork", "pin": "pin", "skewer": "skewer", "discovered": "discovered", "double-check": "double", "mate": "mate2",
             "trapped": "trapped", "removes-defender": "defender", "material": "hanging", "promotion": "promotion", "sacrifice": "sacrifice"}


# ---- spaced repetition ---------------------------------------------------------------------------

def schedule(card: sqlite3.Row, correct: bool) -> dict:
    """SM-2 style: 1 day, 3 days, then multiply by ease. A failure returns the card within minutes."""
    ease, interval, streak = card["ease"], card["interval"], card["streak"]
    if correct:
        interval = [1.0, 3.0][streak] if streak < 2 else min(365.0, max(interval, 3.0) * ease)
        ease, streak, due = min(2.8, ease + .05), streak + 1, now() + interval * 86400 - 3600
        lapses = card["lapses"]
    else:
        ease, interval, streak, lapses, due = max(1.4, ease - .2), 0.0, 0, card["lapses"] + 1, now() + 600
    return {"ease": ease, "interval": interval, "streak": streak, "lapses": lapses, "due": due, "reps": card["reps"] + 1}


def add_card(c, user_id, kind, ref, fen, data, motif=None, phase=None, game_id=None, due=None):
    c.execute("""INSERT INTO cards(user_id,kind,ref,fen,data,motif,phase,game_id,due,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(user_id,kind,ref) DO UPDATE SET data=excluded.data, motif=excluded.motif, phase=excluded.phase""",
              (user_id, kind, ref, fen, json.dumps(data), motif, phase, game_id, due if due is not None else now(), now()))


def cards_from_review(c, user_id: int, color: str, g: dict, moves: list[dict]):
    """Turn a player's own significant mistakes into exercises."""
    keep = []
    for m in moves:
        if m["color"] != color or m["cls"] not in ("mistake", "blunder", "miss"):
            continue
        lines, us = m["detail"]["lines"], m["color"] == "w"
        if not lines[0]["pv"] or m["win_before"] < 8:
            continue  # nothing instructive in a position that was already lost
        top = win_pct(lines[0], us)
        accept = [l["pv"][0] for l in lines if l["pv"] and top - win_pct(l, us) < 3]
        if m["uci"] in accept:
            continue
        tag = next((t.split(":")[1] for t in m["motifs"] if t.startswith(("missed:", "allowed:"))), None) or ("hanging" if "hung-piece" in m["motifs"] else "positional")
        ref = f"{g['id']}:{m['ply']}"
        keep.append(ref)
        add_card(c, user_id, "mistake", ref, m["detail"]["fen"], {
            "accept": accept, "line": lines[0]["pv"][:8], "played": m["uci"], "played_san": m["san"], "cls": m["cls"], "ply": m["ply"],
            "variant": g["variant"], "explain": m["detail"]["explain"], "lines": lines, "after": m["detail"]["after"],
            "white": g["white"], "black": g["black"], "played_at": g["played_at"]}, tag, m["phase"], g["id"])
    old = {r["ref"] for r in c.execute("SELECT ref FROM cards WHERE user_id=? AND kind='mistake' AND game_id=?", (user_id, g["id"]))}
    c.executemany("DELETE FROM cards WHERE user_id=? AND kind='mistake' AND ref=?", [(user_id, r) for r in old - set(keep)])


def card_out(r) -> dict:
    d = dict(r)
    d["data"] = json.loads(d["data"])
    return d


@router.get("/cards")
def cards(kind: str = "mistake", mode: str = Query("due", pattern="^(due|failed|all)$"), motif: str = "", limit: int = 20, user=Depends(current_user)):
    cond = {"due": "AND due<=? AND suspended=0", "failed": "AND lapses>0 AND streak<3 AND ?>0", "all": "AND ?>0"}[mode]
    rows = dicts(f"SELECT * FROM cards WHERE user_id=? AND kind=? {cond} AND (?='' OR motif=?) ORDER BY due LIMIT ?",
                 user["id"], kind, now(), motif, motif, min(limit, 100))
    return [card_out(r) for r in rows]


@router.get("/cards/summary")
def card_summary(user=Depends(current_user)):
    out = {}
    for r in dicts("""SELECT kind, COUNT(*) total, SUM(due<=? AND suspended=0) due, SUM(interval>=21) mastered, SUM(reps>0 AND interval<21) learning
                      FROM cards WHERE user_id=? GROUP BY kind""", now(), user["id"]):
        out[r.pop("kind")] = r
    motifs = dicts("SELECT motif, COUNT(*) n, SUM(interval>=21) mastered FROM cards WHERE user_id=? AND kind='mistake' GROUP BY motif ORDER BY n DESC", user["id"])
    return {"kinds": out, "motifs": motifs}


class Answer(BaseModel):
    correct: bool
    ms: int | None = Field(None, ge=0, le=36_000_000)
    hint: bool = False


@router.post("/cards/{card_id}/answer")
def answer_card(card_id: int, body: Answer, user=Depends(current_user)):
    with tx() as c:
        r = c.execute("SELECT * FROM cards WHERE id=? AND user_id=?", (card_id, user["id"])).fetchone()
        if not r:
            raise HTTPException(404, "Exercise not found.")
        ok = body.correct and not body.hint
        s = schedule(r, ok)
        c.execute("UPDATE cards SET ease=?,interval=?,streak=?,lapses=?,due=?,reps=? WHERE id=?",
                  (s["ease"], s["interval"], s["streak"], s["lapses"], s["due"], s["reps"], card_id))
        c.execute("INSERT INTO attempts(user_id,kind,ref,themes,correct,ms,mode,ts) VALUES(?,?,?,?,?,?,?,?)",
                  (user["id"], r["kind"], r["ref"], r["motif"] or "", ok, body.ms, "review", now()))
        if ok:
            award(user["id"], "card", str(card_id), once=True)
    return {"due": s["due"], "interval": s["interval"], "mastered": s["interval"] >= 21}


@router.delete("/cards/{card_id}")
def drop_card(card_id: int, user=Depends(current_user)):
    db().execute("UPDATE cards SET suspended=1 WHERE id=? AND user_id=?", (card_id, user["id"]))
    return {"ok": True}


# ---- puzzles -------------------------------------------------------------------------------------

def _pz():
    con = ref_db(config.PUZZLES_DB)
    if con is None:
        raise HTTPException(503, "The puzzle database has not been installed yet. Run scripts/build_puzzles.py on the server.")
    return con


def puzzle_out(r) -> dict:
    """Lichess stores the position before the opponent's move; the solver answers from move two."""
    d = dict(r)
    d["moves"] = d["moves"].split()
    d["themes"] = d["themes"].split()
    return d


def pick(con, tags: list[str], lo: int, hi: int, exclude: set[str], rng=random):
    bands = list(range(max(8, lo // 50), max(8, hi // 50) + 1))
    rng.shuffle(bands)
    tag = rng.choice(tags)
    fallback = None
    for band in bands[:8]:
        r0 = rng.randrange(1 << 30)
        for r in con.execute("SELECT pid FROM puzzle_themes WHERE theme=? AND band=? AND r>=? ORDER BY r LIMIT 12", (tag, band, r0)):
            if r["pid"] not in exclude:
                return con.execute("SELECT * FROM puzzles WHERE id=?", (r["pid"],)).fetchone()
            fallback = r["pid"]
    if fallback:
        return con.execute("SELECT * FROM puzzles WHERE id=?", (fallback,)).fetchone()
    # Sparse theme and rating combination: take the nearest rating that exists.
    r = con.execute("SELECT pid FROM puzzle_themes WHERE theme=? ORDER BY abs(band-?), r LIMIT 1", (tag, (lo + hi) // 100)).fetchone()
    return con.execute("SELECT * FROM puzzles WHERE id=?", (r["pid"],)).fetchone() if r else None


def _recent(user_id):
    return {r["ref"] for r in dicts("SELECT ref FROM attempts WHERE user_id=? AND kind='puzzle' ORDER BY ts DESC LIMIT 4000", user_id)}


@router.get("/themes")
def themes(user=Depends(current_user)):
    con = ref_db(config.PUZZLES_DB)
    counts = {r["theme"]: r["n"] for r in con.execute("SELECT theme,n FROM theme_counts")} if con else {}
    stats = {r["themes"]: r for r in dicts("""SELECT mode AS themes, COUNT(*) n, SUM(correct) ok FROM attempts
        WHERE user_id=? AND kind='puzzle' GROUP BY mode""", user["id"])}
    return [{"id": k, "label": v[0], "group": v[2], "count": sum(counts.get(t, 0) for t in v[1]),
             "tried": stats.get(k, {}).get("n", 0), "solved": stats.get(k, {}).get("ok", 0)} for k, v in THEMES.items()]


@router.get("/puzzles/next")
def next_puzzle(theme: str = "mix", level: str = Query("normal", pattern="^(easier|normal|harder)$"), user=Depends(current_user)):
    if theme not in THEMES:
        raise HTTPException(404, "Unknown theme.")
    target = ratings.get(user["id"], "puzzle")["rating"] + {"easier": -250, "normal": 0, "harder": 250}[level]
    r = pick(_pz(), THEMES[theme][1], int(target - 90), int(target + 90), _recent(user["id"]))
    if not r:
        raise HTTPException(404, "No puzzle matches that theme.")
    return puzzle_out(r)


@router.get("/puzzles/daily")
def daily(user=Depends(current_user)):
    day = dt.date.today().isoformat()
    r = pick(_pz(), ["mix"], 1450, 1650, set(), random.Random(f"daily-{day}"))
    done = one("SELECT correct FROM attempts WHERE user_id=? AND kind='puzzle' AND ref=? AND mode='daily' ORDER BY ts LIMIT 1", user["id"], r["id"])
    return {**puzzle_out(r), "date": day, "done": bool(done), "solved": bool(done and done["correct"])}


@router.get("/puzzles/run")
def run_batch(start: int = 600, n: int = 30, step: int = 40, user=Depends(current_user)):
    """A rising-difficulty series, for streak and timed modes."""
    con, seen, out = _pz(), _recent(user["id"]), []
    for i in range(min(n, 60)):
        t = max(500, min(2700, start + i * step))
        r = pick(con, ["mix"], t - 60, t + 60, seen)
        if r:
            seen.add(r["id"])
            out.append(puzzle_out(r))
    return out


class PuzzleAnswer(Answer):
    mode: str = Field("mix", max_length=20)


@router.post("/puzzles/{pid}/answer")
def answer_puzzle(pid: str, body: PuzzleAnswer, user=Depends(current_user)):
    p = _pz().execute("SELECT * FROM puzzles WHERE id=?", (pid,)).fetchone()
    if not p:
        raise HTTPException(404, "Puzzle not found.")
    ok, res = body.correct and not body.hint, None
    first = one("SELECT 1 FROM attempts WHERE user_id=? AND kind='puzzle' AND ref=?", user["id"], pid) is None
    with tx() as c:
        c.execute("INSERT INTO attempts(user_id,kind,ref,themes,correct,ms,rating,mode,ts) VALUES(?,?,?,?,?,?,?,?,?)",
                  (user["id"], "puzzle", pid, p["themes"], ok, body.ms, p["rating"], body.mode, now()))
        if first and body.mode not in ("rush", "streak"):
            res = ratings.update(user["id"], "puzzle", p["rating"], max(60, p["rd"]), 1.0 if ok else 0.0, pid)
        if ok:
            award(user["id"], "run" if body.mode in ("rush", "streak") else "puzzle", pid, once=True)
        else:
            add_card(c, user["id"], "puzzle", pid, p["fen"], {"moves": p["moves"].split(), "themes": p["themes"].split(), "rating": p["rating"]}, due=now() + 86400)
    return {"rating": res}


@router.get("/puzzles/{pid}/explain")
def explain_puzzle(pid: str, user=Depends(current_user)):
    p = _pz().execute("SELECT * FROM puzzles WHERE id=?", (pid,)).fetchone()
    if not p:
        raise HTTPException(404, "Puzzle not found.")
    return explain_solution(p["fen"], p["moves"].split(), offset=1)


def explain_solution(fen: str, moves: list[str], offset: int = 0) -> dict:
    """Describe a known-good line using only facts that can be verified on the board."""
    b = make_board(fen)
    for u in moves[:offset]:
        b.push(chess.Move.from_uci(u))
    line, us, out = moves[offset:], b.turn, []
    mat = tactics.line_material(b, tactics.finish_exchange(b, [chess.Move.from_uci(u) for u in line]), us, 40)
    text = numbered(b, line)
    for i, u in enumerate(line):
        m = chess.Move.from_uci(u)
        if b.turn == us:
            f = [x for x in tactics.motifs(b, m)]
            if f:
                out += [{"san": b.san(m), "text": f"{x['text']}.", "squares": x["squares"]} for x in f[:2]]
            elif i == 0:
                why = "It is a forcing check" if b.gives_check(m) else "It is a capture" if b.is_capture(m) else "It is a quiet move"
                out.append({"san": b.san(m), "text": f"{b.san(m)} is the key move. {why}, and the point appears in the moves that follow.", "squares": []})
        b.push(m)
    end = "The line ends in checkmate." if b.is_checkmate() else None
    swing = tactics.describe_swing(mat["won"], mat["lost"]) if mat["net"] >= 1 else None
    return {"line": text, "steps": out, "result": end or (f"Overall it wins {swing}." if swing else "The line reaches a clearly better position for the solver.")}


class Run(BaseModel):
    mode: str = Field(pattern="^(streak|rush3|rush5)$")
    score: int = Field(ge=0, le=1000)


@router.post("/runs")
def save_run(body: Run, user=Depends(current_user)):
    best = one("SELECT MAX(score) m FROM runs WHERE user_id=? AND mode=?", user["id"], body.mode)["m"]
    db().execute("INSERT INTO runs(user_id,mode,score,ts) VALUES(?,?,?,?)", (user["id"], body.mode, body.score, now()))
    return {"best": max(best or 0, body.score), "record": body.score > (best or 0)}


@router.get("/runs")
def runs(user=Depends(current_user)):
    return {r["mode"]: r for r in dicts("SELECT mode, MAX(score) best, COUNT(*) n FROM runs WHERE user_id=? GROUP BY mode", user["id"])}


# ---- positional exercises and endgames -----------------------------------------------------------

@router.get("/positional")
def positional_next(kind: str = "plan", user=Depends(current_user)):
    seen = {r["ref"] for r in dicts("SELECT ref FROM attempts WHERE user_id=? AND kind='positional'", user["id"])}
    con = _pz()
    allr = con.execute("SELECT id FROM exercises WHERE kind=?", (kind,)).fetchall()
    if not allr:
        raise HTTPException(404, "No exercises of this kind are installed.")
    pool = [r["id"] for r in allr if r["id"] not in seen] or [r["id"] for r in allr]
    r = con.execute("SELECT * FROM exercises WHERE id=?", (random.choice(pool),)).fetchone()
    return {**dict(r), "data": json.loads(r["data"]), "left": len([x for x in allr if x["id"] not in seen])}


@router.get("/positional/kinds")
def positional_kinds(user=Depends(current_user)):
    con = ref_db(config.PUZZLES_DB)
    mine = {r["mode"]: r for r in dicts("SELECT mode, COUNT(*) n, SUM(correct) ok FROM attempts WHERE user_id=? AND kind='positional' GROUP BY mode", user["id"])}
    return [{"kind": r["kind"], "count": r["n"], "tried": mine.get(r["kind"], {}).get("n", 0), "solved": mine.get(r["kind"], {}).get("ok", 0)}
            for r in con.execute("SELECT kind,COUNT(*) n FROM exercises GROUP BY kind")] if con else []


class Generic(Answer):
    ref: str = Field(max_length=80)
    mode: str = Field("", max_length=30)
    themes: str = Field("", max_length=200)


@router.post("/attempt/{kind}")
def attempt(kind: str, body: Generic, user=Depends(current_user)):
    if kind not in ("positional", "endgame", "guess", "opening"):
        raise HTTPException(404, "Unknown exercise type.")
    db().execute("INSERT INTO attempts(user_id,kind,ref,themes,correct,ms,mode,ts) VALUES(?,?,?,?,?,?,?,?)",
                 (user["id"], kind, body.ref, body.themes, body.correct and not body.hint, body.ms, body.mode, now()))
    return {"ok": True, "xp": award(user["id"], kind, body.ref, once=True) if body.correct and not body.hint else 0}


@router.get("/endgames")
def endgames(user=Depends(current_user)):
    done = {r["ref"]: r for r in dicts("SELECT ref, COUNT(*) n, SUM(correct) ok FROM attempts WHERE user_id=? AND kind='endgame' GROUP BY ref", user["id"])}
    return [{**e, "tried": done.get(e["id"], {}).get("n", 0), "solved": done.get(e["id"], {}).get("ok", 0)} for e in ENDGAMES]


# ---- repertoire drills ---------------------------------------------------------------------------

def sync_repertoire(c, user_id: int, study: dict):
    """One card per position where the repertoire says what to play. Progress survives edits."""
    us = study["color"] == "w"
    tree, keep = json.loads(study["tree"]), set()
    stack = [(tree, chess.Board(), [])]
    while stack:
        node, board, path = stack.pop()
        kids = node.get("k", [])
        if kids and board.turn == us:
            key = " ".join(board.epd().split()[:4])
            ref = f"{study['id']}:{key}"
            keep.add(ref)
            add_card(c, user_id, "repertoire", ref, board.fen(), {
                "accept": [k["u"] for k in kids], "main": kids[0]["u"], "comment": kids[0].get("c", ""), "path": path, "color": study["color"],
                "title": study["title"], "study": study["id"], "key": bool(node.get("imp"))})
        for k in kids:
            b = board.copy(stack=False)
            b.push(chess.Move.from_uci(k["u"]))
            stack.append((k, b, [*path, k["u"]]))
    old = [r["ref"] for r in c.execute("SELECT ref FROM cards WHERE user_id=? AND kind='repertoire' AND ref LIKE ?", (user_id, f"{study['id']}:%"))]
    c.executemany("DELETE FROM cards WHERE user_id=? AND kind='repertoire' AND ref=?", [(user_id, r) for r in old if r not in keep])


class EngineMove(BaseModel):
    fen: str = Field(max_length=120)
    elo: int = Field(3190, ge=400, le=3190)


@router.post("/engine-move")
async def training_move(body: EngineMove, user=Depends(current_user)):
    """Stockfish's reply in an endgame drill. Nothing is stored: drills are not games."""
    from . import engine
    from .lan import engine_access
    if engine_access(user["id"]) < 3:
        raise HTTPException(403, "Drills are off while you are playing a LAN game.")
    try:
        board = make_board(body.fen)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if board.is_game_over():
        return {"uci": None}
    try:
        return {"uci": await engine.manager.play(board, body.elo)}
    except Exception as e:
        raise HTTPException(503, "Stockfish did not answer. Try again in a moment.") from e
