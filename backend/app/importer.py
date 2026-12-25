"""Optional game import from Lichess and Chess.com public APIs. Everything else works without a connection."""
from __future__ import annotations

import asyncio
import re

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import current_user
from .games import import_pgn

router = APIRouter(prefix="/api/import")
AGENT = {"User-Agent": "self-hosted-chess-trainer/1.0"}
_busy: set[int] = set()


class Remote(BaseModel):
    site: str = Field(pattern="^(lichess|chesscom)$")
    username: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    count: int = Field(50, ge=1, le=500)


async def _lichess(c: httpx.AsyncClient, name, count) -> str:
    r = await c.get(f"https://lichess.org/api/games/user/{name}", headers={"Accept": "application/x-chess-pgn"},
                    params={"max": count, "clocks": "true", "opening": "true", "perfType": "ultraBullet,bullet,blitz,rapid,classical,correspondence,chess960"})
    _check(r, "Lichess", name)
    return r.text


async def _chesscom(c: httpx.AsyncClient, name, count) -> str:
    r = await c.get(f"https://api.chess.com/pub/player/{name.lower()}/games/archives")
    _check(r, "Chess.com", name)
    parts, n = [], 0
    for url in reversed(r.json().get("archives", [])):
        if not re.match(r"^https://api\.chess\.com/pub/player/", url):
            continue
        a = await c.get(url)  # their guidelines ask for one request at a time
        _check(a, "Chess.com", name)
        for g in reversed(a.json().get("games", [])):
            if g.get("rules") in ("chess", "chess960") and g.get("pgn"):
                parts.append(g["pgn"])
                n += 1
                if n >= count:
                    return "\n\n".join(parts)
    return "\n\n".join(parts)


def _check(r, site, name):
    if r.status_code == 404:
        raise HTTPException(404, f"{site} has no player called {name}.")
    if r.status_code == 429:
        raise HTTPException(429, f"{site} is limiting requests. Wait a minute and try again.")
    if r.status_code >= 400:
        raise HTTPException(502, f"{site} answered with an error ({r.status_code}).")


@router.post("")
async def fetch(body: Remote, user=Depends(current_user)):
    if user["id"] in _busy:
        raise HTTPException(409, "An import is already running.")
    _busy.add(user["id"])
    try:
        async with httpx.AsyncClient(headers=AGENT, timeout=httpx.Timeout(90, connect=8), follow_redirects=True) as c:
            text = await (_lichess if body.site == "lichess" else _chesscom)(c, body.username, body.count)
        if not text.strip():
            raise HTTPException(404, "That player has no public games.")
        return await asyncio.to_thread(import_pgn, user, text, [body.username], body.site, body.count)
    except httpx.HTTPError:
        raise HTTPException(503, "Could not reach the site. Importing from a username needs an internet connection; PGN files work offline.")
    finally:
        _busy.discard(user["id"])
