"""Turns engine output into explanations at three levels.

Every sentence carries a `basis`:
  engine    - read directly from Stockfish's evaluation or principal variation
  tactic    - verified on the board by tactics.py, along a line the engine plays
  heuristic - a positional interpretation; the UI marks these, and the text hedges
If nothing concrete is found, the explanation says so instead of inventing a reason.
"""
from __future__ import annotations

import re

import chess

from . import positional, tactics
from .chessutil import cp_value, fmt_score, numbered, win_pct
from .tactics import NAME, describe_swing, join, line_material, named

LABEL = {"brilliant": "a brilliant move", "great": "a great move", "best": "the best move", "excellent": "an excellent move",
         "good": "a good move", "book": "a book move", "forced": "the only legal move", "inaccuracy": "an inaccuracy",
         "mistake": "a mistake", "blunder": "a blunder", "miss": "a missed win"}
BAD = {"inaccuracy", "mistake", "blunder", "miss"}
TAG_WORD = {"fork": "a fork", "pin": "a pin", "skewer": "a skewer", "discovered": "a discovered attack", "double-check": "a double check",
            "removes-defender": "removing a defender", "trapped": "a trapped piece", "sacrifice": "a sacrifice", "promotion": "promotion"}


def idea(board: chess.Board, score: dict, pv: list[str]) -> dict | None:
    """Why a line is good for the side to move: forced mate, material, or a tactical motif."""
    if not pv:
        return None
    us = board.turn
    b, found = board.copy(stack=False), None
    for i, u in enumerate(pv[:7]):
        m = chess.Move.from_uci(u)
        if not b.is_legal(m):
            break
        if b.turn == us and not found:
            found = next(({**x, "ply": i} for x in tactics.motifs(b, m) if x["tag"] not in ("wins-material", "sacrifice")), None)
        b.push(m)
    mate = score.get("mate")
    if mate and (mate > 0) == us:
        return {"tag": "mate", "mate": abs(mate), "motif": found, "swing": None, "plies": min(len(pv), 2 * abs(mate) - 1), "squares": []}
    mat = line_material(board, pv, us)
    swing = describe_swing(mat["won"], mat["lost"]) if mat["net"] >= 1 else None
    if swing:
        early = found if found and found["ply"] < mat["plies"] else None
        return {"tag": early["tag"] if early else "material", "motif": early, "swing": swing, "net": mat["net"], "plies": mat["plies"],
                "squares": early["squares"] if early else []}
    if found and found["ply"] == 0:
        return {"tag": found["tag"], "motif": found, "swing": None, "net": 0, "plies": 1, "squares": found["squares"]}
    return None


def _cap(s: str) -> str:
    if re.match(r"[a-h][x1-8]", s):  # a pawn move such as exd5 keeps its lower-case file
        return s
    return s[:1].upper() + s[1:]


def explain(board: chess.Board, move: chess.Move, cls: str, lines: list[dict], after: dict, book: str | None = None) -> dict:
    """
    board  : position before the move        lines : engine candidates there (White's point of view)
    after  : best engine line after the move  book  : opening name if the move is known theory
    """
    us, side = board.turn, "White" if board.turn else "Black"
    opp = "Black" if us else "White"
    san = board.san(move)
    pos = board.copy(stack=False)
    pos.push(move)
    best = lines[0]
    best_move = chess.Move.from_uci(best["pv"][0]) if best["pv"] else move
    best_san = board.san(best_move)
    is_best = best_move == move
    played_line = [move.uci(), *after["pv"]]
    wb, wa = win_pct(best, us), win_pct(after, us)

    B, I, A, tags, squares = [], [], [], [], []

    def say(text, basis, levels="BIA"):
        for ch, bucket in (("B", B), ("I", I), ("A", A)):
            if ch in levels:
                bucket.append({"text": _cap(text), "basis": basis})

    mine = tactics.motifs(board, move)
    their_threat = tactics.threat(board)              # what the opponent threatened before the move
    reply = idea(pos, after, after["pv"])             # how the opponent profits from it
    chance = idea(board, best, best["pv"])            # what the engine's choice achieves
    played_mat = line_material(board, played_line, us)
    lost = describe_swing(played_mat["lost"], played_mat["won"]) if played_mat["net"] <= -1 else None
    won = describe_swing(played_mat["won"], played_mat["lost"]) if played_mat["net"] >= 1 else None
    loose_before, loose_after = tactics.en_prise(board, us), tactics.en_prise(pos, us)

    if cls == "book":
        say(f"{san} is a known opening move" + (f": {book}." if book and book != "known theory" else ", played often by masters."), "engine")
        for g in positional.gains(board, move, us)[:2]:
            say(f"It {g['text']}.", "heuristic")
        if not is_best and best["pv"]:
            say(f"Stockfish's first choice is {best_san} ({fmt_score(best, us)}); the played move is {fmt_score(after, us)}.", "engine", "A")
    elif cls == "forced":
        say(f"{san} is the only legal move, so there was nothing to choose.", "tactic")
        if reply and reply["swing"]:
            say(f"{opp} still wins {reply['swing']} with {numbered(pos, after['pv'], min(5, reply['plies']))}.", "engine", "IA")
    elif cls in BAD:
        _explain_bad(**locals())
    else:
        _explain_good(**locals())

    if cls not in ("forced",) and pos.is_checkmate() is False:
        t = tactics.threat(pos) if cls not in BAD else None
        if t and cls != "book":
            say(f"It threatens {t['text']}.", "tactic", "IA")
    if best["pv"]:
        A.append({"text": f"Evaluation for {side}: {fmt_score(best, us)} before the move with best play, {fmt_score(after, us)} after it "
                          f"(winning chances {wb:.0f}% to {wa:.0f}%).", "basis": "engine"})
        alts = [f"{board.san(chess.Move.from_uci(l['pv'][0]))} ({fmt_score(l, us)})" for l in lines[:3] if l["pv"] and l["pv"][0] != move.uci()]
        if alts and cls != "forced":
            A.append({"text": f"Alternatives considered at depth {best.get('depth', '?')}: {', '.join(alts)}.", "basis": "engine"})
    plan = positional.plans(pos, us)
    if plan and cls not in BAD and abs(cp_value(after)) < 600:
        A.append({"text": f"Reasonable plans for {side} from here: {'; '.join(plan)}.", "basis": "heuristic"})
    return {
        "headline": f"{san} is {LABEL[cls]}", "beginner": B, "intermediate": I, "advanced": A,
        "tags": sorted(set(tags)), "squares": squares,
        "threat": {"san": their_threat["san"], "uci": their_threat["uci"], "text": their_threat["text"]} if their_threat else None,
        "best_line": numbered(board, best["pv"], 10), "played_line": numbered(board, played_line, 10),
    }


