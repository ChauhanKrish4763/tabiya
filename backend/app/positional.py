"""Heuristic positional features. These are descriptive, not proof: callers must label them as such."""
from __future__ import annotations

import chess

from .tactics import NAME, join, sq

FILES = chess.BB_FILES
CENTER = [chess.D4, chess.E4, chess.D5, chess.E5]


def _files_near(f):
    return [x for x in (f - 1, f, f + 1) if 0 <= x < 8]


def pawn_structure(board: chess.Board, color: bool) -> dict[str, list[int]]:
    mine, theirs = board.pieces(chess.PAWN, color), board.pieces(chess.PAWN, not color)
    out = {"doubled": [], "isolated": [], "passed": [], "backward": []}
    step = 1 if color else -1
    by_file = {f: [s for s in mine if chess.square_file(s) == f] for f in range(8)}
    for s in mine:
        f, r = chess.square_file(s), chess.square_rank(s)
        if len(by_file[f]) > 1 and s != max(by_file[f], key=lambda x: chess.square_rank(x) * step):
            out["doubled"].append(s)
        neighbours = [p for g in (f - 1, f + 1) if 0 <= g < 8 for p in by_file[g]]
        if not neighbours:
            out["isolated"].append(s)
        ahead = [p for p in theirs if chess.square_file(p) in _files_near(f) and (chess.square_rank(p) - r) * step > 0]
        if not ahead:
            out["passed"].append(s)
        elif neighbours and all((chess.square_rank(p) - r) * step > 0 for p in neighbours):
            stop = s + 8 * step
            if any(stop in board.attacks(p) for p in theirs) and not any(chess.square_file(p) == f for p in ahead):
                out["backward"].append(s)
    return out


def king_safety(board: chess.Board, color: bool) -> dict:
    k = board.king(color)
    f, r, step = chess.square_file(k), chess.square_rank(k), 1 if color else -1
    shield, open_files = 0, []
    pawns = board.pieces(chess.PAWN, color)
    for g in _files_near(f):
        if any(chess.square_file(p) == g and 0 < (chess.square_rank(p) - r) * step <= 2 for p in pawns):
            shield += 1
        if not any(chess.square_file(p) == g for p in pawns):
            open_files.append(g)
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[k])
    attackers = {a for z in zone for a in board.attackers(not color, z) if board.piece_type_at(a) not in (chess.PAWN, chess.KING)}
    queens = bool(board.pieces(chess.QUEEN, not color))
    danger = (len(attackers) * 2 + len(open_files) + (3 - shield)) if queens else len(attackers)
    return {"shield": shield, "open_files": open_files, "attackers": sorted(attackers), "danger": danger}


def outposts(board: chess.Board, color: bool) -> list[int]:
    step, theirs = 1 if color else -1, board.pieces(chess.PAWN, not color)
    out = []
    for t in (chess.KNIGHT, chess.BISHOP):
        for s in board.pieces(t, color):
            f, r = chess.square_file(s), chess.square_rank(s)
            if not 3 <= (r if color else 7 - r) <= 5:
                continue
            guarded = any(board.piece_type_at(a) == chess.PAWN for a in board.attackers(color, s))
            chased = any(abs(chess.square_file(p) - f) == 1 and (chess.square_rank(p) - r) * step > 0 for p in theirs)
            if guarded and not chased:
                out.append(s)
    return out


