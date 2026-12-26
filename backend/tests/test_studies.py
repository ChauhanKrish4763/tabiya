KPK = "7K/8/8/8/8/8/P5k1/8 w - - 0 1"
TREE = {"c": "Only one move\nwins here {really}", "k": [
    {"u": "a2a4", "s": "a4", "c": "The king is outside the square, " + "so the pawn runs " * 12 + "home.", "n": [3],
     "sh": [{"f": "e4", "b": "red"}, {"f": "a4", "t": "a8", "b": "green"}], "k": [{"u": "g2f3", "s": "Kf3", "k": []}]},
    {"u": "h8g7", "s": "Kg7", "c": "Draws", "n": [2], "k": [{"u": "g2f3", "s": "Kf3", "k": []}]}]}


def test_notation_survives_export_and_import(user):
    text = user.post("/api/studies/pgn/export", json={"tree": TREE, "fen": KPK, "headers": {"Event": "Pawn race"}}).text
    (g,) = user.post("/api/studies/pgn/parse", json={"pgn": text}).json()
    assert g["initial_fen"] == KPK and g["event"] == "Pawn race"
    assert g["tree"] == {**TREE, "c": TREE["c"].replace("{", "(").replace("}", ")")}


def test_position_without_moves(user):
    text = user.post("/api/studies/pgn/export", json={"tree": {"k": []}, "fen": KPK, "headers": {"Event": "Just this"}}).text
    (g,) = user.post("/api/studies/pgn/parse", json={"pgn": text}).json()
    assert g["initial_fen"] == KPK and g["tree"] == {"k": []}
    assert user.post("/api/studies/pgn/parse", json={"pgn": "hello there"}).status_code == 422


def test_save_overwrites_and_save_as_does_not(user):
    body = {"kind": "analysis", "title": "Race", "tree": {"k": [], "fen": KPK}}
    a = user.post("/api/studies", json=body).json()
    b = user.post("/api/studies", json={**body, "title": "Race 2"}).json()
    assert user.put(f"/api/studies/{a['id']}", json={**body, "tree": {**TREE, "fen": KPK}}).status_code == 200
    assert user.get(f"/api/studies/{a['id']}").json()["tree"]["k"][0]["s"] == "a4"
    assert user.get(f"/api/studies/{b['id']}").json()["tree"]["k"] == []
    assert len(user.get("/api/studies").json()) == 2
