"""Dashboard statistics and personal weakness detection, computed from stored games and reviews."""
from __future__ import annotations

import chess
from fastapi import APIRouter, Depends

from . import ratings
from .auth import current_user
from .chessutil import START
from .db import dicts, now, one
from .training import THEMES, TAG_THEME

router = APIRouter(prefix="/api/stats")
SCORE = """CASE WHEN g.result='1/2-1/2' THEN .5 WHEN (g.result='1-0')=(p.color='w') THEN 1.0 ELSE 0.0 END"""
# Personal, finished games with a known side. Pass-and-play has no single owner, so it is left out.
BASE = "FROM game_players p JOIN games g ON g.id=p.game_id WHERE p.user_id=? AND p.color IN ('w','b') AND g.status='finished' AND g.result<>'*' AND g.played_at>=?"
MOVES = """FROM game_players p JOIN games g ON g.id=p.game_id JOIN review_moves m ON m.game_id=p.game_id AND m.color=p.color
           WHERE p.user_id=? AND g.status='finished' AND g.played_at>=?"""


def _wdl(group: str, uid, since, extra="", order="n DESC", limit=50):
    return dicts(f"""SELECT {group} k, COUNT(*) n, SUM({SCORE}=1) w, SUM({SCORE}=.5) d, SUM({SCORE}=0) l, ROUND(AVG({SCORE})*100,1) score
        {BASE} {extra} GROUP BY k ORDER BY {order} LIMIT {limit}""", uid, since)


@router.get("/overview")
def overview(days: int = 0, user=Depends(current_user)):
    uid, since = user["id"], now() - days * 86400 if days else 0
    total = dicts(f"SELECT COUNT(*) n, SUM({SCORE}=1) w, SUM({SCORE}=.5) d, SUM({SCORE}=0) l {BASE}", uid, since)[0]
    acc = dicts("""SELECT g.id, g.played_at, json_extract(r.summary,'$.players.'||p.color||'.accuracy') accuracy,
        json_extract(r.summary,'$.players.'||p.color||'.acpl') acpl,
        json_extract(r.summary,'$.players.'||p.color||'.counts.mistake') mistakes, json_extract(r.summary,'$.players.'||p.color||'.counts.blunder') blunders,
        g.ply_count FROM game_players p JOIN games g ON g.id=p.game_id JOIN reviews r ON r.game_id=g.id
        WHERE p.user_id=? AND p.color IN ('w','b') AND r.summary IS NOT NULL AND g.played_at>=? ORDER BY g.played_at DESC LIMIT 300""", uid, since)[::-1]
    mean = lambda k: round(sum(x[k] for x in acc if x[k] is not None) / max(1, sum(x[k] is not None for x in acc)), 1) if acc else None
    phases = dicts(f"SELECT m.phase k, ROUND(AVG(m.accuracy),1) accuracy, ROUND(AVG(m.cpl),1) acpl, COUNT(*) n, SUM(m.cls='blunder') blunders {MOVES} GROUP BY m.phase", uid, since)
    puzzles = dicts("SELECT COUNT(*) n, SUM(correct) ok, AVG(ms) ms FROM attempts WHERE user_id=? AND kind='puzzle' AND ts>=?", uid, since)[0]
    days_ = dicts("""SELECT date(ts,'unixepoch','localtime') day, COUNT(*) n, SUM(correct) ok FROM attempts WHERE user_id=? AND ts>=?
        GROUP BY day ORDER BY day DESC LIMIT 60""", uid, since)[::-1]
    return {
        "total": total, "accuracy": mean("accuracy"), "acpl": mean("acpl"), "reviewed": len(acc), "trend": acc,
        "by_time": _wdl("g.tc_category", uid, since), "by_color": _wdl("p.color", uid, since),
        "openings": {c: _wdl("COALESCE(CASE WHEN instr(g.opening,':')>0 THEN substr(g.opening,1,instr(g.opening,':')-1) ELSE g.opening END,'Unnamed')",
                             uid, since, f"AND p.color='{c}'", limit=12) for c in "wb"},
        "phases": phases, "classes": {r["k"]: r["n"] for r in dicts(f"SELECT m.cls k, COUNT(*) n {MOVES} GROUP BY m.cls", uid, since)},
        "ratings": ratings.all_for(uid),
        "rating_history": dicts("SELECT kind,rating,ts FROM (SELECT * FROM rating_history WHERE user_id=? AND ts>=? ORDER BY ts DESC LIMIT 1500) ORDER BY ts", uid, since),
        "puzzles": puzzles, "training_days": days_, "endgames": endgame_results(uid, since),
    }


