import time

import pytest


def until(ws, pred, n=60):
    for _ in range(n):
        m = ws.receive_json()
        if pred(m):
            return m
    raise AssertionError("message did not arrive")


room = lambda **kw: lambda m: m["t"] == "room" and m["room"] and all(kw[k](m["room"][k]) if callable(kw[k]) else m["room"][k] == kw[k] for k in kw)


@pytest.fixture
def pair(make_user):
    a, b = make_user(), make_user()
    with a.ws() as wa, b.ws() as wb:
        yield a, b, wa, wb


def start(wa, wb, **opts):
    wa.send_json({"t": "room.create", "opts": {"color": "white", "initial": 60, "increment": 1, **opts}})
    code = until(wa, room(started=False))["room"]["code"]
    wb.send_json({"t": "room.join", "code": code.lower()})
    until(wa, room(started=True)); until(wb, room(started=True))
    return code


def mv(ws, code, uci, ply):
    ws.send_json({"t": "room.move", "code": code, "uci": uci, "ply": ply})


def test_full_game(pair):
    a, b, wa, wb = pair
    code = start(wa, wb)
    for i, u in enumerate("f2f3 e7e5 g2g4 d8h4".split()):
        mv((wa, wb)[i % 2], code, u, i)
        for w in (wa, wb):
            m = until(w, lambda m: room()(m) and len(m["room"]["moves"]) == i + 1)
    assert m["room"]["over"]["result"] == "0-1" and m["room"]["over"]["rating"]["b"]["after"] > 1200
    for c in (a, b):
        assert c.get("/api/games").json()["games"][0]["kind"] == "lan"


def test_wrong_turn_and_illegal(pair):
    a, b, wa, wb = pair
    code = start(wa, wb)
    mv(wb, code, "e7e5", 0)
    assert until(wb, room())["room"]["moves"] == []
    mv(wa, code, "e2e5", 0)
    assert until(wa, lambda m: m["t"] == "error")


def test_fair_play_lock(pair):
    a, b, wa, wb = pair
    code = start(wa, wb)
    wa.send_json({"t": "analyse", "id": 1, "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"})
    assert "off" in until(wa, lambda m: m["t"] == "eval")["error"]
    assert a.post("/api/analysis/explain", json={"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "uci": "e2e4"}).status_code == 403


def test_flag_and_reconnect(pair, app):
    a, b, wa, wb = pair
    code = start(wa, wb, initial=10, increment=0)
    mv(wa, code, "e2e4", 0); until(wb, lambda m: room()(m) and len(m["room"]["moves"]) == 1)
    mv(wb, code, "e7e5", 1); until(wa, lambda m: room()(m) and len(m["room"]["moves"]) == 2)
    wb.close()
    assert until(wa, room(gone=lambda g: "b" in g))
    with b.ws() as wb2:
        r = until(wb2, room(started=True))["room"]
        assert r["moves"] == ["e2e4", "e7e5"] and until(wa, room(gone={}))
        t = time.time()
        end = until(wb2, lambda m: room()(m) and m["room"]["over"])
        assert end["room"]["over"]["result"] == "0-1" and time.time() - t < 11


def test_draw_and_rematch(pair):
    a, b, wa, wb = pair
    code = start(wa, wb, initial=None)
    mv(wa, code, "e2e4", 0); mv(wb, code, "e7e5", 1)
    until(wb, lambda m: room()(m) and len(m["room"]["moves"]) == 2)
    wa.send_json({"t": "room.action", "code": code, "what": "draw"})
    until(wb, room(offers={"draw": "w"}))
    wb.send_json({"t": "room.action", "code": code, "what": "draw"})
    assert until(wa, lambda m: room()(m) and m["room"]["over"])["room"]["over"]["result"] == "1/2-1/2"
    wa.send_json({"t": "room.action", "code": code, "what": "rematch"})
    until(wb, room(offers={"rematch": "w"}))
    wb.send_json({"t": "room.action", "code": code, "what": "rematch"})
    r = until(wa, lambda m: room()(m) and not m["room"]["over"])["room"]
    assert r["players"]["b"]["id"] == a.uid


def test_live_analysis(pair):
    a, b, wa, wb = pair
    wa.send_json({"t": "analyse", "id": 7, "fen": "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", "multipv": 2, "depth": 10})
    m = until(wa, lambda m: m["t"] == "eval" and m["done"])
    assert m["lines"][0]["mate"] == 1 and m["lines"][0]["pv"] == ["e1e8"] and len(m["lines"]) == 2
