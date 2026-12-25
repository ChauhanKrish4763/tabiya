"""LAN multiplayer: rooms, server-authoritative rules and clocks, reconnection."""
from __future__ import annotations

import asyncio
import json
import random
import secrets
import time

import chess

from . import ratings
from .chessutil import START, make_board, outcome_of, replay, tc_category
from .db import db, dicts, now, one, tx

CODE = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
ABANDON = 60  # seconds a player may be gone before the opponent can claim the game


class RoomError(Exception):
    pass


class Room:
    def __init__(self, code, host, opts):
        self.code, self.host, self.opts = code, host, opts  # host: {"id","name"}
        self.invited: str | None = opts.get("invite")
        self.created = time.time()
        self.game_id: str | None = None
        self.players: dict[str, dict] = {}     # color -> {"id","name","rating"}
        self.board: chess.Board | None = None
        self.clock = {"w": None, "b": None}
        self.clocks: list[float] = []          # remaining time after each ply
        self.turn_started: float | None = None  # monotonic; None before the first move
        self.offers: dict[str, str] = {}       # "draw"|"takeback"|"rematch" -> color that offered
        self.gone: dict[str, float] = {}       # color -> monotonic time of disconnect
        self.over: dict | None = None
        self.timer: asyncio.Task | None = None

    def color_of(self, uid):
        return next((c for c, p in self.players.items() if p["id"] == uid), None)

    def remaining(self, color):
        t = self.clock[color]
        if t is None:
            return None
        if self.turn_started is not None and not self.over and color == ("w" if self.board.turn else "b"):
            t -= time.monotonic() - self.turn_started
        return max(0.0, t)

    def state(self):
        return {"code": self.code, "game_id": self.game_id, "opts": self.opts, "host": self.host, "players": self.players,
                "started": self.board is not None, "initial_fen": self.board.root().fen() if self.board else None,
                "moves": [m.uci() for m in self.board.move_stack] if self.board else [],
                "clock": {c: self.remaining(c) for c in "wb"}, "running": self.turn_started is not None and not self.over,
                "offers": self.offers, "over": self.over, "clocks": self.clocks,
                "gone": {c: round(time.monotonic() - t) for c, t in self.gone.items()}}


