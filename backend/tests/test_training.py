import pytest
from app import config


def tree(*ucis):
    import chess
    b, root = chess.Board(), {"k": []}
    cur = root
    for u in ucis:
        m = chess.Move.from_uci(u)
        n = {"u": u, "s": b.san(m), "k": []}
        b.push(m); cur["k"].append(n); cur = n
    return root


def test_repertoire_cards_and_deviation(user):
    t = tree("e2e4", "e7e5", "g1f3", "b8c6", "f1b5")
    s = user.post("/api/studies", json={"kind": "repertoire", "title": "Ruy", "color": "w", "tree": t}).json()
    cards = user.get("/api/training/cards?kind=repertoire").json()
    assert {c["data"]["main"] for c in cards} == {"e2e4", "g1f3", "f1b5"}
    c = next(c for c in cards if c["data"]["main"] == "f1b5")
    user.post(f"/api/training/cards/{c['id']}/answer", json={"correct": True})
    t["k"][0]["k"][0]["k"][0]["k"][0]["k"][0]["c"] = "Spanish"
    user.put(f"/api/studies/{s['id']}", json={"kind": "repertoire", "title": "Ruy", "color": "w", "tree": t})
    kept = next(x for x in user.get("/api/training/cards?kind=repertoire&mode=all").json() if x["id"] == c["id"])
    assert kept["reps"] == 1 and kept["data"]["comment"] == "Spanish"
    pgn = f'[White "{user.name}"]\n[Black "x"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 1-0\n'
    user.post("/api/games/import", json={"pgn": pgn})
    d = user.get(f"/api/studies/{s['id']}/deviations").json()
    assert d["mine"][0]["played"] == "Bc4" and d["mine"][0]["book"] == ["Bb5"] and d["games"] == 1


def test_illegal_study_rejected(user):
    assert user.post("/api/studies", json={"kind": "analysis", "title": "x", "tree": {"k": [{"u": "e2e5", "s": "e5", "k": []}]}}).status_code == 422


@pytest.mark.skipif(not config.PUZZLES_DB.exists(), reason="puzzle database not built")
def test_puzzles(user):
    import chess
    for t in ("mix", "fork", "smothered", "queenEnd"):
        p = user.get(f"/api/training/puzzles/next?theme={t}").json()
        b = chess.Board(p["fen"])
        for u in p["moves"]:
            assert b.is_legal(chess.Move.from_uci(u)); b.push_uci(u)
        assert user.get(f"/api/training/puzzles/{p['id']}/explain").json()["steps"]
    r = user.post(f"/api/training/puzzles/{p['id']}/answer", json={"correct": False}).json()
    assert r["rating"]["after"] < r["rating"]["before"]
    assert user.get("/api/training/cards/summary").json()["kinds"]["puzzle"]["total"] == 1
    assert user.get("/api/training/puzzles/daily").json()["id"] == user.get("/api/training/puzzles/daily").json()["id"]
    run = user.get("/api/training/puzzles/run").json()
    assert run[0]["rating"] < run[-1]["rating"]


@pytest.mark.skipif(not config.OPENINGS_DB.exists(), reason="opening database not built")
def test_explorer(user):
    r = user.get("/api/openings/explore").json()
    assert {"e4", "d4"} <= {m["san"] for m in r["moves"][:3]} and r["total"] > 1000
    assert any("Opera" in g["famous"] for g in user.get("/api/openings/library?famous=true").json()["games"])
    assert user.get("/api/openings/search?q=najdorf").json()


def test_backup_restores(user, app):
    import sqlite3
    from app.system import make_backup
    p = make_backup("test")
    con = sqlite3.connect(p)
    assert con.execute("SELECT 1 FROM users WHERE id=?", (user.uid,)).fetchone()
