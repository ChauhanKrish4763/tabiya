/** Thin layer over chessops. UCI strings here always match the server's (python-chess) form. */
import { Chess, castlingSide, normalizeMove } from 'chessops/chess'
import { chessgroundDests } from 'chessops/compat'
import { makeFen, parseFen } from 'chessops/fen'
import { makeSanAndPlay, parseSan } from 'chessops/san'
import type { NormalMove, Role } from 'chessops/types'
import { makeSquare, makeUci, parseSquare, parseUci } from 'chessops/util'

export const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
export type Variant = 'standard' | 'chess960'
export type Score = { cp: number | null; mate: number | null; winner?: string; depth?: number; pv: string[] }
export type Color = 'w' | 'b'
export type PieceAt = { sq: string; color: Color; role: string }

export function position(fen: string): Chess {
  const s = parseFen(fen).unwrap()
  return Chess.fromSetup(s).unwrap()
}
export function validFen(fen: string): string | null {
  const r = parseFen(fen.trim())
  if (r.isErr) return 'That is not a FEN string.'
  const p = Chess.fromSetup(r.value)
  return p.isErr ? 'That position is not legal.' : null
}
export const turnOf = (fen: string): Color => (fen.split(' ')[1] === 'b' ? 'b' : 'w')
export const flip = (c: Color): Color => (c === 'w' ? 'b' : 'w')

/** Canonical UCI for a move entered on the board, or null when illegal. */
export function toUci(pos: Chess, from: string, to: string, promotion?: string, v: Variant = 'standard'): string | null {
  const raw = parseUci(from + to + (promotion ?? ''))
  if (!raw) return null
  const m = normalizeMove(pos, raw) as NormalMove
  if (!pos.isLegal(m)) return null
  const side = castlingSide(pos, m)
  if (side && v === 'standard') return from + (side === 'h' ? 'g' : 'c') + from[1]
  return makeUci(m)
}
export function needsPromotion(pos: Chess, from: string, to: string): boolean {
  const f = parseSquare(from)!
  return pos.board.get(f)?.role === 'pawn' && (to[1] === '8' || to[1] === '1')
}
export type Played = { fen: string; san: string; uci: string }
export function play(fen: string, uci: string): Played | null {
  const pos = position(fen)
  const raw = parseUci(uci)
  if (!raw) return null
  const m = normalizeMove(pos, raw)
  if (!pos.isLegal(m)) return null
  const san = makeSanAndPlay(pos, m)
  return { fen: makeFen(pos.toSetup()), san, uci }
}
export function sanToUci(fen: string, san: string, v: Variant = 'standard'): string | null {
  const pos = position(fen)
  const m = parseSan(pos, san) as NormalMove | undefined
  return m ? toUci(pos, makeSquare(m.from), makeSquare(m.to), m.promotion ? m.promotion[0].replace('k', 'n') : undefined, v) : null
}
export function dests(fen: string, v: Variant): Map<string, string[]> {
  return chessgroundDests(position(fen), { chess960: v === 'chess960' }) as Map<string, string[]>
}
export function pieces(fen: string): PieceAt[] {
  const out: PieceAt[] = []
  fen.split(' ')[0].split('/').forEach((row, r) => {
    let f = 0
    for (const ch of row) {
      if (/\d/.test(ch)) f += +ch
      else {
        out.push({ sq: 'abcdefgh'[f] + (8 - r), color: ch === ch.toUpperCase() ? 'w' : 'b', role: ch.toUpperCase() })
        f++
      }
    }
  })
  return out
}
export function status(fen: string) {
  const p = position(fen)
  const check = p.isCheck()
  const king = p.board.kingOf(p.turn)
  return { check: check && king !== undefined ? makeSquare(king) : null, mate: p.isCheckmate(), stalemate: p.isStalemate(), insufficient: p.isInsufficientMaterial(), end: p.isEnd() }
}
export type Outcome = { result: string; reason: string }
/** Mirrors the server's rules, so games feel immediate; the server's answer is final. */
export function outcome(fens: string[]): Outcome | null {
  const fen = fens[fens.length - 1]
  const s = status(fen)
  if (s.mate) return { result: turnOf(fen) === 'w' ? '0-1' : '1-0', reason: 'checkmate' }
  if (s.stalemate) return { result: '1/2-1/2', reason: 'stalemate' }
  if (s.insufficient) return { result: '1/2-1/2', reason: 'insufficient material' }
  const key = (f: string) => f.split(' ').slice(0, 4).join(' ')
  if (fens.filter(f => key(f) === key(fen)).length >= 3) return { result: '1/2-1/2', reason: 'threefold repetition' }
  if (+fen.split(' ')[4] >= 100) return { result: '1/2-1/2', reason: 'fifty-move rule' }
  return null
}
export function lineSan(fen: string, ucis: string[], max = 12): Played[] {
  const out: Played[] = []
  let f = fen
  for (const u of ucis.slice(0, max)) {
    const p = play(f, u)
    if (!p) break
    out.push(p)
    f = p.fen
  }
  return out
}
export function moveNo(fen: string) {
  const p = fen.split(' ')
  return { n: +p[5] || 1, white: p[1] === 'w' }
}
/** SAN text with move numbers: "14... Nf2 15. Qe2". */
export function lineText(fen: string, ucis: string[], max = 12): string {
  let { n, white } = moveNo(fen)
  return lineSan(fen, ucis, max).map((p, i) => {
    const t = white ? `${n}. ${p.san}` : i === 0 ? `${n}... ${p.san}` : p.san
    if (!white) n++
    white = !white
    return t
  }).join(' ')
}
const VALUE: Record<string, number> = { P: 1, N: 3, B: 3, R: 5, Q: 9, K: 0 }
const FULL: Record<string, number> = { Q: 1, R: 2, B: 2, N: 2, P: 8 }
export function captured(fen: string, startFen = START) {
  const count = (f: string, c: Color) => { const o: Record<string, number> = {}; pieces(f).filter(p => p.color === c).forEach(p => (o[p.role] = (o[p.role] ?? 0) + 1)); return o }
  const side = (c: Color) => {
    const now = count(fen, c), was = startFen === START ? FULL : count(startFen, c)
    return Object.keys(FULL).flatMap(r => Array(Math.max(0, (was[r] ?? 0) - (now[r] ?? 0))).fill(r) as string[])
  }
  const sum = (c: Color) => Object.entries(count(fen, c)).reduce((a, [r, n]) => a + VALUE[r] * n, 0)
  return { byWhite: side('b'), byBlack: side('w'), diff: sum('w') - sum('b') }
}
export function winPct(s: Pick<Score, 'cp' | 'mate' | 'winner'>): number {
  if (s.mate !== null && s.mate !== undefined) return s.mate === 0 ? (s.winner === 'white' ? 100 : 0) : s.mate > 0 ? 100 : 0
  const cp = Math.max(-1500, Math.min(1500, s.cp ?? 0))
  return 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1)
}
export function fmtScore(s: Pick<Score, 'cp' | 'mate' | 'winner'>): string {
  if (s.mate !== null && s.mate !== undefined) return s.mate === 0 ? (s.winner === 'white' ? '1-0' : '0-1') : `${s.mate < 0 ? '-' : ''}M${Math.abs(s.mate)}`
  const v = (s.cp ?? 0) / 100
  return `${v > 0 ? '+' : ''}${Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2)}`
}
export const nullMoveFen = (fen: string) => { const p = fen.split(' '); p[1] = p[1] === 'w' ? 'b' : 'w'; p[3] = '-'; return p.join(' ') }
export type { Role }
