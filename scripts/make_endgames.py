"""Write backend/app/content/endgames.json, verifying every goal against the public Lichess tablebase (developer tool)."""
import json
import time
from pathlib import Path

import chess
import httpx

L = [  # id, group, title, fen, goal for the side to move, lesson
 ("kq", "Basic checkmates", "Queen and king", "8/8/8/4k3/8/8/8/3QK3 w - - 0 1", "win", "Use the queen to shrink the king's box, a knight's move away. Bring your own king up, then mate at the edge. Watch for stalemate."),
 ("kr", "Basic checkmates", "Rook and king", "8/8/8/4k3/8/8/8/4K2R w - - 0 1", "win", "Cut the king off with the rook. When the kings face each other, a rook check drives the enemy king back one rank."),
 ("krr", "Basic checkmates", "Two rooks: the ladder", "8/8/8/4k3/8/8/8/R3K2R w - - 0 1", "win", "The rooks take turns giving check on neighbouring ranks and walk the king to the edge."),
 ("kbb", "Basic checkmates", "Two bishops", "8/8/8/4k3/8/8/8/2B1KB2 w - - 0 1", "win", "Side by side the bishops build a wall. Your king must help to push the enemy king into a corner."),
 ("kbn", "Basic checkmates", "Bishop and knight", "8/8/8/4k3/8/8/8/4KBN1 w - - 0 1", "win", "The hardest basic mate: it only works in a corner of the bishop's colour. Drive the king to an edge first, then along it."),
 ("opp1", "King and pawn", "Opposition: winning", "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1", "win", "With the king on the sixth rank ahead of its pawn, you win whoever is to move."),
 ("opp2", "King and pawn", "Opposition: holding the draw", "8/8/4k3/8/4P3/4K3/8/8 b - - 0 1", "draw", "Keep the kings facing each other with one square between them, and with the other side to move."),
 ("key", "King and pawn", "Key squares", "3k4/8/3K4/8/3P4/8/8/8 w - - 0 1", "win", "The pawn promotes if your king reaches one of the three squares two ranks ahead of it."),
 ("keyw", "King and pawn", "Reach the key squares", "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1", None, "The king goes first and the pawn stays home. Saving pawn moves lets you gain the opposition later."),
 ("rookpawn", "King and pawn", "The rook pawn", "k7/8/1K6/P7/8/8/8/8 b - - 0 1", "draw", "With a rook's pawn the defender only has to reach the corner."),
 ("square", "King and pawn", "The square of the pawn", "8/8/8/7k/P7/8/8/K7 w - - 0 1", None, "Draw a square from the pawn to its promotion rank. If the enemy king cannot step inside it, the pawn queens alone."),
 ("outside", "King and pawn", "The outside passed pawn", "8/5pk1/6p1/8/P7/6P1/5PK1/8 w - - 0 1", None, "The far passed pawn drags the enemy king away, and your king eats the pawns it left behind."),
 ("triang", "King and pawn", "Triangulation", "2k5/8/p1P5/P2K4/8/8/8/8 w - - 0 1", "win", "Sometimes you want to lose a move. The king with more squares takes three steps to do what the other must do in two."),
 ("breakthrough", "King and pawn", "Pawn breakthrough", "8/ppp5/8/PPP5/6k1/8/8/6K1 w - - 0 1", "win", "Three against three can break through by force: push the middle pawn and give up two to queen the third."),
 ("lucena", "Rook endings", "Lucena position", "3K4/3P1k2/8/8/8/8/2r5/4R3 w - - 0 1", "win", "Build a bridge: check the king one file further away, then put the rook on the fourth rank to block the checks."),
 ("philidor", "Rook endings", "Philidor position", "4k3/R7/8/3KP3/8/1r6/8/8 b - - 0 1", "draw", "Keep your rook on the sixth rank until the pawn advances there. Then go to the far end and give checks from behind."),
 ("vancura", "Rook endings", "Vancura defence", "R7/6k1/P4r2/8/8/4K3/8/8 b - - 0 1", "draw", "Attack the rook's pawn from the side, so the enemy rook can never leave it with tempo."),
 ("short", "Rook endings", "Defending from the short side", "5k2/R7/4K3/4P3/8/8/8/1r6 b - - 0 1", "draw", "Your king goes to the short side of the pawn, and the rook gives checks from the long side."),
 ("behind", "Rook endings", "Rook behind the passed pawn", "8/5pkp/6p1/8/P7/6P1/5PKP/R2r4 w - - 0 1", None, "Rooks belong behind passed pawns: your rook gains squares with each pawn move, and the defender's loses them."),
 ("rvp", "Rook endings", "Rook against pawn", "7K/8/8/8/2k5/1p6/8/7R b - - 0 1", "draw", "With the attacking king far away, one pawn supported by its king can hold a rook."),
 ("cutoff", "Rook endings", "Cutting off the king", "2r5/8/8/8/3PK1k1/8/8/5R2 w - - 0 1", None, "Holding the enemy king one or more files away is often worth more than a pawn move."),
 ("qp7", "Queen endings", "Queen against a pawn on the seventh", "7Q/8/7K/8/8/8/3pk3/8 w - - 0 1", "win", "Give checks until the king must block its own pawn. Then bring your king one step closer, and repeat."),
 ("qbishop", "Queen endings", "The bishop-pawn exception", "8/8/8/8/7K/1Q6/2p5/1k6 b - - 0 1", "draw", "Against a rook's or bishop's pawn on the seventh, stalemate tricks usually save the defender when your king is far away."),
 ("qr", "Queen endings", "Queen against rook", "8/8/8/3k4/3r4/8/8/3QK3 w - - 0 1", "win", "Force the rook away from its king, then pick it up with a double attack."),
 ("wrongb", "Minor pieces", "The wrong bishop", "7k/8/8/6KP/8/8/8/3B4 b - - 0 1", "draw", "A rook's pawn with a bishop that does not control the corner cannot win: stay in the corner."),
 ("oppb", "Minor pieces", "Opposite-coloured bishops", "8/3k4/3b4/3P4/2K1P3/8/8/5B2 b - - 0 1", None, "With bishops on opposite colours the defender blocks on squares the enemy bishop can never touch."),
 ("knightp", "Minor pieces", "Knight against a rook pawn", "8/8/8/8/p7/3k4/8/N3K3 w - - 0 1", None, "Knights are clumsy against rook's pawns. Look for forks that win the time you need."),
 ("goodb", "Minor pieces", "Bishop and pawn", "8/8/4k3/8/3KP3/8/3B4/8 w - - 0 1", None, "Shepherd the pawn with your king in front and use the bishop to take away the blocking squares."),
]