def _explain_bad(board, move, cls, lines, after, us, side, opp, san, pos, best, best_san, wb, wa, tags, squares, say, their_threat,
                 reply, chance, played_mat, lost, loose_before, loose_after, played_line, best_move, **_):
    concrete = False
    mated, had_mate = after.get("mate") is not None and wa < 50, best.get("mate") is not None and wb > 50
    if mated and not (best.get("mate") is not None and wb < 50):
        n = abs(after["mate"])
        say(f"{san} allows a forced checkmate in {n}." if n else f"{san} loses to checkmate.", "engine", "BI")
        say(f"{san} allows forced mate in {n}: {numbered(pos, after['pv'], 12)}.", "engine", "A")
        if after["pv"]:
            first = pos.san(chess.Move.from_uci(after["pv"][0]))
            say(f"The key reply is {first}." if n > 1 else f"{first} is mate.", "engine", "BI")
        tags.append("allowed:mate")
        squares.extend([chess.square_name(pos.king(us))])
        concrete = True
    elif reply and (lost or reply["swing"] and played_mat["net"] < 0):
        what = lost or reply["swing"]
        text = f"It loses {what}."
        motif = reply["motif"]
        first = pos.san(chess.Move.from_uci(after["pv"][0]))
        hung = [s for s in loose_after if s not in loose_before]
        ignored = [s for s in loose_after if s in loose_before]
        target = chess.Move.from_uci(after["pv"][0]).to_square
        say(text, "engine", "BI")
        plain = target in hung and tactics.see(pos, chess.Move.from_uci(after["pv"][0])) >= 2
        if motif and not plain:
            if motif["ply"] == 0:
                say(f"{opp} replies {motif['san']}, which {motif['verb']}.", "tactic")
            else:
                say(f"{opp} replies {first}, and then {motif['text']}.", "tactic")
            tags.append(f"allowed:{motif['tag']}")
            squares.extend(motif["squares"])
        elif target in hung:
            if target == move.to_square:
                say(f"The {NAME[pos.piece_type_at(target)]} can be taken on {tactics.sq(target)} with {first}.", "tactic")
            else:
                guard = "and nothing protects it" if not pos.is_attacked_by(us, target) else "and it is not protected well enough"
                say(f"The move leaves {named(pos, target)} open to {first}, {guard}.", "tactic")
            tags.append("hung-piece")
            squares.append(tactics.sq(target))
        elif target in ignored:
            say(f"{_cap(named(pos, target))} was already under attack and still is, so {first} wins it.", "tactic")
            tags += ["hung-piece", "ignored-threat"]
            squares.append(tactics.sq(target))
        else:
            say(f"The trouble starts with {first}.", "engine", "BI")
            tags.append("allowed:material")
        say(f"The line is {numbered(pos, after['pv'], max(3, min(7, reply['plies'])))}.", "engine", "I")
        say(f"It loses {what}: {numbered(pos, after['pv'], 10)}.", "engine", "A")
        concrete = True

    if had_mate and not (after.get("mate") is not None and wa > 50):
        say(f"There was a forced checkmate in {best['mate'] if us else -best['mate']}, starting with {best_san}.", "engine")
        say(f"The mate runs {numbered(board, best['pv'], 12)}.", "engine", "IA")
        tags.append("missed:mate")
        concrete = True
    elif chance and chance["swing"] and chance["net"] > max(0, played_mat["net"]):
        say(f"{best_san} would have won {chance['swing']}.", "engine", "BI")
        if chance["motif"]:
            say(f"The idea: {chance['motif']['text']}.", "tactic")
            tags.append(f"missed:{chance['motif']['tag']}")
        else:
            tags.append("missed:material")
        say(f"{best_san} would have won {chance['swing']}: {numbered(board, best['pv'], 10)}.", "engine", "A")
        concrete = True
    else:
        why = None
        if their_threat and their_threat["value"] >= 2 and concrete:
            after_best = board.copy(stack=False)
            after_best.push(best_move)
            still = tactics.en_prise(after_best, us) if not after_best.is_checkmate() else {}
            tgt = chess.Move.from_uci(their_threat["uci"]).to_square
            if tgt not in still:
                why = f", which deals with the threat of {their_threat['san']}"
                say(f"{opp} was threatening {their_threat['text']}.", "tactic")
                tags.append("ignored-threat")
        good = positional.gains(board, best_move, us)
        say(f"{best_san} was better{why or ''}.", "engine", "BI")
        if not why and good:
            say(f"That move {good[0]['text']}.", "heuristic")
        say(f"Stockfish prefers {numbered(board, best['pv'], 10)} ({fmt_score(best, us)}).", "engine", "A")
        if not why and chance and chance["motif"]:
            say(f"{chance['motif']['text']}.", "tactic", "IA")

    bad = positional.costs(board, move, us)
    if not concrete:
        if bad:
            say(f"{san} {join(c['text'] for c in bad[:2])}.", "heuristic")
        say("Neither side wins material by force here. Stockfish's preference is positional, so the reasons given are an interpretation."
            if bad else "Neither side wins material by force here, and no single feature explains the drop. Compare the two lines on the board to see how play differs.",
            "engine", "IA")
    elif bad:
        say(f"It also {bad[0]['text']}.", "heuristic", "IA")
    tags += [f"cost:{c['tag']}" for c in bad]
    say(f"In the game line, {numbered(board, played_line, 8)} gives {fmt_score(after, us)}.", "engine", "A")


