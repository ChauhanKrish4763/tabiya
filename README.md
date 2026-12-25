<p align="center"><img src="desktop/build/icon.png" width="130" alt=""></p>
<h1 align="center">Tabiya</h1>
<p align="center"><b>Learn chess one small step at a time.</b><br>
A friendly chess school with lessons, puzzles, openings, endgames and Stockfish, all on your own computer.</p>
<p align="center"><a href="https://github.com/ChauhanKrish4763/tabiya/releases/latest"><b>Download</b></a> · <a href="#run-it-on-a-home-server">Home server</a> · <a href="#run-it-from-the-code">Run from the code</a> · <a href="#what-is-inside">What is inside</a></p>

<p align="center"><img src="docs/images/lesson-animated.webp" width="760" alt="An opening lesson: green arrows show the next move and every move is explained"></p>

Tabiya works in two ways, and both are the same app:

- **On your computer.** A normal desktop app for Windows, macOS and Linux. Nothing else to install.
- **On a home server, such as a Raspberry Pi.** Everyone at home opens it in a browser, on a laptop, tablet or phone, with their own account, and can play each other.

No ads and no subscription. Your games and progress stay on your machine. It works offline; only lesson videos (YouTube) and importing games from Lichess or Chess.com need the internet.

## Download

Get the file for your system from the **[latest release](https://github.com/ChauhanKrish4763/tabiya/releases/latest)**.

| Your system | File |
|---|---|
| Windows 10 or 11 | `Tabiya-Windows-Setup.exe` |
| Mac with Apple silicon (M1 or newer) | `Tabiya-macOS-arm64.dmg` |
| Mac with Intel | `Tabiya-macOS-x64.dmg` |
| Ubuntu, Debian, Mint | `Tabiya-Linux-amd64.deb` |
| Other Linux | `Tabiya-Linux-x86_64.AppImage` (make it executable, then open it) |
| Raspberry Pi or other ARM Linux with a desktop | `Tabiya-Linux-arm64.AppImage` |
| Raspberry Pi as a home server | `tabiya-server-linux-arm64.tar.xz` |
| Linux PC as a home server | `tabiya-server-linux-x64.tar.xz` |

The apps are not signed with a paid certificate, so your computer warns you the first time:

- **Windows:** choose *More info*, then *Run anyway*.
- **macOS:** open it once, then go to *System Settings > Privacy & Security* and choose *Open Anyway*.

To let others on your network join a desktop app, use *File > Let others on my network join* (press <kbd>Alt</kbd> to see the menu on Windows and Linux).

## What is inside

**A path to follow.** 61 lessons in seven ranks, from how the knight moves to minority attacks and rook endgames. Already play? Pass a checkpoint and skip ahead.

![The learning path, with daily goal and quests](docs/images/learn.webp)

**Lessons you do, not just read.** Positions with markers, move-by-move explanations, quizzes, real-game puzzles, endgames against Stockfish, and hand-picked videos. A wrong move shows you what goes wrong, and your mistakes come back later until they stick.

![A wrong answer: a red arrow shows how White would punish it](docs/images/lesson.webp)

**Openings with a reason.** 12 courses and 39 lines, each with its idea, its plans and its traps. Learn a line with arrows, then play it from memory.

![The Italian Game course](docs/images/opening.webp)

**Something to walk towards.** Daily goals, streaks, quests, stars, badges, and milestones you set yourself.

![Progress, with milestones and activity](docs/images/progress.webp)

**A full analysis board.** Stockfish 19, game reviews in plain language, an opening explorer, master games, and studies.

![The analysis board](docs/images/analysis.webp)

Also: play Stockfish at any strength, about 690,000 puzzles by theme, puzzle rush, games with friends on the same network, 31 piece sets, many boards and sound packs, and a light and a dark theme.

![The dark theme](docs/images/dark.webp)

## Run it on a home server

Made and tested on a **Raspberry Pi 5 with 4 GB**, with a 64-bit system. Any 64-bit Linux machine works.

```bash
curl -LO https://github.com/ChauhanKrish4763/tabiya/releases/latest/download/tabiya-server-linux-arm64.tar.xz   # or linux-x64
tar -xf tabiya-server-linux-arm64.tar.xz
cd tabiya-server
./tabiya-server              # try it; Ctrl+C stops it
./tabiya-server --install    # keep it running in the background
```

It prints the address to open on your other devices, such as `http://192.168.1.20:8800`. The first account created is the administrator.

- Your data is in `~/.local/share/tabiya`, with a daily backup in `backups/`. To update, replace the folder and run `--install` again.
- To start at boot without logging in: `sudo loginctl enable-linger $USER`.
- To remove the service: `./tabiya-server --uninstall`. Your data stays.
- Other options: `./tabiya-server --help`.
- It is meant for a home network. It uses plain HTTP, so do not open the port to the internet.

## Run it from the code

You need Python 3.12 or newer (on Debian and Ubuntu also the package `python3-venv`).

```bash
git clone https://github.com/ChauhanKrish4763/tabiya.git
cd tabiya
python3 run.py        # on Windows: py run.py
```

The first start downloads the rest into the folder (Python packages, Stockfish, the puzzle and opening databases, and Node.js if you do not have it), about 200 MB, and then opens your browser. After that it starts right away.

`python3 run.py --setup` only prepares everything. On a server you can then use `scripts/chess`, which adds backups, updates with rollback, and logs:

```bash
scripts/chess install                       # set up the service and start it
scripts/chess status | restart | logs -f
scripts/chess backup | backups | restore FILE
scripts/chess update                        # after changing or pulling the code
scripts/chess test
```

Settings such as the port are in `config.toml` (copy `config.example.toml`).

### Changing things

- `backend/` is FastAPI with SQLite, `frontend/` is React. `cd frontend && npm run dev` proxies to a server on port 8800.
- Lessons are in `backend/app/course/`. After editing them, `backend/.venv/bin/python scripts/check_course.py` has Stockfish check every move.
- The desktop app in `desktop/` is a window around the same server. To build it: `python3 run.py --setup`, `python3 desktop/assemble.py`, then `npm ci && npm run dist` in `desktop/`.
- Pushing a tag such as `v1.0.1` builds and publishes every download.
- How it works and why: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Licence and thanks

The code is under the [GPL 3.0 or later](LICENSE). Tabiya stands on [Stockfish](https://stockfishchess.org), [Lichess](https://lichess.org) (puzzles, games, opening data, boards, pieces and sounds), [chessops](https://github.com/niklasf/chessops) and [python-chess](https://github.com/niklasf/python-chess).

Some piece sets and one sound pack are for **non-commercial use only**. Remove them if you want to use Tabiya commercially. Every part and its author is listed in [docs/LICENCES.md](docs/LICENCES.md). Lesson videos belong to their creators and play from YouTube.