def probe(fen):
    for _ in range(4):
        r = httpx.get("https://tablebase.lichess.ovh/standard", params={"fen": fen}, timeout=20, headers={"User-Agent": "chess-trainer-build"})
        if r.status_code == 200:
            return r.json()["category"]
        time.sleep(3)
    raise SystemExit("tablebase unavailable")


out = []
for id_, group, title, fen, want, tip in L:
    b = chess.Board(fen)
    if not b.is_valid():
        print(id_, b.status(), "<<<< INVALID")
        continue
    if len(b.piece_map()) <= 7:
        cat = probe(fen)
        got = "win" if cat in ("win", "cursed-win", "syzygy-win", "maybe-win") else "draw" if cat == "draw" else "loss"
        src = "tablebase"
    else:
        import chess.engine
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
        from app import config
        with chess.engine.SimpleEngine.popen_uci(config.STOCKFISH) as e:
            sc = e.analyse(b, chess.engine.Limit(time=6))["score"].relative.score(mate_score=10000)
        got, src = ("win" if sc > 350 else "draw" if abs(sc) < 40 else f"unclear {sc}"), "engine"
    print(id_, want, got, src, "" if want in (None, got) else "<<<< MISMATCH")
    out.append({"id": id_, "group": group, "title": title, "fen": fen, "goal": want or got, "tip": tip, "verified": src, "color": "w" if b.turn else "b"})
    time.sleep(.4)
Path(__file__).resolve().parent.parent.joinpath("backend/app/content/endgames.json").write_text(json.dumps(out, indent=1))
