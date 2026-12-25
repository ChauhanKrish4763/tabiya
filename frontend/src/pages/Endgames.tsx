import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { MiniBoard } from '../board/Board'
import { MoveTree } from '../components/analysis'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, Loading, Page, groupBy } from '../components/ui'
import { get, post } from '../lib/api'
import { outcome, play, turnOf, type Color } from '../lib/chess'
import { refreshLearn } from '../lib/learn'
import { playSound, soundFor } from '../lib/sound'
import { fail } from '../lib/store'
import { fromMoves } from '../lib/tree'
import { useReplay } from './Game'

export function Endgames() {
  const { id } = useParams(), [list, setList] = useState<any[] | null>(null)
  useEffect(() => { get('/training/endgames').then(setList).catch(fail) }, [id])
  if (!list) return <Loading />
  const e = list.find(x => x.id === id)
  if (e) return <Drill key={e.id} e={e} next={list[(list.indexOf(e) + 1) % list.length]} />
  return <Page title="Endgames" sub="Play each position out against full-strength Stockfish.">{groupBy(list, x => x.group).map(([g, xs]) => <section key={g}><h2>{g}</h2><div className="endgames">{xs!.map(x => <Link key={x.id} to={`/train/endgames/${x.id}`} className="card link"><MiniBoard fen={x.fen} orientation={x.color} /><b>{x.title}</b><small>{x.goal === 'win' ? 'Win it' : 'Hold the draw'}{x.solved ? ', completed' : x.tried ? ', not yet completed' : ''}</small></Link>)}</div></section>)}</Page>
}
/** Play a position out against full-strength Stockfish until its goal is reached or missed. */
export function useSpar(e: { id: string; fen: string; color: Color; goal: 'win' | 'draw'; group: string }, onEnd?: (ok: boolean) => void) {
  const me = e.color, [moves, setMoves] = useState<string[]>([]), { fens } = useReplay(e.fen, moves), fen = fens.at(-1)!, [end, setEnd] = useState<{ ok: boolean; text: string } | null>(null), [busy, setBusy] = useState(false), token = useRef(0), t0 = useRef(performance.now()), undone = useRef(false)
  useEffect(() => () => { token.current++ }, [])
  const settle = (ok: boolean, text: string) => { setEnd({ ok, text }); setTimeout(() => playSound(ok ? 'correct' : 'wrong'), 200); onEnd?.(ok); post('/training/attempt/endgame', { ref: e.id, correct: ok, hint: undone.current, ms: Math.round(performance.now() - t0.current), themes: e.group }).then(r => { if (r.xp) refreshLearn() }).catch(fail) }
  const judge = (fs: string[], n: number): boolean => {
    const o = outcome(fs), win = me === 'w' ? '1-0' : '0-1'
    if (o) { settle(e.goal === 'win' ? o.result === win : o.result !== (me === 'w' ? '0-1' : '1-0'), o.result === '1/2-1/2' ? `Drawn by ${o.reason}.` : o.result === win ? 'Checkmate.' : 'You were checkmated.'); return true }
    if (e.goal === 'draw' && n >= 60) { settle(true, 'You held for 30 moves. That is a draw in practice.'); return true }
    return false
  }
  const onMove = async (u: string) => {
    const m = play(fen, u); if (!m || end || busy) return
    const mv = [...moves, u], fs = [...fens, m.fen], t = ++token.current
    setMoves(mv); playSound(soundFor(m.san))
    if (judge(fs, mv.length)) return
    setBusy(true)
    try { const r = await post('/training/engine-move', { fen: m.fen }); if (t !== token.current || !r.uci) return; const x = play(m.fen, r.uci)!; setMoves([...mv, r.uci]); playSound(soundFor(x.san, false)); judge([...fs, x.fen], mv.length + 1) } catch (er) { if (t === token.current) fail(er) } finally { if (t === token.current) setBusy(false) }
  }
  const reset = (n = 0) => { token.current++; setBusy(false); setEnd(null); setMoves(moves.slice(0, n)); if (n) undone.current = true; else { undone.current = false; t0.current = performance.now() } }
  const undo = () => reset(moves.length - (turnOf(fen) === me ? 2 : 1))
  return { moves, fen, end, busy, onMove, reset, undo, me }
}
function Drill({ e, next }: { e: any; next: any }) {
  const nav = useNavigate(), { moves, fen, end, busy, onMove, reset, undo, me } = useSpar(e), ann = useAnnotations(fen)
  return <Stage start={e.fen} board={{ fen, orientation: me, movable: end || busy ? null : me, onMove: u => void onMove(u), lastMove: moves.at(-1), shapes: ann.shapes, onShapes: ann.setShapes }}
    side={<><div className="game-title"><div><b>{e.title}</b><span className="muted">{e.group}</span></div></div>
      <div className={`verdict ${end ? (end.ok ? 'right' : 'wrong') : ''}`} aria-live="polite"><h2>{end ? (end.ok ? 'Goal reached' : 'Goal missed') : `${me === 'w' ? 'White' : 'Black'}: ${e.goal === 'win' ? 'win this position' : 'hold the draw'}`}</h2><p>{end ? end.text : e.tip}</p></div>
      <MoveTree tree={fromMoves(moves, e.fen)} path={moves} onGo={() => {}} fen={e.fen} empty={turnOf(fen) === me ? 'Your move.' : ''} />
      <div className="btn-row"><Button disabled={moves.length < 2 || busy} onClick={undo}>Undo</Button><Button disabled={!moves.length} onClick={() => reset()}>Start over</Button><Link className="btn plain" to={`/analysis?fen=${encodeURIComponent(fen)}`}>Analyse</Link></div>
      {end && <Button kind="primary" size="lg" onClick={() => nav(`/train/endgames/${next.id}`)}>Next: {next.title}</Button>}<Link to="/train/endgames">All endgames</Link>
      <p className="muted small">{e.verified === 'tablebase' ? 'The goal was checked against an endgame tablebase.' : 'The goal was checked with Stockfish.'} Undoing means the attempt does not count as completed.</p></>} />
}