def features(board: chess.Board, color: bool) -> dict:
    ps = pawn_structure(board, color)
    home = chess.BB_RANK_1 if color else chess.BB_RANK_8
    minors = int(board.occupied_co[color]) & (int(board.knights) | int(board.bishops)) & int(home)
    k = board.king(color)
    rooks = board.pieces(chess.ROOK, color)
    my_pawn_files = {chess.square_file(p) for p in board.pieces(chess.PAWN, color)}
    mobility = 0
    for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        for s in board.pieces(t, color):
            mobility += len(chess.SquareSet(int(board.attacks(s)) & ~int(board.occupied_co[color])))
    return {
        **ps, "king": king_safety(board, color), "outposts": outposts(board, color),
        "undeveloped": list(chess.SquareSet(minors)),
        "castled": chess.square_file(k) in (1, 2, 6) and chess.square_rank(k) == (0 if color else 7),
        "rights": board.has_castling_rights(color),
        "bishop_pair": len(board.pieces(chess.BISHOP, color)) >= 2,
        "open_rooks": [r for r in rooks if chess.square_file(r) not in my_pawn_files],
        "center": [s for s in CENTER if board.color_at(s) == color and board.piece_type_at(s) == chess.PAWN],
        "mobility": mobility,
    }


def _new(a, b, key):
    return [s for s in b[key] if s not in a[key]]


def gains(board: chess.Board, move: chess.Move, color: bool) -> list[dict]:
    """Positional things `move` achieves for the mover."""
    after = board.copy(stack=False)
    after.push(move)
    a, b = features(board, color), features(after, color)
    oa, ob = features(board, not color), features(after, not color)
    piece, to, out = board.piece_type_at(move.from_square), move.to_square, []

    def add(tag, text, squares=()):
        out.append({"tag": tag, "text": text, "squares": [sq(s) for s in squares]})

    if board.is_castling(move):
        add("king-safety", "castles, moving the king to safety and bringing a rook into play", [after.king(color)])
    if piece in (chess.KNIGHT, chess.BISHOP) and len(b["undeveloped"]) < len(a["undeveloped"]):
        c = [s for s in after.attacks(to) if s in CENTER]
        add("development", f"develops the {NAME[piece]}" + (f", eyeing {join(sq(s) for s in c)}" if c else ""), [to])
    if _new(a, b, "outposts"):
        add("outpost", f"puts the {NAME[piece]} on {sq(to)}, where no enemy pawn can chase it away", [to])
    if _new(a, b, "passed"):
        add("passed-pawn", f"creates a passed pawn on {join(sq(s) for s in _new(a, b, 'passed'))}", _new(a, b, "passed"))
    if _new(a, b, "center"):
        add("center", f"claims central space with a pawn on {sq(to)}", [to])
    if piece == chess.ROOK and to in b["open_rooks"] and chess.square_file(to) != chess.square_file(move.from_square):
        full = not any(chess.square_file(p) == chess.square_file(to) for p in after.pieces(chess.PAWN, not color))
        add("open-file", f"puts the rook on the {'open' if full else 'half-open'} {chess.FILE_NAMES[chess.square_file(to)]}-file", [to])
    if board.is_capture(move):
        for key, word in (("doubled", "doubled"), ("isolated", "isolated")):
            n = _new(oa, ob, key)
            if n:
                add("structure", f"leaves the opponent with {'an' if word[0] == 'i' and len(n) == 1 else 'a' if len(n) == 1 else ''} {word} pawn{'s' if len(n) > 1 else ''} on {join(sq(s) for s in n)}".replace("  ", " "), n)
    if ob["king"]["danger"] >= oa["king"]["danger"] + 2:
        add("attack", "adds pressure around the enemy king", [after.king(not color)])
    if not out and piece not in (chess.PAWN, chess.KING) and b["mobility"] >= a["mobility"] + 4:
        add("activity", f"makes the {NAME[piece]} more active", [to])
    return out


