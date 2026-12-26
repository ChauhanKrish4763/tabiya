import time

import chess

SCHOLAR = "e2e4 e7e5 d1h5 b8c6 f1c4 g8f6 h5f7".split()
PGN = """[Event "Test"]
[Site "x"]
[Date "2024.01.02"]
[White "me_online"]
[Black "Rival"]
[Result "1-0"]
[TimeControl "300+3"]

1. e4 {[%clk 0:05:00] Best by test [%cal Ge2e4]} e5 {[%clk 0:04:58]} (1... c5 2. Nf3 $1) 2. Qh5 Nc6 3. Bc4 Nf6?? 4. Qxf7# 1-0

[White "A"]
[Black "B"]
[Result "0-1"]

1. f3 e5 2. g4 Qh4# 0-1
"""


def test_engine_game_and_rules(user):
    g = user.post("/api/games", json={"kind": "engine", "color": "white", "elo": 600, "initial": 300, "increment": 2}).json()
    assert g["my_color"] == "w" and g["tc_initial"] is None and g["rated"]   # no clock against the bot
    assert g["extra"]["speed"] == 6 and g["extra"]["depth"] is None
    slow = user.post("/api/games", json={"kind": "engine", "color": "black", "elo": 2000, "speed": 0, "depth": 3}).json()
    assert not slow["rated"]
    m = user.post(f"/api/games/{slow['id']}/engine-move", json={"moves": []}).json()
    assert m["think"] == 0 and chess.Board().is_legal(chess.Move.from_uci(m["uci"]))
    r = user.post(f"/api/games/{g['id']}/engine-move", json={"moves": ["e2e4"], "clocks": [299]})
    b = chess.Board(); b.push_uci("e2e4")
    assert r.status_code == 200 and b.is_legal(chess.Move.from_uci(r.json()["uci"]))
    assert 0 < r.json()["think"] < 60
    assert user.put(f"/api/games/{g['id']}/state", json={"moves": ["e2e5"]}).status_code == 422
    assert user.put(f"/api/games/{g['id']}/state", json={"moves": ["d2d4"]}).status_code == 409   # rewriting a rated game
    assert user.put(f"/api/games/{g['id']}/state", json={"moves": [], "undone": True}).status_code == 409
    bad = user.post(f"/api/games/{g['id']}/finish", json={"moves": ["e2e4", r.json()["uci"]], "result": "1-0", "termination": "resignation"})
    assert bad.status_code == 422
    done = user.post(f"/api/games/{g['id']}/finish", json={"moves": ["e2e4", r.json()["uci"]], "result": "0-1", "termination": "resignation"}).json()
    assert done["status"] == "finished" and done["extra"]["rating"]["w"]["after"] < done["extra"]["rating"]["w"]["before"]


def test_checkmate_ends_game(user):
    g = user.post("/api/games", json={"kind": "local"}).json()
    r = user.put(f"/api/games/{g['id']}/state", json={"moves": SCHOLAR}).json()
    assert (r["status"], r["result"], r["termination"]) == ("finished", "1-0", "checkmate")
    assert user.put(f"/api/games/{g['id']}/state", json={"moves": SCHOLAR}).status_code == 409


def test_chess960(user):
    g = user.post("/api/games", json={"kind": "engine", "variant": "chess960", "color": "black", "elo": 1500}).json()
    r = user.post(f"/api/games/{g['id']}/engine-move", json={"moves": []}).json()
    assert chess.Board(g["initial_fen"], chess960=True).is_legal(chess.Move.from_uci(r["uci"]))


def test_pgn_round_trip(user):
    r = user.post("/api/games/import", json={"pgn": PGN, "names": ["me_online"]}).json()
    assert r["added"] == 2
    assert user.post("/api/games/import", json={"pgn": PGN, "names": ["me_online"]}).json()["duplicates"] == 2
    games = user.get("/api/games").json()["games"]
    mine = next(g for g in games if g["black"] == "Rival")
    assert mine["my_color"] == "w" and mine["tc_category"] == "blitz"
    full = user.get(f"/api/games/{mine['id']}").json()
    assert len(full["tree"]["k"][0]["k"]) == 2 and full["tree"]["k"][0]["sh"] == [{"f": "e2", "t": "e4", "b": "green"}]
    text = user.get(f"/api/games/{mine['id']}/pgn").text
    assert "( 1... c5 2. Nf3 $1 )" in text and "[%cal Ge2e4]" in text and "Best by test" in text


def test_review_end_to_end(user):
    gid = user.post("/api/games/import", json={"pgn": PGN, "names": ["Rival"]}).json()["ids"][0]
    assert user.post(f"/api/games/{gid}/review", json={"level": "quick"}).status_code == 200
    for _ in range(240):
        r = user.get(f"/api/games/{gid}/review").json()
        if r["status"] in ("done", "failed"):
            break
        time.sleep(.25)
    assert r["status"] == "done", r
    assert all("rating" in p for p in r["summary"]["players"].values())
    m = {x["ply"]: x for x in r["moves"]}
    assert m[6]["cls"] == "blunder" and "allowed:mate" in m[6]["motifs"]
    assert "Qxf7" in " ".join(t["text"] for t in m[6]["detail"]["explain"]["beginner"])
    assert m[7]["cls"] == "best" and r["summary"]["players"]["w"]["accuracy"] > r["summary"]["players"]["b"]["accuracy"]
    cards = user.get("/api/training/cards").json()
    assert len(cards) == 1 and cards[0]["data"]["played_san"] == "Nf6"
    res = user.post(f"/api/training/cards/{cards[0]['id']}/answer", json={"correct": True}).json()
    assert res["interval"] == 1
    assert user.get("/api/training/cards").json() == []
    o = user.get("/api/stats/overview").json()
    assert o["reviewed"] == 1 and o["total"]["l"] == 1
    assert user.get("/api/stats/weaknesses").status_code == 200 and user.get("/api/stats/progress").status_code == 200
    tok = user.post(f"/api/games/{gid}/share").json()["token"]
    user.cookies.clear()
    assert user.get(f"/api/shared/{tok}").json()["review"]["status"] == "done"


def test_move_symbols(user):
    ask = lambda fen, uci: user.post("/api/analysis/classify", json={"fen": fen, "uci": uci, "depth": 12})
    assert ask(chess.STARTING_FEN, "e2e4").json() == {"cls": "book"}
    hangs_queen = "rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
    assert ask(hangs_queen, "d1g4").json()["cls"] in ("blunder", "mistake")
    assert ask("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "d1d8").json()["cls"] == "best"
    assert ask(chess.STARTING_FEN, "e2e5").status_code == 422
