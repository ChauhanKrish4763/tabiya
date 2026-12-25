"""The authoring format for lessons, and the compiler that turns it into what the browser plays.

Authors write moves in ordinary notation (SAN) and marks as short codes: "Gd5 Re4f6" is a green square and a red arrow.
Compiling replays every move, so an illegal position, move or square stops the tests instead of reaching a learner.
"""
from __future__ import annotations

import re

import chess

START = chess.STARTING_FEN
BRUSH = {"G": "green", "R": "red", "B": "blue", "Y": "yellow"}


def after(moves: str, fen: str = START) -> str:
    """The position after a few moves, for authors who think in games rather than FENs."""
    b = chess.Board(fen)
    for s in moves.split():
        b.push_san(s)
    return b.fen()


def marks(text: str) -> list[dict]:
    out = []
    for m in text.split():
        if not re.fullmatch(r"[GRBY]([a-h][1-8]){1,2}", m):
            raise ValueError(f"bad mark {m!r}")
        out.append({"f": m[1:3], "b": BRUSH[m[0]], **({"t": m[3:]} if len(m) > 3 else {})})
    return out


def _board(fen: str) -> chess.Board:
    b = chess.Board(fen)
    if b.status() != chess.STATUS_VALID:
        raise ValueError(f"illegal position {fen}: {b.status()!r}")
    return b


def _side(fen, side):
    return side or ("w" if chess.Board(fen).turn else "b")


# ---- steps ---------------------------------------------------------------------------------------

def read(title, text, fen=START, m="", side=None):
    """A short article beside a board with markers."""
    _board(fen)
    return {"t": "read", "title": title, "text": text, "fen": fen, "side": _side(fen, side), "sh": marks(m)}


def _moves(fen: str, text: str) -> list[dict]:
    """'e4 {comment | Gd5 Re2e4} e5' to a list of moves with comments and marks."""
    b, out = _board(fen), []
    for san, note in re.findall(r"([^\s{}]+)(?:\s*\{([^}]*)\})?", text):
        mv = b.parse_san(san)
        c, _, sh = (note or "").partition("|")
        out.append({"u": mv.uci(), "s": b.san(mv), "c": c.strip(), "sh": marks(sh)})
        b.push(mv)
    return out


def walk(title, text, moves, fen=START, side=None):
    """Play through moves with an explanation for each."""
    return {"t": "walk", "title": title, "text": text, "fen": fen, "side": _side(fen, side), "moves": _moves(fen, moves)}


def line(title, side, moves, text=""):
    """An opening line: shown once with explanations, then recalled from memory."""
    return {"t": "line", "title": title, "side": side, "text": text, "fen": START, "moves": _moves(START, moves)}


def find(prompt, fen, solution, why, also=(), wrong=None, hint="", m="", loose=False):
    """Find a move, or a longer line where the opponent's replies are played out."""
    b = _board(fen)
    sol, first = _moves(fen, solution), {b.parse_san(s).uci() for s in also}
    end = chess.Board(fen)
    for x in sol:
        end.push_uci(x["u"])
    if solution.rstrip().endswith("#") and not end.is_checkmate():
        raise ValueError(f"not mate: {fen} {solution}")
    return {"t": "find", "prompt": prompt, "fen": fen, "side": _side(fen, None), "line": [x["u"] for x in sol], "san": [x["s"] for x in sol],
            "accept": sorted(first), "why": why, "hint": hint, "wrong": {b.parse_san(k).uci(): v for k, v in (wrong or {}).items()},
            "sh": marks(m), **({"loose": True} if loose else {})}


def _auto(fen: str, rule: str) -> list[str]:
    """Squares worked out from the position itself, so the answer key cannot be wrong."""
    b = chess.Board(fen)
    kind, _, arg = rule.partition(":")
    if kind == "undefended":
        c = arg == "w"
        return [chess.square_name(s) for s, p in b.piece_map().items() if p.color == c and p.piece_type not in (chess.KING, chess.PAWN) and not b.attackers(c, s)]
    if kind == "isolated":
        ps = b.pieces(chess.PAWN, arg == "w")
        return [chess.square_name(s) for s in ps if not any(abs(chess.square_file(q) - chess.square_file(s)) == 1 for q in ps)]
    if kind == "reach":
        return [chess.square_name(m.to_square) for m in b.legal_moves if m.from_square == chess.parse_square(arg)]
    raise ValueError(rule)


def tap(prompt, fen, squares, why, side=None):
    _board(fen)
    sq = _auto(fen, squares) if ":" in squares else squares.split()
    if not sq or not all(s in chess.SQUARE_NAMES for s in sq):
        raise ValueError(f"no squares for {prompt}")
    return {"t": "tap", "prompt": prompt, "fen": fen, "side": _side(fen, side), "squares": sorted(sq), "why": why}


def quiz(prompt, options, answer, why, fen=START, m="", side=None):
    _board(fen)
    if not 0 <= answer < len(options):
        raise ValueError(prompt)
    return {"t": "quiz", "prompt": prompt, "options": list(options), "answer": answer, "why": why, "fen": fen, "side": _side(fen, side), "sh": marks(m)}


def drill(theme, n, lo, hi, text=""):
    """A few puzzles on one theme, chosen from the puzzle database when the lesson opens."""
    return {"t": "drill", "theme": theme, "n": n, "lo": lo, "hi": hi, "text": text}


def spar(ref):
    """Play an endgame position out against Stockfish. `ref` is an id in content/endgames.json."""
    return {"t": "spar", "ref": ref}


def video(vid, title, by, note):
    if not re.fullmatch(r"[\w-]{11}", vid):
        raise ValueError(vid)
    return {"t": "video", "id": vid, "title": title, "by": by, "note": note}


# ---- lessons -------------------------------------------------------------------------------------

TRACKS = ("basics", "tactics", "opening", "middlegame", "endgame")


def lesson(id, title, track, blurb, steps, icon="", more=(), opening=None):
    if track not in TRACKS:
        raise ValueError(track)
    return {"id": id, "title": title, "track": track, "blurb": blurb, "steps": steps, "icon": icon or track,
            "more": [{"to": a, "label": b} for a, b in more], "opening": opening}


def rank(n, name, blurb, lessons):
    return {"n": n, "name": name, "blurb": blurb, "lessons": lessons}
