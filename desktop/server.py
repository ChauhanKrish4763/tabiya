"""Starts Tabiya outside a normal server installation: inside the desktop app, from a release download, or from run.py.

The application in backend/app is used as it is. Everything that differs between machines is settled here.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import socket
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]
UNIT = "tabiya-server.service"


def user_data() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Tabiya"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Tabiya"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "tabiya"


def find_stockfish() -> str | None:
    system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    found = [p for p in (ROOT / "runtime/stockfish").rglob(f"stockfish-{system}-*") if p.is_file() and p.suffix in ("", ".exe")]
    return str(found[0]) if found else shutil.which("stockfish")


def adapt():
    """Fill in what other systems lack: the app reads memory and load the way Linux reports them."""
    if sys.platform == "linux":
        return
    import psutil
    from app import system

    class MemInfo:
        def read_text(self):
            m = psutil.virtual_memory()
            return f"MemTotal: {m.total // 1024} kB\nMemAvailable: {m.available // 1024} kB\n"

    system.Path = lambda p, *more: MemInfo() if p == "/proc/meminfo" else Path(p, *more)
    if not hasattr(os, "getloadavg"):
        os.getloadavg = lambda: tuple(psutil.getloadavg())


def lan_ip() -> str | None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # sends nothing; asks which address would be used
            return s.getsockname()[0]
        except OSError:
            return None


def service(on: bool, args):
    """Run as a background service for this user (Linux with systemd)."""
    if sys.platform != "linux" or not shutil.which("systemctl"):
        sys.exit("This needs Linux with systemd.")
    unit = Path.home() / ".config/systemd/user" / UNIT
    ctl = lambda *a: subprocess.run(["systemctl", "--user", *a], check=False)
    if not on:
        ctl("disable", "--now", UNIT); unit.unlink(missing_ok=True); ctl("daemon-reload")
        return print("Service removed. Your games and progress are still in", args.data)
    me = [sys.executable] if FROZEN else [sys.executable, str(Path(__file__).resolve())]
    cmd = " ".join('"%s"' % x.replace("%", "%%") for x in [*me, "--port", str(args.port), "--host", args.host, "--data", str(args.data)])
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.write_text(f"[Unit]\nDescription=Tabiya chess server\n\n[Service]\nExecStart={cmd}\nRestart=on-failure\nRestartSec=3\nNoNewPrivileges=yes\nUMask=0077\n\n[Install]\nWantedBy=default.target\n")
    ctl("daemon-reload")
    if ctl("enable", "--now", UNIT).returncode:
        sys.exit("The service could not be started. See: journalctl --user -u " + UNIT)
    print(f"Tabiya is running at http://{lan_ip() or '127.0.0.1'}:{args.port}\nIt starts when you log in. To start it at boot as well: sudo loginctl enable-linger {os.environ.get('USER', '')}")


def main():
    p = argparse.ArgumentParser(prog="tabiya-server", description="Tabiya: learn, practise and play chess in your browser.")
    p.add_argument("--port", type=int, default=8800)
    p.add_argument("--host", default="0.0.0.0", help="0.0.0.0 lets other devices on your network connect (default); 127.0.0.1 keeps it to this machine")
    p.add_argument("--data", type=Path, default=user_data(), help="where accounts, games and progress are kept (default: %(default)s)")
    p.add_argument("--open", action="store_true", help="open the browser when ready")
    p.add_argument("--install", action="store_true", help="run as a background service (Linux)")
    p.add_argument("--uninstall", action="store_true", help="remove that service, keep all data")
    p.add_argument("--child", action="store_true", help=argparse.SUPPRESS)  # stop when the program that started us goes away
    args = p.parse_args()
    args.data = args.data.expanduser().resolve()
    if args.install or args.uninstall:
        return service(args.install, args)

    args.data.mkdir(parents=True, exist_ok=True)
    os.environ["CHESS_DATA"] = str(args.data)
    if (args.data / "config.toml").exists():
        os.environ.setdefault("CHESS_CONFIG", str(args.data / "config.toml"))
    if not FROZEN:
        sys.path.insert(0, str(ROOT / "backend"))
    from app import config
    if not Path(config.STOCKFISH).is_file():
        config.STOCKFISH = find_stockfish() or sys.exit("Stockfish was not found. Run run.py --setup first.")
    for name in ("OPENINGS_DB", "PUZZLES_DB"):  # reference data comes with the program, not with the user's data
        if not getattr(config, name).exists():
            setattr(config, name, ROOT / "data" / getattr(config, name).name)
    adapt()
    import uvicorn
    from app.main import app
    server = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.port, log_level="warning", ws_ping_interval=15, ws_ping_timeout=20, timeout_graceful_shutdown=5))
    if args.child:
        def watch():
            while sys.stdin.buffer.read(64):
                pass
            server.should_exit = True
        threading.Thread(target=watch, daemon=True).start()
    else:
        here = f"http://127.0.0.1:{args.port}"
        ip = lan_ip() if args.host == "0.0.0.0" else None
        print(f"Tabiya is starting.\n  On this machine:        {here}" + (f"\n  From other devices:     http://{ip}:{args.port}" if ip else "") + f"\n  Your data is kept in:   {args.data}\n  Press Ctrl+C to stop.", flush=True)
        if args.open:
            def visit():
                while not server.started and not server.should_exit:
                    threading.Event().wait(.2)
                if server.started:
                    webbrowser.open(here)
            threading.Thread(target=visit, daemon=True).start()
    with contextlib.suppress(KeyboardInterrupt):
        server.run()
    if not server.started:
        sys.exit(1)


if __name__ == "__main__":
    main()
