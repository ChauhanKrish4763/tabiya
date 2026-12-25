"""Accounts and sessions. Passwords use Argon2id; only a hash of each session token is stored."""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
from collections import defaultdict, deque

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import config
from .db import db, dicts, now, one, tx

router = APIRouter(prefix="/api/auth")
COOKIE = "chess_session"
# 32 MiB keeps hashing strong without letting parallel logins exhaust a 4 GB machine.
hasher = PasswordHasher(time_cost=3, memory_cost=32 * 1024, parallelism=2)
_hash_lock = threading.Semaphore(2)
_DUMMY = hasher.hash("not-a-real-password")
_failures: dict[str, deque] = defaultdict(deque)
USERNAME = re.compile(r"^[A-Za-z0-9_-]{3,20}$")


class Credentials(BaseModel):
    username: str = Field(max_length=40)
    password: str = Field(max_length=200)


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _throttle(*keys: str):
    t = time.monotonic()
    for k in keys:
        q = _failures[k]
        while q and t - q[0] > 300:
            q.popleft()
        if len(q) >= 10:
            raise HTTPException(429, "Too many failed attempts. Wait a few minutes and try again.")


def _fail(*keys: str):
    if len(_failures) > 5000:
        _failures.clear()
    for k in keys:
        _failures[k].append(time.monotonic())


def user_from_token(token: str | None):
    if not token:
        return None
    r = one("""SELECT u.*, s.last_seen, s.token_hash FROM sessions s JOIN users u ON u.id=s.user_id
               WHERE s.token_hash=? AND s.expires_at>?""", _digest(token), now())
    if r and now() - r["last_seen"] > 3600:  # sliding expiry, written at most hourly
        db().execute("UPDATE sessions SET last_seen=?, expires_at=? WHERE token_hash=?",
                     (now(), now() + config.SESSION_DAYS * 86400, r["token_hash"]))
    return r


def current_user(request: Request):
    u = user_from_token(request.cookies.get(COOKIE))
    if not u:
        raise HTTPException(401, "Please log in.")
    return u


def member(user=Depends(current_user)):
    return user


def admin(user=Depends(current_user)):
    if not user["is_admin"]:
        raise HTTPException(403, "Only an administrator can do this.")
    return user


def start_session(request: Request, response: Response, user_id: int):
    token = secrets.token_urlsafe(32)
    with tx() as c:
        c.execute("DELETE FROM sessions WHERE expires_at<?", (now(),))
        c.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?)",
                  (_digest(token), user_id, now(), now(), now() + config.SESSION_DAYS * 86400,
                   request.headers.get("user-agent", "")[:200]))
    response.set_cookie(COOKIE, token, max_age=config.SESSION_DAYS * 86400, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/")


def public(u) -> dict:
    return {"id": u["id"], "username": u["username"], "guest": bool(u["is_guest"]), "admin": bool(u["is_admin"]),
            "prefs": json.loads(u["prefs"]), "created_at": u["created_at"]}


def _check_password(p: str):
    if len(p) < 8:
        raise HTTPException(422, "Use a password with at least 8 characters.")


@router.get("/config")
def auth_config():
    return {"guests": config.GUESTS, "registration": config.REGISTRATION,
            "first_run": one("SELECT 1 FROM users WHERE is_guest=0") is None}


@router.post("/register")
def register(body: Credentials, request: Request, response: Response):
    first = one("SELECT 1 FROM users WHERE is_guest=0") is None
    if not config.REGISTRATION and not first:
        raise HTTPException(403, "New accounts are turned off on this server.")
    if not USERNAME.match(body.username):
        raise HTTPException(422, "Usernames are 3-20 letters, numbers, hyphens or underscores.")
    _check_password(body.password)
    with _hash_lock:
        h = hasher.hash(body.password)
    with tx() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (body.username,)).fetchone():
            raise HTTPException(409, "That username is taken.")
        first = c.execute("SELECT 1 FROM users WHERE is_guest=0").fetchone() is None
        # A guest who registers keeps their games and progress.
        guest = user_from_token(request.cookies.get(COOKIE))
        if guest and guest["is_guest"]:
            uid = guest["id"]
            c.execute("UPDATE users SET username=?, password_hash=?, is_guest=0, is_admin=? WHERE id=?",
                      (body.username, h, first, uid))
        else:
            uid = c.execute("INSERT INTO users(username,password_hash,is_admin,created_at) VALUES(?,?,?,?)",
                            (body.username, h, first, now())).lastrowid
    start_session(request, response, uid)
    return public(one("SELECT * FROM users WHERE id=?", uid))


