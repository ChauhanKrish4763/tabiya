from .build import *
from .openings import opening_lesson

RETI = "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Nf6 Qd3 e5 dxe5 Qa5+ Bd2 Qxe5 O-O-O Nxe4"

RANK = rank(5, "Tactics that win games", "Patterns you will use in every single game", [
    lesson("discovered", "Discovered attacks", "tactics", "Step aside and let another piece fire", [
        read("Two moves in one", "One piece moves and uncovers an attack from the piece behind it. The moving piece can make **its own** threat for free.", "4k3/pp3ppp/8/4N3/7q/8/PP3PPP/4R1K1 w - - 0 1", "Re1e8 Ge5f3 Rf3h4"),
        find("Uncover the rook and win the queen", "4k3/pp3ppp/8/4N3/7q/8/PP3PPP/4R1K1 w - - 0 1", "Nf3+", "The rook gives check while the knight attacks the queen.", also=["Ng6+"]),
        video("XTNplr3nwck", "Discovered Attack: Concepts, Principles and Examples", "Chess Vibes", "How to see the battery before your opponent does."),
        drill("discoveredAttack", 5, 850, 1200),
    ]),
    lesson("double", "Double check", "tactics", "The king has only one answer: run", [
        read("Nothing else helps", "When two pieces check at once, capturing one or blocking one is not enough. The king **must move**. If it cannot, it is mate, however many defenders stand around.", "r6k/pp4pp/7N/8/8/1Q6/PPq3PP/7K w - - 0 1", "Yh6 Yb3g8"),
        find("Vienna, 1910. Reti gave up his queen on move nine", after(RETI), "Qd8+ Kxd8 Bg5+ Kc7 Bd8#", "The bishop and the rook check together. On Ke8 instead, Rd8 is mate.", hint="Drag the king onto the d-file, where your rook is waiting."),
        quiz("You are in double check. What can you do?", ["Capture one attacker with another piece", "Block one line", "Only move the king"], 2, "The king may capture one of them itself, but it has to be the king that moves."),
        drill("doubleCheck", 4, 900, 1300),
    ]),
    opening_lesson("vienna", "The Vienna Game", 2),
    lesson("defender", "Remove the defender", "tactics", "Take the guard, then the treasure", [
        read("Who is holding this together?", "When a target is protected, do not give up. Ask **what** protects it, and whether you can capture it, chase it, or give it a more urgent job.", "6k1/pp3ppp/2n5/1B6/3b4/8/PP3PPP/3R2K1 w - - 0 1", "Rd1d4 Yc6d4 Gb5c6"),
        find("Win a piece", "6k1/pp3ppp/2n5/1B6/3b4/8/PP3PPP/3R2K1 w - - 0 1", "Bxc6 bxc6 Rxd4", "First the guard, then the bishop."),
        read("Overloaded", "A piece with **two jobs** can only do one. Attack both and something falls. Look for a queen guarding two pieces, or a rook guarding the back rank and a knight.", "3r2k1/5ppp/8/q7/8/8/4QPPP/4R1K1 w - - 0 1", "Yd8e8 Re2e8"),
        drill("capturingDefender", 3, 900, 1300, "Take the guard."),
        drill("deflection", 4, 900, 1300, "Drag the guard away."),
    ]),
    lesson("decoy", "Lure the king", "tactics", "Give something to get the king where you want it", [
        read("An offer it cannot refuse", "A **decoy** pulls a piece onto a bad square. Usually it is the king, and usually a fork or a mate is waiting there.", "3q2k1/5p1p/6p1/6N1/8/2Q5/5PPP/6K1 w - - 0 1", "Gc3h8 Yg5f7"),
        find("Your knight is attacked. Forget defending", "3q2k1/5p1p/6p1/6N1/8/2Q5/5PPP/6K1 w - - 0 1", "Qh8+ Kxh8 Nxf7+", "The king is pulled to h8, the knight forks it with the queen, and you end up a knight ahead.", hint="Where would the king have to stand for Nxf7 to be a fork?"),
        drill("attraction", 5, 950, 1350),
    ]),
    lesson("smothered", "The smothered mate", "tactics", "A knight mates a king buried by its own army", [
        find("Mate in one", "6rk/6pp/7N/8/8/8/8/6K1 w - - 0 1", "Nf7#", "Every escape square is taken by a friend, and nothing can block a knight."),
        walk("Philidor's legacy", "Known for five hundred years and still winning games.",
             "Nf7+ {Check. | Rf7h8} Kg8 Nh6+ {Double check, from the queen and the knight. | Rb3g8 Rh6g8} Kh8 Qg8+ {The queen gives herself up. | Rb3g8} Rxg8 Nf7# {Buried alive. | Rf7h8}", "r6k/pp4pp/8/6N1/8/1Q6/PPq3PP/7K w - - 0 1"),
        find("Now you", "r6k/pp4pp/8/6N1/8/1Q6/PPq3PP/7K w - - 0 1", "Nf7+ Kg8 Nh6+ Kh8 Qg8+ Rxg8 Nf7#", "Check, double check, queen, knight."),
        video("SDkZiwb07uA", "How To Win With The Smothered Mate", "Chess Explained", "More ways to reach it."),
        drill("smotheredMate", 4, 900, 1400),
    ]),
    opening_lesson("caro", "The Caro-Kann", 2),
    lesson("patterns", "A gallery of mates", "tactics", "Patterns with names are easier to remember", [
        read("Why learn names?", "Strong players do not calculate these mates. They **recognise** them. Learn the shape, and your eye will find it in the middle of a messy position."),
        find("Anastasia's mate: knight and rook against the side", "5r2/4Nppk/8/4R3/8/8/5PPP/6K1 w - - 0 1", "Rh5#", "The knight covers g8 and g6."),
        find("The Arabian mate: the oldest of them all", "7k/1R6/5N2/8/8/8/8/6K1 w - - 0 1", "Rh7#", "The knight protects the rook and covers g8."),
        find("Boden's mate: two bishops crossing", "2kr4/3p1ppp/2p5/8/5B2/8/4BPPP/6K1 w - - 0 1", "Ba6#", "One bishop on each side of the king. Beware when you castle long with the c-pawn moved."),
        find("The epaulette: a king between its own rooks", "3rkr2/8/8/8/2Q5/8/5PPP/6K1 w - - 0 1", "Qe6#", "The rooks sit on its shoulders and take away the exits."),
        drill("mateIn2", 5, 900, 1250),
    ]),
    lesson("cct", "Checks, captures, threats", "tactics", "The order to think in", [
        read("Look at the loud moves first", "On every move, for both sides:\n\n**1.** All **checks**\n**2.** All **captures**\n**3.** All **threats**\n\nLoud moves limit the replies, so you can see further. Most blunders are a loud move that nobody looked at."),
        quiz("You are about to play a quiet move. What is the last thing to ask?", ["Is it pretty?", "What checks and captures will my opponent have?", "How much time is left?"], 1, "This one habit is worth a couple of hundred rating points."),
        video("C7mX2woX_JI", "How To Calculate In Chess: Captures", "Dina Belenkaya", "Part of a clear series on this very method."),
        drill("mix", 5, 950, 1250, "No theme given. Use the checklist."),
    ], more=[("/train/run/streak", "Try a puzzle streak")]),
    lesson("inbetween", "In-between moves", "tactics", "Who says you must recapture?", [
        read("The move before the move", "Your piece was taken. Everyone expects you to take back. First ask whether a **check** or a **bigger threat** is available. The recapture will often still be there one move later."),
        quiz("Your opponent took your knight and you can take back. What should you check first?", ["Whether a check improves things before you recapture", "Nothing, just take", "Whether they offered a draw"], 0, "German players call it Zwischenzug. It wins whole pieces."),
        drill("intermezzo", 4, 1000, 1450),
    ]),
])
