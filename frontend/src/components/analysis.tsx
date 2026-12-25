import { ChevronFirst, ChevronLast, ChevronLeft, ChevronRight, Pause, Play as PlayIcon, Search } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'
import { fmtScore, lineSan, moveNo, winPct, type Color, type Score, type Variant } from '../lib/chess'
import type { Eval } from '../lib/engine'
import { useStore, type Level } from '../lib/store'
import { NAGS, nodeAt, type Node, type Path } from '../lib/tree'
import { IconBtn, Segmented } from './ui'

export const CLS: Record<string, { label: string; glyph: string }> = {
  brilliant: { label: 'Brilliant', glyph: '!!' }, great: { label: 'Great', glyph: '!' }, best: { label: 'Best', glyph: '★' }, excellent: { label: 'Excellent', glyph: '✓' },
  good: { label: 'Good', glyph: '·' }, book: { label: 'Book', glyph: '≡' }, forced: { label: 'Forced', glyph: '→' }, inaccuracy: { label: 'Inaccuracy', glyph: '?!' },
  miss: { label: 'Missed win', glyph: '×' }, mistake: { label: 'Mistake', glyph: '?' }, blunder: { label: 'Blunder', glyph: '??' },
}
export const Badge = ({ cls }: { cls: string }) => <span className={`cls-badge ${cls}`} aria-label={CLS[cls]?.label}>{CLS[cls]?.glyph}</span>

export function EvalBar({ score, orientation }: { score: Score | null; orientation: Color }) {
  const p = useStore(s => s.prefs)
  const last = useRef(50)
  if (score) last.current = winPct(score)
  const w = last.current, up = orientation === 'w', favours = w >= 50
  return (
    <div className={`evalbar ${p.evalStyle} ${up ? '' : 'flipped'}`} role="meter" aria-label="Evaluation" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(w)} aria-valuetext={score ? fmtScore(score) : 'waiting'}>
      <div className="fill" style={{ height: `${w}%` }} />
      <div className="mid" />
      {p.evalNumbers && score && <span className={favours ? 'at-white' : 'at-black'}>{(score.cp != null && !score.winner ? (Math.abs(score.cp) / 100).toFixed(1) : fmtScore(score).replace(/^[+-]/, ''))}</span>}
    </div>
  )
}

/** Candidate lines. Clicking a move plays the line up to it on the board. */
export function Lines({ fen, lines, onPlay, max = 10, onHover }: { fen: string; lines: Score[]; onPlay?: (ucis: string[]) => void; max?: number; onHover?: (u: string | null) => void }) {
  return <ol className="lines">{lines.map((l, i) => {
    const { n, white } = moveNo(fen)
    return <li key={i} onMouseEnter={() => onHover?.(l.pv[0] ?? null)} onMouseLeave={() => onHover?.(null)}>
      <b className={winPct(l) >= 50 ? 'plus' : 'minus'}>{fmtScore(l)}</b>
      <span>{lineSan(fen, l.pv, max).map((m, j) => {
        const isW = white === (j % 2 === 0), no = n + Math.floor((j + (white ? 0 : 1)) / 2)
        return <button key={j} type="button" disabled={!onPlay} onClick={() => onPlay?.(l.pv.slice(0, j + 1))}>{isW ? <i>{no}.</i> : j === 0 ? <i>{no}...</i> : null}{m.san}</button>
      })}</span>
    </li>
  })}</ol>
}

