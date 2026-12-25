import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Lines } from '../components/analysis'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, Empty, Loading } from '../components/ui'
import { get, post } from '../lib/api'
import { fmtScore, lineText, pieces, play, turnOf } from '../lib/chess'
import { playSound } from '../lib/sound'
import { fail } from '../lib/store'
import { POSITIONAL } from './Train'

export function Positional() {
  const { kind = 'plan' } = useParams(), [x, setX] = useState<any>(null), [err, setErr] = useState(''), [ans, setAns] = useState<{ ok: boolean; text: string } | null>(null), [move, setMove] = useState<string | null>(null), [pick, setPick] = useState<string | null>(null), [hover, setHover] = useState<string | null>(null), t0 = useRef(0)
  const next = () => { setX(null); setAns(null); setMove(null); setPick(null); setHover(null); get(`/training/positional?kind=${kind}`).then(r => { setX(r); t0.current = performance.now() }).catch(e => setErr(e.message)) }
  useEffect(next, [kind])
  const ann = useAnnotations(x?.id ?? '')
  if (err) return <Empty title={err} />
  if (!x) return <Loading />
  const d = x.data, me = turnOf(x.fen), side = me === 'w' ? 'White' : 'Black'
  const settle = (ok: boolean, text: string) => { setAns({ ok, text }); playSound(ok ? 'correct' : 'wrong'); post('/training/attempt/positional', { ref: x.id, correct: ok, mode: kind, ms: Math.round(performance.now() - t0.current) }).catch(fail) }
  const byMove = ['plan', 'piece', 'defence'].includes(kind), best = d.lines?.[0]
  const onMove = (u: string) => {
    if (ans) return
    const ok = d.accept.includes(u), b = play(x.fen, d.accept[0])!.san, mine = play(x.fen, u)!.san
    setMove(u)
    const why = kind === 'defence' ? `The opponent was threatening ${d.threat}.` : `${b} ${d.why[0]}.`
    settle(ok, ok ? `${mine} is ${u === d.accept[0] ? "Stockfish's first choice" : 'as good as the first choice'}. ${why}` : `Stockfish prefers ${b}. ${why}`)
  }
  const onSquare = (s: string) => {
    if (kind !== 'weakness' || ans) return
    const p = pieces(x.fen).find(q => q.sq === s)
    if (!p || p.role !== 'P' || p.color === me) return
    setPick(s); settle(d.squares.includes(s), d.notes.join(' '))
  }
  const trade = (a: string) => settle(a === d.answer, d.answer === 'trade' ? `The exchange ${d.san} is Stockfish's first choice, at ${fmtScore(d.trade_line)}.` : `After ${d.san} the evaluation is ${fmtScore(d.trade_line)}. Keeping the tension with ${lineText(x.fen, d.lines[0].pv, 1)} holds ${fmtScore(d.lines[0])}.`)
  const judge = (a: string) => settle(a === d.answer, `Stockfish gives ${fmtScore(d.lines[0])}. ${d.notes.join(' ')}`)
  const Q: Record<string, string> = { plan: `${side} to move. Which quiet move improves the position most?`, piece: `${side} to move. Which piece should move, and where?`, defence: `${side} to move. Only one move holds.`, weakness: `Click ${me === 'w' ? "Black's" : "White's"} weakest pawn.`, exchange: `${side} can play ${d.san}. Trade, or keep the tension?`, evaluate: 'Material is level. Who stands better?' }
  const shown = move ? play(x.fen, move)!.fen : x.fen
  return <Stage board={{ fen: shown, orientation: me, movable: byMove && !ans ? me : null, onMove, onSquare, lastMove: move ?? d.last, shapes: ann.shapes, onShapes: ann.setShapes, hints: hover ? [hover] : kind === 'exchange' && !ans ? [d.move] : [], marks: ans && kind === 'weakness' ? Object.fromEntries([...(pick ? [[pick, 'bad']] : []), ...d.squares.map((s: string) => [s, 'good'])]) : {} }}
    side={<><div className="game-title"><div><b>{POSITIONAL[kind]?.[0]}</b><span className="muted">{d.origin}</span></div></div>
      <div className={`verdict ${ans ? (ans.ok ? 'right' : 'wrong') : ''}`} aria-live="polite"><h2>{ans ? (ans.ok ? 'Correct' : 'Not quite') : Q[kind]}</h2>{ans && <p>{ans.text}</p>}</div>
      {!ans && kind === 'exchange' && <div className="btn-row"><Button size="lg" onClick={() => trade('trade')}>Trade</Button><Button size="lg" onClick={() => trade('keep')}>Keep it</Button></div>}
      {!ans && kind === 'evaluate' && <div className="btn-row"><Button size="lg" onClick={() => judge('white')}>White</Button><Button size="lg" onClick={() => judge('equal')}>Equal</Button><Button size="lg" onClick={() => judge('black')}>Black</Button></div>}
      {ans && best && <><h3>Engine lines</h3><Lines fen={x.fen} lines={kind === 'exchange' ? [d.lines[0], d.trade_line] : d.lines} max={8} onHover={setHover} />{(kind === 'plan' || kind === 'piece') && <p className="muted small">The move is Stockfish's choice. The reason given is a positional interpretation.</p>}</>}
      {ans && <div className="btn-row"><Button kind="primary" size="lg" onClick={next}>Next</Button>{move && <Button onClick={() => setMove(null)}>Show the position again</Button>}<a className="btn plain" href={`/analysis?fen=${encodeURIComponent(x.fen)}`}>Analyse</a></div>}
      <p className="muted small">{x.left} left to see for the first time</p></>} />
}
