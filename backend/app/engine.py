"""Stockfish process management for a small machine.

Two kinds of slot share one scheduler:

* interactive slot(s): engine moves (highest priority) and live analysis. A live analysis is pre-empted
  when somebody is waiting for an engine move, and time-sliced when several people analyse at once. The
  transposition table survives between slices, so a resumed search catches up almost instantly.
* one background slot: game reviews. It is niced, started on demand, stopped when idle, and pauses while
  an engine move is being computed, when the Pi is hot, when memory is short, or when an admin pauses it.
"""
from __future__ import annotations

import asyncio
import contextlib
import heapq
import itertools
import json
import logging
import math
import os
import random
import time
from dataclasses import dataclass, field
from typing import Callable

import chess
import chess.engine

from . import config
from .chessutil import cache_key, score_dict, terminal_score
from .db import db, get_setting, now, one, set_setting

log = logging.getLogger("chess.engine")
PLAY, QUICK, LIVE = 0, .5, 1   # QUICK: short searches a user is waiting for, such as move symbols
SLICE = 2.5  # seconds a live analysis may run while others wait


def cpu_temp() -> float | None:
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return int(f.read()) / 1000
    except OSError:
        return None


def mem_available_mb() -> int:
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return 99999


def runtime() -> dict:
    return {**config.ENGINE_DEFAULTS, **(get_setting("engine") or {})}


def save_runtime(values: dict) -> dict:
    clean = {}
    for k, v in values.items():
        if k in config.ENGINE_LIMITS:
            lo, hi = config.ENGINE_LIMITS[k]
            clean[k] = max(lo, min(hi, int(v)))
    merged = {**runtime(), **clean}
    merged["resume_temp"] = min(merged["resume_temp"], merged["pause_temp"] - 3)
    set_setting("engine", merged)
    return merged


@dataclass(order=True)
class Job:
    prio: int
    seq: int
    board: chess.Board = field(compare=False)
    limit: chess.engine.Limit = field(compare=False)
    multipv: int = field(compare=False, default=1)
    options: dict = field(compare=False, default_factory=dict)
    on_info: Callable | None = field(compare=False, default=None)
    future: asyncio.Future = field(compare=False, default=None)
    cancelled: bool = field(compare=False, default=False)
    budget: float | None = field(compare=False, default=None)  # seconds left, across slices
    best_depth: int = field(compare=False, default=0)
    result: dict | None = field(compare=False, default=None)

    def cancel(self):
        self.cancelled = True


class Slot:
    """One Stockfish process, restarted transparently if it dies."""

    def __init__(self, name: str, nice: int = 0):
        self.name, self.nice = name, nice
        self.engine: chess.engine.UciProtocol | None = None
        self.transport = None
        self.conf: tuple | None = None
        self.last_used = time.monotonic()
        self.nps = 0

    async def ensure(self, threads: int, hash_mb: int):
        if self.engine and self.engine.returncode.done():
            log.warning("%s engine exited; restarting", self.name)
            self.engine = None
        if not self.engine:
            self.transport, self.engine = await chess.engine.popen_uci(config.STOCKFISH)
            self.conf = None
            if self.nice:
                with contextlib.suppress(OSError):
                    pid = self.transport.get_pid()
                    for tid in os.listdir(f"/proc/{pid}/task"):
                        os.setpriority(os.PRIO_PROCESS, int(tid), self.nice)
            log.info("%s engine started (pid %s)", self.name, self.transport.get_pid())
        if self.conf != (threads, hash_mb):
            await self.engine.configure({"Threads": threads, "Hash": hash_mb})
            self.conf = (threads, hash_mb)
        self.last_used = time.monotonic()
        return self.engine

    async def close(self):
        engine, self.engine, self.conf = self.engine, None, None
        if engine and not engine.returncode.done():
            try:
                await asyncio.wait_for(engine.quit(), 3)
            except (Exception, asyncio.TimeoutError):
                with contextlib.suppress(Exception):
                    self.transport.kill()

    @property
    def pid(self):
        return self.transport.get_pid() if self.engine and not self.engine.returncode.done() else None


def snapshot(infos) -> dict | None:
    lines = [{**score_dict(i["score"]), "depth": i.get("depth", 0), "pv": [m.uci() for m in i.get("pv", [])]}
             for i in infos if "score" in i and i.get("pv")]
    if not lines:
        return None
    return {"depth": lines[0]["depth"], "lines": lines, "nps": infos[0].get("nps", 0), "nodes": infos[0].get("nodes", 0)}