export function EnginePanel({ ev, on, setOn, deeper, fen, onPlay, onHover }: { ev: Eval | null; on: boolean; setOn: (b: boolean) => void; deeper: () => void; fen: string; variant: Variant; onPlay: (u: string[]) => void; onHover?: (u: string | null) => void }) {
  const { prefs, setPrefs } = useStore()
  return (
    <div className="engine">
      <div className="engine-head">
        <IconBtn label={on ? 'Pause analysis' : 'Start analysis'} on={on} onClick={() => setOn(!on)}>{on ? <Pause size={16} /> : <PlayIcon size={16} />}</IconBtn>
        <strong>{on && ev?.lines[0] ? fmtScore(ev.lines[0]) : on ? '…' : 'Stockfish'}</strong>
        <span className="muted">{!on ? 'Paused' : ev?.error ? ev.error : ev?.over ? 'Game over' : ev ? `Depth ${ev.depth}${ev.cached ? ', saved' : ev.nps && !ev.done ? `, ${Math.round(ev.nps / 1000)}k/s` : ''}` : 'Waiting for the engine'}</span>
        <span className="grow" />
        {on && ev?.done && !ev.over && !ev.error && <button type="button" className="textlink" onClick={deeper}><Search size={14} /> Go deeper</button>}
        <label className="mini-select">Lines <select value={prefs.engineLines} onChange={e => setPrefs({ engineLines: +e.target.value })}>{[1, 2, 3, 4, 5].map(n => <option key={n}>{n}</option>)}</select></label>
      </div>
      {on && ev && !ev.over && <Lines fen={fen} lines={ev.lines} onPlay={onPlay} onHover={onHover} />}
    </div>
  )
}

export type Explained = { headline: string; beginner: Say[]; intermediate: Say[]; advanced: Say[]; threat: { san: string; text: string; uci: string } | null; best_line: string; played_line: string; squares: string[] }
type Say = { text: string; basis: 'engine' | 'tactic' | 'heuristic' }
export function Explain({ e, cls, children }: { e: Explained; cls: string; children?: ReactNode }) {
  const { prefs, setPrefs } = useStore()
  const said = e[prefs.level]
  return (
    <div className="explain">
      <div className="explain-head"><Badge cls={cls} /><h3>{e.headline}</h3></div>
      {said.map((s, i) => <p key={i} className={s.basis} title={{ engine: 'Read directly from Stockfish', tactic: 'Checked on the board', heuristic: 'Positional interpretation, not proof' }[s.basis]}>{s.text}{s.basis === 'heuristic' && <em> interpretation</em>}</p>)}
      {prefs.level === 'advanced' && e.threat && <p className="tactic">Before this move the opponent was threatening {e.threat.text}.</p>}
      {children}
      <Segmented<Level> label="Explanation level" value={prefs.level} onChange={level => setPrefs({ level })} options={[['beginner', 'Beginner'], ['intermediate', 'Intermediate'], ['advanced', 'Advanced']]} />
    </div>
  )
}

export function NavButtons({ onFirst, onPrev, onNext, onLast, children }: { onFirst: () => void; onPrev: () => void; onNext: () => void; onLast: () => void; children?: ReactNode }) {
  return <div className="nav-btns"><IconBtn label="First position" onClick={onFirst}><ChevronFirst /></IconBtn><IconBtn label="Previous move" onClick={onPrev}><ChevronLeft /></IconBtn><IconBtn label="Next move" onClick={onNext}><ChevronRight /></IconBtn><IconBtn label="Last position" onClick={onLast}><ChevronLast /></IconBtn>{children}</div>
}
/** Arrow keys, Home/End, F to flip, and Escape. Ignored while typing or in a dialog. */
export function useKeys(map: Record<string, () => void>) {
  const ref = useRef(map)
  ref.current = map
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement
      if (el.closest?.('input,textarea,select,dialog,[contenteditable]')) return
      const mod = e.ctrlKey || e.metaKey
      const fn = ref.current[(mod ? 'mod+' : '') + (e.shiftKey && mod ? 'shift+' : '') + (e.key.length === 1 ? e.key.toLowerCase() : e.key)]
      if (fn && !e.altKey) { e.preventDefault(); fn() }
    }
    addEventListener('keydown', h)
    return () => removeEventListener('keydown', h)
  }, [])
}

