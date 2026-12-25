/** Small SVG charts. Colours come from CSS variables validated for both themes; every chart has hover values and a text alternative. */
import { useRef, useState } from 'react'

const W = 460
type P = { x: number; y: number; label: string }
function nice(lo: number, hi: number): number[] {
  if (lo === hi) { lo -= 1; hi += 1 }
  const raw = (hi - lo) / 3, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map(m => m * mag).find(s => s >= raw)!
  const out = []
  for (let v = Math.floor(lo / step) * step; v <= hi + step * 0.999; v += step) out.push(+v.toFixed(6))
  return out
}
export function LineChart({ points, unit = '', height = 170, title }: { points: P[]; unit?: string; height?: number; title: string }) {
  const [hover, setHover] = useState<number | null>(null)
  const svg = useRef<SVGSVGElement>(null)
  if (points.length < 2) return <p className="muted">Not enough data yet. This chart appears after two results.</p>
  const L = 44, R = 46, T = 12, B = 24, ticks = nice(Math.min(...points.map(p => p.y)), Math.max(...points.map(p => p.y)))
  const x0 = points[0].x, x1 = points.at(-1)!.x, lo = ticks[0], hi = ticks.at(-1)!
  const X = (v: number) => L + ((v - x0) / (x1 - x0 || 1)) * (W - L - R), Y = (v: number) => T + (1 - (v - lo) / (hi - lo)) * (height - T - B)
  const d = points.map((p, i) => `${i ? 'L' : 'M'}${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`).join(''), end = points.at(-1)!
  const h = hover !== null ? points[hover] : null
  return <figure className="chart">
    <svg ref={svg} viewBox={`0 0 ${W} ${height}`} role="img" aria-label={`${title}: from ${points[0].y}${unit} to ${end.y}${unit}`}
      onPointerMove={e => { const r = svg.current!.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * W; let b = 0; points.forEach((p, i) => { if (Math.abs(X(p.x) - x) < Math.abs(X(points[b].x) - x)) b = i }); setHover(b) }} onPointerLeave={() => setHover(null)}>
      {ticks.map(t => <g key={t}><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} className="grid" /><text x={L - 8} y={Y(t) + 4} textAnchor="end">{t.toLocaleString()}</text></g>)}
      <text x={L} y={height - 5}>{points[0].label}</text><text x={W - R} y={height - 5} textAnchor="end">{end.label}</text>
      <path d={d} className="line" />
      {h && <line x1={X(h.x)} x2={X(h.x)} y1={T} y2={height - B} className="cross" />}
      <circle cx={X((h ?? end).x)} cy={Y((h ?? end).y)} r={4.5} className="dot" />
      <text x={W - R + 9} y={Y(end.y) + 4} className="strong">{end.y}{unit}</text>
    </svg>
    {h && <div className="tip" style={{ left: `${(X(h.x) / W) * 100}%` }}><b>{h.y}{unit}</b> {h.label}</div>}
  </figure>
}
/** Wins, draws, losses as one stacked bar: a diverging pair with a neutral middle. */
export function WDL({ w, d, l, names = ['Won', 'Drawn', 'Lost'] }: { w: number; d: number; l: number; names?: [string, string, string] }) {
  const n = w + d + l || 1
  return <div className="wdl" role="img" aria-label={`${names[0]} ${w}, ${names[1]} ${d}, ${names[2]} ${l}`} title={`${names[0]} ${w} (${Math.round(w / n * 100)}%), ${names[1]} ${d} (${Math.round(d / n * 100)}%), ${names[2]} ${l} (${Math.round(l / n * 100)}%)`}>
    {[w, d, l].map((v, i) => v > 0 && <span key={i} className={'wdl'[i]} style={{ flexGrow: v }}>{v / n >= 0.14 ? `${Math.round(v / n * 100)}%` : ''}</span>)}</div>
}
export const WDLKey = () => <div className="key"><span><i className="w" />Won</span><span><i className="d" />Drawn</span><span><i className="l" />Lost</span></div>
export function Bars({ rows, unit = '', max = 100 }: { rows: { k: string; v: number | null; note?: string }[]; unit?: string; max?: number }) {
  return <div className="bars">{rows.map(r => <div key={r.k} title={r.note}><span>{r.k}</span><div><i style={{ width: `${Math.max(0, Math.min(100, ((r.v ?? 0) / max) * 100))}%` }} /></div><b>{r.v === null ? 'n/a' : `${r.v}${unit}`}</b></div>)}</div>
}
/** Winning chances over a game, White's share filled. Clicking jumps to the move. */
export function GameGraph({ graph, classes, ply, onPly }: { graph: number[]; classes: Record<number, string>; ply: number; onPly: (p: number) => void }) {
  const n = graph.length - 1, H = 90, X = (i: number) => (i / Math.max(1, n)) * W, Y = (v: number) => H - (v / 100) * H
  const [hover, setHover] = useState<number | null>(null)
  const at = (e: React.PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); return Math.max(0, Math.min(n, Math.round(((e.clientX - r.left) / r.width) * n))) }
  const top = graph.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join('')
  const dots = Object.entries(classes).filter(([, c]) => ['brilliant', 'great', 'miss', 'mistake', 'blunder'].includes(c))
  return <figure className="chart game-graph">
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label="White's winning chances through the game" onPointerMove={e => setHover(at(e))} onPointerLeave={() => setHover(null)} onPointerDown={e => onPly(at(e))}>
      <rect width={W} height={H} className="g-black" /><path d={`${top}L${W} ${H}L0 ${H}Z`} className="g-white" /><line x1={0} x2={W} y1={H / 2} y2={H / 2} className="g-mid" />
      <line x1={X(ply)} x2={X(ply)} y1={0} y2={H} className="g-now" />{hover !== null && <line x1={X(hover)} x2={X(hover)} y1={0} y2={H} className="cross" />}
    </svg>
    {dots.map(([p, c]) => <i key={p} className={`g-dot ${c}`} style={{ left: `${(+p / n) * 100}%`, top: `${100 - graph[+p]}%` }} />)}
    {hover !== null && <div className="tip" style={{ left: `${Math.max(8, Math.min(92, (hover / n) * 100))}%` }}>White {Math.round(graph[hover])}%{classes[hover] ? `, ${classes[hover]}` : ''}</div>}
  </figure>
}
