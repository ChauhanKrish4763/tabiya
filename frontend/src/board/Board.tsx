import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { dests as legalDests, needsPromotion, pieces as parsePieces, position, status, toUci, turnOf, type Color, type PieceAt, type Variant } from '../lib/chess'
import { useStore } from '../lib/store'
import { soon } from '../lib/images'
import { boardOf } from '../lib/themes'
import type { Brush, Shape } from '../lib/tree'
import { AnnotationLayer, GuideLayer, HintLayer, PlayedMoveLayer } from './Arrows'

export type BoardProps = {
  fen: string
  variant?: Variant
  orientation?: Color
  /** Side(s) the user may move. */
  movable?: Color | 'both' | null
  onMove?: (uci: string) => void
  /** Last move played in this position, for the played-move layer. */
  lastMove?: string | null
  /** Highlight the last move's squares without drawing its arrow. */
  plain?: boolean
  shapes?: Shape[]
  onShapes?: (s: Shape[]) => void
  /** Saved studies: a click only hides the arrows, it does not delete them. */
  keepShapes?: boolean
  /** Arrows and squares that belong to a lesson. */
  guides?: Shape[]
  brush?: Brush
  /** Left button and touch draw instead of moving pieces. */
  drawMode?: boolean
  hints?: string[]
  premovable?: boolean
  blind?: boolean
  marks?: Record<string, string>
  badge?: { sq: string; cls: string; glyph: string } | null
  onSquare?: (sq: string) => void
}
type Tracked = PieceAt & { id: number }
const FILES = 'abcdefgh'
let nextId = 1

/** Give pieces stable identities between positions, so moves animate rather than redraw. */
function track(prev: Tracked[], fen: string): Tracked[] {
  const next = parsePieces(fen), pool = [...prev], out: (Tracked | null)[] = next.map(() => null)
  next.forEach((p, i) => {
    const j = pool.findIndex(q => q.sq === p.sq && q.role === p.role && q.color === p.color)
    if (j >= 0) out[i] = pool.splice(j, 1)[0]
  })
  const dist = (a: string, b: string) => Math.max(Math.abs(a.charCodeAt(0) - b.charCodeAt(0)), Math.abs(+a[1] - +b[1]))
  next.forEach((p, i) => {
    if (out[i]) return
    let best = -1
    pool.forEach((q, j) => { if (q.role === p.role && q.color === p.color && (best < 0 || dist(q.sq, p.sq) < dist(pool[best].sq, p.sq))) best = j })
    out[i] = best >= 0 ? { ...pool.splice(best, 1)[0], sq: p.sq } : { ...p, id: nextId++ }
  })
  return (out as Tracked[]).sort((a, b) => a.id - b.id)
}

