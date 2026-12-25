"""The course content, and the path built on it."""
import chess
import pytest

from app import config
from app.course import LESSONS, OPENINGS, ORDER, RANKS
from app.training import ENDGAMES, sync_repertoire  # noqa: F401


def test_course_is_sound():
    """Moves are replayed when the course is compiled. This checks what the compiler cannot."""
    spar = {e["id"] for e in ENDGAMES}
    for l in LESSONS.values():
        assert l["steps"][-1]["t"] and len(l["steps"]) >= 3, l["id"]
        assert any(s["t"] not in ("read", "video", "walk") for s in l["steps"]), f"{l['id']} has nothing to do"
        for s in l["steps"]:
            if s["t"] == "spar":
                assert s["ref"] in spar
            if s["t"] == "find":
                assert len(s["line"]) % 2, f"{l['id']}: a find must end on the learner's move"
                assert not set(s["wrong"]) & {s["line"][0], *s["accept"]}
            for part in (s.get("text", ""), s.get("why", ""), s.get("prompt", "")):
                assert "\u2014" not in part and part.count("**") % 2 == 0, f"{l['id']}: {part}"
    for o in OPENINGS:
        assert len(o["lines"]) >= 2
        for line in o["lines"]:
            assert sum(1 for m in line["moves"] if m["c"]) >= 2, (o["id"], line["title"])
            assert sum((i % 2 == 0) == (o["side"] == "w") for i in range(len(line["moves"]))) >= 5
    assert [r["n"] for r in RANKS] == [2, 3, 4, 5, 6, 7, 8]


@pytest.mark.skipif(not config.PUZZLES_DB.exists(), reason="puzzle database not built")
def test_path(user):
    o = user.get("/api/learn").json()
    assert o["next"] == "board" and o["rank"] == 2 and not o["placed"] and o["streak"] == 0 and len(o["quests"]) == 3
    assert user.get("/api/learn/lesson/fork").status_code == 403
    l = user.get("/api/learn/lesson/mate1").json()
    pz = [s for s in l["steps"] if s["t"] == "puzzle"]
    assert len(pz) == 5 and all("mateIn1" in p["themes"] for p in pz)

    r = user.post("/api/learn/lesson/board/done", json={"mistakes": 0}).json()
    assert r["stars"] == 3 and r["gained"] == 20 and r["xp"] == 20 and r["streak"] == 1 and r["streakUp"] and r["first"] and [b["id"] for b in r["news"]["badges"]] == ["first"]
    r = user.post("/api/learn/lesson/board/done", json={"mistakes": 5}).json()
    assert r["stars"] == 1 and r["kept"] == 3 and r["gained"] == 5 and r["xp"] == 25 and not r["streakUp"] and not r["news"]["badges"]
    assert user.get("/api/learn").json()["next"] == "sliders"

    q = next(q for q in user.get("/api/learn").json()["quests"] if q["id"] == "lesson")
    assert q["now"] == 1 and user.post("/api/learn/quests/lesson/claim").json()["xp"] == 10 and user.post("/api/learn/quests/lesson/claim").json()["xp"] == 0
    assert user.post("/api/learn/quests/xp/claim").status_code == 409

    for l in RANKS[0]["lessons"][1:]:
        r = user.post(f"/api/learn/lesson/{l['id']}/done", json={"mistakes": 1}).json()
    assert r["crowns"] == [2] and r["opened"] == 3
    assert user.get("/api/learn/lesson/fork").status_code == 200


@pytest.mark.skipif(not config.PUZZLES_DB.exists(), reason="puzzle database not built")
def test_checkpoint_and_placement(user):
    c = user.get("/api/learn/checkpoint/4").json()
    assert len(c["steps"]) >= 10 and c["allowed"] == 2
    assert user.post("/api/learn/lesson/checkpoint-4/done", json={"mistakes": 3}).json()["passed"] is False
    assert user.get("/api/learn").json()["rank"] == 2
    r = user.post("/api/learn/lesson/checkpoint-4/done", json={"mistakes": 1}).json()
    assert r["passed"] and r["opened"] == 5 and r["crowns"] == [4]
    assert user.get("/api/learn").json()["rank"] == 5
    assert user.put("/api/learn/setup", json={"start": 3, "goal": 60}).json()["goal"] == 60
    assert user.get("/api/learn").json()["rank"] == 5 and user.put("/api/learn/setup", json={"goal": 7}).status_code == 422
    assert user.post("/api/learn/lesson/checkpoint-99/done", json={"mistakes": 0}).status_code == 404