class Lobby:
    def __init__(self):
        self.rooms: dict[str, Room] = {}
        self.send = lambda uid, msg: None      # set by ws.Hub
        self.online = lambda: {}
        self.broadcast = lambda msg: None

    # -- helpers
    def push(self, room: Room, extra: dict | None = None):
        msg = {"t": "room", "room": room.state(), **(extra or {})}
        for uid in {room.host["id"], *(p["id"] for p in room.players.values())}:
            self.send(uid, msg)

    def lobby_msg(self, uid):
        name = next((v for k, v in self.online().items() if k == uid), None)
        rooms = [{"code": r.code, "host": r.host, "opts": r.opts} for r in self.rooms.values()
                 if not r.board and not r.over and r.host["id"] != uid and (not r.invited or name and r.invited.lower() == name.lower()) and (not r.opts.get("private") or r.invited)]
        return {"t": "lobby", "rooms": rooms, "online": sorted(n for k, n in self.online().items() if k != uid)}

    def refresh_lobby(self):
        for uid in self.online():
            self.send(uid, self.lobby_msg(uid))

    def active_for(self, uid) -> Room | None:
        return next((r for r in self.rooms.values() if r.board and not r.over and r.color_of(uid)), None)

    # -- lifecycle
    def create(self, user, opts) -> Room:
        if self.active_for(user["id"]):
            raise RoomError("Finish your current LAN game first.")
        for r in [r for r in self.rooms.values() if r.host["id"] == user["id"] and not r.board]:
            del self.rooms[r.code]
        if len(self.rooms) > 200:
            raise RoomError("The server has too many open rooms.")
        initial = opts.get("initial")
        clean = {
            "initial": max(10, min(36000, int(initial))) if initial else None, "increment": max(0, min(600, int(opts.get("increment") or 0))),
            "color": opts.get("color") if opts.get("color") in ("white", "black") else "random",
            "assistance": int(opts.get("assistance") or 1) if int(opts.get("assistance") or 1) in (1, 2, 3) else 1,
            "variant": "chess960" if opts.get("variant") == "chess960" else "standard",
            "private": bool(opts.get("private")), "invite": str(opts["invite"])[:20] if opts.get("invite") else None}
        code = "".join(secrets.choice(CODE) for _ in range(5))
        room = self.rooms[code] = Room(code, {"id": user["id"], "name": user["username"]}, clean)
        self.push(room)
        self.refresh_lobby()
        return room

    def join(self, user, code):
        room = self.rooms.get(str(code).upper().strip())
        if not room:
            raise RoomError("No room has that code.")
        if room.color_of(user["id"]) or room.host["id"] == user["id"]:
            self.push(room)
            return room
        if room.board:
            raise RoomError("That game has already started.")
        if room.invited and room.invited.lower() != user["username"].lower():
            raise RoomError("That invitation is for another player.")
        if self.active_for(user["id"]):
            raise RoomError("Finish your current LAN game first.")
        color = room.opts["color"]
        color = random.choice(["white", "black"]) if color == "random" else color
        guest = {"id": user["id"], "name": user["username"]}
        w, b = (room.host, guest) if color == "white" else (guest, room.host)
        self._start(room, w, b)
        return room

    def _start(self, room: Room, w, b):
        o = room.opts
        cat = tc_category(o["initial"], o["increment"])
        room.players = {c: {**p, "rating": round(ratings.get(p["id"], cat)["rating"])} for c, p in (("w", w), ("b", b))}
        room.board = make_board(START) if o["variant"] == "standard" else chess.Board.from_chess960_pos(random.randrange(960))
        room.clock = {"w": o["initial"], "b": o["initial"]}
        room.clocks, room.turn_started, room.offers, room.over = [], None, {}, None
        online = self.online()
        room.gone = {c: time.monotonic() for c, p in room.players.items() if p["id"] not in online}
        from .games import new_id
        room.game_id = new_id()
        guests = one("SELECT COUNT(*) n FROM users WHERE id IN (?,?) AND is_guest=1", w["id"], b["id"])["n"]
        rated = o["assistance"] == 1 and o["variant"] == "standard" and not guests
        with tx() as c:
            c.execute("""INSERT INTO games(id,kind,status,variant,initial_fen,white,black,white_elo,black_elo,tc_initial,tc_increment,tc_category,
                assistance,rated,event,extra,played_at,created_at,updated_at) VALUES(?,'lan','active',?,?,?,?,?,?,?,?,?,?,?,'LAN game',?,?,?,?)""",
                      (room.game_id, o["variant"], room.board.fen(), w["name"], b["name"], room.players["w"]["rating"], room.players["b"]["rating"],
                       o["initial"], o["increment"] if o["initial"] else None, cat, o["assistance"], rated,
                       json.dumps({"room": room.code, "opts": o, "ids": {"w": w["id"], "b": b["id"]}}), now(), now(), now()))
            for color, p in (("w", w), ("b", b)):
                c.execute("INSERT INTO game_players(user_id,game_id,color,played_at) VALUES(?,?,?,?)", (p["id"], room.game_id, color, now()))
        self.push(room, {"event": "start"})
        self.refresh_lobby()

    def restore(self):
        """After a server restart, games resume with clocks as they stood at the last move."""
        for g in dicts("SELECT * FROM games WHERE kind='lan' AND status='active'"):
            ex = json.loads(g["extra"])
            if now() - g["updated_at"] > 86400:
                self._close(g["id"], "*", "abandoned")
                continue
            r = Room(ex["room"], {"id": ex["ids"]["w"], "name": g["white"]}, ex["opts"])
            r.game_id = g["id"]
            r.players = {"w": {"id": ex["ids"]["w"], "name": g["white"], "rating": g["white_elo"]}, "b": {"id": ex["ids"]["b"], "name": g["black"], "rating": g["black_elo"]}}
            r.board = replay(g["initial_fen"], g["variant"], g["moves"])
            r.clocks = json.loads(g["clocks"]) if g["clocks"] else []
            n, first = len(r.clocks), 0 if r.board.root().turn else 1
            for i, c in enumerate("wb"):
                mine = [t for j, t in enumerate(r.clocks) if (j + first) % 2 == i]
                r.clock[c] = mine[-1] if mine else g["tc_initial"]
            r.gone = {c: time.monotonic() for c in "wb"}
            self.rooms[r.code] = r

    # -- play
    def _need(self, uid, code):
        r = self.rooms.get(code)
        c = r.color_of(uid) if r else None
        if not r or not c:
            raise RoomError("You are not in that room.")
        return r, c

    def _live(self, uid, code):
        r, c = self._need(uid, code)
        if not r.board or r.over:
            raise RoomError("This game is over.")
        return r, c

    def move(self, uid, code, uci, ply):
        r, c = self._live(uid, code)
        if c != ("w" if r.board.turn else "b") or ply != len(r.board.move_stack):
            self.push(r)  # stale client: resend the true state
            return
        left = r.remaining(c)
        if left is not None and left <= 0:
            return self._flag(r, c)
        try:
            m = r.board.parse_uci(uci)
            if not m:
                raise ValueError
        except ValueError:
            self.push(r)
            raise RoomError("That move is not legal.")
        r.board.push(m)
        if left is not None:
            # The clocks start once both sides have made a move.
            r.clock[c] = left + (r.opts["increment"] if r.turn_started is not None else 0)
            r.clocks.append(round(r.clock[c], 2))
        r.turn_started = time.monotonic() if len(r.board.move_stack) >= 2 else None
        r.offers = {k: v for k, v in r.offers.items() if v == c and k == "draw"}
        self._persist(r)
        o = outcome_of(r.board)
        if o:
            return self._end(r, *o)
        self._arm(r)
        self.push(r, {"event": "move"})

    def _persist(self, r):
        db().execute("UPDATE games SET moves=?, clocks=?, ply_count=?, updated_at=? WHERE id=?",
                     (" ".join(m.uci() for m in r.board.move_stack), json.dumps(r.clocks) if r.clocks else None, len(r.board.move_stack), now(), r.game_id))

    def _arm(self, r):
        if r.timer:
            r.timer.cancel()
            r.timer = None
        c = "w" if r.board.turn else "b"
        if r.turn_started is not None and r.remaining(c) is not None:
            async def wait():
                await asyncio.sleep(r.remaining(c) + .02)
                r.timer = None
                self._flag(r, c)
            r.timer = asyncio.create_task(wait())

    def _flag(self, r, c):
        if r.over:
            return
        r.clock[c], r.turn_started = 0.0, None
        if r.board.has_insufficient_material(c == "b"):
            self._end(r, "1/2-1/2", "time out with insufficient material")
        else:
            self._end(r, "0-1" if c == "w" else "1-0", "time forfeit")

    def _close(self, gid, result, reason):
        from .games import finish
        return finish(gid, result, reason)

    def _end(self, r, result, reason):
        if r.timer:
            r.timer.cancel()
            r.timer = None
        for c in "wb":
            r.clock[c] = r.remaining(c)
        r.turn_started, r.offers = None, {}
        changes = self._close(r.game_id, result, reason)
        r.over = {"result": result, "reason": reason, "rating": changes or {}}
        self.push(r, {"event": "end"})

    def action(self, uid, code, what):
        if what == "cancel":
            r = self.rooms.get(code)
            if r and r.host["id"] == uid and not r.board:
                del self.rooms[code]
                self.send(uid, {"t": "room", "room": None})
                self.refresh_lobby()
            return
        if what == "rematch":
            r, c = self._need(uid, code)
            if not r.over:
                return
            if r.offers.get("rematch") not in (None, c):
                b = {k: r.players["b"][k] for k in ("id", "name")}
                w = {k: r.players["w"][k] for k in ("id", "name")}
                self._start(r, b, w)
            else:
                r.offers["rematch"] = c
                self.push(r, {"event": "offer"})
            return
        if what == "leave":
            r = self.rooms.get(code)
            if r and r.over:
                self.rooms.pop(code, None)
                self.push(r, {"event": "closed"})
            return
        r, c = self._live(uid, code)
        other = "b" if c == "w" else "w"
        if what == "resign":
            if len(r.board.move_stack) < 2:
                self._end(r, "*", "aborted")
                db().execute("DELETE FROM games WHERE id=?", (r.game_id,))
            else:
                self._end(r, "0-1" if c == "w" else "1-0", "resignation")
        elif what == "draw":
            if r.offers.get("draw") == other:
                self._end(r, "1/2-1/2", "agreement")
            else:
                r.offers["draw"] = c
                self.push(r, {"event": "offer"})
        elif what == "takeback":
            if r.opts["assistance"] < 2:
                raise RoomError("Taking back moves is off in this game.")
            if not r.board.move_stack:
                return
            if r.offers.get("takeback") == other:
                n = 1 if other != ("w" if r.board.turn else "b") else 2
                for _ in range(min(n, len(r.board.move_stack))):
                    r.board.pop()
                    if r.clocks:
                        r.clocks.pop()
                r.offers = {}
                r.turn_started = time.monotonic() if len(r.board.move_stack) >= 2 else None
                self._persist(r)
                self._arm(r)
                self.push(r, {"event": "takeback"})
            else:
                r.offers["takeback"] = c
                self.push(r, {"event": "offer"})
        elif what == "decline":
            r.offers = {k: v for k, v in r.offers.items() if v == c}
            self.push(r)
        elif what == "claim":
            if time.monotonic() - r.gone.get(other, time.monotonic()) < ABANDON:
                raise RoomError("Your opponent can still reconnect.")
            self._end(r, "1-0" if c == "w" else "0-1", "abandonment")

    # -- presence
    def connected(self, uid):
        for r in self.rooms.values():
            c = r.color_of(uid)
            if c and c in r.gone:
                del r.gone[c]
                self.push(r)
            elif c or r.host["id"] == uid:
                self.send(uid, {"t": "room", "room": r.state()})
        self.refresh_lobby()

    def disconnected(self, uid):
        for r in list(self.rooms.values()):
            c = r.color_of(uid)
            if c:
                r.gone[c] = time.monotonic()
                if r.over and len(r.gone) == 2:
                    self.rooms.pop(r.code, None)
                else:
                    self.push(r)
        self.refresh_lobby()

    def sweep(self):
        """Drop invitations nobody answered."""
        online = self.online()
        for r in list(self.rooms.values()):
            if not r.board and (time.time() - r.created > 3600 or r.host["id"] not in online and time.time() - r.created > 120):
                self.rooms.pop(r.code, None)


lobby = Lobby()


def engine_access(uid) -> int:
    """Assistance level that applies to a user right now: 3 = unrestricted, 2 = evaluation only, 1 = none."""
    r = lobby.active_for(uid)
    return r.opts["assistance"] if r else 3
