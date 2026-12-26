"""Game review: analyse every position on the background engine, classify moves, explain them, aggregate."""
from __future__ import annotations

import asyncio
import json
import logging
import math
import statistics

import chess

from . import engine, tactics
from .chessutil import cp_value, make_board, move_accuracy, phase_of, win_pct
from .db import db, dicts, now, one, tx
from .explain import explain
from .openings import book_name

log = logging.getLogger("chess.review")
LEVELS = {"quick": (12, .6, 2), "standard": (16, 2.0, 2), "deep": (20, 6.0, 3)}  # depth, seconds, candidate lines
CLASSES = ["brilliant", "great", "best", "excellent", "good", "book", "forced", "inaccuracy", "miss", "mistake", "blunder"]
listeners = []  # callables(game_id, user_ids, payload)


def classify(board: chess.Board, move: chess.Move, lines: list[dict], after: dict, book: bool, prev_loss: float) -> str:
    """Move category from win-probability loss, plus rules for the special categories.

    lines: candidates before the move; after: evaluation following it; prev_loss: what the opponent's
    previous move gave away (a big gift that goes unpunished is a 'miss').
    """
    us = board.turn
    if board.legal_moves.count() == 1:
        return "forced"
    wb, wa = win_pct(lines[0], us), win_pct(after, us)
    loss = max(0.0, wb - wa)
    is_best = bool(lines[0]["pv"]) and lines[0]["pv"][0] == move.uci()
    if book and loss < 8:
        return "book"
    if is_best:
        loss = 0.0
    if is_best or loss < 2:
        second = next((win_pct(l, us) for l in lines if l["pv"] and l["pv"][0] != move.uci()), None)
        if wa >= 45 and (second is None or second < 95) and tactics.is_sacrifice(board, move):
            return "brilliant"
        cap = tactics.captured_piece(board, move)
        recapture = cap and board.move_stack and board.peek().to_square == move.to_square
        obvious = after.get("mate") == 0 or recapture or (cap and tactics.see(board, move) >= 2)
        if is_best and second is not None and wb - second >= 12 and wb >= 40 and second < 90 and not obvious:
            return "great"
        return "best" if is_best else "excellent"
    if loss < 5:
        return "good"
    was_winning = wb >= 80 or (lines[0].get("mate") is not None and wb > 50)
    if was_winning and wa < 65 and wa > 25 and loss >= 10:
        return "miss"
    if prev_loss >= 15 and wb >= 65 and 40 <= wa and loss >= 10:
        return "miss"
    return "inaccuracy" if loss < 10 else "mistake" if loss < 20 else "blunder"


