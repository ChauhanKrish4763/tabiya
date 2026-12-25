"""Try a built server the way its first user would. Usage: python check_server.py PATH_TO/tabiya-server"""
import http.cookiejar
import json
import subprocess
import sys
import tempfile
import time
import urllib.request

URL = "http://127.0.0.1:8895"
web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def call(method, path, body=None):
    r = urllib.request.Request(URL + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    with web.open(r, timeout=60) as x:
        return json.load(x) if "json" in x.headers["Content-Type"] else x.read()


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    p = subprocess.Popen([sys.argv[1], "--child", "--port", "8895", "--host", "127.0.0.1", "--data", tmp], stdin=subprocess.PIPE)
    try:
        for i in range(120):
            try:
                print(call("GET", "/api/health"))
                break
            except OSError:
                time.sleep(.5)
        assert b"Tabiya" in call("GET", "/")
        call("POST", "/api/auth/register", {"username": "smoke", "password": "password123"})
        call("PUT", "/api/learn/setup", {"start": 2, "goal": 40})
        assert len(call("GET", "/api/learn/lesson/board")["steps"]) > 2
        assert call("POST", "/api/learn/judge", {"fen": "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq g3 0 2", "uci": "d7d6"})["good"] is False
        assert call("GET", "/api/training/puzzles/daily")["moves"]
        assert call("GET", "/api/system/status")["memory"]["total"] > 500
        assert call("POST", "/api/system/backups")["name"]
    finally:
        p.stdin.close()
        assert p.wait(20) == 0, "the server did not stop cleanly"
print("PASS")
