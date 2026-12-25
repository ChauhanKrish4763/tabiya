"""Ask Stockfish about every move the lessons teach. Run after editing backend/app/course.

    backend/.venv/bin/python scripts/check_course.py [seconds per position] [lesson id ...]
"""
import concurrent.futures as cf
import pathlib
import sys

import chess
import chess.engine

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
from app import config, course  # noqa: E402

T = float(sys.argv[1]) if len(sys.argv) > 1 else .3
ONLY = set(sys.argv[2:])


def jobs():
    seen = set()
    where = [(i, l["steps"]) for i, l in course.LESSONS.items()] + [(f"opening {o['id']}", o["lines"] + o["quizzes"]) for o in course.OPENINGS]
    for lid, steps in where:
        if ONLY and lid.split()[-1] not in ONLY:
            continue
        for st in steps:
            if st["t"] == "find":
                b = chess.Board(st["fen"])
                for i, u in enumerate(st["line"]):
                    if i % 2 == 0:
                        yield lid, "find", st["prompt"], b.fen(), u, st["accept"] if i == 0 else [], st.get("loose", False), list(st["wrong"]) if i == 0 else []
                    b.push_uci(u)
            elif st["t"] in ("line", "walk"):
                b = chess.Board(st["fen"])
                for m in st["moves"]:
                    mine = st["t"] == "walk" or b.turn == (st["side"] == "w")
                    if mine and (b.fen(), m["u"]) not in seen:
                        seen.add((b.fen(), m["u"]))
                        yield lid, st["t"], st["title"], b.fen(), m["u"], [], True, []
                    b.push_uci(m["u"])


def win(score):
    return score.wdl(model="lichess").expectation()


def look(chunk):
    out = []
    with chess.engine.SimpleEngine.popen_uci(str(config.STOCKFISH)) as e:
        e.configure({"Threads": 1, "Hash": 64})
        for lid, kind, title, fen, u, also, loose, wrong in chunk:
            b = chess.Board(fen)
            info = e.analyse(b, chess.engine.Limit(time=T), multipv=4)
            by = {i["pv"][0].uci(): i["score"].pov(b.turn) for i in info}
            best = win(info[0]["score"].pov(b.turn))
            for m in [u, *also]:
                if m not in by:
                    by[m] = e.analyse(b, chess.engine.Limit(time=T), root_moves=[chess.Move.from_uci(m)])["score"].pov(b.turn)
                drop = best - win(by[m])
                if drop > (.03 if kind == "find" else .08):
                    out.append(f"WEAK  {lid} | {title} | {b.san(chess.Move.from_uci(m))} loses {drop:.0%}; best {b.san(info[0]['pv'][0])} {info[0]['score'].pov(b.turn)} vs {by[m]} | {fen}")
            if kind == "find" and not loose:
                for i in info:
                    m, s = i["pv"][0], i["score"].pov(b.turn)
                    if m.uci() not in [u, *also] and win(by[u]) - win(s) < .04 and not (by[u].is_mate() and not s.is_mate()):
                        out.append(f"ALSO  {lid} | {title} | {b.san(m)} {s} is as good as {b.san(chess.Move.from_uci(u))} {by[u]} | {fen}")
            for m in wrong:
                s = by.get(m) or e.analyse(b, chess.engine.Limit(time=T), root_moves=[chess.Move.from_uci(m)])["score"].pov(b.turn)
                if best - win(s) < .05:
                    out.append(f"HARSH {lid} | {title} | {b.san(chess.Move.from_uci(m))} {s} is called wrong, best {best:.2f} | {fen}")
    return out


if __name__ == "__main__":
    todo = list(jobs())
    with cf.ThreadPoolExecutor(3) as pool:
        for part in pool.map(look, [todo[i::3] for i in range(3)]):
            print(*part, sep="\n")
    print(len(todo), "moves checked")