def game_accuracy(wins: list[float], accs: list[tuple[int, float]], color: int) -> float | None:
    """Lichess's published method: mean of a volatility-weighted mean and a harmonic mean."""
    mine = [(ply, a) for ply, a in accs if ply % 2 == color]
    if not mine:
        return None
    size = max(2, min(8, len(accs) // 10))
    weights = []
    for ply, _ in mine:
        lo = max(0, min(ply + 1 - size // 2, len(wins) - size))
        weights.append(max(.5, min(12, statistics.pstdev(wins[lo:lo + size]) if len(wins) > 1 else 1)))
    weighted = sum(w * a for w, (_, a) in zip(weights, mine)) / sum(weights)
    harmonic = len(mine) / sum(1 / max(1, a) for _, a in mine)
    return round((weighted + harmonic) / 2, 1)


# Typical loss (see `game_rating`) by rating, from 35,000 sides of evaluated Lichess games: rapid and slower up to 2500. Above, broadcasts
# of over-the-board games, whose players' ratings are about 200 to 250 lower than their Lichess ones.
PLAYED_LIKE = [(5.5, 500), (4.86, 700), (4.09, 900), (3.23, 1100), (2.85, 1300), (2.59, 1500), (2.24, 1700), (1.95, 1900), (1.6, 2100),
               (1.28, 2300), (1.05, 2500), (.63, 2700), (.35, 2950)]
# How much of that loss our own, shorter searches find in the same games. Measured on 24 sides for quick reviews, on only 4 for standard ones.
FOUND = {"quick": .8, "standard": .95, "deep": 1.0}


def game_rating(moves: list[dict], color: str, level: str = "standard") -> int | None:
    """The rating at which a typical game loses as much winning chances as this one did.

    Counts only moves made while the game was still open, because every move looks perfect in a decided position. The square root keeps one
    blunder from outweighing everything else; of the measures tried, this one follows real ratings best. Still, one game is a rough guide.
    """
    lost = [m["win_loss"] for m in moves if m["color"] == color and 10 < m["win_before"] < 90]
    if len(lost) < 8:
        return None
    x = statistics.fmean(map(math.sqrt, lost)) ** 2 / FOUND.get(level, 1.0)
    (x1, r1), (x2, r2) = next((p for p in zip(PLAYED_LIKE, PLAYED_LIKE[1:]) if x >= p[1][0]), PLAYED_LIKE[-2:])
    r = r1 + (x1 - x) / (x1 - x2) * (r2 - r1)
    return int(round(max(300, min(3000, r)) / 50) * 50)


def _mean(xs):
    xs = list(xs)
    return round(sum(xs) / len(xs), 1) if xs else None


def build(game: dict, evals: list[dict]) -> tuple[dict, list[dict]]:
    """Pure function from a game and one evaluation per position to a summary and per-move rows."""
    board = make_board(game["initial_fen"], game["variant"])
    first = 0 if board.turn else 1
    moves = [chess.Move.from_uci(u) for u in game["moves"].split()]
    clocks = json.loads(game["clocks"]) if game.get("clocks") else []
    out, wins, prev_loss, in_book = [], [win_pct(evals[0]["lines"][0])], 0.0, game["variant"] == "standard"
    for i, move in enumerate(moves):
        us, ply = board.turn, i + first
        pos = board.copy(stack=False)
        pos.push(move)
        name = book_name(pos) if in_book else None
        in_book = in_book and (name is not None or i < 2)
        lines, after = evals[i]["lines"], evals[i + 1]["lines"][0]
        for l in lines:
            l.setdefault("depth", evals[i]["depth"])
        cls = classify(board, move, lines, after, name is not None, prev_loss)
        wb, wa = win_pct(lines[0], us), win_pct(after, us)
        best = bool(lines[0]["pv"]) and lines[0]["pv"][0] == move.uci()
        loss = 0.0 if best else max(0.0, wb - wa)
        cpl = 0 if best else max(0, cp_value(lines[0], us) - cp_value(after, us))
        exp = explain(board, move, cls, lines, after, name)
        clock = clocks[i] if i < len(clocks) else None
        spent = None
        if clock is not None:
            before = clocks[i - 2] if i >= 2 else game["tc_initial"]
            if before is not None:
                spent = max(0, before + (game["tc_increment"] or 0) - clock)
        out.append({
            "ply": i + 1, "color": "w" if us else "b", "san": board.san(move), "uci": move.uci(), "cls": cls,
            "phase": phase_of(board, i, name is not None), "win_before": round(wb, 2), "win_after": round(wa, 2),
            "win_loss": round(loss, 2), "accuracy": round(move_accuracy(wb, wb - loss), 1), "cpl": cpl, "clock": clock, "spent": spent,
            "motifs": exp["tags"], "detail": {"lines": lines, "after": after, "explain": exp, "fen": board.fen()},
        })
        wins.append(win_pct(after))
        prev_loss = loss
        board.push(move)

    accs = [(m["ply"] - 1 + first, m["accuracy"]) for m in out]
    summary = {"players": {}, "graph": [round(w, 1) for w in wins]}
    for color, c in (("w", 0), ("b", 1)):
        mine = [m for m in out if m["color"] == color]
        summary["players"][color] = {
            "accuracy": game_accuracy(wins, accs, c) if not first else _mean(m["accuracy"] for m in mine),
            "acpl": _mean(m["cpl"] for m in mine),
            "counts": {k: sum(m["cls"] == k for m in mine) for k in CLASSES},
            "missed": sum(any(t.startswith("missed:") for t in m["motifs"]) for m in mine),
            "phases": {p: _mean(m["accuracy"] for m in mine if m["phase"] == p) for p in ("opening", "middlegame", "endgame")},
        }
    ranked = sorted((m for m in out if m["win_loss"] >= 10), key=lambda m: -m["win_loss"])
    summary["worst"] = [m["ply"] for m in ranked[:3]]
    order = {"brilliant": 0, "great": 1}
    summary["best"] = [m["ply"] for m in sorted((m for m in out if m["cls"] in order), key=lambda m: order[m["cls"]])][:3]
    # Critical: the moment had a lot at stake, whether or not it was handled well.
    summary["critical"] = sorted({m["ply"] for m in ranked[:6]} | set(summary["best"]))
    return summary, out


class Reviewer:
    def __init__(self):
        self.wake = asyncio.Event()
        self.current: str | None = None
        self.cancelled: set[str] = set()

    def request(self, game_id: str, user_id: int, level: str):
        if level not in LEVELS:
            raise ValueError("Unknown review level.")
        db().execute("""INSERT INTO reviews(game_id,status,level,requested_by,created_at) VALUES(?,'queued',?,?,?)
            ON CONFLICT(game_id) DO UPDATE SET status='queued', progress=0, level=excluded.level, error=NULL,
            requested_by=excluded.requested_by, created_at=excluded.created_at WHERE status NOT IN ('queued','running')""",
                     (game_id, level, user_id, now()))
        self.cancelled.discard(game_id)

    async def run(self):
        db().execute("UPDATE reviews SET status='queued' WHERE status='running'")  # resume after a restart
        while True:
            # Alternate fairly: the user with the oldest request goes first, one game at a time.
            r = one("SELECT * FROM reviews WHERE status='queued' ORDER BY created_at LIMIT 1")
            if not r:
                self.wake.clear()
                try:
                    await asyncio.wait_for(self.wake.wait(), 10)
                except asyncio.TimeoutError:
                    pass
                continue
            self.current = r["game_id"]
            try:
                await self._review(dict(r))
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.exception("review of %s failed", r["game_id"])
                db().execute("UPDATE reviews SET status='failed', error=? WHERE game_id=?", (str(e)[:300] or type(e).__name__, r["game_id"]))
                self._notify(r["game_id"], {"status": "failed", "error": "The review stopped because of an engine error. You can start it again."})
            self.current = None

    @staticmethod
    def _notify(game_id, payload):
        users = [x["user_id"] for x in dicts("SELECT user_id FROM game_players WHERE game_id=?", game_id)]
        for f in listeners:
            f(game_id, users, payload)

    async def _review(self, r: dict):
        g = one("SELECT * FROM games WHERE id=?", r["game_id"])
        if not g:
            return
        g = dict(g)
        depth, seconds, multipv = LEVELS[r["level"]]
        db().execute("UPDATE reviews SET status='running' WHERE game_id=?", (g["id"],))
        board = make_board(g["initial_fen"], g["variant"])
        boards = [board.copy()]
        for u in g["moves"].split():
            board.push(chess.Move.from_uci(u))
            boards.append(board.copy(stack=1))
        evals = [None] * len(boards)
        # Backwards: the hash table then already knows the later positions of each line.
        for done, i in enumerate(reversed(range(len(boards))), 1):
            if g["id"] in self.cancelled:
                self.cancelled.discard(g["id"])
                db().execute("DELETE FROM reviews WHERE game_id=? AND summary IS NULL", (g["id"],))
                db().execute("UPDATE reviews SET status='done' WHERE game_id=?", (g["id"],))
                self._notify(g["id"], {"status": "cancelled"})
                return
            evals[i] = await engine.manager.analyse_bg(boards[i], depth, seconds, multipv)
            p = round(done / len(boards), 3)
            if done % 5 == 0:
                db().execute("UPDATE reviews SET progress=? WHERE game_id=?", (p, g["id"]))
            self._notify(g["id"], {"status": "running", "progress": p, "waiting": engine.manager.bg_blocked()})
        summary, moves = await asyncio.to_thread(build, g, evals)
        self.save(g, summary, moves)
        self._notify(g["id"], {"status": "done", "progress": 1})

    @staticmethod
    def save(g: dict, summary: dict, moves: list[dict]):
        from .training import cards_from_review
        with tx() as c:
            c.execute("DELETE FROM review_moves WHERE game_id=?", (g["id"],))
            c.executemany(
                """INSERT INTO review_moves(game_id,ply,color,san,uci,cls,phase,win_before,win_after,win_loss,accuracy,cpl,clock,spent,motifs,detail)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [(g["id"], m["ply"], m["color"], m["san"], m["uci"], m["cls"], m["phase"], m["win_before"], m["win_after"], m["win_loss"],
                  m["accuracy"], m["cpl"], m["clock"], m["spent"], json.dumps(m["motifs"]), json.dumps(m["detail"])) for m in moves])
            c.execute("UPDATE reviews SET status='done', progress=1, summary=?, finished_at=?, error=NULL WHERE game_id=?",
                      (json.dumps(summary), now(), g["id"]))
            for p in dicts("SELECT * FROM game_players WHERE game_id=?", g["id"]):
                cards_from_review(c, p["user_id"], p["color"], g, moves)


reviewer: Reviewer = None  # created in main.lifespan