/** Main line in two columns, variations inline beneath the move they replace. */
export function MoveTree({ tree, path, onGo, fen, classes, original, empty = 'Play a move on the board to begin.' }: { tree: Node; path: Path; onGo: (p: Path) => void; fen: string; classes?: Record<number, string>; original?: number; empty?: string }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = box.current?.querySelector<HTMLElement>('.mv.on')
    if (el && box.current) { const b = box.current, t = el.offsetTop - b.offsetTop; if (t < b.scrollTop + 30 || t > b.scrollTop + b.clientHeight - 50) b.scrollTop = t - b.clientHeight / 2 }
    else if (box.current && !path.length) box.current.scrollTop = 0
  }, [path.join()])
  const cur = path.join()
  const { n: startNo, white: startWhite } = moveNo(fen)
  const no = (ply: number) => ({ white: startWhite === (ply % 2 === 0), n: startNo + Math.floor((ply + (startWhite ? 0 : 1)) / 2) })
  const Mv = ({ node, p, main }: { node: Node; p: Path; main?: boolean }) => {
    const cls = main ? classes?.[p.length] : undefined
    return <button type="button" className={`mv${p.join() === cur ? ' on' : ''}${main && original !== undefined && p.length > original ? ' added' : ''}`} onClick={() => onGo(p)}>
      {cls && <Badge cls={cls} />}{node.s}{node.n?.map(x => NAGS[x]).filter(Boolean).join('')}{node.imp && <span className="flag" title="Marked important">⚑</span>}{node.sh?.length && !main ? <span className="dot" /> : null}</button>
  }
  const Line = ({ node, p, force }: { node: Node; p: Path; force?: boolean }): ReactNode => { // a variation, inline
    const out: ReactNode[] = []
    let n: Node | undefined = node, q = p, showNo = force ?? true
    while (n) {
      const ply = q.length - 1, k = no(ply)
      out.push(<span key={q.join()} className="vm">{k.white ? <i>{k.n}.</i> : showNo ? <i>{k.n}...</i> : null}<Mv node={n} p={q} />{n.c && <span className="cm">{n.c}</span>}</span>)
      showNo = !!n.c
      const par: Node = n
      if (par.k.length > 1) { out.push(...par.k.slice(1).map(v => <span className="sub" key={v.u! + q.length}>(<Line node={v} p={[...q, v.u!]} />)</span>)); showNo = true }
      n = par.k[0]
      if (n) q = [...q, n.u!]
    }
    return <>{out}</>
  }
  if (!tree.k.length) return <div className="moves" ref={box}><p className="muted pad">{empty}</p></div>
  const rows: ReactNode[] = []
  let node = tree, p: Path = [], open: { n: number; w: ReactNode } | null = null
  if (tree.c) rows.push(<div className="note" key="root">{tree.c}</div>)
  while (node.k.length) {
    const m = node.k[0], q = [...p, m.u!], k = no(p.length), vars = node.k.slice(1), cell = <Mv node={m} p={q} main />
    const extra = (m.c || vars.length) && <div className="vars" key={'x' + q.length}>{m.c && <div className="note">{m.c}</div>}{vars.map(v => <div className="var" key={v.u}><Line node={v} p={[...p, v.u!]} /></div>)}</div>
    if (k.white) {
      if (extra) rows.push(<div className="row" key={q.length}><i>{k.n}</i>{cell}<span className="gap">…</span></div>, extra)
      else open = { n: k.n, w: cell }
    } else {
      rows.push(<div className="row" key={q.length}><i>{k.n}</i>{open ? open.w : <span className="gap">…</span>}{cell}</div>)
      if (extra) rows.push(extra)
      open = null
    }
    node = m; p = q
  }
  if (open) rows.push(<div className="row" key="last"><i>{open.n}</i>{open.w}<span /></div>)
  return <div className="moves" ref={box}>{rows}</div>
}
export const plyNode = (t: Node, p: Path) => nodeAt(t, p)
