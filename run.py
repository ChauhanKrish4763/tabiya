#!/usr/bin/env python3
"""Run Tabiya from its source code on Windows, macOS or Linux.

    python run.py            set up what is missing, start, and open the browser
    python run.py --setup    only set up
    python run.py --help     more options (port, sharing on the network, where data is kept)

Needs Python 3.12 or newer. Downloads go into this folder and are checked before use:
Python packages, Stockfish, the puzzle and opening databases, and Node.js if you do not have it (about 200 MB in total).
"""
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = "https://github.com/ChauhanKrish4763/tabiya/releases/download"
WIN = sys.platform == "win32"
PY = ROOT / "backend/.venv" / ("Scripts/python.exe" if WIN else "bin/python")
SF = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/"
STOCKFISH = {
    "linux-aarch64": ("stockfish-linux-arm64-universal.tar.gz", "fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01"),
    "linux-x86_64": ("stockfish-linux-x86-64-universal.tar.gz", "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f"),
    "darwin": ("stockfish-macos-universal.tar.gz", "a1f0e3bcc5a6927a11fe6fc8e54a779754645f3c2bae2cf13420fd1957adaa77"),
    "win32-arm64": ("stockfish-windows-arm64-universal.zip", "8372ad3f0d7276deb2c70f801f541ec7db463219fc6d9c7592864e542aa4f401"),
    "win32-amd64": ("stockfish-windows-x86-64-universal.zip", "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"),
}
DATA = (f"{REPO}/data-1/tabiya-data.tar.xz", "7b968c2bca6ce03f6c7176de96426ec9aa1e432ff7079725beab4194d20353fe")


def fetch(url: str, sha: str, into: Path):
    """Download, compare the checksum, unpack."""
    print("Downloading", url.rsplit("/", 1)[1])
    with tempfile.TemporaryDirectory() as tmp:
        f, h, start = Path(tmp) / url.rsplit("/", 1)[1], hashlib.sha256(), 0
        for attempt in range(6):  # continue a broken download instead of starting over
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "tabiya-setup", **({"Range": f"bytes={start}-"} if start else {})})
                with urllib.request.urlopen(req, timeout=60) as r, open(f, "ab" if start and r.status == 206 else "wb") as out:
                    shutil.copyfileobj(r, out, 1 << 18)
                break
            except OSError as e:
                start = f.stat().st_size if f.exists() else 0
                if attempt == 5:
                    sys.exit(f"The download failed: {e}")
                time.sleep(2)
        with open(f, "rb") as r:
            while block := r.read(1 << 20):
                h.update(block)
        if h.hexdigest() != sha:
            sys.exit(f"{f.name} does not match its checksum, so it was not used. Please try again.")
        into.mkdir(parents=True, exist_ok=True)
        if f.suffix == ".zip":
            zipfile.ZipFile(f).extractall(into)
        else:
            with tarfile.open(f) as t:
                t.extractall(into, filter="data")


def packages():
    want = (ROOT / "backend/requirements.txt").read_text()
    if WIN:  # uvloop does not exist for Windows, and Python's own event loop does the job
        want = "\n".join(l for l in want.splitlines() if not l.startswith("uvloop"))
    if sys.platform != "linux":
        want += "\npsutil==7.*\n"
    mark = ROOT / "backend/.venv/.tabiya-packages"
    if PY.exists() and mark.exists() and mark.read_text() == want:
        return
    if not PY.exists():
        venv.create(ROOT / "backend/.venv", with_pip=True)
    print("Installing Python packages")
    with tempfile.TemporaryDirectory() as tmp:
        req = Path(tmp) / "requirements.txt"
        req.write_text(want)
        subprocess.run([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", req], check=True)
    mark.write_text(want)


def stockfish():
    if any((ROOT / "runtime/stockfish").rglob("stockfish-*-universal*")):
        return
    m = platform.machine().lower()
    key = "darwin" if sys.platform == "darwin" else f"win32-{m}" if WIN else f"linux-{'aarch64' if m == 'arm64' else m}"
    if key not in STOCKFISH:
        sys.exit(f"There is no ready-made Stockfish for {key}. Install it yourself and set engine.path in config.toml.")
    name, sha = STOCKFISH[key]
    fetch(SF + name, sha, ROOT / "runtime/stockfish")
    if key == "linux-x86_64" and not (ROOT / "config.toml").exists():  # scripts/chess looks for the ARM build unless told otherwise
        (ROOT / "config.toml").write_text(f'[engine]\npath = "{ROOT}/runtime/stockfish/stockfish/stockfish-linux-x86-64-universal"\n')


def web():
    if (ROOT / "frontend/dist/index.html").exists():
        return
    print("Building the interface")
    npm, env = shutil.which("npm"), dict(os.environ)
    try:
        v = subprocess.run([shutil.which("node") or "node", "-p", "process.versions.node"], capture_output=True, text=True).stdout.split(".")
        good = npm and int(v[0]) >= 22
    except (OSError, ValueError):
        good = False
    if not good:  # a copy of Node.js that stays inside this folder
        subprocess.run([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "nodejs-wheel==24.*"], check=True)
        npm = PY.with_name("npm.exe" if WIN else "npm")
        env["PATH"] = f"{PY.parent}{os.pathsep}{env['PATH']}"
    for cmd in (["ci", "--no-audit", "--no-fund"], ["run", "build"]):
        subprocess.run([npm, *cmd], cwd=ROOT / "frontend", env=env, check=True)


def main():
    if sys.version_info < (3, 12):
        sys.exit("Tabiya needs Python 3.12 or newer.")
    args = sys.argv[1:]
    if not {"-h", "--help"} & set(args) or not PY.exists():
        packages()
        stockfish()
        if not all((ROOT / "data" / n).exists() for n in ("openings.db", "puzzles.db")):
            fetch(*DATA, ROOT / "data")
        web()
    if "--setup" in args:
        return print("Everything is in place. Start it with: python run.py" + ("" if WIN else "  (or, as a service: scripts/chess install)"))
    if "--data" not in args:
        args += ["--data", str(ROOT / "data")]
    if not {"--install", "--uninstall", "--open"} & set(args) and (WIN or sys.platform == "darwin" or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        args.append("--open")
    try:
        sys.exit(subprocess.run([PY, "-X", "utf8", ROOT / "desktop/server.py", *args]).returncode)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
