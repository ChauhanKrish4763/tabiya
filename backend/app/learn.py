"""The learning path: lessons, checkpoints, streaks, daily quests, personal milestones, badges and opening courses."""
from __future__ import annotations

import datetime as dt
import json
import random

import chess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import config, engine, ratings
from .analysis import MoveQuery, _judge
from .auth import current_user
from .chessutil import START, win_pct
from .course import LESSONS, OPENING, OPENINGS, ORDER, RANKS
from .db import db, dicts, now, one, ref_db, tx
from .explain import explain
from .lan import engine_access
from .training import ENDGAMES, add_card, explain_solution, pick, puzzle_out, sync_repertoire
from .xp import award, today

router = APIRouter(prefix="/api/learn")
SPAR = {e["id"]: e for e in ENDGAMES}
LAST = RANKS[-1]["n"]
GOALS = (20, 40, 60, 100)


# ---- numbers -------------------------------------------------------------------------------------

def learner(uid: int) -> dict:
    r = one("SELECT * FROM learners WHERE user_id=?", uid)
    return dict(r) if r else {"user_id": uid, "goal": 40, "open_rank": 2, "placed": 0}


def set_learner(uid: int, **kw):
    cur = {**learner(uid), **kw}
    db().execute("INSERT OR REPLACE INTO learners(user_id,goal,open_rank,placed) VALUES(?,?,?,?)", (uid, cur["goal"], cur["open_rank"], cur["placed"]))


def streaks(uid: int) -> tuple[int, int]:
    """Days in a row up to today (today may still be empty), and the longest run ever."""
    days = [dt.date.fromisoformat(r["day"]) for r in dicts("SELECT DISTINCT day FROM xp WHERE user_id=? ORDER BY day", uid)]
    best = run = 0
    for i, d in enumerate(days):
        run = run + 1 if i and (d - days[i - 1]).days == 1 else 1
        best = max(best, run)
    alive = days and (dt.date.today() - days[-1]).days <= 1
    return (run if alive else 0), best


def done_lessons(uid: int) -> dict[str, dict]:
    return {r["lesson"]: r for r in dicts("SELECT * FROM lesson_progress WHERE user_id=?", uid)}


def open_rank(uid: int, done: dict) -> int:
    """The highest rank the learner may enter: earned by finishing lessons, passing a checkpoint or being placed there."""
    n = max([learner(uid)["open_rank"], *[int(k.split("-")[1]) + 1 for k in done if k.startswith("checkpoint-")]])
    for r in RANKS:
        if r["n"] == n and all(l["id"] in done for l in r["lessons"]):
            n += 1
    return min(n, LAST)


def crowned(uid: int, done: dict) -> list[int]:
    return [r["n"] for r in RANKS if f"checkpoint-{r['n']}" in done or all(l["id"] in done for l in r["lessons"])]


def stats(uid: int) -> dict:
    """Everything milestones and badges are measured by."""
    done = done_lessons(uid)
    q = lambda sql, *a: one(sql, uid, *a)[0] or 0  # noqa: E731
    pz = ratings.get(uid, "puzzle")
    return {
        "xp": q("SELECT SUM(amount) FROM xp WHERE user_id=?"),
        "lessons": len([k for k in done if k in LESSONS]),
        "stars": sum(r["stars"] for k, r in done.items() if k in LESSONS),
        "perfect": len([1 for k, r in done.items() if k in LESSONS and r["stars"] == 3]),
        "streak": streaks(uid)[1],
        "rank": max([1, *crowned(uid, done)]),
        "puzzles": q("SELECT COUNT(DISTINCT ref) FROM attempts WHERE user_id=? AND kind='puzzle' AND correct=1"),
        "puzzle_rating": round(pz["rating"]) if q("SELECT COUNT(*) FROM rating_history WHERE user_id=? AND kind='puzzle'") else 0,
        "endgames": q("SELECT COUNT(DISTINCT ref) FROM attempts WHERE user_id=? AND kind='endgame' AND correct=1"),
        "lines": q("SELECT COUNT(DISTINCT ref) FROM attempts WHERE user_id=? AND kind='opening' AND correct=1 AND ref LIKE 'course:%'"),
        "wins": q("""SELECT COUNT(*) FROM games g JOIN game_players p ON p.game_id=g.id WHERE p.user_id=? AND g.status='finished' AND g.kind IN ('engine','lan')
                     AND g.result=CASE p.color WHEN 'w' THEN '1-0' ELSE '0-1' END"""),
        "games": q("SELECT COUNT(*) FROM games g JOIN game_players p ON p.game_id=g.id WHERE p.user_id=? AND g.status='finished' AND g.kind IN ('engine','lan')"),
    }


