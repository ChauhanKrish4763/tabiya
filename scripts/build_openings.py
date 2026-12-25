"""Build data/openings.db from open Lichess data.

Sources: chess-openings names (CC0), rated games (CC0), broadcast games (CC BY-SA 4.0).
Positions are counted by streaming the *sorted* opening sequences, so memory stays flat however many games are used:
  games -> one line per game -> external `sort` -> walk the implicit prefix tree with a stack.
"""
from __future__ import annotations

import csv
import heapq
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import chess
import zstandard

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.chessutil import zkey  # noqa: E402

DL, OUT = ROOT / "data/downloads", ROOT / "data/openings.db"
DEPTH = 24
NOISE = re.compile(r"\{[^}]*\}|\([^)]*\)|\$\d+|\d+\.+|[?!]+|1-0|0-1|1/2-1/2|\*")
HEAD = re.compile(r'\[(\w+) "([^"]*)"\]')
RES = {"1-0": "w", "1/2-1/2": "d", "0-1": "b"}


def games(path):
    """(headers, movetext) pairs. A truncated download simply ends early."""
    h = {}
    with open(path, "rb") as f:
        text = io.TextIOWrapper(zstandard.ZstdDecompressor(max_window_size=2 ** 31).stream_reader(f), encoding="utf-8", errors="replace")
        try:
            for line in text:
                if line[0] == "[":
                    m = HEAD.match(line)
                    if m:
                        h[m[1]] = m[2]
                elif line[0] == "1":
                    yield h, line
                    h = {}
                elif line.strip() == "" and h.get("_done"):
                    h = {}
        except (zstandard.ZstdError, EOFError):
            return


def elo(h, k):
    v = h.get(k, "")
    return int(v) if v.isdigit() else 0


