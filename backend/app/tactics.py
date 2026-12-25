"""Deterministic tactical analysis: exchanges, threats, motifs and material along a line.

Everything returned here is verifiable on the board (legal moves, static exchange evaluation), so the
explanation layer may present it as fact, unlike the heuristics in positional.py.
"""
from __future__ import annotations

import chess

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}
NAME = {t: chess.piece_name(t) for t in chess.PIECE_TYPES}
SLIDERS = (chess.BISHOP, chess.ROOK, chess.QUEEN)
DIRS = {chess.BISHOP: ((1, 1), (1, -1), (-1, 1), (-1, -1)), chess.ROOK: ((1, 0), (-1, 0), (0, 1), (0, -1))}
DIRS[chess.QUEEN] = DIRS[chess.BISHOP] + DIRS[chess.ROOK]


def sq(s) -> str:
    return chess.square_name(s)


def named(board: chess.Board, s: int, article="the") -> str:
    return f"{article} {NAME[board.piece_type_at(s)]} on {sq(s)}"


def join(items) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def material(board: chess.Board, color: bool) -> int:
    return sum(VAL[t] * (len(board.pieces(t, color)) - len(board.pieces(t, not color))) for t in VAL if t != chess.KING)


def captured_piece(board: chess.Board, move: chess.Move) -> int | None:
    if board.is_en_passant(move):
        return chess.PAWN
    return board.piece_type_at(move.to_square) if board.is_capture(move) else None


def _best_recapture(board: chess.Board, target: int) -> int:
    """Most the side to move can win by capturing on `target` (never negative: capturing is optional)."""
    best = None
    for m in board.generate_legal_captures(to_mask=chess.BB_SQUARES[target]):
        v = VAL[board.piece_type_at(m.from_square)]
        if best is None or v < best[0]:
            best = (v, m)
    if best is None:
        return 0
    gain = VAL[board.piece_type_at(target)] if board.piece_at(target) else 1
    after = board.copy(stack=False)
    after.push(best[1])
    return max(0, gain - _best_recapture(after, target))


def see(board: chess.Board, move: chess.Move) -> int:
    """Static exchange evaluation of a legal move, in pawns, for the side making it."""
    cap = captured_piece(board, move)
    gain = (VAL[cap] if cap else 0) + (VAL[move.promotion] - 1 if move.promotion else 0)
    after = board.copy(stack=False)
    after.push(move)
    return gain - _best_recapture(after, move.to_square)


def flipped(board: chess.Board) -> chess.Board | None:
    """The same position with the other side to move, or None if that would be illegal."""
    if board.is_check():
        return None
    b = board.copy(stack=False)
    b.push(chess.Move.null())
    return b


def winning_captures(board: chess.Board) -> list[tuple[int, chess.Move]]:
    out = {}
    for m in board.generate_legal_captures():
        v = see(board, m)
        if v > 0 and (m.to_square not in out or v > out[m.to_square][0]):
            out[m.to_square] = (v, m)
    return sorted(out.values(), key=lambda x: -x[0])


def en_prise(board: chess.Board, color: bool) -> dict[int, int]:
    """Squares of `color`'s pieces the opponent could win by capturing, with the value won."""
    b = board if board.turn != color else flipped(board)
    return {m.to_square: v for v, m in winning_captures(b)} if b else {}


def mate_in_one(board: chess.Board) -> chess.Move | None:
    return next((m for m in board.legal_moves if board.gives_checkmate(m)), None)


def threat(board: chess.Board) -> dict | None:
    """What the side NOT to move would do if the other side passed."""
    b = flipped(board)
    if b is None:
        return None
    m = mate_in_one(b)
    if m:
        return {"tag": "mate", "uci": m.uci(), "san": b.san(m), "value": 100, "text": f"{b.san(m)}, which would be checkmate"}
    caps = winning_captures(b)
    if caps:
        v, m = caps[0]
        target = "the pawn en passant" if b.is_en_passant(m) else named(b, m.to_square)
        return {"tag": "capture", "uci": m.uci(), "san": b.san(m), "value": v, "text": f"{b.san(m)}, winning {target}" if v >= VAL.get(captured_piece(b, m), 1) else f"{b.san(m)}, winning material on {sq(m.to_square)}"}
    for m in b.legal_moves:
        if board.piece_type_at(m.from_square) in (chess.KNIGHT, chess.PAWN, chess.QUEEN):
            f = next((x for x in motifs(b, m, deep=False) if x["tag"] == "fork"), None)
            if f:
                return {"tag": "fork", "uci": m.uci(), "san": b.san(m), "value": 3, "text": f"{b.san(m)}, {f['short']}"}
    return None


def _ray(board, start, d):
    f, r = chess.square_file(start) + d[0], chess.square_rank(start) + d[1]
    while 0 <= f < 8 and 0 <= r < 8:
        s = chess.square(f, r)
        if board.piece_at(s):
            yield s
        f, r = f + d[0], r + d[1]


