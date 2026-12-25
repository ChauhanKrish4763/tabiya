/** Repertoire practice: the opponent's moves are played out, then the user recalls theirs. */
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Stage } from '../components/Stage'
import { Button, Empty, Loading } from '../components/ui'
import { get, post } from '../lib/api'
import { START, play, type Color } from '../lib/chess'
import { playSound, soundFor } from '../lib/sound'
import { fail } from '../lib/store'
import { fenAt } from '../lib/tree'

export function Drill() {
  const [q] = useSearchParams(), study = q.get('study')
  const [cards, setCards] = useState<any[] | null>(null), [i, setI] = useState(0), [state, setState] = useState<'ask' | 'right' | 'wrong'>('ask'), [fen, setFen] = useState(START), [last, setLast] = useState<string | null>(null), [score, setScore] = useState([0, 0]), [missed, setMissed] = useState(false)
  const t0 = useRef(0), c = cards?.[i]
  useEffect(() => { get(`/training/cards?kind=repertoire&mode=${study ? 'all' : 'due'}&limit=100`).then((r: any[]) => setCards(r.filter(x => !study || String(x.data.study) === study).sort((a, b) => a.data.path.length - b.data.path.length || a.due - b.due).slice(0, 40))).catch(fail) }, [study])
  useEffect(() => {
    if (!c) return
    const p: string[] = c.data.path
    setState('ask'); setMissed(false); t0.current = performance.now()
    if (p.length) { setFen(fenAt(START, p.slice(0, -1))); setLast(p.at(-2) ?? null); const h = setTimeout(() => { const m = play(fenAt(START, p.slice(0, -1)), p.at(-1)!)!; setFen(m.fen); setLast(p.at(-1)!); playSound(soundFor(m.san, false)) }, 350); return () => clearTimeout(h) }
    setFen(START); setLast(null)
  }, [c?.id])
  if (!cards) return <Loading />
  if (!cards.length) return <Empty title="Nothing to practise"><p>Add moves to a repertoire, or come back when some are due.</p><Link className="btn primary" to="/openings#repertoire">Open my repertoire</Link></Empty>
  if (!c) return <Empty title={`Done: ${score[0]} of ${score[1]} recalled`}><p>Moves you missed come back in a few minutes; the others return after longer and longer gaps.</p><Link className="btn primary" to="/openings#repertoire">Back to my repertoire</Link></Empty>
  const settle = (ok: boolean) => { if (missed) return; setScore(s => [s[0] + (ok ? 1 : 0), s[1] + 1]); post(`/training/cards/${c.id}/answer`, { correct: ok, ms: Math.round(performance.now() - t0.current) }).catch(fail) }
  const onMove = (u: string) => {
    const ok = c.data.accept.includes(u), m = play(fen, u)!
    if (ok) { settle(true); setFen(m.fen); setLast(u); setState('right'); playSound('correct'); if (!c.data.comment) setTimeout(() => setI(n => (n === i ? n + 1 : n)), 750) }
    else { settle(false); setMissed(true); setState('wrong'); playSound('wrong') }
  }
  const main = play(fenAt(START, c.data.path), c.data.main)!.san
  return <Stage board={{ fen, orientation: c.data.color as Color, movable: state === 'right' ? null : (c.data.color as Color), onMove, lastMove: last, hints: state === 'wrong' ? [c.data.main] : [] }}
    side={<><div className="game-title"><div><b>{c.data.title}</b><span className="muted">Move {i + 1} of {cards.length}</span></div></div><progress max={cards.length} value={i} />
      <div className={`verdict ${state}`}><h2>{state === 'ask' ? 'What does your repertoire play here?' : state === 'right' ? 'Correct' : `Your repertoire plays ${main}`}</h2>{state === 'wrong' && <p>Play it on the board to continue.</p>}{state !== 'ask' && c.data.comment && <p>{c.data.comment}</p>}{c.data.key && <p className="muted">You marked this position as important.</p>}</div>
      {state === 'right' && c.data.comment && <Button kind="primary" onClick={() => setI(i + 1)}>Next</Button>}
      <p className="muted">{score[0]} of {score[1]} recalled this session</p><Link to={`/study/${c.data.study}`}>Open this repertoire</Link></>} />
}
