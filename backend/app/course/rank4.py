from .build import *
from .openings import opening_lesson

OPERA = "e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5"

RANK = rank(4, "Start well", "Reach a good position without memorising much", [
    lesson("scholar", "Beat the early queen", "opening", "Laugh at the four-move mate", [
        walk("Defend with gain of time", "White brings the queen out on move two. Let her run around while you develop.",
             "e4 e5 Qh5 {Attacks e5 and stares at f7. | Rh5e5 Yh5f7} Nc6 {Protects e5 and develops.} Bc4 {Now Qxf7 mate is a real threat. | Rh5f7 Rc4f7} g6 {Blocks, and hits the queen. | Gg6h5} Qf3 {Threatens f7 again. | Rf3f7} Nf6 {Blocks and develops. Black is already more comfortable. | Gf6}", side="b"),
        find("White threatens mate on f7 again. Your move", after("e4 e5 Qh5 Nc6 Bc4 g6 Qf3"), "Nf6", "A developing move that blocks the file.", also=["f5", "Qe7", "Qf6"], loose=True),
        find("White got greedy with g4. Hit back", after("e4 e5 Qh5 Nc6 Bc4 g6 Qf3 Nf6 g4"), "Nd4", "It attacks the queen **and** the c2 pawn, where a fork waits. That is what early queen moves cost.", also=["d5"], hint="Which knight jump attacks the queen?"),
        quiz("Why is an early queen move usually bad?", ["It is against the rules", "She gets chased, and you lose time", "She is too weak"], 1, "Each time she runs, your opponent develops a piece for free."),
        drill("mateIn1", 3, 600, 900),
    ]),
    opening_lesson("italian", "The Italian Game", 2),
    lesson("backrank", "Back-rank mates", "tactics", "When the king's own pawns betray it", [
        read("A house with no back door", "After castling, three pawns shield the king. If they never move, a rook or queen landing on the last rank is **mate**.\n\nThe cure is one quiet pawn move, such as h3, called making **luft**: air for the king.", "3r2k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1", "Rd8d1 Gh2h3"),
        find("Break through on the back rank", "3r2k1/5ppp/8/q7/8/8/4QPPP/4R1K1 w - - 0 1", "Qe8+ Rxe8 Rxe8#", "The queen drags the only defender off the board's edge.", hint="Two of your pieces look at e8. One black piece guards it."),
        quiz("It is quiet, and your king has no air. What is the best habit?", ["Wait until there is a threat", "Play h3 or g3 when you have a free move", "Move the king to h1"], 1, "It costs one move and removes a whole family of disasters."),
        drill("backRankMate", 5, 700, 1100),
    ]),
    opening_lesson("london", "The London System", 2),
    lesson("rookmate", "Mate with the rook", "endgame", "King and rook against king", [
        read("Your king does the work", "The rook draws a **fence**. When the kings stand **face to face**, a check from the side pushes the enemy king back one rank.\n\nIf it is their turn and they do not step in front of you, make a waiting move with the rook.", "8/8/8/3k4/8/3K4/8/7R w - - 0 1", "Yd3d5 Gh1h5 Rh5d5"),
        walk("Push it back, rank by rank", "Watch for the moment the kings face each other.",
             "Rh5+ {Face to face, so check. | Rh5d5} Kd6 Ke4 {Step beside, not opposite. | Ge4} Kc6 Kd4 {Follow it. | Gd4} Kb6 Kc4 Ka6 Kb4 {The edge is near, and it must turn back.} Kb6 Rh6+ {Face to face again. | Rh6b6} Kc7 Kc5 Kb7 Kb5 Ka7 Rg6 {A waiting move. The king has to step in front of yours. | Gh6g6} Kb7 Rg7+ {Check, and back it goes. | Rg7b7} Ka8 Kb6 Kb8 Rg8# {Face to face at the edge is mate. | Rg8b8 Gb6}", "8/8/8/3k4/8/3K4/8/7R w - - 0 1"),
        find("Mate in one", "3k4/8/3K4/8/8/8/8/7R w - - 0 1", "Rh8#", "Kings opposed, rook on the edge."),
        spar("kr"),
        video("R0gzvT0IO0M", "How to Checkmate with King and Rook", "ChessNetwork", "Calm and thorough."),
    ]),
    opening_lesson("e5", "Black against 1.e4", 2),
    opening_lesson("qgd", "Black against 1.d4", 2),
    lesson("opera", "Model game: the Opera", "middlegame", "Morphy, 1858. Development beats everything", [
        walk("A lesson in tempo", "Paul Morphy against a duke and a count, in a box at the Paris opera.",
             "e4 e5 Nf3 d6 d4 Bg4 {This bishop will have to give itself up.} dxe5 Bxf3 Qxf3 dxe5 Bc4 {Threatens mate on f7. | Rf3f7 Rc4f7} Nf6 Qb3 {A double attack on f7 and b7. | Rb3f7 Rb3b7} Qe7 Nc3 {Morphy could win a pawn, but he prefers another piece in play.} c6 Bg5 b5 {Black kicks the bishop, with the king still in the middle.}"),
        find("What would Morphy do?", after(OPERA), "Nxb5", "A knight for two pawns, and every line towards the king flies open.", loose=True, hint="Black is behind in development. Open the position."),
        walk("The storm", "Every white piece joins in.", "Nxb5 cxb5 Bxb5+ {Check and a pin. | Rb5e8} Nbd7 O-O-O {The rook arrives with tempo. | Gd1d7} Rd8 {Defends d7, but look how tied up Black is.}", after(OPERA)),
        find("Keep the attack rolling", after(OPERA + " Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8"), "Rxd7 Rxd7 Rd1", "The last sleeping piece joins, and the pinned rook cannot move.", hint="Take the piece that is pinned, then replace the rook you used."),
        find("Finish with one of the most famous moves ever played", after(OPERA + " Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7"), "Qb8+ Nxb8 Rd8#", "The queen for a mate with the last two pieces. Black's rook on h8 and bishop on f8 never moved."),
        quiz("What is the main lesson of this game?", ["Sacrifice early and often", "Bring every piece into the game before Black does", "Always castle long"], 1, "The sacrifices worked **because** White had more pieces in play."),
        video("oVRUmWDT60o", "The Opera Game Explained: Morphy's Stunning Attack", "Jen Shahade & Fabi", "Two strong players enjoy it with you."),
    ]),
])