def _alignments(board, slider: int):
    """(kind, front, back) for enemy pieces lined up on a slider's rays."""
    p = board.piece_at(slider)
    for d in DIRS[p.piece_type]:
        hits = []
        for s in _ray(board, slider, d):
            hits.append(s)
            if len(hits) == 2:
                break
        if len(hits) < 2 or any(board.color_at(s) == p.color for s in hits):
            continue
        a, b = (board.piece_type_at(s) for s in hits)
        mine = VAL[p.piece_type]
        if b == chess.KING and a != chess.PAWN:
            yield "pin", hits[0], hits[1]
        elif a not in (chess.PAWN, chess.KING) and VAL[b] > VAL[a] and VAL[b] > mine:
            yield "pin", hits[0], hits[1]
        elif (a == chess.KING or VAL[a] > mine) and b != chess.PAWN and VAL[a] >= VAL[b] and (
                VAL[b] > mine or not board.is_attacked_by(not p.color, hits[1])):
            yield "skewer", hits[0], hits[1]


def _safe_squares(board, s) -> bool:
    """Whether the side to move can move the piece on `s` somewhere without losing material."""
    return any(see(board, m) >= 0 for m in board.generate_legal_moves(from_mask=chess.BB_SQUARES[s]))


def motifs(board: chess.Board, move: chess.Move, deep=True) -> list[dict]:
    """Tactical features created by `move`, most important first."""
    us, them = board.turn, not board.turn
    after = board.copy(stack=False)
    san = board.san(move)
    after.push(move)
    to, frm = move.to_square, move.from_square
    if board.is_castling(move):
        return []
    out: list[dict] = []

    def add(tag, text, squares=(), short=None):
        out.append({"tag": tag, "text": text, "short": short or text, "san": san,
                    "verb": text[len(san) + 1:], "squares": [sq(s) for s in squares]})

    mover = after.piece_type_at(to)
    checkers = list(after.checkers()) if after.is_check() else []
    king = after.king(them)
    if after.is_checkmate():
        kind = "checkmate"
        home = chess.square_rank(king) == (7 if them == chess.BLACK else 0)
        around = [s for s in chess.SquareSet(chess.BB_KING_ATTACKS[king])]
        if any(after.piece_type_at(c) == chess.KNIGHT for c in checkers) and all(after.color_at(s) == them for s in around):
            kind = "smothered mate"
        elif home and any(after.piece_type_at(c) in (chess.ROOK, chess.QUEEN) and chess.square_rank(c) == chess.square_rank(king) for c in checkers):
            kind = "back-rank mate"
        add("mate", f"{san} is {kind}", [to, king])
        return out
    if len(checkers) > 1:
        add("double-check", f"{san} gives double check, so the king has to move", [*checkers, king])
    elif checkers and checkers[0] != to:
        add("discovered", f"{san} uncovers a check from {named(after, checkers[0])}", [checkers[0], king])

    loose = _best_recapture(after, to) if not after.is_checkmate() else 0
    cap = captured_piece(board, move)
    risk = loose - (VAL[cap] if cap else 0)

    # Fork: two or more real targets, by a piece that cannot simply be taken.
    targets = []
    for s in after.attacks(to):
        if after.color_at(s) != them:
            continue
        t = after.piece_type_at(s)
        if t == chess.KING or VAL[t] > VAL[mover] or (t != chess.PAWN and not after.is_attacked_by(them, s)):
            targets.append(s)
    targets.sort(key=lambda s: -VAL[after.piece_type_at(s)])
    if len(targets) >= 2 and mover != chess.KING and loose == 0:
        what = join(named(after, s) for s in targets[:3])
        add("fork", f"{san} forks {what}", [to, *targets], f"forking {what}")

    if mover in SLIDERS and loose == 0:
        for kind, a, b in _alignments(after, to):
            if len(targets) >= 2 and a in targets and b in targets:
                continue
            if kind == "pin":
                add("pin", f"{san} pins {named(after, a)} to {named(after, b)}", [to, a, b], f"pinning {named(after, a)} to {named(after, b)}")
            else:
                add("skewer", f"{san} skewers {named(after, a)}, with {named(after, b)} behind it", [to, a, b],
                    f"skewering {named(after, a)} and {named(after, b)}")

    for t in SLIDERS:  # lines opened for other pieces
        for s in after.pieces(t, us):
            if s == to or s in checkers:
                continue
            for hit in chess.SquareSet(int(after.attacks(s)) & ~int(board.attacks(s)) & int(after.occupied_co[them])):
                ht = after.piece_type_at(hit)
                if ht != chess.KING and frm in chess.SquareSet.between(s, hit) and (
                        VAL[ht] > VAL[t] or ht != chess.PAWN and not after.is_attacked_by(them, hit)):
                    add("discovered", f"{san} uncovers an attack by {named(after, s)} on {named(after, hit)}", [s, hit])

    if move.promotion:
        add("promotion", f"{san} promotes to a {NAME[move.promotion]}", [to])
    gain = see(board, move)
    if cap and gain > 0:
        if loose == 0:
            add("wins-material", f"{san} takes the {NAME[cap]} on {sq(to)} for nothing", [to], f"taking a free {NAME[cap]}")
        else:
            mine = board.piece_type_at(frm)
            swap = VAL[cap] > VAL[mine] and gain == VAL[cap] - VAL[mine]
            add("wins-material", f"{san} wins the {NAME[cap]} on {sq(to)} for a {NAME[mine]}" if swap else f"{san} wins material on {sq(to)}", [to])
        if deep:  # was the captured piece holding something else?
            before_loose = {m.to_square for _, m in winning_captures(board)}
            again = flipped(after)
            for v, m in winning_captures(again) if again else ():
                if m.to_square not in before_loose and m.to_square != to and board.piece_at(to) and m.to_square in board.attacks(to):
                    add("removes-defender", f"{san} removes the defender of {named(after, m.to_square)}", [to, m.to_square])
                    break
    if deep and risk >= 2:
        add("sacrifice", f"{san} offers the {NAME[mover]}" + (f" for a {NAME[cap]}" if cap else ""), [to])
    if deep and not checkers:
        for s in after.attacks(to):
            t = after.piece_type_at(s)
            if after.color_at(s) == them and t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) and VAL[t] >= VAL[mover]:
                if s in en_prise(after, them) and not _safe_squares(after, s) and s not in {m.to_square for _, m in winning_captures(board)}:
                    add("trapped", f"{san} attacks {named(after, s)}, which has no safe square", [to, s], f"trapping {named(after, s)}")
                    break
    return out