BADGES = [  # id, title, how, metric, target, icon
    ("first", "First step", "Finish a lesson", "lessons", 1, "pawn"), ("ten", "Getting serious", "Finish 10 lessons", "lessons", 10, "book"),
    ("thirty", "Bookworm", "Finish 30 lessons", "lessons", 30, "book"), ("all", "The full board", f"Finish all {len(ORDER)} lessons", "lessons", len(ORDER), "crown"),
    ("clean", "Spotless", "Earn three stars in 5 lessons", "perfect", 5, "star"), ("shine", "Constellation", "Collect 100 stars", "stars", 100, "star"),
    ("s3", "Warming up", "Practise 3 days in a row", "streak", 3, "flame"), ("s7", "A whole week", "Practise 7 days in a row", "streak", 7, "flame"),
    ("s30", "Unstoppable", "Practise 30 days in a row", "streak", 30, "flame"),
    ("p50", "Sharp eyes", "Solve 50 puzzles", "puzzles", 50, "bolt"), ("p500", "Tactician", "Solve 500 puzzles", "puzzles", 500, "bolt"),
    ("e5", "Endgame hands", "Win 5 different endgames", "endgames", 5, "flag"), ("e20", "Technician", "Win 20 different endgames", "endgames", 20, "flag"),
    ("l5", "Prepared", "Learn 5 opening lines", "lines", 5, "map"), ("l25", "Theoretician", "Learn 25 opening lines", "lines", 25, "map"),
    ("w1", "First blood", "Win a game", "wins", 1, "sword"), ("w25", "Regular winner", "Win 25 games", "wins", 25, "sword"),
    ("x1k", "One thousand", "Earn 1,000 XP", "xp", 1000, "gem"), ("x5k", "Five thousand", "Earn 5,000 XP", "xp", 5000, "gem"),
    ("r4", "Middle of the board", "Complete rank 4", "rank", 4, "rook"), ("r8", "Promoted", "Complete rank 8", "rank", 8, "queen"),
]
METRICS = {"lessons": "lessons finished", "stars": "stars collected", "xp": "XP earned", "streak": "days in a row", "rank": "rank completed", "puzzles": "puzzles solved",
           "puzzle_rating": "puzzle rating", "endgames": "endgames won", "lines": "opening lines learned", "wins": "games won", "games": "games played", "own": "done"}


def settle(uid: int, s: dict | None = None) -> dict:
    """Record badges and milestones that have just been reached, and return them once so they can be celebrated."""
    s = s or stats(uid)
    have = {r["badge"] for r in dicts("SELECT badge FROM badges WHERE user_id=?", uid)}
    fresh = [b for b in BADGES if b[0] not in have and s[b[3]] >= b[4]]
    goals = [g for g in dicts("SELECT * FROM goals WHERE user_id=? AND done_at IS NULL AND metric!='own'", uid) if s[g["metric"]] >= g["target"]]
    if fresh or goals:
        with tx() as c:
            c.executemany("INSERT OR IGNORE INTO badges VALUES(?,?,?)", [(uid, b[0], now()) for b in fresh])
            c.executemany("UPDATE goals SET done_at=? WHERE id=?", [(now(), g["id"]) for g in goals])
    return {"badges": [{"id": b[0], "title": b[1], "how": b[2], "icon": b[5]} for b in fresh], "goals": [{"id": g["id"], "title": g["title"]} for g in goals]}


# ---- daily quests --------------------------------------------------------------------------------

