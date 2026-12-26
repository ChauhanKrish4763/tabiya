import { Eraser, Maximize, Palette, Pencil, RefreshCw } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Board, type BoardProps } from '../board/Board'
import { captured, type Color, type Score } from '../lib/chess'
import { useStore } from '../lib/store'
import { BRUSH } from '../lib/themes'
import type { Brush, Shape } from '../lib/tree'
import { EvalBar } from './analysis'
import { Appearance } from './Appearance'
import { Dialog, IconBtn, clockText } from './ui'

/** Annotations kept per position, so stepping through a game never loses them. */
export function useAnnotations(key: string) {
  const [all, setAll] = useState<Record<string, Shape[]>>({})
  return { shapes: all[key] ?? [], setShapes: (s: Shape[]) => setAll(a => ({ ...a, [key]: s })) }
}
export type PlayerInfo = { name: string; rating?: number | null; clock?: number | null; active?: boolean; note?: ReactNode }
export function Strip({ p, color, fen, start }: { p: PlayerInfo; color: Color; fen: string; start?: string }) {
  const set = useStore(s => s.prefs.pieces), c = captured(fen, start), mine = color === 'w' ? c.byWhite : c.byBlack, lead = color === 'w' ? c.diff : -c.diff
  return <div className="strip"><i className={`swatch ${color}`} /><b>{p.name}</b>{p.rating ? <span className="muted">{p.rating}</span> : null}{p.note}
    <span className="taken" aria-label={`Captured ${mine.length} pieces`}>{mine.map((r, i) => <img key={i} className={i && mine[i - 1] !== r ? 'gap' : ''} src={`/pieces/${set}/${color === 'w' ? 'b' : 'w'}${r}.svg`} alt="" />)}{lead > 0 && <em>+{lead}</em>}</span>
    {p.clock !== undefined && p.clock !== null && <time className={`clock${p.active ? ' active' : ''}${p.clock < 20 ? ' low' : ''}`}>{clockText(p.clock)}</time>}</div>
}

/** Board column with evaluation bar, players and tools, beside a panel. */
export function Stage({ board, white, black, score, showEval, side, start, onFlip, tools, banner, dim }: { board: BoardProps; /** The board shows something other than the game itself. */ dim?: boolean; white?: PlayerInfo; black?: PlayerInfo; score?: Score | null; showEval?: boolean; side: ReactNode; start?: string; onFlip?: () => void; tools?: ReactNode; banner?: ReactNode }) {
  const [brush, setBrush] = useState<Brush>('green'), [draw, setDraw] = useState(false), [look, setLook] = useState(false)
  const evalSide = useStore(s => s.prefs.evalSide)
  const o = board.orientation ?? 'w', top: Color = o === 'w' ? 'b' : 'w', info = { w: white, b: black }
  return (
    <div className="stage">
      <div className="board-col">
        {info[top] && <Strip p={info[top]!} color={top} fen={board.fen} start={start} />}
        <div className={`board-row ${evalSide}${dim ? ' exploring' : ''}`}>{showEval && <EvalBar score={score ?? null} orientation={o} />}<Board {...board} brush={brush} drawMode={draw} /></div>
        {info[o] && <Strip p={info[o]!} color={o} fen={board.fen} start={start} />}
        <div className="board-tools">
          {board.onShapes && <>
            <IconBtn label="Draw with left button or touch" on={draw} onClick={() => setDraw(!draw)}><Pencil size={17} /></IconBtn>
            <div className="brushes" role="radiogroup" aria-label="Arrow colour">{(Object.keys(BRUSH) as Brush[]).map(b => <button type="button" key={b} role="radio" aria-checked={b === brush} aria-label={`${b} arrows`} title={`${b} arrows`} className={b === brush ? 'on' : ''} style={{ background: BRUSH[b] }} onClick={() => setBrush(b)} />)}</div>
            <IconBtn label="Clear arrows and squares" disabled={!board.shapes?.length} onClick={() => board.onShapes!([])}><Eraser size={17} /></IconBtn></>}
          <span className="grow" />{tools}
          <IconBtn label="Board, pieces and sounds" onClick={() => setLook(true)}><Palette size={17} /></IconBtn>
          <IconBtn label="Fullscreen" onClick={() => { if (document.fullscreenElement) void document.exitFullscreen(); else void document.documentElement.requestFullscreen?.().catch(() => {}) }}><Maximize size={17} /></IconBtn>
          {onFlip && <IconBtn label="Flip board (F)" onClick={onFlip}><RefreshCw size={17} /></IconBtn>}
        </div>
      </div>
      <div className="panel">{banner}{side}</div>
      {look && <Dialog title="Board, pieces and sounds" wide onClose={() => setLook(false)}><Appearance /></Dialog>}
    </div>
  )
}
