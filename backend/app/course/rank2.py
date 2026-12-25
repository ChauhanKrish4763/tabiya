from .build import *

RANK = rank(2, "First steps", "How the pieces move and how a game ends", [
    lesson("board", "The board", "basics", "Names for every square, and what each piece is worth", [
        read("Every square has a name", "Columns are **files**, a to h. Rows are **ranks**, 1 to 8. A square is named by its file and then its rank, so the marked square is **e4**.\n\nWhite always starts on ranks 1 and 2.", m="Ge4 Ye1e4"),
        tap("Tap d5", START, "d5", "File d, rank 5. Once you can name squares without counting, chess books and videos open up."),
        tap("Tap f7, the softest spot in Black's camp", START, "f7", "Only the king guards f7 at the start. Many early attacks aim there."),
        read("What the pieces are worth", "Count material in pawns:\n\nPawn **1**, knight **3**, bishop **3**, rook **5**, queen **9**.\n\nThe king has no price. Lose it and the game is over.", m="Ga1 Gb1 Gc1 Gd1"),
        quiz("You can give up a rook to win a bishop and a pawn. Who gains?", ["You do", "Your opponent does", "It is even"], 1, "A rook is 5. Bishop and pawn make 4. You would be one pawn worse off."),
        quiz("Which trade is even?", ["Knight for bishop", "Queen for rook", "Rook for knight"], 0, "Knight and bishop are both worth about 3."),
        video("OCSbzArwB10", "How To Play Chess: The Ultimate Beginner Guide", "GothamChess", "The whole game in one sitting. Good if any rule still feels shaky."),
    ]),
    lesson("sliders", "Rook, bishop, queen", "basics", "The pieces that slide", [
        read("They slide until something stops them", "The **rook** moves along files and ranks. The **bishop** moves along diagonals and never leaves its colour. The **queen** does both.\n\nNone of them can jump.", "4k3/8/8/8/3Q4/8/8/4K3 w - - 0 1", "Gd4d8 Gd4h4 Gd4h8 Gd4a7"),
        find("Take the pawn with the rook", "4k3/8/8/3p4/8/8/8/3RK3 w - - 0 1", "Rxd5", "The d-file is clear, so the rook slides straight up and captures."),
        find("Take the knight with the bishop", "4k3/8/5n2/8/3B4/8/8/4K3 w - - 0 1", "Bxf6", "Two steps along the diagonal."),
        find("What can the queen win?", "4k3/pp6/8/1n6/8/3Q4/8/4K3 w - - 0 1", "Qxb5+", "The queen moves like a bishop here. The knight had no defender, so it is free.", hint="Look along the diagonals from d3."),
        tap("Tap every square the rook can move to", "4k3/8/8/1p1R1P2/8/3P4/8/4K3 w - - 0 1", "reach:d5", "It captures the enemy pawn on b5 but stops before its own pawns on f5 and d3."),
    ]),
    lesson("steppers", "Knight, king, pawn", "basics", "The jumper, the boss and the foot soldiers", [
        read("The knight jumps", "Two squares one way, then one to the side: an L. It is the only piece that **jumps** over others, and it always lands on the opposite colour.", "4k3/8/8/8/3N4/8/8/4K3 w - - 0 1", "Gc6 Ge6 Gf5 Gf3 Ge2 Gc2 Gb3 Gb5"),
        tap("Tap every square this knight can reach", "4k3/8/8/8/8/2N5/8/4K3 w - - 0 1", "reach:c3", "Eight squares from the middle. In a corner it would have only two, which is why knights love the centre."),
        read("Pawns walk forward and fight sideways", "A pawn steps one square forward, or two on its first move. It captures **diagonally** forward. It never goes back, so think before you push.", "4k3/8/8/3p1p2/4P3/8/8/4K3 w - - 0 1", "Re4d5 Re4f5 Ge4e5"),
        find("Which capture wins more?", "4k3/8/8/3p1n2/4P3/8/PPP5/4K3 w - - 0 1", "exf5", "A knight is worth three pawns.", wrong={"exd5": "That wins a pawn, but a knight was on offer."}),
        quiz("Which piece can jump over others?", ["Bishop", "Knight", "Queen"], 1, "Only the knight."),
        quiz("How far can the king move?", ["One square in any direction", "Like a queen", "Two squares forward"], 0, "One square, and never onto a square the enemy attacks."),
    ]),
    lesson("mate", "Check and checkmate", "basics", "How a game is won, and how it slips to a draw", [
        read("Check is a warning", "A king under attack is **in check** and must deal with it at once. There are three ways: **move** the king, **capture** the attacker, or **block** the line.\n\nIf none of them work, it is **checkmate**.", "4k3/8/8/8/8/8/4r3/4K3 w - - 0 1", "Re2e1"),
        find("Get out of check", "4k3/8/8/8/8/8/4r3/4K3 w - - 0 1", "Kxe2", "The rook had no defender, so the king simply takes it."),
        find("Deliver checkmate", "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", "Re8#", "The king's own pawns lock it in. This is the back-rank mate, and you will see it all your life."),
        quiz("Black to move. What is the result?", ["Checkmate", "Stalemate, a draw", "Black must resign"], 1, "Black is not in check but has no legal move. That is **stalemate**, and the game is drawn.", "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", side="w"),
        find("Win at once, without stalemate", "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1", "Qc8#", "Check first, then make sure every exit is covered.", wrong={"Qc7": "Now Black has no move and is not in check: stalemate. Half a point gone."}),
    ]),
    lesson("special", "Three special moves", "basics", "Castling, promotion and en passant", [
        read("Castling", "Once per game the king moves **two squares** towards a rook, and the rook hops to its other side.\n\nNeither piece may have moved, the squares between must be empty, and the king may not start in, cross or land in check.", "4k3/8/8/8/8/8/5PPP/4K2R w K - 0 1", "Ge1g1 Yh1f1"),
        find("Castle", "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQK2R w KQkq - 0 5", "O-O", "The king is tucked away and the rook joins the game, all in one move.", loose=True, hint="Move the king two squares sideways."),
        quiz("Your king is in check. May you castle out of it?", ["Yes", "No"], 1, "Never out of check, through check or into check."),
        find("Promote the pawn", "8/P5k1/8/8/8/8/6K1/8 w - - 0 1", "a8=Q", "A pawn that reaches the last rank becomes any piece you like. Nearly always, that is a queen."),
        read("En passant", "When an enemy pawn uses its two-step to land **beside** your pawn, you may capture it as if it had moved only one. You must do it straight away or lose the chance.", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2", "Yd7d5 Ge5d6"),
        find("Black just played d7 to d5. Capture en passant", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2", "exd6", "Your pawn lands on d6 and the pawn on d5 disappears.", loose=True),
    ]),
    lesson("mate1", "Your first checkmates", "tactics", "Mate in one, again and again", [
        read("Two questions", "Before you play a mating move, ask:\n\n**1.** Is it check?\n**2.** Can the king run, can they capture, can they block?\n\nThree times no means mate.", "5rk1/5ppp/8/8/8/2Q5/1B3PPP/6K1 w - - 0 1", "Gc3g7 Yb2g7"),
        find("Mate in one", "5rk1/5ppp/8/8/8/2Q5/1B3PPP/6K1 w - - 0 1", "Qxg7#", "The bishop on b2 protects the queen, so the king cannot take her."),
        find("Mate in one", "6k1/R7/8/8/8/8/1R6/6K1 w - - 0 1", "Rb8#", "One rook guards the seventh rank while the other checks on the eighth."),
        find("Mate in one", "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "Qxf7#", "Queen and bishop meet on f7. This is the scholar's mate. Soon you will learn to stop it."),
        drill("mateIn1", 5, 400, 750, "Five positions from real games."),
    ]),
    lesson("ladder", "The ladder", "endgame", "Two rooks walk a king off the board", [
        walk("Rung by rung", "Each rook takes a rank. The king is pushed back one step at a time.",
             "Rg4 {The king may not cross the fourth rank. | Gg4a4} Kc5 Rh5+ {Check. It has to step back. | Rh5c5} Kc6 Rg6+ {The rooks take turns. | Rg6c6} Kc7 Rh7+ {Again. | Rh7c7} Kd8 Rg8# {Nowhere left to go. | Rg8d8 Gh7a7}", "8/8/8/3k4/8/8/8/K5RR w - - 0 1"),
        quiz("The king walks up and attacks one of your rooks. What now?", ["Give check anyway", "Slide that rook to the far side of the same rank", "Bring your king"], 1, "It still guards the same rank, but from a safe distance."),
        spar("krr"),
    ]),
])
