import { Eye, EyeOff, Flag, Undo2 } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { EnginePanel, Explain, MoveTree, NavButtons, useKeys } from '../components/analysis'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, IconBtn, Loading } from '../components/ui'
import { get, post, put } from '../lib/api'
import { outcome, play, turnOf, type Color, type Variant } from '../lib/chess'
import { useEngine } from '../lib/engine'
import { useMoveBadge } from '../lib/classify'
import { dropCurrent, saveClock, savedClock, setCurrent } from '../lib/resume'
import { playSound, soundFor } from '../lib/sound'
import { fail, useStore } from '../lib/store'
import { fromMoves } from '../lib/tree'

export const REASON: Record<string, string> = { checkmate: 'by checkmate', resignation: 'by resignation', 'time forfeit': 'on time', abandonment: 'by abandonment' }
export function resultText(result: string, reason?: string | null) {
  const how = reason ? REASON[reason] ?? `by ${reason}` : ''
  return result === '1/2-1/2' ? `Draw ${how}` : result === '*' ? 'No result' : `${result === '1-0' ? 'White' : 'Black'} wins ${how}`
}
/** Ticks only while running, and reports the flag once. */
export function useClock(base: { w: number | null; b: number | null }, running: Color | null, since: number, onFlag?: (c: Color) => void) {
  const [, tick] = useState(0), fired = useRef(0), warned = useRef(0)
  useEffect(() => { if (!running || base[running] === null) return; const h = setInterval(() => tick(n => n + 1), 100); return () => clearInterval(h) }, [running, since])
  const left = (c: Color) => base[c] === null ? null : Math.max(0, base[c]! - (running === c ? (performance.now() - since) / 1000 : 0))
  useEffect(() => {
    if (!running) return
    const t = left(running)
    if (t !== null && t <= 0 && fired.current !== since) { fired.current = since; onFlag?.(running) }
    if (t !== null && t < 10 && t > 0 && (base[running] ?? 0) >= 10 && warned.current !== since) { warned.current = since; playSound('low') }
  })
  return { w: left('w'), b: left('b') }
}
export function useReplay(start: string, moves: string[]) {
  return useMemo(() => { const fens = [start], sans: string[] = []; for (const u of moves) { const m = play(fens.at(-1)!, u); if (!m) break; fens.push(m.fen); sans.push(m.san) } return { fens, sans } }, [start, moves.join()])
}
export function ReviewStart({ id }: { id: string }) {
  const nav = useNavigate()
  const go = async (level: string) => { try { await post(`/games/${id}/review`, { level }); nav(`/review/${id}`) } catch (e) { fail(e) } }
  return <div className="btn-row"><Button kind="primary" onClick={() => void go('standard')}>Review game</Button><Button onClick={() => void go('quick')}>Quick review</Button><Button onClick={() => void go('deep')}>Deep review</Button></div>
}

