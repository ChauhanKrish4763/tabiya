/**
 * Two independent arrow systems, each its own SVG layer with its own data and geometry.
 *
 * PlayedMoveLayer  reference 1.jpeg: opaque forest green, thin shaft, compact head, centre to centre,
 *                  always paired with filled yellow squares. Derived only from the position being shown.
 * AnnotationLayer  reference 2.jpeg: translucent teal, wide shaft, broad flat head. Drawn by the user;
 *                  never touched by navigation or by the played-move layer.
 * GuideLayer       arrows and squares placed by a lesson. The learner cannot erase them by accident.
 * HintLayer        engine suggestions: solid blue, slimmer than a drawn arrow.
 *
 * Units: one square = 1.
 */
import type { Shape } from '../lib/tree'
import { BRUSH } from '../lib/themes'

export type Pt = [number, number]
export const centre = (sq: string, white: boolean): Pt => {
  const f = sq.charCodeAt(0) - 97, r = +sq[1] - 1
  return white ? [f + 0.5, 7.5 - r] : [7.5 - f, r + 0.5]
}
type Geo = { shaft: number; headW: number; headL: number; start?: number; end?: number }
/** A single polygon, so a translucent arrow has no darker overlap where head meets shaft. */
function arrow(a: Pt, b: Pt, g: Geo): string {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len
  const p = (d: number, s: number) => `${(a[0] + ux * d - uy * s).toFixed(3)},${(a[1] + uy * d + ux * s).toFixed(3)}`
  const s0 = g.start ?? 0, tip = len - (g.end ?? 0), neck = tip - g.headL
  return [p(s0, -g.shaft / 2), p(neck, -g.shaft / 2), p(neck, -g.headW / 2), p(tip, 0), p(neck, g.headW / 2), p(neck, g.shaft / 2), p(s0, g.shaft / 2)].join(' ')
}

const PLAYED: Geo = { shaft: 0.135, headW: 0.35, headL: 0.33 }
const HINT: Geo = { shaft: 0.13, headW: 0.38, headL: 0.34, start: 0.12, end: 0.02 }
const DRAWN: Geo = { shaft: 0.19, headW: 0.53, headL: 0.42, end: -0.08 }

export function PlayedMoveLayer({ move, white, under }: { move: [string, string] | null; white: boolean; under: boolean }) {
  if (!move || move[0] === move[1]) return null
  return (
    <svg className={`layer played-layer${under ? ' under' : ''}`} viewBox="0 0 8 8" data-from={move[0]} data-to={move[1]} aria-hidden>
      <polygon points={arrow(centre(move[0], white), centre(move[1], white), PLAYED)} />
    </svg>
  )
}

export const GuideLayer = ({ shapes, white }: { shapes: Shape[]; white: boolean }) => <AnnotationLayer shapes={shapes} draft={null} white={white} cls="guide-layer" />

export function AnnotationLayer({ shapes, draft, white, cls = 'annotation-layer' }: { shapes: Shape[]; draft: Shape | null; white: boolean; cls?: string }) {
  const all = draft ? [...shapes, draft] : shapes
  return (
    <svg className={`layer ${cls}`} viewBox="0 0 8 8" data-count={shapes.length} aria-hidden>
      {all.map((s, i) => {
        const [x, y] = centre(s.f, white)
        return s.t && s.t !== s.f
          ? <polygon key={s.f + s.t + i} points={arrow([x, y], centre(s.t, white), DRAWN)} fill={BRUSH[s.b]} opacity={0.8} />
          : <rect key={s.f + i} x={x - 0.46} y={y - 0.46} width={0.92} height={0.92} rx={0.08} fill={BRUSH[s.b]} fillOpacity={0.16} stroke={BRUSH[s.b]} strokeWidth={0.075} opacity={0.92} />
      })}
    </svg>
  )
}

export function HintLayer({ moves, white }: { moves: string[]; white: boolean }) {
  return (
    <svg className="layer hint-layer" viewBox="0 0 8 8" aria-hidden>
      {moves.map((u, i) => <polygon key={u} points={arrow(centre(u.slice(0, 2), white), centre(u.slice(2, 4), white), HINT)} opacity={[0.95, 0.55, 0.35][i] ?? 0.3} />)}
    </svg>
  )
}
