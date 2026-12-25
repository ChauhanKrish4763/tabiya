import chess
import pytest
from app import tactics as t, positional as p
from app.explain import explain


def tags(fen, uci):
    return [m["tag"] for m in t.motifs(chess.Board(fen), chess.Move.from_uci(uci))]


@pytest.mark.parametrize("fen,uci,tag", [
    ("r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1", "b5c7", "fork"),
    ("4k3/4n3/8/8/8/8/8/R3K3 w - - 0 1", "a1a7", None),
    ("4k3/8/2n5/8/8/8/8/4KB2 w - - 0 1", "f1b5", "pin"),
    ("4q3/8/4k3/8/8/8/8/R5K1 w - - 0 1", "a1e1", "skewer"),
    ("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", "e1e8", "mate"),
    ("4k3/8/8/8/4N3/8/8/4RK2 w - - 0 1", "e4c5", "discovered"),
    ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", "promotion"),
])
def test_motifs(fen, uci, tag):
    got = tags(fen, uci)
    assert (tag in got) if tag else "fork" not in got


def test_back_rank_named():
    m = t.motifs(chess.Board("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"), chess.Move.from_uci("e1e8"))
    assert "back-rank mate" in m[0]["text"]


def test_smothered():
    m = t.motifs(chess.Board("6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1"), chess.Move.from_uci("g5f7"))
    assert "smothered" in m[0]["text"]


def test_see():
    b = chess.Board("4k3/3p4/4n3/8/8/8/8/4RK2 w - - 0 1")
    assert t.see(b, chess.Move.from_uci("e1e6")) == -2      # rook takes a knight defended by a pawn
    b = chess.Board("4k3/8/4n3/8/8/8/8/4RK2 w - - 0 1")
    assert t.see(b, chess.Move.from_uci("e1e6")) == 3


def test_swing_words():
    assert t.describe_swing([4], [3]).startswith("the exchange")
    assert t.describe_swing([3], [2]) is None
    assert t.describe_swing([2], [1]) == "a knight for a pawn"
    assert t.describe_swing([1, 1], []) == "two pawns"


def test_pawn_structure():
    b = chess.Board("4k3/p6p/8/3P4/8/P7/P6P/4K3 w - - 0 1")
    s = p.pawn_structure(b, chess.WHITE)
    assert s["doubled"] == [chess.A2] and chess.D5 in s["isolated"] and chess.D5 in s["passed"]


def test_explains_hung_queen():
    b = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/5Q2/PPPP1PPP/RNB1KBNR w KQkq - 0 3")
    mv = chess.Move.from_uci("f3f5")
    e = explain(b, mv, "blunder", [{"cp": 20, "mate": None, "depth": 12, "pv": ["e4d5", "d8d5", "f3d5"]}],
                {"cp": -900, "mate": None, "pv": ["c8f5", "e4f5", "g8f6"]})
    text = " ".join(x["text"] for x in e["beginner"])
    assert "queen" in text and "Bxf5" in text and "exd5" in text
    assert "hung-piece" in e["tags"]


def test_never_claims_material_without_line():
    b = chess.Board()
    e = explain(b, chess.Move.from_uci("a2a4"), "inaccuracy", [{"cp": 30, "mate": None, "pv": ["e2e4", "e7e5", "g1f3"]}],
                {"cp": -30, "mate": None, "pv": ["e7e5", "e2e4"]})
    text = " ".join(x["text"] for x in e["advanced"])
    assert "loses" not in text and "positional" in text or "no single feature" in text


def test_puzzle_line_counts_the_pending_recapture():
    from app.training import explain_solution
    # ...Rc3+ Kd2 e3+ Qxe3 Rxe3 Kxe3: a queen for a rook and a pawn, although the puzzle stops one move earlier.
    r = explain_solution("2k5/p1r5/1p6/3p3p/3Pp1b1/PP2K3/2P2Q2/8 b - - 0 34", ["c7c3", "e3d2", "e4e3", "f2e3", "c3e3"])
    assert r["result"] == "Overall it wins a queen for a rook and a pawn."
    assert "forcing check" in r["steps"][0]["text"]
    assert any("wins the queen on e3 for a rook" in s["text"] for s in r["steps"])
