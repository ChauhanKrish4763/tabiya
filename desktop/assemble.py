"""Build desktop/bundle/tabiya-server: one folder with everything Tabiya needs, for the system this runs on.
Needs `python run.py --setup` first. The desktop app and the server downloads are both made from this folder."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "backend/.venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
OUT = ROOT / "desktop/bundle/tabiya-server"

subprocess.run([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "pyinstaller==6.22.3"], check=True)
subprocess.run([PY, "-m", "PyInstaller", "-y", "--log-level", "WARN", "--distpath", ROOT / "desktop/bundle", "--workpath", ROOT / "desktop/work", ROOT / "desktop/server.spec"], check=True)
shutil.copytree(ROOT / "frontend/dist", OUT / "frontend/dist", dirs_exist_ok=True)
shutil.copytree(ROOT / "runtime/stockfish", OUT / "runtime/stockfish", dirs_exist_ok=True)
(OUT / "data").mkdir(exist_ok=True)
for n in ("openings.db", "puzzles.db"):
    shutil.copy2(ROOT / "data" / n, OUT / "data" / n)
shutil.copy2(ROOT / "LICENSE", OUT / "LICENSE.txt")
shutil.copy2(ROOT / "docs/LICENCES.md", OUT / "LICENCES.md")
print("Built", OUT)
