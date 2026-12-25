import random
import statistics

import chess

from app.pacing import think_time

MID = "r1bq1rk1/pp2bppp/2n1pn2/3p4/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 0 11"


def avg(board, *a):
    r = random.Random(1)
    return statistics.mean(think_time(board, *a, rng=r) for _ in range(400))


def test_speed_is_roughly_the_average():
    for s in (2, 6, 15, 30):
        assert .8 * s < avg(chess.Board(MID), s) < 1.4 * s
    assert think_time(chess.Board(MID), 0) == 0
    r = random.Random(2)
    assert all(.4 <= think_time(chess.Board(MID), 6, r) <= 21 for _ in range(400))


def test_openings_recaptures_and_forced_moves_are_quick():
    b = chess.Board(MID)
    assert avg(chess.Board()) < avg(b) / 2
    r = chess.Board("r1bq1rk1/pp2bppp/2n1p3/3n4/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 0 11")
    r.push_uci("c3d5")
    assert avg(r) < avg(b) * .6
    assert avg(chess.Board("7k/8/8/8/8/8/6q1/7K w - - 0 60")) < 2
