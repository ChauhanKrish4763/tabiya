"""One WebSocket per browser tab, carrying live analysis, review progress and LAN play."""
from __future__ import annotations

import asyncio
import json
import logging
from urllib.parse import urlparse

import chess
import chess.engine
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from . import engine, review
from .auth import COOKIE, user_from_token
from .chessutil import make_board, terminal_score
from .lan import RoomError, engine_access, lobby

router = APIRouter()
log = logging.getLogger("chess.ws")


class Client:
    def __init__(self, ws, user):
        self.ws, self.user = ws, user
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=300)
        self.job: engine.Job | None = None
        self.sub = None

    def send(self, msg):
        try:
            self.queue.put_nowait(msg)
        except asyncio.QueueFull:
            pass  # a stalled client; it resynchronises when it reconnects

    async def pump(self):
        while True:
            await self.ws.send_text(json.dumps(await self.queue.get()))


class Hub:
    def __init__(self):
        self.clients: set[Client] = set()

    def online(self):
        return {c.user["id"]: c.user["username"] for c in self.clients}

    def send(self, uid, msg):
        for c in self.clients:
            if c.user["id"] == uid:
                c.send(msg)

    def review_event(self, game_id, users, payload):
        for u in users:
            self.send(u, {"t": "review", "game_id": game_id, **payload})


hub = Hub()
lobby.send, lobby.online = hub.send, hub.online
review.listeners.append(hub.review_event)


async def start_analysis(c: Client, m: dict):
    stop_analysis(c)
    sub, level = m.get("id"), engine_access(c.user["id"])
    if level < 2:
        return c.send({"t": "eval", "id": sub, "error": "Engine help is off in this LAN game.", "done": True})
    try:
        board = make_board(m.get("fen"), m.get("variant", "standard"))
    except ValueError as e:
        return c.send({"t": "eval", "id": sub, "error": str(e), "done": True})
    term = terminal_score(board)
    if term:
        return c.send({"t": "eval", "id": sub, "depth": 0, "lines": [{**term, "pv": []}], "done": True, "over": True})
    conf = engine.runtime()
    multipv = max(1, min(5, int(m.get("multipv", 1)))) if level == 3 else 1
    depth = max(1, min(conf["live_max_depth"], int(m.get("depth") or conf["live_max_depth"])))
    seconds = min(conf["live_max_seconds"], float(m.get("seconds") or conf["live_max_seconds"]))
    if m.get("deeper"):
        depth, seconds = min(60, conf["live_max_depth"] + 12), conf["live_max_seconds"] * 3

    def emit(res, done=False):
        lines = res["lines"] if level == 3 else [{**l, "pv": []} for l in res["lines"][:1]]
        c.send({"t": "eval", "id": sub, "depth": res["depth"], "lines": lines, "nps": res.get("nps", 0), "nodes": res.get("nodes", 0),
                "cached": res.get("cached", False), "done": done})
    hit = await asyncio.to_thread(engine.cached, board, 8, multipv)
    if hit:
        emit(hit, hit["depth"] >= depth)
        if hit["depth"] >= depth:
            return
    c.sub = sub
    job = await engine.manager.submit(engine.LIVE, board, chess.engine.Limit(depth=depth), multipv=multipv,
                                      on_info=lambda s: c.sub == sub and (not hit or s["depth"] >= hit["depth"]) and emit(s), budget=seconds)
    c.job = job

    async def finish():
        try:
            res = await job.future
        except Exception:
            return c.send({"t": "eval", "id": sub, "error": "The engine stopped. Restart the analysis.", "done": True})
        if res:
            if res["depth"] >= 12:
                await asyncio.to_thread(engine.store, board, res, multipv)
            if c.sub == sub and not job.cancelled:
                emit(res, True)
    asyncio.create_task(finish())


def stop_analysis(c: Client):
    if c.job:
        c.job.cancel()
        c.job = None
    c.sub = None


async def handle(c: Client, m: dict):
    t = m.get("t")
    if t == "analyse":
        await start_analysis(c, m)
    elif t == "stop":
        stop_analysis(c)
    elif t == "lobby":
        c.send(lobby.lobby_msg(c.user["id"]))
        r = next((r for r in lobby.rooms.values() if r.color_of(c.user["id"]) or r.host["id"] == c.user["id"]), None)
        c.send({"t": "room", "room": r.state() if r else None})
    elif t == "room.create":
        lobby.create(c.user, m.get("opts") or {})
    elif t == "room.join":
        lobby.join(c.user, m.get("code", ""))
        if engine_access(c.user["id"]) < 3:  # any analysis already open must stop when a game begins
            for x in hub.clients:
                if engine_access(x.user["id"]) < 3:
                    stop_analysis(x)
    elif t == "room.move":
        lobby.move(c.user["id"], m.get("code"), str(m.get("uci")), m.get("ply"))
    elif t == "room.action":
        lobby.action(c.user["id"], m.get("code"), m.get("what"))
    elif t == "ping":
        c.send({"t": "pong"})


@router.websocket("/ws")
async def endpoint(ws: WebSocket):
    origin = ws.headers.get("origin")
    if origin and urlparse(origin).netloc != ws.headers.get("host"):
        return await ws.close(4403)
    u = user_from_token(ws.cookies.get(COOKIE))
    if not u:
        await ws.accept()
        return await ws.close(4401)
    await ws.accept()
    c = Client(ws, {"id": u["id"], "username": u["username"]})
    first = c.user["id"] not in hub.online()
    hub.clients.add(c)
    pump = asyncio.create_task(c.pump())
    if first:
        lobby.connected(c.user["id"])
    try:
        while True:
            raw = await ws.receive_text()
            if len(raw) > 20000:
                continue
            try:
                m = json.loads(raw)
                await handle(c, m)
            except RoomError as e:
                c.send({"t": "error", "message": str(e)})
            except (ValueError, TypeError, AttributeError, KeyError) as e:
                log.info("bad message from %s: %r", c.user["username"], e)
                c.send({"t": "error", "message": "The server could not read that request."})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        stop_analysis(c)
        hub.clients.discard(c)
        pump.cancel()
        if c.user["id"] not in hub.online():
            lobby.disconnected(c.user["id"])
