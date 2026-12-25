from .build import *
from .openings import opening_lesson

RANK = rank(6, "Endgames that matter", "A handful of positions that decide real games", [
    lesson("square", "The square of the pawn", "endgame", "Can the king catch it? Know at a glance", [
        read("Draw a box", "From the pawn, draw a **square** to the promotion rank. If the enemy king can step inside it, it catches the pawn. If not, the pawn queens alone.", "8/8/8/7k/P7/8/8/K7 w - - 0 1", "Ya4e4 Ye4e8 Ye8a8"),
        find("Your king is far away. Is this won?", "8/8/5k2/8/P7/8/8/K7 w - - 0 1", "a5", "The square shrinks as the pawn runs, and the king is one step too late.", wrong={"Kb2": "Now the king steps into the square and catches the pawn."}),
        quiz("Same position, but Black moves first. What happens?", ["White still wins", "Black catches the pawn"], 1, "Ke6 or Ke7 enters the square in time. One tempo decides.", "8/8/5k2/8/P7/8/8/K7 b - - 0 1", "Ya4e4 Ye4e8", "w"),
        walk("Reti's miracle", "The most famous endgame study. White is hopelessly late for both pawns, and draws.",
             "Kg7 {It walks on a diagonal and chases **two** goals at once. | Gg7f6 Yf6h4 Yf6d7} h4 Kf6 {Still too far from both. Or is it?} Kb6 Ke5 {Now it threatens to help its own pawn. | Ge5d6} h3 Kd6 {| Gd6c7} h2 c7 Kb7 Kd7 {Both pawns queen.} h1=Q c8=Q+ {Draw.}", "7K/8/k1P5/7p/8/8/8/8 w - - 0 1"),
        spar("square"),
    ]),
    lesson("opposition", "The opposition", "endgame", "Two kings, and the one who moves loses", [
        read("A staring contest", "When kings face each other with one square between, the side that does **not** have to move has the **opposition**. The other king must give way.", "4k3/8/4K3/4P3/8/8/8/8 b - - 0 1", "Ye6e8 Ge7", "w"),
        find("King or pawn?", "4k3/8/3K4/4P3/8/8/8/8 w - - 0 1", "Ke6", "Take the opposition and the pawn walks in.", wrong={"e6": "Then Kd8, e7+ Ke8, and you must either drop the pawn or give stalemate."}),
        find("Now you defend. Hold the draw", "8/8/4k3/8/4P3/4K3/8/8 b - - 0 1", "Ke5", "Face to face is the simplest way, and White has to move. Any move that keeps you in front of the pawn also holds.", also=["Kd6", "Ke7", "Kd7"], hint="Take the opposition yourself."),
        find("The pawn has reached the sixth. Which way back?", "8/3k4/3P4/3K4/8/8/8/8 b - - 0 1", "Kd8", "Always **straight back**. Then whichever side the king comes, you step opposite it.", wrong={"Kc8": "Kc6 takes the opposition, and the pawn queens.", "Ke8": "Ke6 takes the opposition, and the pawn queens."}),
        spar("opp2"),
        video("V6Ofy-0cCk0", "King and Pawn Endgames: Opposition and Distant Opposition", "Chess for Charity", "Goes on to the distant opposition."),
    ]),
    opening_lesson("qg", "The Queen's Gambit", 2),
    lesson("keysquares", "Key squares", "endgame", "The three squares your king is fighting for", [
        read("King first, pawn later", "For a pawn that has not crossed the middle, the key squares are **two ranks ahead** of it: three in a row. Get your king onto any of them and the pawn will queen, whoever is to move.", "4k3/8/8/8/4P3/4K3/8/8 w - - 0 1", "Gd6 Ge6 Gf6"),
        tap("Tap the key squares of this pawn", "4k3/8/8/8/2P5/2K5/8/8 w - - 0 1", "b6 c6 d6", "Two ranks ahead: b6, c6 and d6."),
        quiz("What is the usual mistake?", ["Pushing the pawn too early", "Moving the king too far"], 0, "Each pawn move pushes the key squares further away, and it throws away a spare tempo."),
        spar("keyw"),
        read("The exception", "A **rook's pawn** is different. If the defending king reaches the corner, it is a draw even with your king in front. Remember this before you trade into one.", "k7/8/1K6/P7/8/8/8/8 b - - 0 1", "Ra8 Ya5a7", "w"),
        video("fkFXB2V3SY8", "Key Squares in King and Pawn Endgames", "Chessfactor", "IM Alex Astaneh explains why they work."),
    ]),
    lesson("breakthrough", "Pawn breakthroughs", "endgame", "Give two, queen the third", [
        find("Three against three, and Black's king is closer. Win", "8/ppp5/8/PPP5/6k1/8/8/6K1 w - - 0 1", "b6 axb6 c6 bxc6 a6", "One pawn gets through. If Black takes with the c-pawn instead, a6 does the same on the other side.", hint="Start with the pawn in the middle."),
        read("The outside passed pawn", "A passed pawn far from the others is a **decoy**. The enemy king must go and stop it, and yours eats everything it left behind.", "8/5pk1/6p1/8/P7/6P1/5PK1/8 w - - 0 1", "Ga4a8 Rg7a7 Gg2f7"),
        spar("outside"),
        drill("pawnEndgame", 4, 1000, 1400),
    ]),
    opening_lesson("french", "The French Defence", 2),
    lesson("philidor", "The Philidor draw", "endgame", "Hold rook against rook and pawn", [
        read("The sixth-rank wall", "Your king stands in front of the pawn. Put your rook on the **sixth rank** (counted from their side) so their king cannot come forward.", "4k3/R7/8/3KP3/8/1r6/8/8 b - - 0 1", "Gb3b6 Gb6g6"),
        walk("Wait, then switch", "When the pawn steps onto your wall, its king has lost its shelter.",
             "Rb6 {The wall. White cannot make progress without the pawn. | Gb6h6} e6 {Now Kd6 is threatened. | Yd5d6} Rb1 {So go to the far end, right away. | Gb1} Kd6 Rd1+ {Checks from behind, and nowhere to hide. | Rd1d6} Ke5 Re1+ Kf6 Rf1+ {White can never escape. Draw.}", "4k3/R7/8/3KP3/8/1r6/8/8 b - - 0 1"),
        quiz("When do you leave the sixth rank?", ["As soon as possible", "Only after the pawn moves there", "Never"], 1, "Before that, the king could hide in front of the pawn. After that, it cannot."),
        spar("philidor"),
    ]),
    lesson("lucena", "The Lucena win", "endgame", "Build the bridge", [
        read("One square from glory", "Your king sits in front of its pawn on the seventh, and the enemy king is cut off. If you step out, the rook checks you forever. You need a **bridge**.", "3K4/3P1k2/8/8/8/8/2r5/4R3 w - - 0 1", "Yd7d8 Rc2c8"),
        walk("Four steps", "Cut off, fourth rank, step out, block.",
             "Rf1+ {First push the king one file further. | Rf1f7} Kg7 Rf4 {The key move: the rook waits on the fourth rank. | Gf4d4} Rc1 Ke7 {Now come out.} Re1+ Kd6 Rd1+ Ke6 {Edging closer to your rook.} Re1+ Kd5 Rd1+ Rd4 {The bridge. No more checks, and the pawn queens. | Gd4 Yd7d8}", "3K4/3P1k2/8/8/8/8/2r5/4R3 w - - 0 1"),
        spar("lucena"),
        video("yrdgbB_dhg0", "The Lucena & Philidor Positions", "GM Yasser Seirawan, Saint Louis Chess Club", "The two positions every player should know, from a wonderful teacher."),
    ]),
    lesson("rookactivity", "Active rooks", "endgame", "In rook endings, activity beats pawns", [
        read("Behind the pawn", "Rooks belong **behind** passed pawns, yours or theirs. Behind your own, the rook gains space with each step. In front of it, the rook gets smaller and smaller.", "8/5pkp/6p1/8/P7/6P1/5PKP/R2r4 w - - 0 1", "Ga1a4 Ga4a8"),
        quiz("You can defend a weak pawn passively, or give it up for an active rook. What do strong players do?", ["Usually defend", "Usually go active"], 1, "A rook that attacks from behind or from the side is often worth more than a pawn."),
        spar("behind"),
        drill("rookEndgame", 4, 1050, 1450),
        video("1VHJ8EU2eeE", "Rook Endgames You Should Know", "Saint Louis Chess Club", "A friendly overview."),
    ]),
    lesson("minor", "Bishops and draws", "endgame", "When an extra pawn, or two, is not enough", [
        read("Opposite colours", "If each side has one bishop and they stand on **different colours**, the defender can build a wall on squares the attacker can never touch. Two extra pawns are sometimes not enough.", "8/3k4/3b4/3P4/2K1P3/8/8/5B2 b - - 0 1", "Rd6 Ye5"),
        spar("oppb"),
        read("The wrong bishop", "With a **rook's pawn**, your bishop must control the corner where it queens. If it runs on the other colour, the defender sits in the corner and laughs.", "7k/8/8/6KP/8/8/8/3B4 b - - 0 1", "Rh8 Yd1h5", "w"),
        spar("wrongb"),
    ]),
])
