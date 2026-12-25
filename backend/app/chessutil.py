"""Shared chess helpers: scores, win probability, position keys and move formatting.

A score is a dict from White's point of view: {"cp": int|None, "mate": int|None}. A finished
game has {"mate": 0, "winner": "white"|"black"} or {"cp": 0} for a draw.
"""
from __future__ import annotations

import math

import chess
import chess.engine
import chess.polyglot

START = chess.STARTING_FEN


def make_board(fen: str | None = None, variant: str = "standard") -> chess.Board:
    b = chess.Board(fen or START, chess960=variant == "chess960")
    if b.status() != chess.STATUS_VALID:
        raise ValueError("That position is not legal.")
    return b


def score_dict(pov: chess.engine.PovScore) -> dict:
    w = pov.white()
    return {"cp": None, "mate": w.mate()} if w.is_mate() else {"cp": w.score(), "mate": None}


def terminal_score(board: chess.Board) -> dict | None:
    if board.is_checkmate():
        return {"cp": None, "mate": 0, "winner": "black" if board.turn else "white"}
    if board.is_stalemate() or board.is_insufficient_material() or board.is_fivefold_repetition() or board.is_seventyfive_moves():
        return {"cp": 0, "mate": None}
    return None


def win_pct(score: dict, color: bool = chess.WHITE) -> float:
    """Expected result in 0-100 for `color` (the published Lichess centipawn model)."""
    if score.get("mate") is not None:
        w = 100.0 if (score["winner"] == "white" if score["mate"] == 0 else score["mate"] > 0) else 0.0
    else:
        cp = max(-1500, min(1500, score["cp"]))
        w = 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)
    return w if color else 100 - w


def cp_value(score: dict, color: bool = chess.WHITE, cap: int = 1000) -> int:
    if score.get("mate") is not None:
        v = cap if win_pct(score) > 50 else -cap
    else:
        v = max(-cap, min(cap, score["cp"]))
    return v if color else -v


def move_accuracy(win_before: float, win_after: float) -> float:
    if win_after >= win_before:
        return 100.0
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * (win_before - win_after)) - 3.1669 + 1))


def fmt_score(score: dict, color: bool = chess.WHITE) -> str:
    if score.get("mate") is not None:
        if score["mate"] == 0:
            return "checkmate"
        m = score["mate"] if color else -score["mate"]
        return f"mate in {m}" if m > 0 else f"mated in {-m}"
    v = (score["cp"] if color else -score["cp"]) / 100
    return f"{v:+.2f}"


def zkey(board: chess.Board) -> int:
    """Zobrist key as a signed 64-bit integer (SQLite INTEGER)."""
    k = chess.polyglot.zobrist_hash(board)
    return k - (1 << 64) if k >= 1 << 63 else k


def cache_key(board: chess.Board) -> str:
    return ("960 " if board.chess960 else "") + board.epd(en_passant="legal")


def san_line(board: chess.Board, ucis, limit: int = 99) -> list[str]:
    b, out = board.copy(stack=False), []
    for u in ucis[:limit]:
        m = chess.Move.from_uci(u) if isinstance(u, str) else u
        if not b.is_legal(m):
            break
        out.append(b.san(m))
        b.push(m)
    return out


def numbered(board: chess.Board, ucis, limit: int = 99) -> str:
    """'14...Nf2 15.Qe2 Nxh1' style text for a line starting at `board`."""
    n, turn, parts = board.fullmove_number, board.turn, []
    for i, s in enumerate(san_line(board, ucis, limit)):
        if turn:
            parts.append(f"{n}.{s}")
        else:
            parts.append(f"{n}...{s}" if i == 0 else s)
            n += 1
        turn = not turn
    return " ".join(parts)


def phase_of(board: chess.Board, ply: int, in_book: bool) -> str:
    """Opening ends when the players leave theory and have developed; endgame starts with little material."""
    heavy = sum({chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3}.get(p.piece_type, 0)
                for p in board.piece_map().values())
    if heavy <= 26:
        return "endgame"
    home = sum(bin(int(board.occupied_co[c]) & rank & int(board.knights | board.bishops)).count("1")
               for c, rank in ((chess.WHITE, chess.BB_RANK_1), (chess.BLACK, chess.BB_RANK_8)))
    if ply < 40 and (in_book or ply < 12 or home >= 4 and ply < 24):
        return "opening"
    return "middlegame"


def tc_category(initial: int | None, inc: int | None) -> str:
    if initial is None:
        return "unlimited"
    est = initial + 40 * (inc or 0)
    return "bullet" if est < 180 else "blitz" if est < 480 else "rapid" if est < 1800 else "classical"


def replay(initial_fen: str, variant: str, moves) -> chess.Board:
    b = make_board(initial_fen, variant)
    for u in moves.split() if isinstance(moves, str) else moves:
        m = b.parse_uci(u)
        b.push(m)
    return b


def outcome_of(board: chess.Board) -> tuple[str, str] | None:
    """(result, reason) if the rules end the game. Threefold and 50-move draws are automatic, as on most sites."""
    if board.is_checkmate():
        return ("0-1" if board.turn else "1-0"), "checkmate"
    if board.is_stalemate():
        return "1/2-1/2", "stalemate"
    if board.is_insufficient_material():
        return "1/2-1/2", "insufficient material"
    if board.is_repetition(3):
        return "1/2-1/2", "threefold repetition"
    if board.halfmove_clock >= 100:
        return "1/2-1/2", "fifty-move rule"
    return None