def costs(board: chess.Board, move: chess.Move, color: bool) -> list[dict]:
    """Positional drawbacks `move` creates for the mover."""
    after = board.copy(stack=False)
    after.push(move)
    a, b = features(board, color), features(after, color)
    piece, to, out = board.piece_type_at(move.from_square), move.to_square, []

    def add(tag, text, squares=()):
        out.append({"tag": tag, "text": text, "squares": [sq(s) for s in squares]})

    if a["rights"] and not b["rights"] and not board.is_castling(move) and not a["castled"]:
        add("king-safety", "gives up the right to castle", [after.king(color)])
    if b["king"]["shield"] < a["king"]["shield"] and piece == chess.PAWN:
        add("king-safety", f"loosens the pawns in front of the king on {sq(after.king(color))}", [move.from_square, after.king(color)])
    for key, word in (("isolated", "isolated"), ("backward", "backward"), ("doubled", "doubled")):
        n = _new(a, b, key)
        if n:
            add("structure", f"leaves {'an' if word[0] == 'i' else 'a'} {word} pawn on {sq(n[0])}" if len(n) == 1
                else f"leaves {word} pawns on {join(sq(s) for s in n)}", n)
    lost = [s for s in a["passed"] if s not in b["passed"] and s != move.from_square]
    if lost:
        add("passed-pawn", f"gives up the passed pawn on {sq(lost[0])}", lost)
    if len(b["undeveloped"]) >= 2 and piece not in (chess.KNIGHT, chess.BISHOP) and not board.is_castling(move) \
            and board.fullmove_number <= 15 and piece != chess.PAWN:
        add("development", f"spends time while {join(f'the {NAME[board.piece_type_at(s)]} on {sq(s)}' for s in b['undeveloped'][:2])} "
                           f"{'are' if len(b['undeveloped']) > 1 else 'is'} still undeveloped", b["undeveloped"])
    if piece != chess.KING and b["mobility"] <= a["mobility"] - 5:
        add("activity", f"makes the {NAME[piece]} less active on {sq(to)}", [to])
    if a["bishop_pair"] and not b["bishop_pair"]:
        add("bishop-pair", "gives up the bishop pair", [to])
    return out


def weaknesses(board: chess.Board, color: bool) -> list[dict]:
    """Static weaknesses of one side, used by the position explorer and the weak-pawn exercises."""
    f, side, out = features(board, color), "White" if color else "Black", []
    for key, note in (("isolated", "no neighbouring pawn can defend it"), ("backward", "it cannot advance safely or be protected by a pawn"),
                      ("doubled", "it cannot protect the pawn in front of it")):
        for s in f[key]:
            out.append({"tag": key, "text": f"{side}'s pawn on {sq(s)} is {key}: {note}.", "squares": [sq(s)]})
    k = f["king"]
    if k["open_files"] and board.pieces(chess.QUEEN, not color):
        out.append({"tag": "king-safety", "text": f"{side}'s king has no pawn on the {join(chess.FILE_NAMES[x] for x in k['open_files'])}-file"
                    f"{'s' if len(k['open_files']) > 1 else ''} near it.", "squares": [sq(board.king(color))]})
    return out


def plans(board: chess.Board, color: bool) -> list[str]:
    """Plans that follow directly from structure. Empty when nothing clear-cut applies."""
    me, them, out = features(board, color), features(board, not color), []
    step = 1 if color else -1
    adv = [s for s in me["passed"] if (chess.square_rank(s) if color else 7 - chess.square_rank(s)) >= 3]
    if adv:
        s = max(adv, key=lambda x: chess.square_rank(x) * step)
        out.append(f"advance and support the passed pawn on {sq(s)}")
    weak = them["isolated"] + them["backward"]
    if weak:
        out.append(f"put pressure on the weak pawn on {sq(weak[0])}")
    for f in range(8):
        if not any(chess.square_file(p) == f for p in board.pieces(chess.PAWN, True) | board.pieces(chess.PAWN, False)) \
                and board.pieces(chess.ROOK, color) and not any(chess.square_file(r) == f for r in board.pieces(chess.ROOK, color)):
            out.append(f"bring a rook to the open {chess.FILE_NAMES[f]}-file")
            break
    if len(me["undeveloped"]) >= 2 and board.fullmove_number <= 14:
        out.append("finish developing the minor pieces")
    if not me["castled"] and me["rights"] and board.fullmove_number <= 14:
        out.append("get the king castled")
    return out[:3]