def is_sacrifice(board: chess.Board, move: chess.Move) -> bool:
    """A piece (not just a pawn) is offered: after the move the opponent can win at least two pawns net."""
    after = board.copy(stack=False)
    cap = captured_piece(board, move)
    already = max(en_prise(board, board.turn).values(), default=0)
    after.push(move)
    if after.is_checkmate():
        return False
    best = 0
    for v, m in winning_captures(after):
        if after.piece_type_at(m.to_square) != chess.PAWN:
            best = max(best, v)
    net = best - (VAL[cap] if cap else 0)
    # Leaving something that was already lost is not a sacrifice unless the move itself puts more at stake.
    return net >= 2 and (best > already or _best_recapture(after, move.to_square) - (VAL[cap] if cap else 0) >= 2)


def line_material(board: chess.Board, ucis, color: bool, limit: int = 12) -> dict:
    """Follow a line until exchanges settle. Returns net material and what each side captured."""
    b = board.copy(stack=False)
    start = material(b, color)
    won, lost, best = [], [], {"net": 0, "won": [], "lost": [], "plies": 0}
    moves = [chess.Move.from_uci(u) if isinstance(u, str) else u for u in ucis[:limit]]
    for i, m in enumerate(moves):
        if not b.is_legal(m):
            break
        cap = captured_piece(b, m)
        if cap:
            (won if b.turn == color else lost).append(cap)
        if m.promotion:
            (won if b.turn == color else lost).append(-m.promotion)
        b.push(m)
        nxt = moves[i + 1] if i + 1 < len(moves) and b.is_legal(moves[i + 1]) else None
        if nxt is not None:
            settled = not b.is_capture(nxt) and not nxt.promotion
        else:
            settled = not (cap and _best_recapture(b, m.to_square) > 0)
        if settled:
            best = {"net": material(b, color) - start, "won": won[:], "lost": lost[:], "plies": i + 1}
    return best


def finish_exchange(board: chess.Board, moves: list[chess.Move]) -> list[chess.Move]:
    """Puzzle lines stop on the winning capture. Add the recaptures still to come, so the material count is honest."""
    b, out = board.copy(stack=False), list(moves)
    cap = False
    for m in moves:
        cap = b.is_capture(m)
        b.push(m)
    while cap and _best_recapture(b, out[-1].to_square) > 0:
        m = min(b.generate_legal_captures(to_mask=chess.BB_SQUARES[out[-1].to_square]), key=lambda x: VAL[b.piece_type_at(x.from_square)])
        out.append(m)
        b.push(m)
    return out


def describe_swing(won: list[int], lost: list[int]) -> str | None:
    """'a knight for a pawn', 'the exchange', ... from the winner's side; None if it is an even trade."""
    norm = lambda l: sorted((abs(p) if p > 0 else p for p in l), key=lambda p: -VAL[abs(p)])
    w, l = norm(won), norm(lost)
    minor = lambda p: "m" if p in (2, 3) else p
    for p in list(w):
        q = next((x for x in l if minor(x) == minor(p)), None)
        if q is not None:
            w.remove(p)
            l.remove(q)
    promo = [p for p in w if p < 0]
    w = [p for p in w if p > 0]
    l = [p for p in l if p > 0]

    def words(ps):
        parts = []
        for t in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
            n = ps.count(t)
            if n:
                parts.append(f"a {NAME[t]}" if n == 1 else f"{ {2: 'two', 3: 'three', 4: 'four'}.get(n, n) } {NAME[t]}s")
        return join(parts)
    if promo and not w:
        return "a new " + NAME[-promo[0]]
    if not w:
        return None
    if w == [chess.ROOK] and len(l) == 1 and minor(l[0]) == "m":
        return "the exchange (a rook for a minor piece)"
    return words(w) + (f" for {words(l)}" if l else "")