@router.post("/guest")
def guest(request: Request, response: Response):
    if not config.GUESTS:
        raise HTTPException(403, "Guest access is turned off on this server.")
    ip = request.client.host if request.client else "?"
    _throttle(f"guest:{ip}")
    _fail(f"guest:{ip}")
    uid = db().execute("INSERT INTO users(username,is_guest,created_at) VALUES(?,1,?)",
                       (f"Guest-{secrets.token_hex(3)}", now())).lastrowid
    start_session(request, response, uid)
    return public(one("SELECT * FROM users WHERE id=?", uid))


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    ip = request.client.host if request.client else "?"
    keys = (f"ip:{ip}", f"user:{body.username.lower()}")
    _throttle(*keys)
    u = one("SELECT * FROM users WHERE username=? AND is_guest=0", body.username)
    with _hash_lock:
        try:  # always verify something, so timing does not reveal which usernames exist
            ok = hasher.verify(u["password_hash"] if u else _DUMMY, body.password) and bool(u)
        except Argon2Error:
            ok = False
    if not ok:
        _fail(*keys)
        raise HTTPException(401, "Wrong username or password.")
    _failures.pop(keys[1], None)
    start_session(request, response, u["id"])
    return public(u)


@router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        db().execute("DELETE FROM sessions WHERE token_hash=?", (_digest(token),))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.post("/password")
def change_password(body: PasswordChange, request: Request, user=Depends(member)):
    if user["is_guest"]:
        raise HTTPException(400, "Guests have no password. Create an account first.")
    key = f"user:{user['username'].lower()}"
    _throttle(key)
    with _hash_lock:
        try:
            hasher.verify(user["password_hash"], body.current)
        except Argon2Error:
            _fail(key)
            raise HTTPException(401, "Your current password is not right.")
        _check_password(body.new)
        h = hasher.hash(body.new)
    with tx() as c:
        c.execute("UPDATE users SET password_hash=? WHERE id=?", (h, user["id"]))
        c.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (user["id"], user["token_hash"]))
    return {"ok": True}


@router.get("/me")
def me(user=Depends(current_user)):
    return public(user)


@router.put("/prefs")
def save_prefs(prefs: dict, user=Depends(current_user)):
    text = json.dumps(prefs)
    if len(text) > 20000:
        raise HTTPException(413, "Preferences are too large.")
    db().execute("UPDATE users SET prefs=? WHERE id=?", (text, user["id"]))
    return {"ok": True}


@router.get("/sessions")
def sessions(user=Depends(current_user)):
    return [{**{k: r[k] for k in ("created_at", "last_seen", "user_agent")}, "current": r["token_hash"] == user["token_hash"]}
            for r in dicts("SELECT * FROM sessions WHERE user_id=? AND expires_at>? ORDER BY last_seen DESC", user["id"], now())]


@router.post("/sessions/revoke-others")
def revoke_others(user=Depends(current_user)):
    db().execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (user["id"], user["token_hash"]))
    return {"ok": True}


def purge_guests():
    """Remove guests whose sessions have all expired."""
    db().execute("DELETE FROM users WHERE is_guest=1 AND id NOT IN (SELECT user_id FROM sessions WHERE expires_at>?)", (now(),))
