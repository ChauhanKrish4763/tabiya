import random
from collections import Counter

import chess
import pytest

from app import config
from app.openings import BOOK_BELOW, book_move, identify

pytestmark = pytest.mark.skipif(not config.OPENINGS_DB.exists(), reason="openings.db is not built")


def game(elo, rng, recent=(), plies=8):
    b = chess.Board()
    for _ in range(plies):
        u = book_move(b, elo, recent, rng)
        if not u:
            break
        b.push_uci(u)
    return b


def test_weak_bots_open_with_known_and_varied_lines():
    rng, names, recent, lengths = random.Random(1), Counter(), [], []
    for _ in range(40):
        b = game(400, rng, recent[:12])
        assert b.ply() >= 4      # a rare line can leave the book early
        lengths.append(b.ply())
        moves = [m.uci() for m in b.move_stack]
        names[identify(chess.STARTING_FEN, moves)[1]] += 1
        recent.insert(0, " ".join(moves))
    assert sum(lengths) / len(lengths) >= 7, lengths
    assert None not in names and len(names) >= 25, names


def test_a_move_played_lately_becomes_unlikely():
    rng = random.Random(2)
    share = lambda recent: sum(book_move(chess.Board(), 800, recent, rng) == "e2e4" for _ in range(600)) / 600
    assert share(["e2e4 e7e5"] * 3) < .1 < .3 < share([])
    assert share(["d2d4 d7d5"] * 3) > share([])


def test_the_book_ends():
    late = chess.Board(); late.fullmove_number = 11
    assert book_move(late, 400) is None
    assert book_move(chess.Board(), BOOK_BELOW) is None
    assert book_move(chess.Board("7K/8/8/8/8/8/P5k1/8 w - - 0 1"), 400) is None
    assert book_move(chess.Board.from_chess960_pos(5), 400) is None