def endgame_results(uid, since):
    """Results of games that reached an endgame, by the type of endgame first reached."""
    out: dict[str, list] = {}
    for g in dicts(f"SELECT g.id,g.initial_fen,g.variant,g.moves,{SCORE} s {BASE} AND g.ply_count>=40 ORDER BY g.played_at DESC LIMIT 400", uid, since):
        kind = _endgame_type(g)
        if kind:
            out.setdefault(kind, []).append(g["s"])
    return [{"k": k, "n": len(v), "score": round(sum(v) / len(v) * 100, 1)} for k, v in sorted(out.items(), key=lambda x: -len(x[1]))]


_types: dict[str, str | None] = {}


def _endgame_type(g):
    key = f"{g['id']}:{len(g['moves'])}"
    if key not in _types:
        if len(_types) > 20000:
            _types.clear()
        b, kind = chess.Board(g["initial_fen"], chess960=g["variant"] == "chess960"), None
        for u in g["moves"].split():
            b.push(chess.Move.from_uci(u))
        counts = lambda t: len(b.pieces(t, True)) + len(b.pieces(t, False))
        q, r, m = counts(chess.QUEEN), counts(chess.ROOK), counts(chess.KNIGHT) + counts(chess.BISHOP)
        if q * 9 + r * 5 + m * 3 <= 26:
            kind = "Pawn endings" if not q + r + m else "Queen endings" if q and not r + m else "Rook endings" if r and not q + m \
                else "Minor-piece endings" if m and not q + r else "Mixed endings"
        _types[key] = kind
    return _types[key]


@router.get("/weaknesses")
def weaknesses(user=Depends(current_user)):
    """Recurring problems. Each needs enough evidence, and carries the numbers behind it."""
    uid, out, since = user["id"], [], 0
    games = one(f"SELECT COUNT(DISTINCT g.id) n {MOVES}", uid, since)["n"]

    def add(id_, title, detail, severity, action):
        out.append({"id": id_, "title": title, "detail": detail, "severity": round(severity, 2), "action": action})

    if games >= 3:
        tags = {}
        for r in dicts(f"SELECT j.value tag, COUNT(DISTINCT g.id) games, COUNT(*) n {MOVES.replace('WHERE', ', json_each(m.motifs) j WHERE', 1)} AND m.win_loss>=8 GROUP BY j.value", uid, since):
            tags[r["tag"]] = r
        for tag, theme in TAG_THEME.items():
            allowed, missed = tags.get(f"allowed:{tag}", {"n": 0})["n"], tags.get(f"missed:{tag}", {"n": 0})["n"]
            n = allowed + missed
            if n >= 3 and n / games >= .15:
                label = "forced mates" if tag == "mate" else "chances to win material" if tag == "material" else THEMES[theme][0].lower()
                add(f"motif-{tag}", f"Missing {label}", f"In {games} reviewed games you overlooked {missed} for yourself and allowed {allowed} against you.",
                    n / games, {"type": "puzzles", "theme": theme, "label": f"Practise {THEMES[theme][0].lower()}"})
        hung = tags.get("hung-piece")
        if hung and hung["n"] >= 3 and hung["n"] / games >= .2:
            add("hanging", "Leaving pieces undefended", f"{hung['n']} times in {hung['games']} of {games} reviewed games, a move left a piece that could simply be taken.",
                hung["n"] / games * 1.2, {"type": "puzzles", "theme": "hanging", "label": "Practise hanging pieces"})
        ks = tags.get("cost:king-safety")
        if ks and ks["n"] >= 3 and ks["n"] / games >= .25:
            add("king", "Weakening your own king", f"{ks['n']} of your costly moves also loosened your king's cover or gave up castling.",
                ks["n"] / games, {"type": "puzzles", "theme": "defence", "label": "Practise defending"})
        conv = dicts(f"""SELECT COUNT(*) n, SUM(s<1) dropped FROM (SELECT g.id, {SCORE} s, MAX(m.win_after) top {MOVES} GROUP BY g.id HAVING top>=88)""", uid, since)[0]
        if conv["n"] >= 5 and conv["dropped"] / conv["n"] >= .25:
            add("conversion", "Letting winning positions slip", f"You had a clearly winning position in {conv['n']} games and failed to win {conv['dropped']} of them.",
                conv["dropped"] / conv["n"] * 1.3, {"type": "endgames", "label": "Practise converting"})
        t = dicts(f"""SELECT (m.clock < MAX(20, g.tc_initial*.1)) low, COUNT(*) n, AVG(m.cls IN ('mistake','blunder','miss')) rate {MOVES}
            AND m.clock IS NOT NULL AND g.tc_initial IS NOT NULL GROUP BY low""", uid, since)
        rate = {r["low"]: r for r in t}
        if 1 in rate and 0 in rate and rate[1]["n"] >= 30 and rate[1]["rate"] > max(.04, rate[0]["rate"] * 1.6):
            add("time", "Errors under time pressure", f"With little time left, {rate[1]['rate'] * 100:.0f}% of your moves are serious errors, against {rate[0]['rate'] * 100:.0f}% otherwise.",
                rate[1]["rate"] * 5, {"type": "rush", "label": "Try puzzle rush"})
        ph = {r["k"]: r for r in dicts(f"SELECT m.phase k, AVG(m.accuracy) a, COUNT(*) n {MOVES} AND m.cls NOT IN ('book','forced') GROUP BY m.phase", uid, since) if r["n"] >= 40}
        if len(ph) >= 2:
            worst = min(ph.values(), key=lambda r: r["a"])
            rest = [r["a"] for r in ph.values() if r is not worst]
            gap = sum(rest) / len(rest) - worst["a"]
            if gap >= 4:
                act = {"endgame": {"type": "endgames", "label": "Train endgames"}, "opening": {"type": "openings", "label": "Work on your repertoire"},
                       "middlegame": {"type": "puzzles", "theme": "middlegame", "label": "Practise middlegames"}}[worst["k"]]
                add("phase", f"The {worst['k']} is your weakest phase", f"Your moves there average {worst['a']:.0f}% accuracy, {gap:.0f} points below the other phases.", gap / 12, act)
    avg = one(f"SELECT AVG({SCORE})*100 a, COUNT(*) n {BASE}", uid, since)
    if avg["n"] >= 10:
        for c, word in (("w", "White"), ("b", "Black")):
            for o in _wdl("COALESCE(CASE WHEN instr(g.opening,':')>0 THEN substr(g.opening,1,instr(g.opening,':')-1) ELSE g.opening END,'')", uid, since, f"AND p.color='{c}'"):
                if o["k"] and o["n"] >= 5 and o["score"] <= avg["a"] - 18:
                    add(f"opening-{c}-{o['k']}", f"Poor results in the {o['k']} as {word}", f"You score {o['score']:.0f}% in {o['n']} games, against {avg['a']:.0f}% overall.",
                        (avg["a"] - o["score"]) / 45, {"type": "openings", "label": "Study this opening", "q": o["k"]})
        for e in endgame_results(uid, since):
            if e["n"] >= 5 and e["score"] <= avg["a"] - 15 and e["k"] != "Mixed endings":
                theme = {"Rook endings": "rookEnd", "Pawn endings": "pawnEnd", "Queen endings": "queenEnd"}.get(e["k"], "minorEnd")
                add(f"endgame-{theme}", f"Losing {e['k'].lower()}", f"You score {e['score']:.0f}% in {e['n']} games that reached one, against {avg['a']:.0f}% overall.",
                    (avg["a"] - e["score"]) / 40, {"type": "puzzles", "theme": theme, "label": f"Practise {e['k'].lower()}"})
    out.sort(key=lambda x: -x["severity"])
    return {"reviewed": games, "games": avg["n"], "enough": games >= 3, "items": out[:8]}