export function Game() {
  const { id } = useParams(), nav = useNavigate(), user = useStore(s => s.user)!, prefs = useStore(s => s.prefs)
  const [g, setG] = useState<any>(null), [moves, setMoves] = useState<string[]>([]), [clocks, setClocks] = useState<(number | null)[]>([]), [view, setView] = useState<number | null>(null)
  const [flipped, setFlipped] = useState(false), [thinking, setThinking] = useState(false), [stuck, setStuck] = useState(false), [since, setSince] = useState(0), [blind, setBlind] = useState(false), [sure, setSure] = useState(false)
  const [coach, setCoach] = useState<any>(null), [engineOn, setEngineOn] = useState(true)
  const token = useRef(0), live = useRef<{ moves: string[]; clocks: (number | null)[] }>({ moves: [], clocks: [] })
  const start = g?.initial_fen ?? '', variant: Variant = g?.variant ?? 'standard'
  const { fens, sans } = useReplay(start || 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', moves)
  const over = g?.status === 'finished', ply = view ?? moves.length, fen = fens[Math.min(ply, fens.length - 1)], head = fens.at(-1)!
  const me: Color | 'both' = g?.my_color === 'n' ? 'both' : g?.my_color, bot = g?.kind === 'engine', assist = over ? 1 : g?.assistance ?? 1
  const canUndo = g && !over && !g.rated && (assist >= 2 || g.extra.practice || !bot)
  const ann = useAnnotations(moves.slice(0, ply).join())
  const { ev, deeper } = useEngine(fen, variant, !!g && assist >= 2 && engineOn, assist === 3 ? prefs.engineLines : 1)

  // Without agreed help the symbols wait until the game is over: they are engine advice.
  const badge = useMoveBadge(!!g && (over || assist >= 2) && !blind, ply ? fens[ply - 1] : undefined, ply ? moves[ply - 1] : undefined, variant)

  const firstW = start ? turnOf(start) === 'w' : true
  const base = { w: null, b: null } as { w: number | null; b: number | null }
  if (g?.tc_initial) { base.w = base.b = g.tc_initial; clocks.forEach((t, i) => { if (t !== null) base[(i % 2 === 0) === firstW ? 'w' : 'b'] = t }) }
  const running = g && !over && g.tc_initial && moves.length >= 2 ? turnOf(head) : null
  const left = useClock(base, running, since, c => void end(c === 'w' ? '0-1' : '1-0', 'time forfeit'))
  // Leaving the page pauses the clock: remember it, whether the page is closed, put aside by the phone, or left for another tab of the app.
  const now_ = useRef<{ id: string; plies: number; left: number } | null>(null)
  now_.current = g && running && left[running] !== null && (me === 'both' || running === me) ? { id: g.id, plies: moves.length, left: left[running]! } : null
  useEffect(() => {
    const keep = () => { const s = now_.current; if (s) saveClock(s.id, s.plies, s.left) }
    addEventListener('pagehide', keep); document.addEventListener('visibilitychange', keep)
    return () => { keep(); removeEventListener('pagehide', keep); document.removeEventListener('visibilitychange', keep) }
  }, [id])
  useEffect(() => { if (g && g.id === id) { if (g.status === 'active') setCurrent({ user: user.id, id: g.id }); else dropCurrent(g.id) } }, [g, id])

  const commit = (m: string[], c: (number | null)[]) => { live.current = { moves: m, clocks: c }; setMoves(m); setClocks(c); setSince(performance.now()); setView(null) }
  const finishWith = (x: any) => { if (x?.status === 'finished') { token.current++; setThinking(false); setG(x); playSound('end') } }
  const body = () => ({ moves: live.current.moves, clocks: g?.tc_initial ? live.current.clocks : null })
  useEffect(() => {
    get(`/games/${id}`).then(x => {
      if (x.kind === 'lan' || x.kind === 'import') return nav(`/review/${id}`, { replace: true })
      setG(x); commit(x.moves, x.clocks ?? [])
      const kept = x.status === 'active' && x.tc_initial ? savedClock(x.id, x.moves.length) : null
      if (kept !== null) setSince(performance.now() - Math.max(0, ((x.clocks ?? []).at(-2) ?? x.tc_initial) - kept) * 1000)
      if (x.status === 'active' && x.kind === 'engine') { const r = play0(x); if (turnOf(r) !== x.my_color) void reply(x) }
    }).catch(e => { if (e.status === 404) dropCurrent(id!); fail(e); nav('/play') })
    return () => { token.current++ }
  }, [id])
  const play0 = (x: any) => x.moves.reduce((f: string, u: string) => play(f, u)?.fen ?? f, x.initial_fen)

  const spend = (color: Color): number | null => g?.tc_initial || live.current.clocks.length ? (base[color] ?? 0) - (live.current.moves.length >= 2 ? (performance.now() - since) / 1000 : 0) + (live.current.moves.length >= 2 ? g.tc_increment ?? 0 : 0) : null
  const reply = async (game: any) => {
    const t = ++token.current, asked = performance.now(), n = live.current.moves.length
    setThinking(true); setStuck(false)
    try {
      const r = await post(`/games/${id}/engine-move`, { moves: live.current.moves, clocks: game.tc_initial ? live.current.clocks : null })
      if (t !== token.current) return
      if (r.game) return finishWith(r.game)
      const wait = Math.max(0, Math.max(350, (r.think ?? 0) * 1000) - (performance.now() - asked))
      if (wait) await new Promise(f => setTimeout(f, wait))
      if (t !== token.current || live.current.moves.length !== n) return
      const f = live.current.moves.reduce((x, u) => play(x, u)!.fen, game.initial_fen as string), m = play(f, r.uci)!
      const cl = [...live.current.clocks]
      if (game.tc_initial) { const prev = cl.length >= 2 ? cl.at(-2)! : game.tc_initial; cl.push(Math.max(0.1, +(prev - (n >= 2 ? (performance.now() - asked) / 1000 : 0) + (n >= 2 ? game.tc_increment ?? 0 : 0)).toFixed(2))) }
      commit([...live.current.moves, r.uci], cl)
      playSound(soundFor(m.san, false))
      setThinking(false)
      finishWith(await put(`/games/${id}/state`, { moves: live.current.moves, clocks: game.tc_initial ? live.current.clocks : null }))
    } catch (e) { if (t === token.current) { setThinking(false); setStuck(true); fail(e) } }
  }
  const onMove = async (uci: string) => {
    const m = play(head, uci)
    if (!m || over) return
    const left_ = spend(turnOf(head)), cl = g.tc_initial ? [...clocks, Math.max(0.1, +left_!.toFixed(2))] : clocks, mv = [...moves, uci], before = head
    commit(mv, cl)
    playSound(soundFor(m.san))
    if (assist === 3) { setCoach(null); post('/analysis/explain', { fen: before, uci, variant, depth: 12 }).then(r => { if (live.current.moves.length <= mv.length + 1) setCoach(r) }).catch(() => {}) }
    const done = outcome([...fens, m.fen])
    if (bot && !done) return void reply(g)
    try { finishWith(await put(`/games/${id}/state`, body())) } catch (e) { fail(e) }
  }
  const undo = async () => {
    token.current++; setThinking(false); setCoach(null)
    let n = moves.length - 1
    if (bot && turnOf(fens[Math.max(0, n)]) !== me) n--
    if (n < 0) return
    commit(moves.slice(0, n), clocks.slice(0, n))
    try { await put(`/games/${id}/state`, { ...body(), undone: true }) } catch (e) { fail(e) }
    if (bot && n === 0 && turnOf(start) !== me) void reply(g)
  }
  const end = async (result: string, termination: string) => { token.current++; setThinking(false); try { const r = await post(`/games/${id}/finish`, { ...body(), result, termination }); if (r.deleted) { dropCurrent(g.id); nav('/play') } else finishWith(r) } catch (e) { fail(e) } }
  const again = async () => { try { const n = await post('/games', { kind: g.kind, variant: g.variant, color: me === 'w' ? 'black' : 'white', elo: g.engine_elo ?? 1500, initial: g.tc_initial, increment: g.tc_increment ?? 0, assistance: g.assistance, white: g.white, black: g.black, practice: g.extra.practice, speed: g.extra.speed, depth: g.extra.depth, fen: g.variant === 'standard' && !start.startsWith('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w') ? start : null }); setG(null); setCoach(null); nav(`/game/${n.id}`) } catch (e) { fail(e) } }
  const go = (n: number) => { const v = Math.max(0, Math.min(moves.length, n)); setView(v === moves.length ? null : v) }
  useKeys({ ArrowLeft: () => go(ply - 1), ArrowRight: () => go(ply + 1), ArrowUp: () => go(0), Home: () => go(0), ArrowDown: () => go(moves.length), End: () => go(moves.length), f: () => setFlipped(!flipped), 'mod+z': () => { if (canUndo) void undo() }, Escape: () => ann.setShapes([]) })
  const tree = useMemo(() => fromMoves(moves, start || fens[0]), [moves.join(), start])
  if (!g) return <Loading what="Opening the game" />
  const orient: Color = ((me === 'b') !== flipped) ? 'b' : 'w', rc = g.extra.rating?.[g.my_color]
  const info = (c: Color) => ({ name: g[c === 'w' ? 'white' : 'black'], rating: c === 'w' ? g.white_elo : g.black_elo, clock: left[c], active: running === c, note: bot && c !== me && thinking ? <span className="muted">thinking…</span> : undefined })
  return (
    <Stage start={start} white={info('w')} black={info('b')} score={ev?.lines[0]} showEval={assist >= 2} onFlip={() => setFlipped(!flipped)}
      board={{ fen, variant, orientation: orient, blind, movable: over || view !== null ? null : me, onMove: u => void onMove(u), lastMove: ply ? moves[ply - 1] : null, badge, premovable: bot && !over && view === null, shapes: ann.shapes, onShapes: ann.setShapes }}
      tools={<IconBtn label={blind ? 'Show pieces' : 'Blindfold: hide pieces'} on={blind} onClick={() => setBlind(!blind)}>{blind ? <EyeOff size={17} /> : <Eye size={17} />}</IconBtn>}
      banner={over ? <div className="result"><h2>{resultText(g.result, g.termination)}</h2>{rc && <p>Rating {rc.after} <b className={rc.after >= rc.before ? 'up' : 'down'}>{rc.after >= rc.before ? '+' : ''}{rc.after - rc.before}</b></p>}
        {moves.length >= 2 && <ReviewStart id={g.id} />}<div className="btn-row"><Button onClick={() => void again()}>Play again</Button><Link className="btn plain" to={`/analysis?game=${g.id}`}>Open on analysis board</Link></div></div> : null}
      side={<>
        {assist === 3 && <EnginePanel ev={ev} on={engineOn} setOn={setEngineOn} deeper={deeper} fen={fen} variant={variant} onPlay={() => {}} />}
        {assist === 3 && coach && <Explain e={coach.explain} cls={coach.cls} />}
        <MoveTree tree={tree} path={moves.slice(0, ply)} onGo={p => go(p.length)} fen={start} empty={bot && me === 'b' ? 'Stockfish plays first.' : 'Your move. Drag a piece, or click it and then its destination.'} />
        <NavButtons onFirst={() => go(0)} onPrev={() => go(ply - 1)} onNext={() => go(ply + 1)} onLast={() => go(moves.length)} />
        {stuck && <Button kind="primary" onClick={() => void reply(g)}>Ask Stockfish again</Button>}
        {!over && <div className="btn-row">
          {canUndo && <Button disabled={!moves.length} onClick={() => void undo()}><Undo2 size={16} /> Undo</Button>}
          {me === 'both' && <Button onClick={() => void end('1/2-1/2', 'agreement')}>Agree a draw</Button>}
          {sure ? <><Button kind="danger" onClick={() => { setSure(false); void end((me === 'both' ? turnOf(head) : me) === 'w' ? '0-1' : '1-0', moves.length < 2 ? 'aborted' : 'resignation') }}>{moves.length < 2 ? 'Yes, cancel game' : `Yes, ${me === 'both' ? (turnOf(head) === 'w' ? 'White resigns' : 'Black resigns') : 'resign'}`}</Button><Button onClick={() => setSure(false)}>Keep playing</Button></>
            : <Button onClick={() => setSure(true)}><Flag size={16} /> {moves.length < 2 ? 'Cancel game' : 'Resign'}</Button>}
          {!g.rated && <Button onClick={() => void again()}>Restart</Button>}
          <Link className="btn plain" to="/play">New game</Link>
        </div>}
        {!over && <p className="muted small">{g.rated ? 'Rated game' : 'Not rated'}{sans.length ? `, move ${Math.ceil(sans.length / 2)}` : ''}{g.assistance > 1 ? g.assistance === 3 ? '. Full analysis on' : '. Evaluation bar on' : ''}{user.guest ? '. Create an account to keep your games on every device.' : ''}</p>}
      </>} />
  )
}
