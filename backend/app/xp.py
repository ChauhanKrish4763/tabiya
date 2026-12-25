"""Experience points: the one number every kind of practice adds to."""
from __future__ import annotations

import datetime as dt

from .db import db, now

POINTS = {"puzzle": 3, "run": 1, "card": 2, "endgame": 8, "positional": 3, "guess": 2, "opening": 4, "game": 10, "win": 10, "quest": 10}


def today() -> str:
    return dt.date.today().isoformat()


def award(user_id: int, source: str, ref: str = "", amount: int | None = None, once: bool = False) -> int:
    """Add points and return how many were given. With `once`, the same thing earns points only once a day."""
    if once and db().execute("SELECT 1 FROM xp WHERE user_id=? AND day=? AND source=? AND ref=?", (user_id, today(), source, ref)).fetchone():
        return 0
    n = POINTS[source] if amount is None else amount
    if n > 0:
        db().execute("INSERT INTO xp(user_id,amount,source,ref,day,ts) VALUES(?,?,?,?,?,?)", (user_id, n, source, ref, today(), now()))
    return n
