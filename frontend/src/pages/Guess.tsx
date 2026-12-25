import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge, CLS, MoveTree } from '../components/analysis'
import { Stage } from '../components/Stage'
import { Button, Loading, Segmented } from '../components/ui'
import { get, post } from '../lib/api'
import { START, play, type Color } from '../lib/chess'
import { playSound, soundFor } from '../lib/sound'
import { fail } from '../lib/store'
import { fromMoves } from '../lib/tree'
import { useReplay } from './Game'

const POINTS: Record<string, number> = { brilliant: 3, great: 3, best: 3, excellent: 2, good: 1, book: 1, forced: 1 }
export function Guess() {
  const { id } = useParams(), [g, setG] = useState<any>(null), [side, setSide] = useState<Color | null>(null), [n, setN] = useState(0), [score, setScore] = useState({ pts: 0, exact: 0, n: 0 }), [out, setOut] = useState<any>(null), [busy, setBusy] = useState(false), alive = useRef(true)
  useEffect(() => { alive.current = true; get(`/openings/library/${id}`).then(x => { setG({ ...x, moves: x.moves.split(' ') }); setSide(x.result === '0-1' ? 'b' : 'w') }).catch(fail); return () => { alive.current = false } }, [id])
  const moves: string[] = g?.moves.slice(0, n) ?? [], { fens } = useReplay(START, moves), fen = fens.at(-1)!, done = g && n >= g.moves.length, mine = side && (n % 2 === 0) === (side === 'w')
  const skip = g ? Math.min(8, g.moves.length) : 0
  useEffect(() => { if (g && side) { setN(skip + (((skip % 2 === 0) === (side === 'w')) ? 0 : 1)); setScore({ pts: 0, exact: 0, n: 0 }); setOut(null) } }, [g?.id, side])
  useEffect(() => { if (!g || done || mine || out || !n) return; const h = setTimeout(() => { playSound('opponent'); setN(n + 1) }, 600); return () => clearTimeout(h) }, [n, mine, done, out])
  if (!g || !side) return <Loading />
  const guess = async (u: string) => {
    if (busy || out) return
    const real = g.moves[n], realSan = play(fen, real)!.san, my = play(fen, u)!.san, exact = u === real
    playSound(soundFor(my))
    if (exact) { setScore(s => ({ pts: s.pts + 3, exact: s.exact + 1, n: s.n + 1 })); setOut({ exact, my, real: realSan, pts: 3 }) }
    else { setBusy(true); try { const e = await post('/analysis/explain', { fen, uci: u, depth: 14 }); if (!alive.current) return; const p = POINTS[e.cls] ?? 0; setScore(s => ({ pts: s.pts + p, exact: s.exact, n: s.n + 1 })); setOut({ exact, my, real: realSan, cls: e.cls, pts: p, why: e.explain.beginner[0]?.text }) } catch (e) { fail(e) } finally { setBusy(false) } }
    post('/training/attempt/guess', { ref: `${id}:${n}`, correct: exact, mode: 'guess' }).catch(() => {})
  }
  const next = () => { setOut(null); setN(n + 1) }
  return <Stage white={{ name: g.white }} black={{ name: g.black }} board={{ fen, orientation: side, movable: mine && !out && !busy && !done ? side : null, onMove: u => void guess(u), lastMove: moves.at(-1), hints: out && !out.exact ? [g.moves[n]] : [] }}
    side={<><div className="game-title"><div><b>{g.famous ?? `${g.white} vs ${g.black}`}</b><span className="muted">{[g.event, g.year].filter(Boolean).join(', ')}</span></div></div>
      <Segmented label="Your side" value={side} onChange={setSide} options={[['w', `Play as ${g.white.split(' ').at(-1)}`], ['b', `Play as ${g.black.split(' ').at(-1)}`]]} />
      <div className={`verdict ${out ? (out.pts ? 'right' : 'wrong') : ''}`} aria-live="polite"><h2>{done ? `${score.pts} of ${score.n * 3} points` : busy ? 'Checking your move…' : out ? (out.exact ? `${out.my}: exactly right` : `The game went ${out.real}`) : mine ? 'What was played here?' : 'Watch the reply'}</h2>
        {out && !out.exact && <p><Badge cls={out.cls} /> Your {out.my} was {CLS[out.cls].label.toLowerCase()}, worth {out.pts}. {out.why}</p>}{done && <p>You found {score.exact} of {score.n} moves exactly.</p>}</div>
      {out && <Button kind="primary" size="lg" onClick={next}>Continue</Button>}{done && <Link className="btn primary" to={`/analysis?lib=${id}`}>Study the game</Link>}
      <p>{score.pts} points, {score.exact} exact of {score.n}</p><MoveTree tree={fromMoves(moves, START)} path={moves} onGo={() => {}} fen={START} />
      <p className="muted small">3 points for the game move or an engine first choice, fewer for other sound moves.</p></>} />
}
