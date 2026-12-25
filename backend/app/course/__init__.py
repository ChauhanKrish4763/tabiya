"""The learning path: seven ranks, from a pawn's first step to promotion."""
from . import rank2, rank3, rank4, rank5, rank6, rank7, rank8
from .openings import BY_ID as OPENING, OPENINGS

RANKS = [r.RANK for r in (rank2, rank3, rank4, rank5, rank6, rank7, rank8)]
LESSONS = {l["id"]: {**l, "rank": r["n"]} for r in RANKS for l in r["lessons"]}
ORDER = list(LESSONS)
assert len(ORDER) == sum(len(r["lessons"]) for r in RANKS), "two lessons share an id"
