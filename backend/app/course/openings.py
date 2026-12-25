"""Opening courses. Each line is shown with explanations, then recalled, and can be sent to the learner's repertoire."""
from .build import *


def course(id, name, side, eco, blurb, idea, m, at, plans, lines, vid, quizzes=()):
    fen = after(at)
    return {"id": id, "name": name, "side": side, "eco": eco, "blurb": blurb, "fen": fen, "plans": plans, "video": video(*vid),
            "idea": read(f"The idea: {name}", idea, fen, m, side), "quizzes": list(quizzes), "lines": lines}


OPENINGS = [
    course("italian", "Italian Game", "w", "C50", "Natural moves, quick castling, pressure on f7",
           "The bishop on c4 looks straight at **f7**, the square only the king guards. You develop, castle, and prepare **d4** with c3.", "Yc4f7 Gc2c3 Gd2d4", "e4 e5 Nf3 Nc6 Bc4",
           ["Castle early and play c3, then d4 when it is ready", "Bring the b1 knight to g3 by way of d2 and f1", "Keep the bishop alive: tuck it away on b3 if a5 comes"], [
        line("The quiet main line", "w", "e4 {Centre, and lines for bishop and queen.} e5 Nf3 {Attacks e5. | Rf3e5} Nc6 Bc4 {Eyes f7. | Yc4f7} Bc5 c3 {Prepares d4 and gives the bishop a retreat. | Gc3d4} Nf6 d3 {Solid. You can still play d4 later.} d6 O-O {King first.} O-O Re1 {Supports e4 and frees f1 for the knight. | Gd2f1 Gf1g3} a6 a4 {Stops b5 and gains space.}"),
        line("The open centre", "w", "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 {Threatens to build a big centre.} Nf6 d4 {Strike now. | Gd4} exd4 cxd4 {Two pawns side by side.} Bb4+ Bd2 {Simple and sound.} Bxd2+ Nbxd2 {Recapture with development.} d5 {Black must hit back.} exd5 Nxd5 Qb3 {Pressure on d5 and f7. | Rb3d5 Yb3f7}"),
        line("Two Knights: go for f7", "w", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 {Two pieces attack f7. | Rg5f7 Rc4f7} d5 exd5 {Open the diagonal again.} Na5 {The best defence. Black gives a pawn for activity.} Bb5+ {Keep the extra pawn for now.} c6 dxc6 bxc6 Bd3 {The modern square. The knight on g5 can go back to e4. | Gg5e4}"),
        line("The Fried Liver", "w", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 {The natural move, and a mistake.} Nxf7 {The king must come out. | Rf7} Kxf7 Qf3+ {Hits the king and the knight on d5. | Rf3f7 Rf3d5} Ke6 {The only way to keep the knight.} Nc3 {A third attacker. Black is a piece up and in real danger. | Rc3d5}"),
    ], ("iXIhqxa6W-A", "Italian Game Explained", "Jonathan Schrantz", "A beginner-friendly tour of the main ideas."), [
        quiz("Why does White play c3?", ["To protect the b-pawn", "To support d4", "To let the queen out to a4"], 1, "The whole plan is a strong pawn centre with d4.")]),

    course("ruy", "Ruy Lopez", "w", "C60", "Slow pressure, the classic of classics",
           "The bishop attacks the **knight** that defends e5. Nothing is won yet, but the pressure never goes away. You will build with c3 and d4.", "Yb5c6 Rc6e5 Gc2c3 Gd2d4", "e4 e5 Nf3 Nc6 Bb5",
           ["Re1, c3, h3, then d4", "The knight tour b1, d2, f1, g3", "Keep the light-squared bishop: it is your best attacker"], [
        line("The closed main line", "w", "e4 e5 Nf3 Nc6 Bb5 {Pressure on the defender of e5. | Yb5c6} a6 Ba4 {Keep the pin idea alive.} Nf6 O-O {Offers the e4 pawn, because you get it back.} Be7 Re1 {Now e4 is truly protected.} b5 Bb3 {A lovely diagonal. | Yb3f7} d6 c3 {A square for the bishop, and support for d4.} O-O h3 {Stops the pin with Bg4 before you play d4. | Rc8g4 Gd2d4}"),
        line("The Berlin, without the endgame", "w", "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 Re1 {Simple. Win the pawn back. | Re1e4} Nd6 Nxe5 {The bishop can wait.} Be7 Bf1 {It has done its job and goes home. White is a little more active.}"),
        line("The Exchange", "w", "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 {Give the bishop for a better pawn structure.} dxc6 O-O {Now e5 is really threatened. | Rf3e5} f6 d4 {Open the centre. In a pure pawn ending you would have an extra pawn on the kingside.} exd4 Nxd4"),
    ], ("41rPFNY_CAY", "Chess Openings: Ruy Lopez", "thechesswebsite", "The big picture in one video."), [
        quiz("Why is 4. Bxc6 followed by 5. Nxe5 not simply winning a pawn?", ["Black plays Qd4 and gets it back", "It is illegal", "The knight gets trapped"], 0, "The queen forks the knight and the e4 pawn.", after("e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6 Nxe5"), "Gd8d4 Rd4e5 Rd4e4", "w")]),

    course("london", "London System", "w", "D02", "One reliable setup against almost everything",
           "You build a **pyramid**: pawns on c3, d4 and e3 with the bishop already outside on **f4**. Know the setup and you are ready for most replies.", "Gc3 Gd4 Ge3 Yf4", "d4 d5 Bf4 Nf6 e3 c5 c3",
           ["Knight to e5, then f4 and a kingside attack", "Bishop to d3, aiming at h7", "If Black takes your f4 bishop, recapture and enjoy the e5 square"], [
        line("The main setup", "w", "d4 d5 Bf4 {The bishop comes out before e3 shuts it in.} Nf6 e3 {Now the other pieces have a home.} c5 c3 {The pyramid. | Gc3 Gd4 Ge3} Nc6 Nd2 {Ready to recapture, and it keeps Qb3 in reserve.} e6 Ngf3 Bd6 Bg3 {Let them take: the h-file would open for your rook. | Yh1h7} O-O Bd3 {Looks at h7. | Rd3h7}"),
        line("Against the kingside fianchetto", "w", "d4 Nf6 Bf4 g6 e3 Bg7 Nf3 O-O Be2 {Modest, because d3 would run into e5 ideas.} d6 h3 {A hiding place on h2 for the bishop. | Gf4h2} Nbd7 O-O"),
        line("When Black attacks b2", "w", "d4 d5 Bf4 c5 e3 Nc6 c3 Qb6 {The critical test. | Rb6b2} Qb3 {Offer the trade. After it, your a-file opens. | Gb3b6} c4 Qc2 {Now you can break with e4 or b3 later. | Ge3e4 Yb2b3}"),
    ], ("WtBMFWuwv1E", "Chess Openings: London System", "thechesswebsite", "Short overview of the setup."), [
        quiz("Why does the bishop come out before e3?", ["To attack c7 at once", "Because e3 would lock it in", "To let the king castle long"], 1, "That is the whole point of the London.")]),

    course("qg", "Queen's Gambit", "w", "D06", "Offer a wing pawn to win the centre",
           "You offer the **c-pawn** for Black's grip on d5. It is hardly a gambit: if Black takes, you win the pawn back easily.", "Gc4d5 Ye2e4", "d4 d5 c4",
           ["Win the centre with e4", "Minority attack: b4 and b5 in the Exchange", "Pressure on the c-file"], [
        line("Declined: the Exchange", "w", "d4 d5 c4 {Attack d5 from the side. | Rc4d5} e6 Nc3 Nf6 cxd5 {Fix the structure early.} exd5 Bg5 {Pin the knight that guards d5. | Yg5d8} Be7 e3 O-O Bd3 c6 Qc2 {Hits h7 and keeps both castling sides open. | Rc2h7}"),
        line("Accepted: get it back", "w", "d4 d5 c4 dxc4 e3 {Opens the bishop's path to c4. | Gf1c4} Nf6 Bxc4 {Pawn regained, bishop developed.} e6 Nf3 c5 O-O a6 Bb3 {Steps away before b5. Another good plan is e4.}"),
        line("Accepted: punish greed", "w", "d4 d5 c4 dxc4 e3 b5 {Black tries to keep the pawn.} a4 {Undermine it. | Ra4b5} c6 axb5 cxb5 Qf3 {The rook on a8 has nowhere to hide. | Rf3a8}"),
        line("The Slav", "w", "d4 d5 c4 c6 {Solid: supports d5 without locking in the bishop.} Nf3 Nf6 Nc3 dxc4 a4 {Stops b5. | Rb7b5} Bf5 e3 e6 Bxc4 Bb4 O-O"),
    ], ("NTOPdpKMuUI", "How To Play The Queen's Gambit", "Anna Cramling", "A cheerful, clear introduction."), [
        quiz("Black takes on c4. What is the calm reply?", ["Qa4+ at any cost", "e3, and the bishop takes back", "b3, sacrificing a pawn"], 1, "You develop and regain the pawn in one go.", after("d4 d5 c4 dxc4"), "Ge2e3 Gf1c4", "w")]),

    course("vienna", "Vienna Game", "w", "C25", "A surprise weapon with a sting",
           "Instead of attacking e5 with the knight, you play **Nc3** and keep the **f-pawn** free to charge. Many opponents do not know what to do.", "Gf2f4 Yf4e5", "e4 e5 Nc3",
           ["Play f4 and open the f-file", "Castle short and point the rook at f7", "If Black plays quietly, Bc4 and d3 are fine too"], [
        line("The Vienna Gambit", "w", "e4 e5 Nc3 {Protects e4, so f4 becomes possible.} Nf6 f4 {The point. | Rf4e5} d5 {The best answer: hit back in the centre.} fxe5 Nxe4 Nf3 {Stops Qh4 check. | Rd8h4} Be7 d4 {A strong centre with an open f-file.} O-O Bd3 {Challenges the knight and looks at h7. | Yd3e4 Yd3h7}"),
        line("When Black takes on f4", "w", "e4 e5 Nc3 Nf6 f4 exf4 {Natural, and already uncomfortable.} e5 {Kick the knight. | Re5f6} Ng8 {It has to go home.} Nf3 {Stops Qh4 check and develops.} d6 d4 {You own the centre, and Black has developed nothing. | Gd4 Ge5}"),
        line("The calm version", "w", "e4 e5 Nc3 Nc6 Bc4 {Like the Italian, with the f-pawn still free.} Nf6 d3 Bc5 Bg5 {A pin that annoys, since the knight can jump to d5. | Yg5d8 Gc3d5} d6 Nd5 {Jumps in and doubles the pressure on the pinned knight. | Rd5f6 Rg5f6}"),
    ], ("FV67KSxkJQw", "The Vienna Game: Ideas, Principles and Common Variations", "Hanging Pawns", "Thorough, with typical middlegames."), [
        quiz("What does 2. Nc3 keep possible that 2. Nf3 does not?", ["The f2 to f4 push", "Castling long", "Bc4"], 0, "With the knight on f3 the f-pawn is blocked.")]),

    course("scotch", "Scotch Game", "w", "C44", "Open the centre at once",
           "You trade a pair of centre pawns and get an open game with **free pieces**. Less theory than the Ruy Lopez, and lots of play.", "Gd4 Yf1c4 Yc1e3", "e4 e5 Nf3 Nc6 d4 exd4 Nxd4",
           ["Use the space in the centre", "Trade on c6 when it damages Black's pawns", "Castle long in the sharper lines"], [
        line("The Mieses", "w", "e4 e5 Nf3 Nc6 d4 {Open it up.} exd4 Nxd4 Nf6 Nxc6 {Give Black an extra centre pawn, but win time.} bxc6 e5 {Kick the knight. | Re5f6} Qe7 {Pins the pawn.} Qe2 {Unpins by protecting it.} Nd5 c4 {Kick again. The position is unusual, and you know it better. | Rc4d5}"),
        line("Classical: bishop to c5", "w", "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 {Protects d4, and sets a small trap: Nxc6 would uncover an attack on c5. | Ge3c5} Qf6 {More pressure on d4. | Rf6d4 Rc5d4} c3 {Holds everything.} Nge7 Bc4 {Develop and get ready to castle.} O-O O-O"),
    ], ("Y-c3WDEIQvw", "The Scotch Game: Chess Openings Explained", "Saint Louis Chess Club", "A full lesson with a coach."), [
        quiz("What is the main difference from the Italian?", ["The centre opens straight away", "White never castles", "Black gets the better centre"], 0, "Open lines mean development counts even more.")]),

    course("e5", "1...e5 for Black", "b", "C20", "Meet 1.e4 with the most natural move in chess",
           "You claim your **share of the centre** and develop with tempo. Learn four short answers and nothing after 1.e4 will scare you.", "Ge5 Yb8c6 Yg8f6", "e4 e5 Nf3 Nc6",
           ["Develop towards the centre and castle by move six", "Prepare the freeing push d5", "Against early attacks: defend with tempo"], [
        line("Against the Italian", "b", "e4 e5 Nf3 Nc6 {Defends e5 and develops.} Bc4 Bc5 {Same idea as White: eyes on f2. | Yc5f2} c3 Nf6 {Attacks e4 before White gets d4 in. | Rf6e4} d3 d6 O-O O-O Re1 a6 {A square for the bishop on a7, away from b4. | Gc5a7}"),
        line("Against the Ruy Lopez", "b", "e4 e5 Nf3 Nc6 Bb5 a6 {Ask the question.} Ba4 Nf6 {Hit e4.} O-O Be7 {Get ready to castle.} Re1 b5 {Now e5 was threatened, so chase the bishop. | Gb5a4} Bb3 d6 {Solid.} c3 O-O"),
        line("Against the Scotch", "b", "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 {Attack the knight at once. | Rc5d4} Be3 Qf6 {A second attacker, and a hint at f2. | Rf6d4 Yf6f2} c3 Nge7 {The best square, because f6 is taken.} Bc4 O-O"),
        line("Against the King's Gambit", "b", "e4 e5 f4 exf4 {Take it.} Nf3 d5 {And give it back for quick development. | Gd5} exd5 Nf6 {You will win d5 back and stand well. | Rf6d5} Bc4 Nxd5 O-O Be7"),
    ], ("jfcVjIa1EGM", "Every Chess Opening Principle Explained", "GM Igor Smirnov, Remote Chess Academy", "The principles behind all these moves."), [
        quiz("White attacks e5 with 2. Nf3. Which defence also develops?", ["2...f6", "2...Nc6", "2...Qe7"], 1, "f6 weakens your king and Qe7 blocks your bishop.", after("e4 e5 Nf3"), side="b")]),

    course("caro", "Caro-Kann", "b", "B10", "Solid as a rock, with a free bishop",
           "You prepare **d5** with the c-pawn. Unlike in the French, your light-squared bishop gets **outside** the pawn chain.", "Gd5 Yc8f5", "e4 c6 d4 d5",
           ["Bishop out to f5 or g4, then e6", "Strike with c5 later", "You are often happy in the endgame"], [
        line("The Advance", "b", "e4 c6 {Prepares d5.} d4 d5 {Challenge the centre. | Rd5e4} e5 Bf5 {Out before e6 shuts the door. | Gc8f5} Nf3 e6 Be2 c5 {Attack the base of the chain. | Rc5d4} Be3 cxd4 Nxd4 Ne7 {Protects the bishop, and heads for c6.}"),
        line("The Classical", "b", "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 {Develops and attacks the knight. | Rf5e4} Ng3 Bg6 h4 {Threatens to trap your bishop with h5. | Rh4h5} h6 {A hole to slip into. | Gg6h7} Nf3 Nd7 {Stops Ne5 for good. | Rf3e5}"),
        line("The Exchange", "b", "e4 c6 d4 d5 exd5 cxd5 Bd3 {Stops Bf5.} Nc6 {Attacks d4. | Yc6d4} c3 Nf6 Bf4 Bg4 {The other good diagonal.} Qb3 Qd7 {Guards b7, and prepares e6. | Gd7b7}"),
    ], ("rmbU97iftC8", "Learn the Caro-Kann Defense", "GothamChess", "Ten minutes, all main lines."), [
        quiz("Why does Black play c6 rather than e6?", ["To keep the c8 bishop's diagonal open", "To attack b5", "It is just a matter of taste"], 0, "That bishop is the whole difference from the French.")]),

    course("french", "French Defence", "b", "C00", "Let them come, then knock out the base",
           "You allow White space and then attack the pawn chain at its **base** with c5. Your light-squared bishop starts out bad, so look for ways to trade it.", "Rc5d4 Yc8", "e4 e6 d4 d5 e5 c5",
           ["Hit d4 with c5, Nc6 and Qb6", "Break with f6 when you are ready", "Free or trade the c8 bishop"], [
        line("The Advance", "b", "e4 e6 d4 d5 e5 c5 {At the base of the chain. | Rc5d4} c3 Nc6 {More pressure. | Rc6d4} Nf3 Qb6 {And more, with an eye on b2. | Rb6d4 Yb6b2} Be2 cxd4 cxd4 Nh6 {On its way to f5. | Gh6f5} Nc3 Nf5 {Three pieces attack d4. | Rf5d4 Rc6d4 Rb6d4}"),
        line("The Winawer", "b", "e4 e6 d4 d5 Nc3 Bb4 {Pin the defender of e4. | Yb4e1} e5 c5 a3 Bxc3+ {Give the bishop, damage the pawns.} bxc3 Ne7 {Flexible: it can go to f5 or c6. White has the bishops, you have targets. | Yc3}"),
        line("The Tarrasch", "b", "e4 e6 d4 d5 Nd2 {Avoids the pin.} c5 {The most active reply.} exd5 exd5 {You accept an isolated pawn for free development.} Ngf3 Nc6 Bb5 Bd6 {Natural squares for everything.} O-O Nge7"),
        line("The Exchange", "b", "e4 e6 d4 d5 exd5 exd5 {Your bad bishop is free at last. | Gc8g4} Nf3 Nf6 Bd3 Bd6 O-O O-O Bg5 Bg4 {A mirror image. To win, be the first to break the symmetry.}"),
    ], ("LxfeZTg-vF8", "How to Play the French Defense", "ChessImprover", "Openings explained, step by step."), [
        quiz("In the Advance, what is the base of White's chain?", ["e5", "d4", "f2"], 1, "Attack a chain where it is held up, not at its tip.", after("e4 e6 d4 d5 e5"), side="b")]),

    course("sicilian", "Sicilian Defence", "b", "B20", "Fight for the win from move one",
           "You trade a **wing pawn for a centre pawn** and get the half-open c-file. The games are sharp and unbalanced.", "Rc5d4 Yc8c1", "e4 c5",
           ["Pressure on the c-file", "Queenside pawns forward with a6 and b5", "Look for the d5 break: if it works, you are fine"], [
        line("The Najdorf", "b", "e4 c5 {Controls d4 without copying White.} Nf3 d6 d4 cxd4 Nxd4 Nf6 {Forces Nc3. | Rf6e4} Nc3 a6 {The Najdorf. Keeps pieces off b5 and prepares b5. | Ga6b5} Be2 e5 {Gain space and chase the knight.} Nb3 Be7 {Castle next.} O-O O-O"),
        line("The Dragon", "b", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 {The bishop will breathe fire down the long diagonal. | Yg7a1} Be3 Bg7 f3 {Protects e4 and stops Ng4.} O-O Qd2 Nc6 {Fight for d4 and for the c-file. | Yc6d4}"),
        line("Against the quiet 2.c3", "b", "e4 c5 c3 {White wants a full centre.} Nf6 {Attack e4 while c3 is taken by a pawn. | Rf6e4} e5 Nd5 {It stands well here, since c3 is not available to a knight.} d4 cxd4 Nf3 Nc6 cxd4 d6 {Chip away at e5. | Rd6e5}"),
    ], ("UQlQjco7Mc8", "Sicilian Defense: Strategy, All Variations, Structures, Plans", "Hanging Pawns", "A map of the whole Sicilian."), [
        quiz("After the trade on d4, which file belongs to Black's rooks?", ["The c-file", "The e-file", "The h-file"], 0, "Your c-pawn is gone, so the file is half open.", after("e4 c5 Nf3 d6 d4 cxd4 Nxd4"), "Yc8c2", "b")]),

    course("qgd", "Queen's Gambit Declined", "b", "D30", "The sturdiest answer to 1.d4",
           "You hold the centre with **d5 and e6**, develop quietly and castle. Later you free yourself with c5 or by trading a few pieces.", "Gd5 Ge6 Yc7c5", "d4 d5 c4 e6",
           ["Castle, then b6 and Bb7, or c5", "Trade a pair of minor pieces to get room", "Watch out for the minority attack"], [
        line("The main line", "b", "d4 d5 c4 e6 {Hold the centre.} Nc3 Nf6 Bg5 Be7 {Break the pin before it hurts.} e3 O-O {King first.} Nf3 h6 {Ask the bishop, and make air. | Gh6g5} Bh4 b6 {Your problem bishop gets a diagonal. | Gc8b7}"),
        line("Against the London", "b", "d4 d5 Bf4 c5 {Hit the pyramid early. | Rc5d4} e3 Nc6 c3 Nf6 Nd2 Bf5 {Your bishop gets out too, before e6.} Ngf3 e6 {Comfortable equality.}"),
        line("The Elephant Trap", "b", "d4 d5 c4 e6 Nc3 Nf6 Bg5 Nbd7 {A quiet move with a hidden point.} cxd5 exd5 Nxd5 {White thinks the pin wins a pawn.} Nxd5 {It does not. | Rd5} Bxd8 Bb4+ {The only legal reply is to give the queen back. | Rb4e1} Qd2 Bxd2+ Kxd2 Kxd8 {You are a whole piece up.}"),
    ], ("cESggzFZ_wI", "Queen's Gambit Opening Explained", "GM Igor Smirnov, Remote Chess Academy", "Seen from White, so you know what is coming."), [
        quiz("What is the drawback of e6?", ["It locks in the c8 bishop", "It loses a pawn", "It exposes the king"], 0, "That is why b6 and Bb7 is such a common plan.", after("d4 d5 c4 e6"), "Yc8e6", "b")]),

    course("kid", "King's Indian", "b", "E60", "Give up the centre, then blow it up",
           "White takes the centre. You castle behind the **g7 bishop**, strike with **e5**, and when the centre locks you storm the kingside.", "Gg7 Rd6e5 Yf7f5", "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6",
           ["Play e5. If White closes with d5, play for f5", "Then f4, g5, g4: attack the king", "Do not be afraid of losing the queenside"], [
        line("The classical main line", "b", "d4 Nf6 c4 g6 Nc3 Bg7 {The dragon in its cave.} e4 d6 {Stop e5. | Rd6e5} Nf3 O-O {King first, fight later.} Be2 e5 {The strike. | Re5d4} O-O Nc6 {Force White to decide.} d5 Ne7 {The knight turns towards the kingside. Next: Ne8 or Nd7, and f5. | Gf7f5 Ye7g6}"),
        line("The Samisch", "b", "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 {A very solid centre.} O-O Be3 e5 {Strike anyway.} d5 Nh5 {Frees the f-pawn and looks at f4. | Gf7f5 Yh5f4} Qd2 f5"),
        line("The fianchetto", "b", "d4 Nf6 c4 g6 Nf3 Bg7 g3 {White copies you.} O-O Bg2 d6 O-O Nbd7 {Supports e5. | Gd7e5} Nc3 e5 {The same plan as always.}"),
    ], ("YCVuOc-MNvg", "The King's Indian Defense Explained in 12 minutes", "ChessDojo", "Fast and full of ideas."), [
        quiz("White closed the centre with d5. Where do you attack?", ["On the queenside", "On the kingside, with f5", "In the centre"], 1, "Your pawn chain points at the kingside. Follow it.", after("d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7"), "Gf7f5", "b")]),
]
BY_ID = {o["id"]: o for o in OPENINGS}


def opening_lesson(oid: str, title: str, n: int):
    """A path lesson built from the first lines of an opening course; the rest wait in the Openings section."""
    o = BY_ID[oid]
    a, *rest = o["lines"][:n]
    return lesson(f"op-{oid}", title, "opening", o["blurb"], [o["idea"], a, *o["quizzes"], *rest, o["video"]], opening=oid,
                  more=[(f"/openings/course/{oid}", "All lines and plans")])