class Manager:
    def __init__(self):
        self.heap: list[Job] = []
        self.seq = itertools.count()
        self.wake = asyncio.Condition()
        self.slots = [Slot("interactive-0")]
        self.running: dict[str, Job] = {}
        self.bg = Slot("background", nice=15)
        self.bg_lock = asyncio.Lock()
        self.bg_paused = False      # by an admin
        self.bg_busy = False
        self.hot = False
        self.tasks: list[asyncio.Task] = []
        self.version = "Stockfish"

    async def start(self):
        conf = runtime()
        self.slots = [Slot(f"interactive-{i}") for i in range(conf["interactive_slots"])]
        self.tasks = [asyncio.create_task(self._worker(s)) for s in self.slots]
        self.tasks.append(asyncio.create_task(self._housekeeping()))
        try:
            e = await self.slots[0].ensure(conf["interactive_threads"], conf["interactive_hash"])
            self.version = e.id.get("name", "Stockfish")
        except Exception:
            log.exception("Stockfish could not be started from %s", config.STOCKFISH)

    async def stop(self):
        for t in self.tasks:
            t.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await asyncio.gather(*(s.close() for s in [*self.slots, self.bg]))

    async def _housekeeping(self):
        while True:
            await asyncio.sleep(3)
            conf, temp = runtime(), cpu_temp()
            if temp is not None:
                if temp >= conf["pause_temp"]:
                    if not self.hot:
                        log.warning("CPU at %.0f C: background analysis paused", temp)
                    self.hot = True
                elif temp <= conf["resume_temp"]:
                    self.hot = False
            idle = time.monotonic()
            if self.bg.engine and not self.bg_busy and idle - self.bg.last_used > 60:
                await self.bg.close()
            for s in self.slots:
                if s.engine and s.name not in self.running and idle - s.last_used > 1200:
                    await s.close()

    # ---- interactive -------------------------------------------------------------------------

    async def submit(self, prio, board, limit, multipv=1, options=None, on_info=None, budget=None) -> Job:
        job = Job(prio, next(self.seq), board.copy(), limit, multipv, options or {}, on_info,
                  asyncio.get_running_loop().create_future(), budget=budget)
        async with self.wake:
            heapq.heappush(self.heap, job)
            self.wake.notify()
        return job

    def _waiting(self, prio) -> bool:
        return any(j.prio <= prio and not j.cancelled for j in self.heap)

    async def _worker(self, slot: Slot):
        while True:
            async with self.wake:
                await self.wake.wait_for(lambda: bool(self.heap))
                job = heapq.heappop(self.heap)
            if job.cancelled:
                self._finish(job)
                continue
            self.running[slot.name] = job
            requeue = False
            for attempt in (1, 2):
                try:
                    requeue = await self._run(slot, job)
                    break
                except (chess.engine.EngineError, OSError) as e:  # includes engine crashes
                    log.warning("%s: %s (attempt %d)", slot.name, e, attempt)
                    await slot.close()
                    if attempt == 2 and not job.future.done():
                        job.future.set_exception(e)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    log.exception("analysis failed")
                    if not job.future.done():
                        job.future.set_exception(e)
                    break
            self.running.pop(slot.name, None)
            slot.last_used = time.monotonic()
            if requeue:
                job.seq = next(self.seq)
                async with self.wake:
                    heapq.heappush(self.heap, job)
                    self.wake.notify()
            else:
                self._finish(job)

    @staticmethod
    def _finish(job: Job):
        if not job.future.done():
            job.future.set_result(job.result)

    async def _run(self, slot: Slot, job: Job) -> bool:
        """Run one job. Returns True if it was pre-empted and must be queued again."""
        conf = runtime()
        engine = await slot.ensure(conf["interactive_threads"], conf["interactive_hash"])
        started, preempted = time.monotonic(), False
        limit = job.limit
        if job.budget is not None:
            limit = chess.engine.Limit(time=max(.05, job.budget), depth=job.limit.depth, nodes=job.limit.nodes)
        with await engine.analysis(job.board, limit, multipv=job.multipv, options=job.options) as analysis:
            async def consume():
                last = 0.0
                async for _ in analysis:
                    snap = snapshot(analysis.multipv)
                    if not snap or snap["depth"] < job.best_depth or len(snap["lines"]) < min(job.multipv, job.board.legal_moves.count()):
                        continue
                    if snap["lines"][-1]["depth"] < snap["depth"] - 1:
                        continue
                    fresh = snap["depth"] > job.best_depth
                    job.result, job.best_depth = snap, snap["depth"]
                    slot.nps = snap["nps"]
                    t = time.monotonic()
                    if job.on_info and (fresh and t - last > .08 or t - last > .4):
                        last = t
                        job.on_info(snap)
            task = asyncio.create_task(consume())
            while not task.done():
                await asyncio.wait({task}, timeout=.05)
                ran = time.monotonic() - started
                if job.cancelled:
                    analysis.stop()
                elif job.prio > PLAY and not preempted and (
                        self._waiting(job.prio - .25) or ran > SLICE and self._waiting(job.prio)):
                    preempted = True
                    analysis.stop()
            await task
            best = await analysis.wait()
        if job.result is None:
            job.result = snapshot(analysis.multipv)
        if job.result is not None:
            job.result = {**job.result, "bestmove": best.move.uci() if best.move else None}
        if job.budget is not None:
            job.budget -= time.monotonic() - started
        return preempted and not job.cancelled and (job.budget is None or job.budget > .1)

    async def play(self, board: chess.Board, elo: int, depth: int | None = None) -> str:
        """Choose a move at roughly `elo`.

        1320-3190 uses Stockfish's own calibrated UCI_LimitStrength/UCI_Elo. Below that range Stockfish
        has no setting, so weaker play is approximated: a shallow Multi-PV search with a rating-dependent
        chance of preferring an inferior candidate. `depth` overrides how far ahead the bot looks.
        """
        if elo < 1320:
            depth = depth or 2 + round((elo - 400) / 920 * 5)
            job = await self.submit(PLAY, board, chess.engine.Limit(depth=max(1, depth), time=1), multipv=10)
            res = await job.future
            spread = 260 * math.exp(-(elo - 400) / 420) + 25
            from .chessutil import cp_value
            scores = [cp_value(l, board.turn, 1500) for l in res["lines"]]
            weights = [math.exp((s - scores[0]) / spread) for s in scores]
            return random.choices(res["lines"], weights)[0]["pv"][0]
        think = .25 + (min(elo, 3190) - 1320) / 1870 * 1.25
        opts = {} if elo >= 3190 else {"UCI_LimitStrength": True, "UCI_Elo": elo}
        job = await self.submit(PLAY, board, chess.engine.Limit(time=3, depth=depth) if depth else chess.engine.Limit(time=think), options=opts)
        res = await job.future
        return res["bestmove"]

    # ---- background --------------------------------------------------------------------------

    def bg_blocked(self) -> str | None:
        if self.bg_paused:
            return "paused by an administrator"
        if any(j.prio == PLAY for j in [*self.running.values(), *self.heap]):
            return "waiting for an engine move"
        if self.hot:
            return "cooling down"
        if mem_available_mb() < runtime()["min_free_mb"]:
            return "waiting for free memory"
        return None

    async def analyse_bg(self, board: chess.Board, depth: int, seconds: float, multipv: int) -> dict:
        """Analyse one position on the background engine, using and filling the persistent cache."""
        term = terminal_score(board)
        if term:
            return {"depth": 99, "lines": [{**term, "depth": 99, "pv": []}]}
        hit = cached(board, depth, multipv)
        if hit:
            return hit
        async with self.bg_lock:
            for attempt in (1, 2):
                while self.bg_blocked():
                    await asyncio.sleep(.25)
                conf = runtime()
                self.bg_busy = True
                try:
                    engine = await self.bg.ensure(conf["background_threads"], conf["background_hash"])
                    infos = await engine.analyse(board, chess.engine.Limit(depth=depth, time=seconds), multipv=multipv)
                    res = snapshot(infos)
                    if res is None:
                        raise chess.engine.EngineError("engine returned no evaluation")
                    self.bg.nps = res["nps"]
                    store(board, res, multipv, asked=depth)
                    return res
                except (chess.engine.EngineError, OSError):
                    await self.bg.close()
                    if attempt == 2:
                        raise
                finally:
                    self.bg_busy = False
                    self.bg.last_used = time.monotonic()

    def status(self) -> dict:
        def info(s: Slot):
            rss = None
            if s.pid:
                with contextlib.suppress(OSError):
                    with open(f"/proc/{s.pid}/statm") as f:
                        rss = int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 1048576
            return {"name": s.name, "running": s.pid is not None, "rss_mb": rss, "nps": s.nps}
        return {"version": self.version, "slots": [info(s) for s in self.slots], "background": info(self.bg),
                "interactive_jobs": len(self.running), "interactive_queue": len(self.heap), "hot": self.hot,
                "background_busy": self.bg_busy, "background_paused": self.bg_paused, "background_blocked": self.bg_blocked()}


def cached(board, depth: int, multipv: int) -> dict | None:
    r = one("SELECT * FROM eval_cache WHERE key=?", cache_key(board))
    if r and r["depth"] >= depth and r["multipv"] >= min(multipv, board.legal_moves.count()):
        return {"depth": r["depth"], "lines": json.loads(r["lines"])[:multipv], "nps": 0, "nodes": 0, "cached": True}
    return None


def store(board, res: dict, multipv: int, asked: int | None = None):
    # A time-limited search may stop short of the requested depth; storing the request
    # as satisfied avoids repeating the same search forever, while lines keep true depths.
    depth = max(res["depth"], asked or 0)
    db().execute("""INSERT INTO eval_cache VALUES(?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET
        depth=excluded.depth, multipv=excluded.multipv, lines=excluded.lines, created_at=excluded.created_at
        WHERE excluded.depth>=depth AND excluded.multipv>=multipv""",
                 (cache_key(board), depth, multipv, json.dumps(res["lines"]), "sf", now()))


manager: Manager = None  # created in main.lifespan, inside the running event loop
