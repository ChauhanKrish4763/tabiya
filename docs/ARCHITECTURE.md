# Architecture and decisions

    browser (React) -- HTTP + WebSocket --> one uvicorn process (FastAPI)
                                              |-- SQLite (WAL): app.db, openings.db, puzzles.db
                                              |-- Stockfish, interactive slot (live analysis, moves)
                                              '-- Stockfish, background slot (reviews, niced)

**One process, no Docker, no Redis.** Rooms, clocks and the engine queue live in memory in one place, so there is nothing
to synchronise. LAN games are also written to the database on each move and restored after a restart.

**SQLite.** One household writes little. WAL lets reads continue during writes. A backup is one verified file.

**Two engine slots.** One Stockfish process uses about 400 MB, so there is a single interactive engine shared by everybody,
working in slices of 2.5 seconds so that several people analysing take turns. An engine opponent's move jumps the queue.
Reviews use a second, low-priority engine that pauses when the interactive one is busy, when the CPU is hot, or when memory is low.
Measured on a Pi 5: 411k positions/s on one thread, 731k on two, no gain on three. Finished evaluations are cached.

**Strength.** From 1320 up, Stockfish's own `UCI_Elo` is used. It cannot go lower, so weaker levels choose among
shallow candidate moves with a weighting. Those numbers are approximate, and the setup screen says so.

**Bot openings.** Below 2000 the bot starts from the opening database (`openings.book_move`): moves of masters and players above 1800,
for about 4 moves at 400 and 9 near 2000. Popular moves are likelier, and moves it chose in the user's last 12 games are avoided.

**The bot's pace.** Games against Stockfish have no clock. The engine answers within a second or so; `pacing.py` picks a human-looking
delay around the chosen speed and the browser holds the move back that long, so the engine is not kept busy. A manual depth
changes the bot's real strength, so those games are not rated.

**Move symbols** on the board come from a quick depth-13 check, so a full review can judge a move differently. In a game played without
help they appear only once it is over.

**Two arrow systems.** `frontend/src/board/Arrows.tsx` has separate SVG layers with separate data. The played-move layer is computed
from the position on show and holds no state. The annotation layer holds what the user drew, per position. Neither reads the other.
Engine suggestions are a third layer of solid blue arrows: the best move, and the second only if it is safe too (`goodMoves` in `lib/engine.ts`). Lessons have a fourth for their own markers.
A left click that makes no move removes the drawn arrows. If it does make a move, they stay with the old position and return with it.
Saved studies pass `keepShapes`, because their arrows are content.

**Saving.** On the analysis board, Save writes over the opened study and Save as makes a new one. Unsaved changes are kept in the browser tab
until they are saved or discarded. Repertoires still save themselves, because practice uses the stored copy.
PGN is the one format for export and import; it carries side lines, comments, symbols and arrows.

**Learning.** Lessons are Python in `backend/app/course/`, written with the small vocabulary in `build.py` (read, walk, line, find,
tap, quiz, drill, spar, video) and compiled at start, which replays every move, so an illegal line stops the server from starting.
`scripts/check_course.py` compares them with Stockfish. Ranks open one by one; a checkpoint opens the next rank early.
Missed steps become spaced-repetition cards of kind `lesson`. XP is a ledger (`xp.py`): each row names its source, so nothing can
pay twice, and streaks, quests and daily goals are computed from it. Celebrations wait until a lesson is over.
YouTube is contacted only when a learner presses play.

**Reviews.** Moves are classified by loss of winning chances rather than centipawns, so an error in a won position
counts for less. Thresholds and the accuracy formula are in `review.py`. The labels follow the usual names; the exact rules
are this project's and will differ from other sites.
The game rating ("played like") is the rating at which a typical game gives away as much as this one (`review.game_rating`). Its table was
measured on 35,000 sides of evaluated Lichess games, so it is on the Lichess scale. A single game says only roughly how strong a player is.
Moves tried on the board during a review leave the game: the board dims and the live engine takes over until the user goes back.

**Explanations are computed, not generated.** `tactics.py` establishes facts from the board and engine line (what is attacked, defended,
captured, mated). `positional.py` provides judgements such as activity or weak pawns; these are marked *interpretation* in the interface.
Nothing is said when no rule applies. No language model is involved.

**Fair play.** While a player is in a LAN game, the server refuses engine help beyond what both players agreed to, on every
endpoint. A second device or a second account cannot be detected.

**Opening statistics** come from tournament broadcasts (both players 2200+, engine tournaments excluded) and a sample of
online games, 24 plies deep. They are shown apart from engine evaluations.

**Security.** Argon2id password hashes, random session tokens stored hashed, HttpOnly SameSite cookies, origin checks, login rate limits.
Traffic is plain HTTP, which is normal on a home network but readable by others on it. Do not forward this port to the internet;
use a VPN such as Tailscale for remote access.

**Not built:** engine-versus-engine tournaments, which would occupy the only interactive engine for hours.

**Packages.** `desktop/server.py` starts the unchanged application anywhere: it sets the data folder, finds Stockfish and supplies what other
systems lack. PyInstaller turns it into one folder (`desktop/assemble.py`), which is the server download. The desktop app is Electron around
that same folder. It binds to 127.0.0.1 unless the person chooses to share it, and closes the server through its standard input,
so no process is left behind. The databases are too large for git; `run.py` fetches them from the release `data-1` and checks them.
On macOS, Stockfish keeps its original file (`signIgnore`): signing it again cuts the Intel build off from its built-in network.