def _explain_good(board, move, cls, lines, after, us, side, opp, san, pos, best, best_san, is_best, wb, wa, tags, squares, say, mine,
                  their_threat, won, loose_before, loose_after, played_line, **_):
    if pos.is_checkmate():
        say(f"{mine[0]['text']}. The game is over." if mine else f"{san} is checkmate.", "tactic")
        return
    second = next((l for l in lines[1:] if l["pv"]), None)
    said = False
    mate = after.get("mate")
    if mate and wa > 50:
        say(f"{san} leads to a forced checkmate in {abs(mate)}.", "engine")
        said = True
    if cls == "brilliant":
        say(f"{san} gives up material on purpose, and it works.", "tactic", "BI")
        say(f"Stockfish's main line is {numbered(board, played_line, 8)}, and the evaluation stays at {fmt_score(after, us)} for {side}.", "engine", "IA")
        said = True
    if cls == "great" and second:
        say(f"This was the only strong move: everything else gives away a large part of {side}'s chances.", "engine", "BI")
        say(f"The next best move, {board.san(chess.Move.from_uci(second['pv'][0]))}, drops to {fmt_score(second, us)}.", "engine", "IA")
        said = True
    for m in [x for x in mine if x["tag"] != "sacrifice"][:2]:
        say(f"{m['text']}.", "tactic")
        tags.append(f"found:{m['tag']}")
        squares.extend(m["squares"])
        said = True
    if won and not any(m["tag"] == "wins-material" for m in mine):
        say(f"With best play it wins {won}.", "engine", "BI")
        say(f"It wins {won}: {numbered(board, played_line, 10)}.", "engine", "A")
        said = True
    if their_threat and their_threat["value"] >= 2:
        tgt = chess.Move.from_uci(their_threat["uci"]).to_square
        met = (tactics.mate_in_one(pos) is None) if their_threat["tag"] == "mate" else tgt not in loose_after or tgt == move.to_square and move.to_square not in loose_after
        if met:
            say(f"It answers the threat of {their_threat['text']}.", "tactic")
            tags.append("found:defence")
            said = True
    gains = positional.gains(board, move, us)
    for g in gains[: 1 if said else 2]:
        say(f"It {g['text']}.", "heuristic", "IA" if said else "BIA")
        said = True
    cap = tactics.captured_piece(board, move)
    if not said and cap:
        say(f"It exchanges on {tactics.sq(move.to_square)}, and the material stays level.", "tactic")
        said = True
    if not said:
        say("It keeps the position under control. There is no single tactical point; the engine simply finds nothing clearly better.", "engine")
    if not is_best and cls in ("excellent", "good"):
        say(f"{best_san} was slightly more accurate.", "engine", "BI")
        say(f"Slightly more accurate was {numbered(board, best['pv'], 8)} ({fmt_score(best, us)}).", "engine", "A")
    else:
        say(f"The expected continuation is {numbered(board, played_line, 10)}.", "engine", "A")
