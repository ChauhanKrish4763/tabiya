"""Tests run against a real server process with a temporary data directory."""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest
from websockets.sync.client import connect

TMP = tempfile.mkdtemp(prefix="chess-test-")
os.environ["CHESS_DATA"] = TMP
BACKEND = Path(__file__).resolve().parents[1]
for n in ("openings.db", "puzzles.db"):
    if (BACKEND.parent / "data" / n).exists():
        os.symlink(BACKEND.parent / "data" / n, Path(TMP) / n)


class Socket:
    def __init__(self, url, cookie):
        self.c = connect(url, additional_headers={"Cookie": cookie}, open_timeout=5)

    def send_json(self, m): self.c.send(json.dumps(m))
    def receive_json(self): return json.loads(self.c.recv(timeout=15))
    def close(self): self.c.close()
    def __enter__(self): return self
    def __exit__(self, *_): self.close()


class Client(httpx.Client):
    def ws(self):
        return Socket(str(self.base_url).replace("http", "ws").rstrip("/") + "/ws", "; ".join(f"{k}={v}" for k, v in self.cookies.items()))


@pytest.fixture(scope="session")
def app():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    log = open(Path(TMP) / "server.log", "w")
    p = subprocess.Popen([sys.executable, "-m", "app.main"], cwd=BACKEND, env={**os.environ, "CHESS_PORT": str(port)}, stdout=log, stderr=log)
    make = lambda: Client(base_url=f"http://127.0.0.1:{port}", timeout=30)
    for _ in range(100):
        try:
            if make().get("/api/health").status_code == 200:
                break
        except httpx.TransportError:
            time.sleep(.1)
    yield make
    p.send_signal(signal.SIGTERM)
    p.wait(15)
    text = (Path(TMP) / "server.log").read_text()
    shutil.rmtree(TMP, ignore_errors=True)
    assert "Traceback" not in text, text[-4000:]


_n = 0


@pytest.fixture
def make_user(app):
    def make(name=None):
        global _n
        _n += 1
        c = app()
        c.name = name or f"player{_n}"
        r = c.post("/api/auth/register", json={"username": c.name, "password": "correct horse"})
        assert r.status_code == 200, r.text
        c.uid = r.json()["id"]
        return c
    return make


@pytest.fixture
def user(make_user):
    return make_user()