export function Board(props: BoardProps) {
  const { fen, variant = 'standard', orientation = 'w', movable = null, onMove, lastMove, shapes = [], onShapes, brush, drawMode, hints = [], premovable, blind, marks = {}, badge, onSquare, keepShapes, plain, guides = [] } = props
  const prefs = useStore(s => s.prefs)
  const theme = boardOf(prefs.board, prefs.custom)
  const white = orientation === 'w'
  const root = useRef<HTMLDivElement>(null)
  const tracked = useRef<{ fen: string; list: Tracked[] }>({ fen: '', list: [] })
  if (tracked.current.fen !== fen) tracked.current = { fen, list: track(tracked.current.list, fen) }
  const list = tracked.current.list

  const [sel, setSel] = useState<string | null>(null)
  const [drag, setDrag] = useState<{ sq: string; x: number; y: number; moved: boolean; wasSel: boolean } | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const [promo, setPromo] = useState<{ from: string; to: string; color: Color } | null>(null)
  const [premove, setPremove] = useState<[string, string] | null>(null)
  const [draft, setDraft] = useState<Shape | null>(null)
  // A left click puts drawn arrows away. If it turns into a move they stay stored with this position and are
  // back when the user returns to it; if it does not, they are erased.
  const [hushed, setHushed] = useState(false)
  const dropped = useRef<string | null>(null)

  const turn = turnOf(fen)
  const mayMove = movable === 'both' || movable === turn
  const pos = useMemo(() => position(fen), [fen])
  const st = useMemo(() => status(fen), [fen])
  const dests = useMemo(() => (mayMove && onMove && !st.end ? legalDests(fen, variant) : new Map<string, string[]>()), [fen, variant, mayMove, !!onMove, st.end])
  const at = (sq: string) => list.find(p => p.sq === sq)
  const canPre = !!premovable && prefs.premove && !!movable && movable !== 'both' && movable !== turn

  useEffect(() => { setSel(null); setPromo(null); setDrag(null); setHushed(false) }, [fen])
  // A premove runs as soon as it becomes legal, and is dropped if it is not.
  useEffect(() => {
    if (premove && mayMove) {
      const [f, t] = premove
      setPremove(null)
      const u = toUci(pos, f, t, needsPromotion(pos, f, t) ? 'q' : undefined, variant)
      if (u) onMove?.(u)
    }
  }, [fen, mayMove])
  useEffect(() => { if (!premovable) setPremove(null) }, [premovable])
  useLayoutEffect(() => { dropped.current = null })

  const squareAt = (e: { clientX: number; clientY: number }): string | null => {
    const r = root.current!.getBoundingClientRect()
    let f = Math.floor(((e.clientX - r.left) / r.width) * 8), k = Math.floor(((e.clientY - r.top) / r.height) * 8)
    if (f < 0 || f > 7 || k < 0 || k > 7) return null
    if (!white) { f = 7 - f; k = 7 - k }
    return FILES[f] + (8 - k)
  }
  const attempt = (from: string, to: string, viaDrag = false): boolean => {
    if (from === to) return false
    if (canPre && at(from)?.color === movable) { setPremove([from, to]); setSel(null); return true }
    if (!mayMove || !onMove || !(dests.get(from)?.includes(to) || toUci(pos, from, to, needsPromotion(pos, from, to) ? 'q' : undefined, variant))) return false
    if (needsPromotion(pos, from, to) && !prefs.autoQueen) { setPromo({ from, to, color: turn }); return true }
    const u = toUci(pos, from, to, needsPromotion(pos, from, to) ? 'q' : undefined, variant)
    if (!u) return false
    if (viaDrag) dropped.current = to
    setSel(null)
    onMove(u)
    return true
  }
  const brushFor = (e: React.PointerEvent): Brush => (e.shiftKey ? 'red' : e.altKey ? 'blue' : e.ctrlKey || e.metaKey ? 'yellow' : brush ?? 'green')

  const erase = () => { if (shapes.length && !keepShapes) onShapes?.([]) }

  const down = (e: React.PointerEvent) => {
    const sq = squareAt(e)
    if (!sq || promo) return
    if ((e.button === 2 || (drawMode && e.button === 0)) && onShapes) {
      e.preventDefault()
      root.current!.setPointerCapture(e.pointerId)
      setPremove(null)
      setDrag(null)
      setDraft({ f: sq, b: brushFor(e) })
      return
    }
    if (e.button !== 0) return
    setHushed(true)
    onSquare?.(sq)
    if (sel && sel !== sq && attempt(sel, sq)) return
    if (premove) setPremove(null)
    const p = at(sq)
    if (p && onMove && ((mayMove && p.color === turn) || (canPre && p.color === movable))) {
      e.preventDefault()
      root.current!.setPointerCapture(e.pointerId)
      setDrag({ sq, x: e.clientX, y: e.clientY, moved: false, wasSel: sel === sq })
      setSel(sq)
    } else { setSel(null); erase() }
  }
  const move = (e: React.PointerEvent) => {
    if (draft) { const sq = squareAt(e); if (sq && sq !== draft.t) setDraft({ ...draft, t: sq === draft.f ? undefined : sq }); return }
    if (!drag) return
    const moved = drag.moved || Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > 4
    if (moved) { setDrag({ ...drag, x: e.clientX, y: e.clientY, moved }); setOver(squareAt(e)) }
  }
  const up = (e: React.PointerEvent) => {
    if (draft) {
      const same = (s: Shape) => s.f === draft.f && s.t === draft.t
      const base = hushed ? [] : shapes, hit = base.find(same), rest = base.filter(s => !same(s))
      onShapes?.(hit && hit.b === draft.b ? rest : [...rest, draft]) // drawing the same shape again erases it
      setDraft(null)
      setHushed(false)
      return
    }
    if (!drag) return
    const to = squareAt(e)
    if (drag.moved && to) { if (attempt(drag.sq, to, true)) setSel(null) } else if (!drag.moved && drag.wasSel) { setSel(null); erase() }
    setDrag(null)
    setOver(null)
  }

  const xy = (sq: string) => { const f = FILES.indexOf(sq[0]), r = +sq[1] - 1; return white ? [f, 7 - r] : [7 - f, r] }
  const place = (sq: string) => { const [x, y] = xy(sq); return { transform: `translate(${x * 100}%, ${y * 100}%)` } }
  // A function, not a component: a component made here would be a new type on every render, and its animations would start again.
  const square = (key: string, sq: string, cls: string) => <div key={key} className={`sq ${cls}`} data-sq={sq} style={place(sq)} />
  const lm: [string, string] | null = lastMove ? [lastMove.slice(0, 2), lastMove.slice(2, 4)] : null
  const bg = theme.img ? { backgroundImage: `url(${theme.img})` } : { ['--sq-light' as string]: theme.light, ['--sq-dark' as string]: theme.dark }
  const targets = sel && prefs.showDests ? dests.get(sel) ?? [] : []

  return (
    <div className={`board-frame coords-${prefs.coords}`} style={{ ['--sq-light' as string]: theme.light, ['--sq-dark' as string]: theme.dark, ['--anim' as string]: `${prefs.anim}ms` }}>
      <div ref={root} className={`board ${theme.img ? '' : 'flat'} ${white ? '' : 'flipped'} ${drag?.moved ? 'dragging' : ''} ${mayMove || canPre ? 'live' : ''}`} style={bg}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={() => { setDrag(null); setDraft(null); setOver(null) }}
        onContextMenu={e => e.preventDefault()} role="application" aria-label={`Chess board, ${turn === 'w' ? 'White' : 'Black'} to move`} data-fen={fen}>
        {lm && lm.map((s, i) => square('lm' + i, s, 'last'))}
        {premove && premove.map((s, i) => square('pm' + i, s, 'premove'))}
        {Object.entries(marks).map(([s, c]) => square('mk' + s, s, `mark ${c}`))}
        {st.check && square('check', st.check, st.mate ? 'check mate' : 'check')}
        {sel && square('sel', sel, 'selected')}
        {drag?.moved && over && square('over', over, 'over')}
        {!plain && prefs.playedArrow && prefs.arrowUnder && <PlayedMoveLayer move={lm} white={white} under />}
        {!blind && list.map(p => {
          const dragging = drag?.moved && drag.sq === p.sq
          const r = dragging ? root.current!.getBoundingClientRect() : null
          const style = r ? { transform: `translate(${((drag!.x - r.left) / r.width) * 800 - 50}%, ${((drag!.y - r.top) / r.height) * 800 - 50}%)`, transition: 'none', zIndex: 9 }
            : { ...place(p.sq), ...(dropped.current === p.sq ? { transition: 'none' } : {}) }
          return <div key={p.id} className={`piece${dragging ? ' held' : ''}`} data-piece={p.color + p.role} data-at={p.sq} style={style}><img src={`/pieces/${prefs.pieces}/${p.color}${p.role}.svg`} alt="" draggable={false} /></div>
        })}
        {targets.map(t => square('d' + t, t, at(t) ? 'dest take' : 'dest'))}
        {!plain && prefs.playedArrow && !prefs.arrowUnder && <PlayedMoveLayer move={lm} white={white} under={false} />}
        {hints.length > 0 && <HintLayer moves={hints} white={white} />}
        {guides.length > 0 && <GuideLayer key={fen} shapes={guides} white={white} />}
        <AnnotationLayer shapes={hushed && !drawMode ? [] : shapes} draft={draft} white={white} />
        {badge && prefs.moveSymbols && <div className="sq badge-sq" style={place(badge.sq)}><span className={`cls-badge ${badge.cls}`}>{badge.glyph}</span></div>}
        {prefs.coords !== 'off' && <Coords white={white} />}
        {promo && (
          <div className="promo" onPointerDown={e => { e.stopPropagation(); if (e.target === e.currentTarget) setPromo(null) }}>
            <div className="promo-col" style={{ left: `${xy(promo.to)[0] * 12.5}%`, ...(xy(promo.to)[1] === 0 ? { top: 0 } : { bottom: 0, flexDirection: 'column-reverse' }) }}>
              {['Q', 'N', 'R', 'B'].map(r => (
                <button key={r} aria-label={{ Q: 'Queen', N: 'Knight', R: 'Rook', B: 'Bishop' }[r]}
                  onClick={() => { const u = toUci(pos, promo.from, promo.to, r.toLowerCase(), variant); setPromo(null); if (u) onMove?.(u) }}>
                  <img src={`/pieces/${prefs.pieces}/${promo.color}${r}.svg`} alt="" />
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function Coords({ white }: { white: boolean }) {
  const f = white ? [...FILES] : [...FILES].reverse(), r = white ? [8, 7, 6, 5, 4, 3, 2, 1] : [1, 2, 3, 4, 5, 6, 7, 8]
  return <>
    <div className="coords files" aria-hidden>{f.map((c, i) => <span key={c} className={i % 2 ? 'on-light' : 'on-dark'}>{c}</span>)}</div>
    <div className="coords ranks" aria-hidden>{r.map((c, i) => <span key={c} className={i % 2 ? 'on-dark' : 'on-light'}>{c}</span>)}</div>
  </>
}

/** Fetches the picture of the board, if it has one, so that a board shown next has it at once. */
export async function loadBoardImage() {
  const { prefs } = useStore.getState(), src = boardOf(prefs.board, prefs.custom).img
  if (src) { const i = new Image(); i.src = src; await soon([i]) }
}
/** A small static board for lists and previews. */
export function MiniBoard({ fen, orientation = 'w', lastMove, theme: override, pieces: set, eager }: { /** Load the pieces even while the board is hidden. */ eager?: boolean; fen: string; orientation?: Color; lastMove?: string | null; theme?: string; pieces?: string }) {
  const prefs = useStore(s => s.prefs)
  const theme = boardOf(override ?? prefs.board, prefs.custom), white = orientation === 'w'
  const place = (sq: string) => { const f = FILES.indexOf(sq[0]), r = +sq[1] - 1; return { transform: `translate(${(white ? f : 7 - f) * 100}%, ${(white ? 7 - r : r) * 100}%)` } }
  return (
    <div className={`board mini ${theme.img ? '' : 'flat'}`} style={{ ['--sq-light' as string]: theme.light, ['--sq-dark' as string]: theme.dark, ...(theme.img ? { backgroundImage: `url(${theme.img})` } : {}) }} aria-hidden>
      {lastMove && [lastMove.slice(0, 2), lastMove.slice(2, 4)].map(s => <div key={s} className="sq last" style={place(s)} />)}
      {parsePieces(fen).map(p => <div key={p.sq} className="piece" style={place(p.sq)}><img src={`/pieces/${set ?? prefs.pieces}/${p.color}${p.role}.svg`} alt="" loading={eager ? 'eager' : 'lazy'} /></div>)}
    </div>
  )
}
