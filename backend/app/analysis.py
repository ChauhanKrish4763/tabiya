"""On-demand position insight and move explanations for the analysis board."""
from __future__ import annotations

import chess
import chess.engine
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import engine, positional, tactics
from .auth import current_user
from .chessutil import make_board, terminal_score, win_pct
from .explain import explain
from .lan import engine_access
from .openings import book_name
from .review import classify

router = APIRouter(prefix="/api/analysis")


class Position(BaseModel):
    fen: str = Field(max_length=120)
    variant: str = "standard"


class MoveQuery(Position):
    uci: str = Field(max_length=6)
    depth: int = Field(14, ge=8, le=22)


def _board(p: Position):
    try:
        return make_board(p.fen, p.variant)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/position")
def position(body: Position, user=Depends(current_user)):
    if engine_access(user["id"]) < 3:
        raise HTTPException(403, "Analysis is off while you are playing a LAN game.")
    b = _board(body)
    t = tactics.threat(b)
    return {"threat": t, "weaknesses": {"w": positional.weaknesses(b, True), "b": positional.weaknesses(b, False)},
            "plans": {"w": positional.plans(b, True), "b": positional.plans(b, False)}}


async def _eval(board, depth, multipv, prio=engine.LIVE, budget=8):
    term = terminal_score(board)
    if term:
        return {"depth": 99, "lines": [{**term, "depth": 99, "pv": []}]}
    hit = engine.cached(board, depth, multipv)
    if hit:
        return hit
    job = await engine.manager.submit(prio, board, chess.engine.Limit(depth=depth), multipv=multipv, budget=budget)
    try:
        res = await job.future
    finally:
        job.cancel()
    if not res:
        raise HTTPException(503, "Stockfish did not answer. Try again in a moment.")
    engine.store(board, res, multipv)
    return res


@router.post("/explain")
async def explain_move(body: MoveQuery, user=Depends(current_user)):
    if engine_access(user["id"]) < 3:
        raise HTTPException(403, "Analysis is off while you are playing a LAN game.")
    board, move, lines, after, name, cls = await _judge(body)
    return {"cls": cls, "san": board.san(move), "lines": lines, "after": after, "explain": explain(board, move, cls, lines, after, name)}


@router.post("/classify")
async def classify_move(body: MoveQuery, user=Depends(current_user)):
    """Only the symbol for a move, at evaluation-bar level of help: it names no better move."""
    if engine_access(user["id"]) < 2:
        raise HTTPException(403, "Analysis is off while you are playing a LAN game.")
    return {"cls": (await _judge(body, engine.QUICK, 3))[5]}


async def _judge(body: MoveQuery, prio=engine.LIVE, budget=8):
    board = _board(body)
    try:
        move = board.parse_uci(body.uci)
    except ValueError:
        raise HTTPException(422, "That is not a legal move.")
    before = await _eval(board, body.depth, 3, prio, budget)
    pos = board.copy()
    pos.push(move)
    # Three lines here too: this position is the next move's "before", so it is then already in the cache.
    after = (await _eval(pos, body.depth, 3, prio, budget))["lines"][0]
    lines = before["lines"]
    if lines[0]["pv"] and lines[0]["pv"][0] == move.uci() and win_pct(after, board.turn) < win_pct(lines[0], board.turn):
        after = {**after, "cp": lines[0]["cp"], "mate": lines[0]["mate"]} if not pos.is_checkmate() else after
    name = book_name(pos) if body.variant == "standard" else None
    return board, move, lines, after, name, classify(board, move, lines, after, name is not None, 0)
