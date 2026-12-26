"""PGN <-> the JSON variation tree shared with the frontend.

Tree node: {"u": uci, "s": san, "c": comment, "n": [nags], "sh": [{"f","t"?,"b"}], "k": [children]}
The first child is the main line. The root has no "u".
"""
from __future__ import annotations

import datetime as dt
import io
import re

import chess
import chess.pgn

BRUSH = {"G": "green", "R": "red", "Y": "yellow", "B": "blue"}
SHAPES = re.compile(r"\[%(cal|csl)\s+([^\]]*)\]")
COMMANDS = re.compile(r"\[%[^\]]*\]")
MAX_NODES = 6000


def _comment_text(node) -> str:
    return " ".join(node.comments)


def _parse_comment(text: str):
    shapes = []
    for kind, body in SHAPES.findall(text):
        for item in body.split(","):
            item = item.strip()
            if len(item) >= 3 and item[0] in BRUSH and re.fullmatch(r"([a-h][1-8]){1,2}", item[1:]):
                shapes.append({"f": item[1:3], "b": BRUSH[item[0]], **({"t": item[3:5]} if len(item) == 5 else {})})
    return COMMANDS.sub("", text).strip(), shapes


def node_to_tree(root: chess.pgn.GameNode) -> tuple[dict, bool]:
    """Iterative (deep games would overflow recursion). Returns (tree, has_annotations)."""
    text, shapes = _parse_comment(_comment_text(root))
    tree = {"k": []}
    if text:
        tree["c"] = text
    if shapes:
        tree["sh"] = shapes
    rich, count, stack = bool(text or shapes), 0, [(root, tree, root.board())]
    while stack:
        node, out, board = stack.pop()
        rich |= len(node.variations) > 1
        for v in node.variations:
            count += 1
            if count > MAX_NODES:
                return tree, rich
            child = {"u": v.move.uci(), "s": board.san(v.move), "k": []}
            text, shapes = _parse_comment(_comment_text(v))
            if text:
                child["c"] = text
            if shapes:
                child["sh"] = shapes
            if v.nags:
                child["n"] = sorted(v.nags)
            rich |= bool(text or shapes or v.nags)
            out["k"].append(child)
            b = board.copy(stack=False)
            b.push(v.move)
            stack.append((v, child, b))
    return tree, rich


def _write_comment(n: dict) -> str:
    rev = {v: k for k, v in BRUSH.items()}
    arrows = ",".join(rev.get(s["b"], "G") + s["f"] + s["t"] for s in n.get("sh", []) if s.get("t"))
    squares = ",".join(rev.get(s["b"], "G") + s["f"] for s in n.get("sh", []) if not s.get("t"))
    return " ".join(x for x in (n.get("c", "").replace("{", "(").replace("}", ")"), f"[%csl {squares}]" if squares else "", f"[%cal {arrows}]" if arrows else "") if x)


def tree_to_pgn(tree: dict, fen: str, headers: dict, variant="standard", clocks=None) -> str:
    game = chess.pgn.Game()
    for k in ("Event", "Site", "Date", "Round", "White", "Black", "Result"):
        game.headers[k] = str(headers.get(k) or {"Date": "????.??.??", "Result": "*"}.get(k, "?"))
    for k, v in headers.items():
        if v not in (None, "") and re.fullmatch(r"[A-Za-z0-9_]+", k):
            game.headers[k] = str(v).replace("\n", " ")
    board = chess.Board(fen, chess960=variant == "chess960")
    if fen != chess.STARTING_FEN or variant == "chess960":
        game.setup(board)
    game.comments = [c for c in [_write_comment(tree)] if c]
    stack, main = [(tree, game, 0, True)], None
    while stack:
        src, node, depth, on_main = stack.pop()
        board = node.board()
        made = []
        for i, ch in enumerate(src.get("k", [])):
            m = board.parse_uci(ch["u"])
            v = node.add_variation(m, comment=_write_comment(ch), nags=set(ch.get("n", [])))
            if clocks and on_main and i == 0 and depth < len(clocks) and clocks[depth] is not None:
                v.set_clock(clocks[depth])
            made.append((ch, v, depth + 1, on_main and i == 0))
        stack.extend(made)
    return str(game)


def line_tree(moves: list[str], fen: str, variant="standard") -> dict:
    b = chess.Board(fen, chess960=variant == "chess960")
    root = cur = {"k": []}
    for u in moves:
        m = b.parse_uci(u)
        n = {"u": m.uci(), "s": b.san(m), "k": []}
        b.push(m)
        cur["k"].append(n)
        cur = n
    return root


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _when(h) -> float | None:
    date, time_ = h.get("UTCDate") or h.get("Date", ""), h.get("UTCTime", "12:00:00")
    try:
        return dt.datetime.strptime(f"{date} {time_}", "%Y.%m.%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
    except ValueError:
        y = _int(date[:4])
        return dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp() if y and y > 1 else None


def read_games(text: str, limit: int = 5000, positions: bool = False):
    """Yield (game dict | None, error | None) for each game in a PGN. `positions`: also accept a position without moves."""
    handle = io.StringIO(text.lstrip("\ufeff"))
    for _ in range(limit):
        try:
            g = chess.pgn.read_game(handle)
        except Exception as e:  # malformed input must not abort the rest of the file
            yield None, str(e)
            continue
        if g is None:
            return
        h = g.headers
        variant = (h.get("Variant") or "Standard").lower()
        if variant not in ("standard", "from position", "chess960", "fischerandom", "chess 960"):
            yield None, f"{h.get('White')} vs {h.get('Black')}: the variant {h.get('Variant')} is not supported"
            continue
        moves = [m.uci() for m in g.mainline_moves()]
        if not moves and not (positions and ("FEN" in h or g.comments or h.get("Event", "?") != "?")):
            yield None, f"{h.get('White', '?')} vs {h.get('Black', '?')}: no moves" + (f" ({g.errors[0]})" if g.errors else "")
            continue
        board = g.board()
        if board.status() != chess.STATUS_VALID:
            yield None, "illegal starting position"
            continue
        clocks = [n.clock() for n in g.mainline()]
        tree, rich = node_to_tree(g)
        tc = re.fullmatch(r"(\d+)(?:\+(\d+))?", h.get("TimeControl", ""))
        yield {
            "variant": "chess960" if board.chess960 else "standard", "initial_fen": board.fen(), "moves": moves,
            "clocks": clocks if any(c is not None for c in clocks) else None, "white": h.get("White", "?"), "black": h.get("Black", "?"),
            "white_elo": _int(h.get("WhiteElo")), "black_elo": _int(h.get("BlackElo")), "result": h.get("Result", "*"),
            "termination": h.get("Termination"), "tc_initial": int(tc[1]) if tc else None, "tc_increment": int(tc[2] or 0) if tc else None,
            "event": h.get("Event"), "site": h.get("Site"), "played_at": _when(h), "tree": tree if rich else None,
            "link": h.get("Link") or (h.get("Site") if "lichess.org/" in h.get("Site", "") else None), "errors": len(g.errors),
        }, None
