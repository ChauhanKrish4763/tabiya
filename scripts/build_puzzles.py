"""Build data/puzzles.db from the Lichess puzzle database (CC0). Keeps well-tested puzzles, spread evenly by rating.
Positional exercises (scripts/build_exercises.py) are stored in the same file and survive a rebuild."""
from __future__ import annotations

import csv
import io
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import zstandard

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.training import THEMES  # noqa: E402

SRC, OUT = ROOT / "data/downloads/lichess_db_puzzle.csv.zst", ROOT / "data/puzzles.db"
PER_BAND = int(sys.argv[1]) if len(sys.argv) > 1 else 14000
WANTED = {t for _, tags, _ in THEMES.values() for t in tags} - {"mix"}
RARE = {"doubleCheck", "smotheredMate", "zugzwang", "clearance", "intermezzo", "capturingDefender", "queenEndgame", "knightEndgame", "skewer", "trappedPiece"}


def main():
    new = OUT.with_suffix(".new")
    new.unlink(missing_ok=True)
    con = sqlite3.connect(new)
    con.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
      CREATE TABLE puzzles(id TEXT PRIMARY KEY, fen TEXT, moves TEXT, rating INTEGER, rd INTEGER, themes TEXT, url TEXT) WITHOUT ROWID;
      CREATE TABLE puzzle_themes(theme TEXT, band INTEGER, r INTEGER, pid TEXT, PRIMARY KEY(theme,band,r,pid)) WITHOUT ROWID;
      CREATE TABLE theme_counts(theme TEXT PRIMARY KEY, n INTEGER);
      CREATE TABLE exercises(id TEXT PRIMARY KEY, kind TEXT, fen TEXT, data TEXT);
      CREATE INDEX exercises_kind ON exercises(kind);""")
    rng, bands, rare, counts, a, b, n = random.Random(7), Counter(), Counter(), Counter(), [], [], 0
    with open(SRC, "rb") as f:
        for row in csv.DictReader(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), "utf-8")):
            rating, tags = int(row["Rating"]), set(row["Themes"].split())
            if int(row["Popularity"]) < 85 or int(row["NbPlays"]) < 100 or int(row["RatingDeviation"]) > 100:
                continue
            band = rating // 50
            keep = bands[band] < PER_BAND
            for t in tags & RARE:
                if rare[t] < 9000:
                    keep, rare[t] = True, rare[t] + 1
            if not keep:
                continue
            bands[band] += 1
            n += 1
            a.append((row["PuzzleId"], row["FEN"], row["Moves"], rating, int(row["RatingDeviation"]), row["Themes"], row["GameUrl"]))
            r = rng.randrange(1 << 30)
            use = (tags & WANTED) | {"mix"}
            counts.update(use)
            b.extend((t, band, r, row["PuzzleId"]) for t in use)
            if len(a) >= 20000:
                con.executemany("INSERT OR IGNORE INTO puzzles VALUES(?,?,?,?,?,?,?)", a)
                con.executemany("INSERT OR IGNORE INTO puzzle_themes VALUES(?,?,?,?)", b)
                a, b = [], []
                print(n, flush=True)
    con.executemany("INSERT OR IGNORE INTO puzzles VALUES(?,?,?,?,?,?,?)", a)
    con.executemany("INSERT OR IGNORE INTO puzzle_themes VALUES(?,?,?,?)", b)
    con.executemany("INSERT INTO theme_counts VALUES(?,?)", counts.items())
    if OUT.exists():
        con.commit()
        con.execute("ATTACH ? AS old", (str(OUT),))
        con.execute("INSERT INTO exercises SELECT * FROM old.exercises")
    con.commit()
    con.close()
    new.replace(OUT)
    print("done", n, "puzzles", OUT.stat().st_size // 1_000_000, "MB", dict(counts))


if __name__ == "__main__":
    main()
