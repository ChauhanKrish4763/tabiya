"""Glicko-2, applied one game at a time."""
from __future__ import annotations

import math

from .db import dicts, now, one, tx

TAU, SCALE = 0.5, 173.7178
START = {"rating": 1200.0, "rd": 350.0, "vol": 0.06, "games": 0}


def glicko2(r, rd, vol, opp_r, opp_rd, score):
    mu, phi = (r - 1500) / SCALE, rd / SCALE
    mu_j, phi_j = (opp_r - 1500) / SCALE, opp_rd / SCALE
    g = 1 / math.sqrt(1 + 3 * phi_j ** 2 / math.pi ** 2)
    e = 1 / (1 + math.exp(-g * (mu - mu_j)))
    v = 1 / (g * g * e * (1 - e))
    delta = v * g * (score - e)
    a = math.log(vol ** 2)

    def f(x):
        ex = math.exp(x)
        return ex * (delta ** 2 - phi ** 2 - v - ex) / (2 * (phi ** 2 + v + ex) ** 2) - (x - a) / TAU ** 2
    lo = a
    if delta ** 2 > phi ** 2 + v:
        hi = math.log(delta ** 2 - phi ** 2 - v)
    else:
        k = 1
        while f(a - k * TAU) < 0:
            k += 1
        hi = a - k * TAU
    fl, fh = f(lo), f(hi)
    while abs(hi - lo) > 1e-6:
        mid = lo + (lo - hi) * fl / (fh - fl)
        fm = f(mid)
        if fm * fh <= 0:
            lo, fl = hi, fh
        else:
            fl /= 2
        hi, fh = mid, fm
    vol = math.exp(lo / 2)
    star = math.sqrt(phi ** 2 + vol ** 2)
    phi = 1 / math.sqrt(1 / star ** 2 + 1 / v)
    mu += phi ** 2 * g * (score - e)
    return mu * SCALE + 1500, max(45.0, min(350.0, phi * SCALE)), vol


def get(user_id: int, kind: str) -> dict:
    r = one("SELECT rating,rd,vol,games FROM ratings WHERE user_id=? AND kind=?", user_id, kind)
    return dict(r) if r else dict(START)


def update(user_id: int, kind: str, opp: float, opp_rd: float, score: float, ref: str | None = None) -> dict:
    with tx() as c:
        cur = get(user_id, kind)
        r, rd, vol = glicko2(cur["rating"], cur["rd"], cur["vol"], opp, opp_rd, score)
        r = max(100.0, r)
        c.execute("""INSERT INTO ratings VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id,kind) DO UPDATE SET
            rating=excluded.rating, rd=excluded.rd, vol=excluded.vol, games=excluded.games, updated_at=excluded.updated_at""",
                  (user_id, kind, r, rd, vol, cur["games"] + 1, now()))
        c.execute("INSERT INTO rating_history(user_id,kind,rating,ts,ref) VALUES(?,?,?,?,?)", (user_id, kind, r, now(), ref))
    return {"before": round(cur["rating"]), "after": round(r), "provisional": rd > 110}


def all_for(user_id: int) -> dict:
    return {r["kind"]: {"rating": round(r["rating"]), "rd": round(r["rd"]), "games": r["games"], "provisional": r["rd"] > 110}
            for r in dicts("SELECT * FROM ratings WHERE user_id=?", user_id)}