def test_missed_steps_come_back(user):
    i = next(i for i, s in enumerate(LESSONS["sliders"]["steps"]) if s["t"] == "find")
    user.post("/api/learn/lesson/sliders/done", json={"mistakes": 1, "missed": [i, 999, 0]})
    c = user.get("/api/training/cards?kind=lesson&mode=all").json()
    assert len(c) == 1 and c[0]["data"]["prompt"] == LESSONS["sliders"]["steps"][i]["prompt"]
    assert user.get("/api/learn/practice").json()["steps"] == []  # tomorrow, not now
    assert user.post(f"/api/training/cards/{c[0]['id']}/answer", json={"correct": True}).status_code == 200
    assert user.get("/api/learn").json()["today"] == 17


def test_milestones(user):
    g = user.post("/api/learn/goals", json={"metric": "lessons", "target": 1}).json()
    assert g[0]["now"] == 0 and g[0]["title"] == "1 lessons finished"
    own = user.post("/api/learn/goals", json={"metric": "own", "title": "Beat my friend"}).json()[1]
    r = user.post("/api/learn/lesson/board/done", json={"mistakes": 0}).json()
    assert [x["title"] for x in r["news"]["goals"]] == ["1 lessons finished"]
    assert user.post("/api/learn/goals", json={"metric": "lessons", "target": 1}).status_code == 409
    assert next(x for x in user.post(f"/api/learn/goals/{own['id']}/done").json() if x["id"] == own["id"])["done_at"]
    p = user.get("/api/learn/progress").json()
    assert p["stats"]["lessons"] == 1 and p["days"][0]["xp"] == 20 and next(b for b in p["badges"] if b["id"] == "first")["at"]
    assert len(user.delete(f"/api/learn/goals/{own['id']}").json()) == 1


def test_opening_course(user):
    assert {o["id"] for o in user.get("/api/learn/openings").json()} >= {"italian", "caro", "sicilian"}
    user.post("/api/training/attempt/opening", json={"ref": "course:italian:0", "correct": True})
    o = user.get("/api/learn/openings/italian").json()
    assert o["lines"][0]["done"] == 1 and o["study"] is None
    # The same lines inside a lesson on the path count towards the course.
    user.put("/api/learn/setup", json={"start": 8, "goal": 40})
    refs = [s.get("ref") for s in user.get("/api/learn/lesson/op-italian").json()["steps"] if s["t"] == "line"]
    assert refs and all(r.startswith("course:italian:") for r in refs)
    s = user.post("/api/learn/openings/italian/repertoire").json()
    assert s["new"] and user.post("/api/learn/openings/italian/repertoire").json() == {"id": s["id"], "new": False}
    cards = user.get("/api/training/cards?kind=repertoire&limit=100").json()
    start = next(c for c in cards if c["fen"] == chess.STARTING_FEN)
    assert start["data"]["accept"] == ["e2e4"] and len(cards) > 15
    assert user.get(f"/api/studies/{s['id']}").json()["color"] == "w"


def test_judge_explains(user):
    fen = "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1"
    r = user.post("/api/learn/judge", json={"fen": fen, "uci": "c1c7"}).json()
    assert r["good"] is False and r["text"]
    r = user.post("/api/learn/judge", json={"fen": chess.STARTING_FEN, "uci": "d2d4"}).json()
    assert r["good"] is True
    assert user.post("/api/learn/judge", json={"fen": fen, "uci": "c1c1"}).status_code == 422


def test_other_practice_earns_points(user):
    a = {"ref": "kq", "correct": True}
    assert user.post("/api/training/attempt/endgame", json=a).json()["xp"] == 8
    assert user.post("/api/training/attempt/endgame", json=a).json()["xp"] == 0  # once a day for the same thing
    assert user.post("/api/training/attempt/endgame", json={**a, "ref": "kr", "correct": False}).json()["xp"] == 0
    assert user.get("/api/learn/brief").json()["today"] == 8


def test_order():
    assert len(ORDER) == len(set(ORDER)) == 61
