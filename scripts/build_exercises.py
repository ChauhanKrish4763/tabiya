"""Generate positional exercises from master games, each answer checked by Stockfish.

Usage: build_exercises.py [positions]   Safe to stop and re-run: results are added incrementally.
"""
from __future__ import annotations

import asyncio
import json
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import chess
import chess.engine

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app import config, positional, tactics  # noqa: E402
from app.chessutil import win_pct  # noqa: E402
from app.engine import cpu_temp, snapshot  # noqa: E402

TARGET = 90
WHY = {"outpost": "piece", "open-file": "piece", "activity": "piece", "development": "piece"}


async def main(limit):
    src = sqlite3.connect(config.OPENINGS_DB)
    out = sqlite3.connect(config.PUZZLES_DB, timeout=30)
    have = Counter(dict(out.execute("SELECT kind,COUNT(*) FROM exercises GROUP BY kind")))
    rng = random.Random()
    games = src.execute("SELECT id,white,black,year,moves,plies FROM library WHERE plies>50 AND famous IS NULL ORDER BY random() LIMIT ?", (limit,)).fetchall()
    _, eng = await chess.engine.popen_uci(config.STOCKFISH)
    await eng.configure({"Threads": 2, "Hash": 64})
    for n, (gid, white, black, year, moves, plies) in enumerate(games):
        while (cpu_temp() or 0) > 73:
            await asyncio.sleep(5)
        b, stop = chess.Board(), rng.randrange(22, min(plies - 4, 80))
        ucis = moves.split()
        for u in ucis[:stop]:
            b.push(chess.Move.from_uci(u))
        if b.is_check() or b.legal_moves.count() < 8:
            continue
        us, ref, origin = b.turn, f"{gid}-{stop}", f"{white} - {black}, {year}"

        def save(kind, data):
            if have[kind] < TARGET:
                have[kind] += 1
                out.execute("INSERT OR REPLACE INTO exercises VALUES(?,?,?,?)", (f"{kind}-{ref}", kind, b.fen(), json.dumps({"origin": origin, "last": ucis[stop - 1], **data})))
                out.commit()

        weak = {s for k in ("isolated", "backward") for s in positional.pawn_structure(b, not us)[k]}
        if len(weak) == 1 and have["weakness"] < TARGET:
            notes = [w["text"] for w in positional.weaknesses(b, not us) if w["tag"] in ("isolated", "backward")]
            save("weakness", {"squares": [chess.square_name(s) for s in weak], "notes": notes})
        if all(have[k] >= TARGET for k in ("plan", "piece", "exchange", "evaluate", "defence")):
            if have["weakness"] >= TARGET:
                break
            continue
        res = snapshot(await eng.analyse(b, chess.engine.Limit(depth=15, time=8), multipv=4))
        L = res["lines"]
        wins = [win_pct(l, us) for l in L]
        best = chess.Move.from_uci(L[0]["pv"][0])
        accept = [l["pv"][0] for l, w in zip(L, wins) if wins[0] - w < 2.5]
        quiet = not b.is_capture(best) and not b.gives_check(best) and not best.promotion
        data = {"accept": accept, "lines": L}
        if quiet and 25 < wins[0] < 82 and len(accept) <= 2 and len(L) > 2 and wins[0] - wins[2] >= 4 and tactics.line_material(b, L[0]["pv"], us)["net"] < 1:
            g = positional.gains(b, best, us)
            if g:
                save("piece" if g[0]["tag"] in WHY and b.piece_type_at(best.from_square) != chess.PAWN else "plan", {**data, "why": [x["text"] for x in g]})
        if len(L) > 1 and 42 <= wins[0] <= 62 and wins[1] <= wins[0] - 15 and not (b.is_capture(best) and best.to_square == b.peek().to_square):
            t = tactics.threat(b)
            if t:
                save("defence", {**data, "threat": t["text"]})
        trades = [m for m in b.generate_legal_captures() if tactics.captured_piece(b, m) != chess.PAWN and tactics.see(b, m) == 0
                  and m.to_square != b.peek().to_square]
        if trades and have["exchange"] < TARGET:
            m = trades[0]
            r = snapshot(await eng.analyse(b, chess.engine.Limit(depth=15, time=5), root_moves=[m], multipv=1))
            w = win_pct(r["lines"][0], us)
            if m == best and wins[0] - wins[1] >= 4 or wins[0] - w >= 5:
                save("exchange", {"move": m.uci(), "san": b.san(m), "answer": "trade" if m == best else "keep", "trade_line": r["lines"][0], "lines": L[:2]})
        cp = L[0]["cp"]
        if cp is not None and tactics.material(b, True) == 0 and not tactics.winning_captures(b) and (abs(cp) <= 20 or 110 <= abs(cp) <= 400):
            ans = "equal" if abs(cp) <= 20 else "white" if cp > 0 else "black"
            if out.execute("SELECT COUNT(*) FROM exercises WHERE kind='evaluate' AND json_extract(data,'$.answer')=?", (ans,)).fetchone()[0] < TARGET / 3:
                notes = [f"White {g}" for g in positional.plans(b, True)[:0]]
                save("evaluate", {"answer": ans, "cp": cp, "lines": L[:1], "notes": notes + [w["text"] for c in (True, False) for w in positional.weaknesses(b, c)][:4]})
        if n % 50 == 0:
            print(n, dict(have), flush=True)
    await eng.quit()
    print("done", dict(have))


asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 3000))