QUESTS = {  # id: (text, target, what counts today)
    "xp": ("Earn {n} XP", 40, "SELECT COALESCE(SUM(amount),0) FROM xp WHERE user_id=? AND day=? AND source!='quest'"),
    "lesson": ("Finish a lesson", 1, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='lesson'"),
    "perfect": ("Finish a lesson with three stars", 1, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='lesson' AND ref LIKE '%:3'"),
    "puzzles": ("Solve {n} puzzles", 8, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source IN ('puzzle','run')"),
    "cards": ("Practise {n} old mistakes", 5, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='card'"),
    "endgame": ("Win an endgame drill", 1, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='endgame'"),
    "line": ("Recall an opening line", 1, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='opening'"),
    "game": ("Play a full game", 1, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='game'"),
    "plan": ("Answer {n} strategy questions", 3, "SELECT COUNT(*) FROM xp WHERE user_id=? AND day=? AND source='positional'"),
}


def quests(uid: int) -> list[dict]:
    day = today()
    due = one("SELECT COUNT(*) FROM cards WHERE user_id=? AND suspended=0 AND due<=?", uid, now())[0]
    claimed = {r["ref"] for r in dicts("SELECT ref FROM xp WHERE user_id=? AND day=? AND source='quest'", uid, day)}
    counted = {k: one(q[2], uid, day)[0] for k, q in QUESTS.items()}
    # "Old mistakes" is only offered when there are some, and never disappears once it has been started.
    rest = [k for k in QUESTS if k not in ("xp", "lesson") and (k != "cards" or due >= 5 or counted["cards"])]
    ids = ["xp", "lesson", random.Random(f"{day}-{uid}").choice(rest)]
    return [{"id": k, "text": QUESTS[k][0].format(n=QUESTS[k][1]), "target": QUESTS[k][1], "now": min(QUESTS[k][1], counted[k]), "claimed": k in claimed} for k in ids]


@router.post("/quests/{qid}/claim")
def claim(qid: str, user=Depends(current_user)):
    q = next((q for q in quests(user["id"]) if q["id"] == qid), None)
    if not q or q["now"] < q["target"]:
        raise HTTPException(409, "This quest is not finished yet.")
    with tx():
        return {"xp": award(user["id"], "quest", qid, once=True)}


# ---- the path ------------------------------------------------------------------------------------

def card_of(l: dict, done: dict) -> dict:
    p = done.get(l["id"])
    kinds = {s["t"] for s in l["steps"]}
    return {"id": l["id"], "title": l["title"], "track": l["track"], "icon": l["icon"], "blurb": l["blurb"], "opening": l["opening"], "stars": p["stars"] if p else 0, "times": p["times"] if p else 0,
            "steps": len(l["steps"]), "has": [k for k in ("video", "drill", "spar", "line", "walk") if k in kinds]}


def brief(uid: int) -> dict:
    """The numbers shown in the header of every page."""
    s, (streak, best), me = one("SELECT COALESCE(SUM(amount),0) t, COALESCE(SUM(CASE day WHEN ? THEN amount END),0) d FROM xp WHERE user_id=?", today(), uid), streaks(uid), learner(uid)
    return {"xp": s["t"], "today": s["d"], "goal": me["goal"], "streak": streak, "best": best, "active": s["d"] > 0, "placed": bool(me["placed"])}


@router.get("/brief")
def get_brief(user=Depends(current_user)):
    return {**brief(user["id"]), "news": settle(user["id"])}


@router.get("")
def overview(user=Depends(current_user)):
    uid = user["id"]
    done = done_lessons(uid)
    top, crowns = open_rank(uid, done), crowned(uid, done)
    ranks = [{"n": r["n"], "name": r["name"], "blurb": r["blurb"], "open": r["n"] <= top, "crown": r["n"] in crowns, "tested": f"checkpoint-{r['n']}" in done,
              "lessons": [card_of(l, done) for l in r["lessons"]]} for r in RANKS]
    here = next((r for r in ranks if r["n"] == top), ranks[-1])
    nxt = next((l["id"] for l in here["lessons"] if not l["times"]), None) or next((l["id"] for r in ranks if r["open"] for l in r["lessons"] if not l["times"]), None)
    week = {r["day"]: r["n"] for r in dicts("SELECT day, SUM(amount) n FROM xp WHERE user_id=? GROUP BY day ORDER BY day DESC LIMIT 7", uid)}
    monday = dt.date.today() - dt.timedelta(days=dt.date.today().weekday())
    due = one("SELECT COUNT(*) FROM cards WHERE user_id=? AND kind IN ('lesson','puzzle') AND suspended=0 AND due<=?", uid, now())[0]
    return {**brief(uid), "ranks": ranks, "rank": top, "next": nxt, "quests": quests(uid), "due": due, "news": settle(uid),
            "week": [{"day": d.isoformat(), "xp": week.get(d.isoformat(), 0)} for d in (monday + dt.timedelta(days=i) for i in range(7))]}


class Setup(BaseModel):
    goal: int | None = None
    start: int | None = Field(None, ge=2, le=LAST)


@router.put("/setup")
def setup(body: Setup, user=Depends(current_user)):
    kw = {}
    if body.goal is not None:
        if body.goal not in GOALS:
            raise HTTPException(422, "Pick one of the daily goals.")
        kw["goal"] = body.goal
    if body.start is not None:
        kw.update(open_rank=max(body.start, learner(user["id"])["open_rank"]), placed=1)
    set_learner(user["id"], **kw)
    return brief(user["id"])


# ---- playing a lesson ----------------------------------------------------------------------------

def puzzles(tag: str, n: int, lo: int, hi: int, seen: set, uid: int | None = None) -> list[dict]:
    con, out = ref_db(config.PUZZLES_DB), []
    if con is None:
        return out
    if uid:  # drift gently towards the learner's level, within reach of what the lesson needs
        r = ratings.get(uid, "puzzle")
        if r["games"] >= 10:
            shift = max(-100, min(300, int(r["rating"]) - (lo + hi) // 2))
            lo, hi = lo + shift, hi + shift
    for i in range(n):
        t = lo + (hi - lo) * i // max(1, n - 1)
        r = pick(con, [tag], t - 60, t + 60, seen)
        if r and r["id"] not in seen:
            seen.add(r["id"])
            out.append({"t": "puzzle", "theme": tag, **puzzle_out(r)})
    return out


def play(steps: list[dict], uid: int, oid: str | None = None) -> list[dict]:
    seen = {r["ref"] for r in dicts("SELECT ref FROM attempts WHERE user_id=? AND kind='puzzle' ORDER BY ts DESC LIMIT 4000", uid)}
    out = []
    for i, s in enumerate(steps):
        if s["t"] == "drill":
            out += [{**p, "text": s["text"], "src": i} for p in puzzles(s["theme"], s["n"], s["lo"], s["hi"], seen, uid)]
        elif s["t"] == "spar":
            out.append({"t": "spar", "src": i, **{k: v for k, v in SPAR[s["ref"]].items() if k != "verified"}})
        elif s["t"] == "line" and oid:
            out.append({**s, "src": i, "ref": f"course:{oid}:{OPENING[oid]['lines'].index(s)}"})
        else:
            out.append({**s, "src": i})
    return out


def _lesson(lid: str) -> dict:
    if lid not in LESSONS:
        raise HTTPException(404, "There is no lesson with that name.")
    return LESSONS[lid]


@router.get("/lesson/{lid}")
def lesson(lid: str, user=Depends(current_user)):
    l, done = _lesson(lid), done_lessons(user["id"])
    if l["rank"] > open_rank(user["id"], done):
        raise HTTPException(403, f"Rank {l['rank']} is still locked. Finish the rank before it, or pass its checkpoint.")
    return {**{k: l[k] for k in ("id", "title", "track", "blurb", "rank", "more", "opening")}, "steps": play(l["steps"], user["id"], l["opening"]), "times": done.get(lid, {}).get("times", 0)}


@router.get("/checkpoint/{n}")
def checkpoint(n: int, user=Depends(current_user)):
    """A test that opens the next rank. Anyone may try, so nobody has to sit through what they already know."""
    r = next((r for r in RANKS if r["n"] == n), None)
    if not r:
        raise HTTPException(404, "There is no such rank.")
    asks = [dict(s, lesson=l["title"]) for l in r["lessons"] for s in l["steps"]
            if s["t"] in ("quiz", "tap") or s["t"] == "find" and len(s["line"]) <= 5 and s["prompt"] != "Again"]
    random.shuffle(asks)
    finds, others = [s for s in asks if s["t"] == "find"][:4], [s for s in asks if s["t"] != "find"][:4]
    base = 450 + 130 * (n - 2)
    seen: set = set()
    tags = list({s["theme"] for l in r["lessons"] for s in l["steps"] if s["t"] == "drill"}) or ["mix"]
    random.shuffle(tags)
    pz = [p for t in tags[:4] for p in puzzles(t, 1, base + 50, base + 250, seen)]
    steps = finds + others + pz
    random.shuffle(steps)
    return {"id": f"checkpoint-{n}", "title": f"Checkpoint: {r['name']}", "track": "basics", "blurb": r["blurb"], "rank": n, "more": [], "opening": None, "steps": steps, "times": 0, "allowed": 2}


@router.get("/practice")
def practice(user=Depends(current_user)):
    """Old mistakes from lessons and puzzles that are due again."""
    steps = []
    for r in dicts("SELECT * FROM cards WHERE user_id=? AND kind IN ('lesson','puzzle') AND suspended=0 AND due<=? ORDER BY due LIMIT 10", user["id"], now()):
        d = json.loads(r["data"])
        steps.append({**d, "card": r["id"]} if r["kind"] == "lesson" else
                     {"t": "puzzle", "id": r["ref"], "fen": r["fen"], "moves": d["moves"], "themes": d["themes"], "rating": d["rating"], "text": "", "card": r["id"]})
    return {"id": "practice", "title": "Practise your mistakes", "track": "tactics", "blurb": "", "rank": 0, "more": [], "opening": None, "steps": steps, "times": 0}


class Done(BaseModel):
    mistakes: int = Field(ge=0, le=500)
    missed: list[int] = Field([], max_length=100)
    ms: int = Field(0, ge=0)


@router.post("/lesson/{lid}/done")
def finish_lesson(lid: str, body: Done, user=Depends(current_user)):
    uid, before = user["id"], done_lessons(user["id"])
    was = {"rank": open_rank(uid, before), "crowns": crowned(uid, before), "streak": brief(uid)}
    exam = lid.startswith("checkpoint-")
    if exam:
        n = int(lid.split("-")[1]) if lid.split("-")[1].isdigit() else 0
        if not any(r["n"] == n for r in RANKS):
            raise HTTPException(404, "There is no such rank.")
        if body.mistakes > 2:
            return {"passed": False, "stars": 0, "gained": 0, **brief(uid)}
    elif _lesson(lid)["rank"] > was["rank"]:
        raise HTTPException(403, "That rank is still locked.")
    stars = 3 if body.mistakes == 0 else 2 if body.mistakes <= 2 else 1
    first = lid not in before
    with tx() as c:
        c.execute("""INSERT INTO lesson_progress(user_id,lesson,stars,times,first_at,last_at) VALUES(?,?,?,1,?,?)
                     ON CONFLICT(user_id,lesson) DO UPDATE SET stars=MAX(stars,excluded.stars), times=times+1, last_at=excluded.last_at""", (uid, lid, stars, now(), now()))
        xp = award(uid, "lesson", f"{lid}:{stars}", (30 if exam else 10 + 5 * (stars - 1)) if first else 5)
        if not exam:
            steps = LESSONS[lid]["steps"]
            for i in {i for i in body.missed if 0 <= i < len(steps)}:
                if steps[i]["t"] in ("find", "tap", "quiz"):
                    add_card(c, uid, "lesson", f"{lid}:{i}", steps[i]["fen"], {**steps[i], "lesson": LESSONS[lid]["title"]}, due=now() + 86400)
    after = done_lessons(uid)
    s = brief(uid)
    return {"passed": True, "stars": stars, "kept": max(stars, before.get(lid, {}).get("stars", 0)), "first": first, "gained": xp, **s,
            "streakUp": not was["streak"]["active"], "goalHit": was["streak"]["today"] < s["goal"] <= s["today"],
            "crowns": [n for n in crowned(uid, after) if n not in was["crowns"]], "opened": open_rank(uid, after) if open_rank(uid, after) > was["rank"] else None, "news": settle(uid)}


class Judge(BaseModel):
    fen: str = Field(max_length=120)
    uci: str = Field(max_length=6)
    best: str = Field("", max_length=6)


@router.post("/judge")
async def judge(body: Judge, user=Depends(current_user)):
    """Why a move that is not the lesson's answer does or does not work, and what the opponent would reply."""
    if engine_access(user["id"]) < 3:
        return {"good": False, "text": "", "reply": None}
    board, move, lines, after, name, cls = await _judge(MoveQuery(fen=body.fen, uci=body.uci, depth=12), engine.LIVE, 3)
    us = board.turn
    loss = win_pct(lines[0], us) - win_pct(after, us)
    ex = explain(board, move, cls, lines, after, name)
    mate_missed = lines[0]["mate"] is not None and (lines[0]["mate"] > 0) == us and after["mate"] is None
    # Do not name the right move here: the learner is about to look for it.
    best = [board.san(chess.Move.from_uci(l["pv"][0])) for l in lines[:1] if l["pv"]]
    pos = board.copy(stack=False)
    pos.push(move)
    text = ("That is stalemate. The game would end in a draw at once." if pos.is_stalemate() and loss > 4 else
            next((t["text"] for t in ex["beginner"] if not any(x in t["text"] for x in best)), "") or
            ("There is a forced checkmate here, and this lets it go." if mate_missed else
             f"{'White' if pos.turn else 'Black'} has a good answer in {pos.san(chess.Move.from_uci(after['pv'][0]))}. {'That turns the game around.' if loss >= 30 else 'You had something clearly better.' if loss >= 12 else 'There is a stronger move here.'}" if loss >= 4 and after["pv"] else ""))
    text = "That is playable, but it misses the point of this position." if text.startswith("It keeps the position under control") else text.replace("The idea: ", "Then ")
    return {"good": loss < 4 and not mate_missed, "loss": round(loss), "text": text, "reply": after["pv"][0] if after["pv"] else None}


class Line(BaseModel):
    fen: str = Field(max_length=120)
    moves: list[str] = Field(max_length=40)


@router.post("/why")
def why(body: Line, user=Depends(current_user)):
    """Explain a solved puzzle from facts on the board."""
    try:
        return explain_solution(body.fen, body.moves)
    except ValueError:
        raise HTTPException(422, "That line is not legal.")


# ---- milestones and badges -----------------------------------------------------------------------

class Goal(BaseModel):
    title: str = Field("", max_length=80)
    metric: str
    target: int = Field(1, ge=1, le=1_000_000)
    deadline: dt.date | None = None


def goals_of(uid: int, s: dict) -> list[dict]:
    out = []
    for g in dicts("SELECT * FROM goals WHERE user_id=? ORDER BY done_at IS NOT NULL, done_at DESC, created_at", uid):
        cur = g["target"] if g["done_at"] else 0 if g["metric"] == "own" else min(g["target"], s[g["metric"]])
        out.append({**g, "now": cur, "unit": METRICS[g["metric"]]})
    return out


@router.get("/progress")
def progress(user=Depends(current_user)):
    uid = user["id"]
    s, done = stats(uid), done_lessons(uid)
    news = settle(uid, s)
    got = {r["badge"]: r["ts"] for r in dicts("SELECT badge,ts FROM badges WHERE user_id=?", uid)}
    tracks = {}
    for l in LESSONS.values():
        t = tracks.setdefault(l["track"], {"track": l["track"], "total": 0, "done": 0, "stars": 0})
        t["total"] += 1
        t["done"] += l["id"] in done
        t["stars"] += done.get(l["id"], {}).get("stars", 0)
    return {**brief(uid), "stats": s, "rank": open_rank(uid, done), "tracks": list(tracks.values()), "goals": goals_of(uid, s), "news": news,
            "days": dicts("SELECT day, SUM(amount) xp FROM xp WHERE user_id=? AND day>=? GROUP BY day ORDER BY day", uid, (dt.date.today() - dt.timedelta(days=118)).isoformat()),
            "badges": [{"id": b[0], "title": b[1], "how": b[2], "icon": b[5], "target": b[4], "now": min(b[4], s[b[3]]), "at": got.get(b[0])} for b in BADGES]}


@router.post("/goals")
def add_goal(body: Goal, user=Depends(current_user)):
    if body.metric not in METRICS:
        raise HTTPException(422, "Unknown kind of milestone.")
    if body.metric == "own" and not body.title.strip():
        raise HTTPException(422, "Give your milestone a name.")
    if one("SELECT COUNT(*) FROM goals WHERE user_id=? AND done_at IS NULL", user["id"])[0] >= 20:
        raise HTTPException(409, "Twenty open milestones is plenty. Finish or remove one first.")
    if body.metric != "own" and stats(user["id"])[body.metric] >= body.target:
        raise HTTPException(409, "You are already there. Aim a little higher.")
    title = body.title.strip() or ("Complete rank {}".format(body.target) if body.metric == "rank" else f"Reach a puzzle rating of {body.target}" if body.metric == "puzzle_rating" else f"{body.target:,} {METRICS[body.metric]}")
    db().execute("INSERT INTO goals(user_id,title,metric,target,deadline,created_at) VALUES(?,?,?,?,?,?)",
                 (user["id"], title, body.metric, 1 if body.metric == "own" else body.target, body.deadline.isoformat() if body.deadline else None, now()))
    return goals_of(user["id"], stats(user["id"]))


@router.post("/goals/{gid}/done")
def tick_goal(gid: int, user=Depends(current_user)):
    if not db().execute("UPDATE goals SET done_at=? WHERE id=? AND user_id=? AND metric='own' AND done_at IS NULL", (now(), gid, user["id"])).rowcount:
        raise HTTPException(404, "Milestone not found.")
    return goals_of(user["id"], stats(user["id"]))


@router.delete("/goals/{gid}")
def drop_goal(gid: int, user=Depends(current_user)):
    db().execute("DELETE FROM goals WHERE id=? AND user_id=?", (gid, user["id"]))
    return goals_of(user["id"], stats(user["id"]))


# ---- opening courses -----------------------------------------------------------------------------

def _lines_done(uid: int) -> dict[str, int]:
    return {r["ref"]: r["n"] for r in dicts("SELECT ref, COUNT(*) n FROM attempts WHERE user_id=? AND kind='opening' AND correct=1 AND ref LIKE 'course:%' GROUP BY ref", uid)}


@router.get("/openings")
def openings(user=Depends(current_user)):
    got = _lines_done(user["id"])
    return [{**{k: o[k] for k in ("id", "name", "side", "eco", "blurb", "fen")}, "lines": len(o["lines"]),
             "learned": sum(f"course:{o['id']}:{i}" in got for i in range(len(o["lines"])))} for o in OPENINGS]


def _opening(oid: str) -> dict:
    if oid not in OPENING:
        raise HTTPException(404, "There is no course for that opening.")
    return OPENING[oid]


@router.get("/openings/{oid}")
def opening(oid: str, user=Depends(current_user)):
    o, got = _opening(oid), _lines_done(user["id"])
    rep = one("SELECT id FROM studies WHERE user_id=? AND kind='repertoire' AND note=?", user["id"], f"course:{oid}")
    return {**o, "lines": [{**l, "done": got.get(f"course:{oid}:{i}", 0)} for i, l in enumerate(o["lines"])], "study": rep["id"] if rep else None}


@router.post("/openings/{oid}/repertoire")
def to_repertoire(oid: str, user=Depends(current_user)):
    """Copy a course into the learner's own repertoire, where spaced repetition takes over."""
    o = _opening(oid)
    have = one("SELECT id FROM studies WHERE user_id=? AND kind='repertoire' AND note=?", user["id"], f"course:{oid}")
    if have:
        return {"id": have["id"], "new": False}
    root: dict = {"k": [], "fen": START}
    for l in o["lines"]:
        cur = root
        for m in l["moves"]:
            kid = next((k for k in cur["k"] if k["u"] == m["u"]), None)
            if not kid:
                kid = {"u": m["u"], "s": m["s"], "k": []}
                cur["k"].append(kid)
            if m["c"] and not kid.get("c"):
                kid["c"] = m["c"].replace("**", "")
            if m["sh"] and not kid.get("sh"):
                kid["sh"] = m["sh"]
            cur = kid
    with tx() as c:
        sid = c.execute("INSERT INTO studies(user_id,kind,title,folder,color,tree,note,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (user["id"], "repertoire", o["name"], "Courses", o["side"], json.dumps(root), f"course:{oid}", now(), now())).lastrowid
        sync_repertoire(c, user["id"], dict(c.execute("SELECT * FROM studies WHERE id=?", (sid,)).fetchone()))
    return {"id": sid, "new": True}
