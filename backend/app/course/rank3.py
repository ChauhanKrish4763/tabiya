from .build import *

RANK = rank(3, "Stop losing pieces", "Most games below 1200 are decided by free pieces", [
    lesson("counting", "Count before you capture", "tactics", "Attackers, defenders, and who comes out ahead", [
        read("Count both sides", "Look at the square you want to capture on.\n\nCount your **attackers** and their **defenders**. With more attackers than defenders you usually win something, as long as your cheap pieces go first.", "3q2k1/5ppp/8/3n4/8/8/3R1PPP/3Q2K1 w - - 0 1", "Gd2d5 Gd1d5 Rd8d5"),
        find("Two attackers against one defender. Use it", "3q2k1/5ppp/8/3n4/8/8/3R1PPP/3Q2K1 w - - 0 1", "Rxd5", "If Black takes back, your queen takes the queen. So the knight is simply gone."),
        quiz("White has two attackers on d5 and Black one defender. Should the knight take?", ["Yes, two beats one", "No, it costs more than it wins"], 1, "Knight takes, pawn takes, rook takes: you gave **3** and got **2**. Counting pieces is not enough. Count their value too.", "4k3/8/4p3/3p4/8/4N3/8/3RK3 w - - 0 1", "Ge3d5 Gd1d5 Re6d5"),
        quiz("You are a rook ahead. What should you do with the other pieces?", ["Trade them", "Avoid trades"], 0, "Fewer pieces means fewer tricks for them, and your extra rook counts for more. When you are behind, do the opposite."),
        drill("hangingPiece", 3, 500, 800),
    ]),
    lesson("loose", "Loose pieces fall off", "tactics", "Find undefended pieces, yours and theirs", [
        read("LPDO", "**Loose pieces drop off.** A piece nobody defends is a target, even if nothing attacks it yet. Before each move, scan the board for loose pieces on **both** sides.", "6k1/pp3p1p/2n3p1/3r4/1b6/5N2/PP3PPP/3R2K1 w - - 0 1", "Rd5"),
        find("One black piece is loose. Take it", "6k1/pp3p1p/2n3p1/3r4/1b6/5N2/PP3PPP/3R2K1 w - - 0 1", "Rxd5", "The knight protects the bishop, but nobody looked after the rook."),
        tap("Tap every black piece (not pawns) that nobody defends", "r3r1k1/1p1q1ppp/p1n5/3b4/8/1n1P1N2/PPQ1BPPP/R3R1K1 w - - 0 1", "undefended:b", "Follow each piece and ask who would take back."),
        tap("Now your own side. Tap every loose white piece", "r2q1rk1/pp3ppp/2n1b3/8/1b2N3/3B1N2/PPQ2PPP/R1B2RK1 w - - 0 1", "undefended:w", "Checking your own loose pieces takes three seconds and saves most games."),
        video("Ao9iOeK_jvU", "Chess Fundamentals #1: Undefended Pieces", "John Bartholomew", "The best single video for players under 1400."),
        drill("hangingPiece", 4, 600, 950),
    ]),
    lesson("answers", "Five answers to a threat", "basics", "Do not panic, choose", [
        read("When something is attacked", "You have five options:\n\n**Move** it. **Defend** it. **Block** the line. **Capture** the attacker. Or make a **bigger threat**.\n\nRun through all five before you touch a piece.", "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3", "Rh5f7 Rc4f7"),
        find("White threatens mate on f7. Stop it", "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3", "g6", "Blocks the queen and attacks her at the same time. Defending with tempo is the best kind.", also=["Qe7", "Qf6"], wrong={"Nf6": "This attacks the queen, but Qxf7 is checkmate first."}),
        quiz("Your knight is attacked by a pawn. Which answer almost never works?", ["Move it", "Defend it", "Capture the pawn"], 1, "If a pawn takes your defended knight and you take back, you still lost 3 for 1."),
        quiz("Your queen is attacked, and you can give checkmate. What do you do?", ["Save the queen", "Give checkmate"], 1, "The biggest threat wins. Always check whether you can ignore theirs."),
        drill("defensiveMove", 3, 700, 1050),
    ]),
    lesson("fork", "The fork", "tactics", "One piece, two targets", [
        read("Attack two things at once", "Your opponent has one move. If you make **two threats**, one of them gets through. That is a fork, and knights are the masters of it.", "r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1", "Gd5c7 Rc7a8 Rc7e8"),
        find("Fork the king and rook", "r3k3/pp3ppp/8/3N4/8/8/PP3PPP/4K3 w - - 0 1", "Nc7+", "The king must move, and then the rook falls."),
        find("Pawns fork too", "6k1/pp3ppp/8/2n1n3/8/8/PP1PBPPP/6K1 w - - 0 1", "d4", "The cheapest fork there is: one pawn step attacks both knights."),
        video("MbMslp2WcI0", "The Chess Tactics Guide For Beginners", "Chess Vibes", "Forks, pins and skewers side by side."),
        drill("fork", 5, 600, 950),
    ]),
    lesson("pin", "The pin", "tactics", "A piece that dares not move", [
        read("Stuck in place", "A **pinned** piece shields something more valuable behind it. If that is the king, moving is illegal. If it is the queen, moving is just expensive.\n\nA pinned piece is also a poor defender.", "2b1k3/1p3ppp/2n5/1B6/3P4/8/1P3PPP/2B1K3 w - - 0 1", "Rb5e8 Yc6"),
        find("The knight is pinned. Pile up on it", "2b1k3/1p3ppp/2n5/1B6/3P4/8/1P3PPP/2B1K3 w - - 0 1", "d5", "The knight cannot run, so a pawn attack wins it.", wrong={"Bxc6+": "That swaps bishop for knight, which is even. The knight was not going anywhere, so attack it again."}),
        find("Pin the queen", "4k3/pp2q3/8/8/8/8/PP3PPP/R4K2 w - - 0 1", "Re1", "She cannot leave the file, because her king is behind her. Your king protects the rook, so you win a queen for a rook."),
        quiz("A pawn is pinned to its king. Does it really defend the square in front of it?", ["Yes", "Not if capturing would expose the king"], 1, "Look for squares that only a pinned piece protects. They are free for you."),
        drill("pin", 5, 600, 1000),
    ]),
    lesson("skewer", "The skewer", "tactics", "A pin turned inside out", [
        read("The big one is in front", "In a skewer the **valuable** piece stands in front. It has to step aside, and you take what was behind it.", "8/8/3k3q/8/8/8/5PPP/R5K1 w - - 0 1", "Ga1a6 Ra6h6"),
        find("Skewer king and queen", "8/8/3k3q/8/8/8/5PPP/R5K1 w - - 0 1", "Ra6+", "The king steps off the sixth rank and the queen is yours."),
        find("Now with a bishop", "7r/8/8/4k3/8/8/3B1PPP/6K1 w - - 0 1", "Bc3+", "King first, rook behind it, all on one diagonal."),
        quiz("What should make you look for a skewer?", ["Two enemy pieces on one line", "A closed centre", "Doubled pawns"], 0, "King and queen, queen and rook, king and rook: if they share a line, look for a rook, bishop or queen that can join it."),
        drill("skewer", 4, 600, 1100),
    ]),
    lesson("queenmate", "Mate with the queen", "endgame", "Box the king in, then bring help", [
        walk("The knight's-move trick", "Keep the queen a **knight's move** from the king. It can only shuffle towards the edge.",
             "Qg6 {A knight's move from e5. No checks needed. | Gg6 Ye5} Kd5 Qf6 {Copy the king. | Gf6 Yd5} Kc5 Qe6 {Again. | Ge6 Yc5} Kb5 Qd6 {And again. The box shrinks. | Gd6 Yb5} Ka5 Qb8 {Stop copying. The king is on the edge, so lock the door. | Gb8b1} Ka4 Kd2 {Now walk your king over. | Ge1d2} Ka3 Kc3 {Close enough to protect the queen. | Gc3} Ka4 Qb4# {Mate, guarded by the king. | Rb4a4 Gc3b4}", "8/8/8/4k3/8/8/2Q5/4K3 w - - 0 1"),
        find("Finish it, but carefully", "k7/2K5/8/8/8/8/8/1Q6 w - - 0 1", "Qb7#", "Protected by your king.", also=["Qa1", "Qa2", "Qb8"], wrong={"Qb6": "Stalemate! The king has no move and is not in check."}),
        spar("kq"),
        video("APSL8uNJ0Bw", "How to Checkmate with King & Queen and King & Rook", "Pawn to Legend", "Both basic mates, slowly."),
    ]),
    lesson("principles", "Golden rules of the opening", "opening", "What to do before you know any theory", [
        read("Three jobs", "**1. Centre.** Put a pawn on e4 or d4.\n**2. Develop.** Bring out knights and bishops, each once.\n**3. King.** Castle early.\n\nDo those three and you will reach a decent position against anyone.", after("e4 e5 Nf3 Nc6 Bc4 Bc5"), "Ge4 Gf3 Gc4 Ye1g1", "w"),
        walk("The rules in action", "Every move does a job.", "e4 {Takes the centre and frees the bishop and queen.} e5 Nf3 {Develops and attacks e5. | Rf3e5} Nc6 {Defends by developing.} Bc4 {Develops and eyes f7. | Yc4f7} Bc5 O-O {King safe after four moves.} Nf6 d3 {Protects e4 and opens a road for the other bishop. | Gd3e4 Yc1g5}"),
        quiz("Which of these breaks the rules?", ["2. Nf3", "2. Bc4", "2. a4"], 2, "It does nothing for the centre, development or the king.", after("e4 e5")),
        quiz("When is it fine to move a piece twice in the opening?", ["Never", "When it wins something or avoids losing something", "Whenever you like"], 1, "Rules are for quiet positions. Free pieces come first."),
        find("Black moved a pawn too many and pinned the knight carelessly. Punish it", "rn1qkbnr/ppp2p1p/3p2p1/4p3/2B1P1b1/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 0 5", "Nxe5 Bxd1 Bxf7+ Ke7 Nd5#", "Legal's mate. If Black is wise and does not take the queen, you are still a pawn up.", hint="Is the knight really pinned if you can give mate?"),
        video("nROIk2oUBX4", "9 Most Important Chess Opening Principles", "Hanging Pawns", "The same rules in more depth, with exceptions."),
    ]),
])
