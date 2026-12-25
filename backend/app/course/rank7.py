from .build import *
from .openings import opening_lesson

GIFT = "rnbq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 7"
MINOR = "r1bq1rk1/pp1nbppp/2p2n2/3p2B1/3P4/2NBPN2/PPQ2PPP/R4RK1 w - - 0 10"

RANK = rank(7, "Middlegame plans", "What to do when there is nothing to take", [
    lesson("outposts", "Outposts", "middlegame", "A home for your knight that no pawn can disturb", [
        read("A hole in the wall", "An **outpost** is a square that enemy pawns can no longer attack. A knight there, backed by one of your pawns, is often as strong as a rook.", "r2q1rk1/pp2bppp/2np4/2p1p3/2P1P3/2NP4/PP3PPP/R1BQ1RK1 w - - 0 1", "Gd5 Yc3d5 Ye4d5 Yc4d5"),
        tap("Each side has one great outpost in the centre. Tap both", "r2q1rk1/pp2bppp/2np4/2p1p3/2P1P3/2NP4/PP3PPP/R1BQ1RK1 w - - 0 1", "d5 d4", "No black pawn can ever attack d5, and no white pawn can ever attack d4."),
        find("Use yours", "r2q1rk1/pp2bppp/2np4/2p1p3/2P1P3/2NP4/PP3PPP/R1BQ1RK1 w - - 0 1", "Nd5", "Black can trade it off, but a pawn takes back and White gains space.", loose=True),
        quiz("How do you fight a knight on an outpost?", ["Attack it with a pawn", "Trade it for one of your pieces", "Ignore it"], 1, "By definition no pawn can reach it. So offer a trade, ideally your worse piece for their best."),
        video("-jH7C636jK8", "Weak Squares vs Outposts vs De Facto Outposts", "Dr. Can's Chess Clinic", "Clear definitions with examples."),
    ], more=[("/train/positional/piece", "Improve a piece")]),
    lesson("bishops", "Good and bad bishops", "middlegame", "Your pawns decide", [
        read("Look at your pawns", "A bishop is **bad** when its own pawns stand on its colour and block it. It is **good** when they stand on the other colour.\n\nPut your pawns on the opposite colour of your bishop.", after("e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3"), "Rc8 Yd5 Ye6 Yf7", "w"),
        quiz("In the French Advance, which black piece is the problem child?", ["The knight on c6", "The bishop on c8", "The bishop on f8"], 1, "It is locked behind e6 and d5. Black's plans often start with trading it or freeing it.", after("e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3"), side="b"),
        quiz("You have a bad bishop. Which is not a cure?", ["Trade it", "Move it outside the pawn chain", "Put more pawns on its colour"], 2, "That only makes it worse."),
        video("CjKjPE3y8zA", "Good Knight vs Bad Bishop", "michechess", "One instructive game from start to finish."),
        drill("bishopEndgame", 3, 1150, 1500, "Bishops in the endgame."),
    ], more=[("/train/positional/exchange", "Trade or keep?")]),
    lesson("files", "Open files", "middlegame", "Roads for your rooks", [
        read("Rooks need roads", "An **open file** has no pawns. The rook that takes it first can march to the **seventh rank**, where pawns are still at home and the king is stuck behind them.", "r5k1/ppp2ppp/8/8/8/8/PPP2PPP/3R2K1 w - - 0 1", "Gd1d7 Yd7b7 Yd7f7"),
        find("Use the open file", "r7/ppp2ppk/7p/8/8/8/PPP2PPP/3R2K1 w - - 0 1", "Rd7", "The rook hits c7 and f7 at the same time. Black cannot save both."),
        quiz("Both rooks could go to the open file. Which order is usual?", ["Rook first, then double behind it", "Queen first, rooks behind"], 0, "The cheaper piece leads. If a queen leads, a rook can chase her away."),
        video("RhKPC8OItRo", "The Power of Open Files in Chess", "Bad Bishop Chess Channel", "How to open a file, then use it."),
        drill("rookEndgame", 3, 1150, 1500),
    ], more=[("/train/positional/plan", "Find the plan")]),
    opening_lesson("scotch", "The Scotch Game", 2),
    lesson("weakpawns", "Weak pawns", "middlegame", "Isolated, doubled, backward", [
        read("Pawns that need a babysitter", "**Isolated:** no friendly pawn on a neighbouring file.\n**Doubled:** two on one file.\n**Backward:** left behind, with an enemy guard on the square ahead.\n\nA pawn is only weak if you can **attack** it, so look for an open file in front of it.", "r4rk1/p1p2ppp/2p5/8/4p3/1P2P3/1P1P1PPP/R4RK1 w - - 0 1", "Ra7 Rc6 Rc7"),
        tap("Tap every isolated black pawn", "r4rk1/p1p2ppp/2p5/8/4p3/1P2P3/1P1P1PPP/R4RK1 w - - 0 1", "isolated:b", "No neighbours on either side. The doubled c-pawns are isolated too."),
        tap("Now White's isolated pawns", "r4rk1/pp3ppp/2n5/3p4/8/P1P1P3/2P2PPP/R4RK1 w - - 0 1", "isolated:w", "Check both neighbouring files for each pawn."),
        quiz("How do you play against a weak pawn?", ["Take it as fast as possible", "Blockade it, attack it, then tie the enemy down"], 1, "Often the real prize is not the pawn. It is the passive pieces that guard it."),
        video("yIi02rQma3Y", "Weak pawns overview: isolated, backward, doubled", "NM Dan Heisman", "Definitions you can trust."),
    ], more=[("/train/positional/weakness", "Spot the weak pawn")]),
    lesson("iqp", "The isolated queen's pawn", "middlegame", "Strong now, weak later", [
        read("A pawn with two faces", "The lone pawn on d4 gives White **space**, open lines and the e5 square. In the endgame it is just a target.\n\nWith it, attack and keep pieces on. Against it, trade pieces and block it.", "r1bq1rk1/pp2bppp/2n1pn2/8/2BP4/2N2N2/PP2QPPP/R1BR2K1 w - - 0 1", "Yd4 Ge5 Rd5"),
        quiz("You are playing **against** the isolated pawn. Where does your knight belong?", ["On d5, right in front of it", "On a5", "On f8"], 0, "Blockade first. A blocked pawn also blocks its own pieces.", "r1bq1rk1/pp2bppp/2n1pn2/8/2BP4/2N2N2/PP2QPPP/R1BR2K1 w - - 0 1", side="b"),
        quiz("You **have** the isolated pawn. Which trade suits you?", ["Swap queens and minor pieces", "Avoid trades and look for the d5 push"], 1, "The push d4 to d5 opens everything while your pieces are better placed."),
        video("7JBDkazXyiI", "The Isolated Queen Pawn, Part 1", "Jim's Chess Channel", "Plans for both sides."),
        video("Nm3b6PbQFT0", "How to Play Against an Isolated Pawn", "Soren Chess Coach", "The other side of the story."),
    ]),
    lesson("minority", "The minority attack", "middlegame", "Two pawns attack three", [
        walk("Make a weakness", "In the Queen's Gambit Exchange, White's a- and b-pawns march at Black's three. The aim is not to queen a pawn, but to leave Black with a **weak** one.",
             "Rab1 {Supports b4. | Gb1b4} a5 a3 {Insists.} Re8 b4 {Here it comes. | Gb4b5} axb4 axb4 {Next is b5, hitting c6. After a trade there, c6 or d5 will need care for the rest of the game. | Gb4b5 Rb5c6}", MINOR),
        quiz("After b5 and a trade on c6, what does White usually attack?", ["The king", "The backward pawn on c6, along the c-file", "The pawn on h7"], 1, "Rooks go to the c-file, a knight heads for c5 or e5."),
        quiz("How should Black respond?", ["Wait and defend", "Play on the kingside and in the centre at the same time"], 1, "If Black only defends, the plan works by itself. Ne4 and a kingside attack are the classic answers."),
        video("sJqxsDUdk8Y", "How to Minority Attack in Chess", "NM Sean Lei", "See it in full games."),
    ], more=[("/train/positional/plan", "Find the plan")]),
    lesson("greekgift", "The Greek gift", "middlegame", "Bishop takes h7, check", [
        read("When is it sound?", "The bishop crashes in on h7, the knight jumps to **g5** and the queen to **h5**. Look for these signs:\n\nNo black knight on f6. Your knight can reach g5 safely. Your queen can reach the h-file. A pawn on **e5** helps a lot.", GIFT, "Rd3h7 Gf3g5 Gd1h5 Ye5"),
        find("Open the gift", GIFT, "Bxh7+ Kxh7 Ng5+ Kg8 Qh5", "Mate on h7 is threatened, and the king has no good defenders nearby.", hint="Bishop, knight, queen."),
        walk("Why Black cannot hold", "The main line, to the end.",
             "Bxh7+ Kxh7 Ng5+ Kg8 Qh5 {Threat: Qh7 mate. | Rh5h7} Re8 {Makes room for the king.} Qxf7+ {Not at once h7. First cut off the escape. | Rf7} Kh8 Qh5+ Kg8 Qh7+ Kf8 Qh8+ Ke7 Qxg7# {The e5 pawn covers the last squares. | Rg7e7 Ge5d6 Ge5f6}", GIFT),
        video("rJVaFwG2AzM", "Grandmaster's Guide to the Greek Gift Sacrifice", "ChessMood", "Including the cases when it fails."),
        drill("kingsideAttack", 4, 1150, 1500),
    ]),
    opening_lesson("sicilian", "The Sicilian Defence", 2),
    lesson("opposite", "Opposite-side castling", "middlegame", "A race, so do not look back", [
        read("Push the pawns you did not castle behind", "With kings on opposite wings you can throw pawns at theirs without exposing your own. The first to **open a file** usually wins.", after("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 Be3 Bg7 f3 O-O Qd2 Nc6 Bc4 Bd7 O-O-O"), "Gh2h4 Gh4h5 Rc8c3", "w"),
        quiz("What matters most in such a race?", ["Winning pawns", "Speed: each move should bring the attack closer", "Keeping everything protected"], 1, "Spend a move on defence only when you must."),
        quiz("They push h4 and h5 at your g6 pawn. What is often the best reaction?", ["Move the g-pawn", "Counterattack at once on the other wing"], 1, "Every pawn you move in front of your king opens a line for them."),
        video("BtUneWJ1z7Q", "Opposite Side Castling in Chess", "ChessKid", "Short and clear."),
        drill("exposedKing", 4, 1150, 1500),
    ]),
    lesson("prophylaxis", "Stop their plan", "middlegame", "The quiet question strong players ask", [
        read("What does my opponent want?", "Before you look for your own plan, imagine it is their move **twice**. What would they play? If it hurts, stop it now, while it is cheap. This is **prophylaxis**."),
        quiz("Your position is better and nothing is urgent. What would Karpov do?", ["Attack at all costs", "Take away the opponent's last useful idea first", "Offer a draw"], 1, "With no plan left, the other side slowly runs out of good moves."),
        drill("defensiveMove", 4, 1150, 1500, "Find the move that keeps you safe."),
        drill("quietMove", 3, 1200, 1550, "No check, no capture. Just a strong quiet move."),
    ], more=[("/train/positional/defence", "Hold the position")]),
])