def main():
    t0, tmp = time.time(), ROOT / "data/build"
    tmp.mkdir(exist_ok=True)
    raw, srt = tmp / "lines.txt", tmp / "sorted.txt"
    counts, top = {"masters": 0, "players": 0}, []
    with open(raw, "w") as out:
        for p in sorted(DL.glob("lichess_db_broadcast_*.pgn.zst")):
            for h, text in games(p):
                w, b, r = elo(h, "WhiteElo"), elo(h, "BlackElo"), RES.get(h.get("Result"))
                if h.get("WhiteTitle") == "BOT" or h.get("BlackTitle") == "BOT" or max(w, b) >= 2900:
                    continue  # engine tournaments are broadcast too, and are not master play
                if not r or min(w, b) < 2200 or h.get("Variant", "Standard") != "Standard" or "FEN" in h:
                    continue
                mv = NOISE.sub(" ", text).split()
                if len(mv) < 10:
                    continue
                out.write(" ".join(mv[:DEPTH]) + f"\t0{r}\n")
                counts["masters"] += 1
                item = (w + b, counts["masters"], h.get("White"), h.get("Black"), w, b, h["Result"], (h.get("UTCDate") or h.get("Date") or "")[:4],
                        h.get("BroadcastName") or h.get("Event"), " ".join(mv))
                (heapq.heappush if len(top) < 12000 else heapq.heappushpop)(top, item)
            print(p.name, counts, f"{time.time() - t0:.0f}s", flush=True)
        for p in DL.glob("rated_part*.pgn.zst"):
            for h, text in games(p):
                ev, r = h.get("Event", ""), RES.get(h.get("Result"))
                if not r or "ullet" in ev or "FEN" in h or h.get("WhiteTitle") == "BOT" or h.get("BlackTitle") == "BOT":
                    continue
                avg = (elo(h, "WhiteElo") + elo(h, "BlackElo")) / 2
                mv = NOISE.sub(" ", text[:4000]).split()[:DEPTH]
                if avg < 600 or len(mv) < 8:
                    continue
                band = 1 if avg < 1400 else 2 if avg < 1800 else 3 if avg < 2200 else 4
                out.write(" ".join(mv) + f"\t{band}{r}\n")
                counts["players"] += 1
            print(p.name, counts, f"{time.time() - t0:.0f}s", flush=True)
    subprocess.run(["sort", "-S", "300M", "-T", str(tmp), "-o", str(srt), str(raw)], env={**os.environ, "LC_ALL": "C"}, check=True)
    raw.unlink()

    new = OUT.with_suffix(".new")
    new.unlink(missing_ok=True)
    con = sqlite3.connect(new)
    con.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
      CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
      CREATE TABLE names(key INTEGER PRIMARY KEY, eco TEXT, name TEXT, moves TEXT);
      CREATE TABLE moves(key INTEGER, uci TEXT, src INTEGER, w INTEGER, d INTEGER, b INTEGER, PRIMARY KEY(key,uci,src)) WITHOUT ROWID;
      CREATE TABLE library(id INTEGER PRIMARY KEY, white TEXT, black TEXT, white_elo INTEGER, black_elo INTEGER, result TEXT, year TEXT, event TEXT,
        eco TEXT, opening TEXT, moves TEXT, plies INTEGER, famous TEXT);
      CREATE TABLE library_positions(key INTEGER, game_id INTEGER, PRIMARY KEY(key,game_id)) WITHOUT ROWID;""")
    names = {}
    with tarfile.open(DL / "openings.tgz") as t:
        for m in t.getmembers():
            if re.search(r"/[a-e]\.tsv$", m.name):
                for row in csv.DictReader(io.TextIOWrapper(t.extractfile(m), "utf-8"), delimiter="\t"):
                    b = chess.Board()
                    for tok in row["pgn"].split():
                        if not tok.endswith("."):
                            b.push_san(tok)
                    names[zkey(b)] = (row["eco"], row["name"], " ".join(x.uci() for x in b.move_stack))
    con.executemany("INSERT INTO names VALUES(?,?,?,?)", [(k, *v) for k, v in names.items()])

    # Walk sorted lines. stack[i] = [san, counts per source, board after the move or None]
    root, stack, batch, nodes = chess.Board(), [], [], 0

    def board_at(i):
        if i < 0:
            return root
        if stack[i][2] is None:
            b = board_at(i - 1).copy(stack=False)
            b.push_san(stack[i][0])
            stack[i][2] = b
        return stack[i][2]

    def pop():
        nonlocal nodes
        san, cnt, _ = stack[-1]
        if cnt[0].total >= 2 or sum(c.total for c in cnt[1:]) >= 4:
            try:
                parent = board_at(len(stack) - 2)
                uci = parent.parse_san(san).uci()
            except ValueError:
                stack.pop()
                return
            k = zkey(parent)
            batch.extend((k, uci, s, c.w, c.d, c.b) for s, c in enumerate(cnt) if c.total)
            nodes += 1
            if len(batch) > 20000:
                flush()
        stack.pop()

    def flush():
        con.executemany("""INSERT INTO moves VALUES(?,?,?,?,?,?) ON CONFLICT(key,uci,src) DO UPDATE SET w=w+excluded.w, d=d+excluded.d, b=b+excluded.b""", batch)
        batch.clear()

    class C:
        __slots__ = ("w", "d", "b", "total")

        def __init__(self):
            self.w = self.d = self.b = self.total = 0

    with open(srt) as f:
        for line in f:
            seq, tail = line.rstrip("\n").split("\t")
            sans, src, res = seq.split(" "), int(tail[0]), tail[1]
            i = 0
            while i < len(stack) and i < len(sans) and stack[i][0] == sans[i]:
                i += 1
            while len(stack) > i:
                pop()
            for s in sans[i:]:
                stack.append([s, [C() for _ in range(5)], None])
            for e in stack:
                c = e[1][src]
                setattr(c, res, getattr(c, res) + 1)
                c.total += 1
    while stack:
        pop()
    flush()
    srt.unlink()
    print("tree nodes kept", nodes, f"{time.time() - t0:.0f}s", flush=True)

    def add(gid, white, black, we, be, result, year, event, moves, famous=None, strict=False):
        b, eco, pos = chess.Board(), (None, None), set()
        try:
            for i, s in enumerate(moves.split()):
                if i < DEPTH:
                    pos.add(zkey(b))
                b.push_san(s)
                if i < 36:
                    eco = names.get(zkey(b), (None, None))[:2] if names.get(zkey(b)) else eco
        except ValueError as e:
            if strict:
                raise SystemExit(f"{famous}: {e}")
            return
        con.execute("INSERT INTO library VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (gid, white, black, we, be, result, year, event, *eco,
                    " ".join(m.uci() for m in b.move_stack), len(b.move_stack), famous))
        con.executemany("INSERT OR IGNORE INTO library_positions VALUES(?,?)", [(k, gid) for k in pos])

    famous = json.loads((ROOT / "backend/app/content/famous.json").read_text())
    for i, g in enumerate(famous, 1):
        mv = " ".join(NOISE.sub(" ", g["moves"]).split())
        add(i, g["white"], g["black"], None, None, g["result"], g["year"], g["event"], mv, g["title"], strict=True)
    for i, (_, _, w, b, we, be, res, year, ev, mv) in enumerate(sorted(top, reverse=True), 1000):
        add(i, w, b, we, be, res, year, ev, mv)
    for k, v in {**counts, "names": len(names), "built": time.time(), "depth": DEPTH}.items():
        con.execute("INSERT INTO meta VALUES(?,?)", (k, json.dumps(v)))
    con.commit()
    con.execute("PRAGMA optimize")
    con.close()
    new.replace(OUT)
    print("done", OUT.stat().st_size // 1_000_000, "MB", f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
