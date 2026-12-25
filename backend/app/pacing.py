"""How long the bot appears to think, so a game has a human rhythm.

Stockfish has usually decided within a second. The browser holds the move back until this time has passed, so the engine
itself stays free for others. It affects only timing, never the choice of move.
"""
from __future__ import annotations

import math
import random

import chess

DEFAULT_SPEED = 6   # average seconds for an ordinary middlegame move
MAX_SPEED = 30


def think_time(board: chess.Board, speed: float = DEFAULT_SPEED, rng=random) -> float:
    """Seconds to wait before showing the next move. `board` needs its move stack to recognise recaptures."""
    if speed <= 0:
        return 0
    ply, legal = board.ply(), list(board.legal_moves)
    last = board.peek() if board.move_stack else None
    if len(legal) == 1:
        f = .15
    elif last and _was_capture(board) and any(m.to_square == last.to_square for m in legal):
        f = .4                                                      # the obvious recapture
    else:
        f = .3 + .7 * min(1, max(0, (ply - 4) / 14))                # known opening moves come quickly
        f *= .7 + .4 * min(1, len(legal) / 40)                      # more choice, more thought
        if board.is_check():
            f *= .7
        elif 18 <= ply <= 60 and sum(board.is_capture(m) for m in legal) >= 3:
            f *= 1.2                                                # tension in the middlegame
        if rng.random() < .08 and ply > 12:
            f *= 2                                                  # now and then, a long think
    t = speed * f * math.exp(rng.gauss(0, .4))
    return round(min(max(t, .4), speed * 3.5), 2)


def _was_capture(board: chess.Board) -> bool:
    b = board.copy(stack=1)
    m = b.pop()
    return b.is_capture(m)