@router.get("/progress")
def progress(user=Depends(current_user)):
    """The last 30 days against the 30 before, so improvement is visible."""
    uid, t = user["id"], now()

    def window(a, b):
        m = one(f"SELECT AVG(m.cpl) acpl, AVG(m.cls='blunder')*100 bl, COUNT(DISTINCT g.id) n {MOVES} AND g.played_at<?", uid, a, b)
        # Accuracy is the mean of game accuracies, the same figure the overview shows.
        ga = one("""SELECT AVG(json_extract(r.summary,'$.players.'||p.color||'.accuracy')) a FROM game_players p JOIN games g ON g.id=p.game_id
            JOIN reviews r ON r.game_id=g.id AND r.status='done' WHERE p.user_id=? AND g.played_at>=? AND g.played_at<?""", uid, a, b)
        z = one("SELECT AVG(correct)*100 ok, COUNT(*) n FROM attempts WHERE user_id=? AND kind='puzzle' AND ts>=? AND ts<?", uid, a, b)
        x = one("SELECT AVG(correct)*100 ok, COUNT(*) n FROM attempts WHERE user_id=? AND kind='mistake' AND ts>=? AND ts<?", uid, a, b)
        r = lambda v: round(v, 1) if v is not None else None
        return {"accuracy": r(ga["a"]), "acpl": r(m["acpl"]), "blunder_rate": r(m["bl"]), "games": m["n"], "puzzle_rate": r(z["ok"]), "puzzles": z["n"],
                "mistake_rate": r(x["ok"]), "mistakes": x["n"]}
    return {"now": window(t - 30 * 86400, t + 1), "before": window(t - 60 * 86400, t - 30 * 86400)}
