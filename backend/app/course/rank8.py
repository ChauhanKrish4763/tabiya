from .build import *
from .openings import opening_lesson

RUB = ("d4 d5 Nf3 e6 e3 c5 c4 Nc6 Nc3 Nf6 dxc5 Bxc5 a3 a6 b4 Bd6 Bb2 O-O Qd2 Qe7 Bd3 dxc4 Bxc4 b5 Bd3 Rd8 Qe2 Bb7 O-O Ne5 Nxe5 Bxe5 f4 Bc7 "
       "e4 Rac8 e5 Bb6+ Kh1 Ng4 Be4 Qh4 g3")

RANK = rank(8, "Promotion", "Put it all together and become something new", [
    lesson("candidates", "Candidate moves", "tactics", "Choose first, calculate second", [
        read("Make a short list", "Do not dive into the first move you see. Name **two or three candidates**, then look at each one once. Stop when a line is clearly good, and compare.", "3q2k1/5p1p/6p1/6N1/8/2Q5/5PPP/6K1 w - - 0 1"),
        quiz("When should you stop calculating a line?", ["After exactly five moves", "When there are no more checks, captures or threats in it"], 1, "That is called a quiet position. Judge it, then go back and compare."),
        video("R0fSsGsxUvA", "Basics of chess calculation", "Hanging Pawns", "How a serious improver trains this."),
        drill("mateIn3", 3, 1250, 1600, "Three moves deep. No moving the pieces in your head twice."),
        drill("mix", 4, 1300, 1600),
    ], more=[("/train/run/rush5", "Five-minute rush")]),
    opening_lesson("ruy", "The Ruy Lopez", 2),
    lesson("queenend", "Queen endings", "endgame", "Queen against a pawn that is one step from queening", [
        read("Queen against a pawn on the seventh", "Check until the king is forced **in front** of its own pawn. That gives you one free move, so bring your king one step closer. Repeat.", "7Q/8/7K/8/8/8/3pk3/8 w - - 0 1", "Yd2d1 Gh6g5"),
        spar("qp7"),
        read("The two exceptions", "Against a **rook's** or **bishop's** pawn, the defender has stalemate tricks in the corner. If your king is far away, it is a draw.", "8/8/8/8/7K/1Q6/2p5/1k6 b - - 0 1", "Yb1a1 Rb3c2", "w"),
        spar("qbishop"),
    ]),
    lesson("sacrifice", "Sacrifice with purpose", "middlegame", "Pay in material, collect in time and open lines", [
        read("What do you get back?", "A good sacrifice buys something you can name: **time**, **open lines** to the king, or **pieces that cannot come home**. If you cannot name it, keep your pieces."),
        quiz("Three attackers are near the king and one defender is at home. What should you look for?", ["A trade of queens", "A sacrifice that rips the pawns open", "A safe pawn move"], 1, "Count attackers against defenders around the king. A lead of two is usually enough."),
        drill("sacrifice", 5, 1250, 1600),
        drill("clearance", 2, 1250, 1600, "Clear the way for another piece."),
    ]),
    opening_lesson("kid", "The King's Indian", 2),
    lesson("zugzwang", "Zugzwang and triangles", "endgame", "When having to move is the problem", [
        read("I would rather pass", "In **zugzwang** every move makes things worse. In king endings you can force it by **losing a move**: your king takes three steps in a triangle where theirs has only two squares.", "2k5/8/p1P5/P2K4/8/8/8/8 w - - 0 1", "Gd5c4 Gc4d4 Gd4d5"),
        spar("triang"),
        drill("zugzwang", 4, 1250, 1600),
    ]),
    lesson("rubinstein", "Model game: Rubinstein's Immortal", "middlegame", "Lodz, 1907. Every black piece attacks", [
        walk("Quiet beginnings", "Rotlewi against Akiba Rubinstein. Watch who wastes time.",
             "d4 d5 Nf3 e6 e3 c5 c4 Nc6 Nc3 Nf6 dxc5 Bxc5 a3 a6 b4 Bd6 Bb2 O-O Qd2 {The queen will move again soon. That is a lost move.} Qe7 Bd3 dxc4 Bxc4 b5 Bd3 Rd8 Qe2 {There it is.} Bb7 O-O Ne5 {Simple play: trade, and open the bishops. | Yb7g2 Yd6h2} Nxe5 Bxe5 f4 {Weakens the king.} Bc7 e4 Rac8 e5 Bb6+ {Both bishops now cut across the board. | Rb6g1 Rb7g2} Kh1 Ng4 {Threatens Qh4. | Yg4h2} Be4 Qh4 g3", side="b"),
        find("Black to move, with the queen attacked. Find Rubinstein's reply", after(RUB), "Rxc3", "He leaves the queen where she stands. If gxh4, then Rd2 follows, and White's bishop on e4 has too much to do.", hint="Which white piece defends the bishop on e4?"),
        find("Again", after(RUB + " Rxc3 gxh4"), "Rd2", "A second rook offered. The white queen has to leave the defence of e4.", hint="Attack the last defender."),
        find("And the last quiet blow", after(RUB + " Rxc3 gxh4 Rd2 Qxd2 Bxe4+ Qg2"), "Rh3", "White resigned. Mate on h2 cannot be stopped, because the queen on g2 is pinned."),
        video("TyYkhp7Vo9o", "Rubinstein's Immortal Chess Game", "thechesswebsite", "The whole game with ideas for both sides."),
    ], more=[("/library?tab=masters", "Guess the move in more classics")]),
])
