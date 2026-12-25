from app.db import one


def test_register_login_logout(user, make_user):
    assert user.get("/api/auth/me").json()["username"] == user.name
    row = one("SELECT password_hash FROM users WHERE id=?", user.uid)
    assert row["password_hash"].startswith("$argon2id$")
    assert user.post("/api/auth/register", json={"username": user.name.upper(), "password": "12345678"}).status_code == 409
    user.post("/api/auth/logout")
    assert user.get("/api/auth/me").status_code == 401
    assert user.post("/api/auth/login", json={"username": user.name, "password": "nope nope"}).status_code == 401
    assert user.post("/api/auth/login", json={"username": user.name, "password": "correct horse"}).status_code == 200


def test_password_change_revokes_other_sessions(user, app):
    other = app()
    other.post("/api/auth/login", json={"username": user.name, "password": "correct horse"})
    assert other.get("/api/auth/me").status_code == 200
    assert user.post("/api/auth/password", json={"current": "wrong", "new": "12345678"}).status_code == 401
    assert user.post("/api/auth/password", json={"current": "correct horse", "new": "battery staple"}).status_code == 200
    assert user.get("/api/auth/me").status_code == 200 and other.get("/api/auth/me").status_code == 401


def test_cross_origin_refused(user):
    assert user.put("/api/auth/prefs", json={}, headers={"origin": "http://evil.example"}).status_code == 403


def test_users_are_isolated(make_user):
    a, b = make_user(), make_user()
    gid = a.post("/api/games", json={"kind": "local"}).json()["id"]
    assert b.get(f"/api/games/{gid}").status_code == 404
    assert b.put(f"/api/games/{gid}/state", json={"moves": ["e2e4"]}).status_code == 404


def test_guest_keeps_games_when_registering(app):
    g = app()
    uid = g.post("/api/auth/guest").json()["id"]
    r = g.post("/api/auth/register", json={"username": "wasguest", "password": "12345678"}).json()
    assert r["id"] == uid and not r["guest"]


def test_zz_login_throttle(app, make_user):
    u, c = make_user(), app()
    codes = [c.post("/api/auth/login", json={"username": u.name, "password": "x"}).status_code for _ in range(11)]
    assert codes[0] == 401 and codes[-1] == 429
