import { Eye, Lightbulb } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { Explain, Lines } from '../components/analysis'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, Empty, Loading, Segmented, clockText, when } from '../components/ui'
import { del, get, post } from '../lib/api'
import { play, status, turnOf, type Color, type Variant } from '../lib/chess'
import { playSound, soundFor } from '../lib/sound'
import { fail } from '../lib/store'
import { useClock } from './Game'

type Pz = { id: string; fen: string; moves: string[]; rating: number; themes: string[] }
type Phase = 'intro' | 'ask' | 'wait' | 'solved' | 'failed' | 'showing' | 'shown'
/**
 * Plays a puzzle: the opponent moves first, then every solver move must match (any mate also counts). A wrong move is taken back and the
 * solver can go on trying; with `once` it ends the puzzle. The first wrong move, or asking for the solution, counts as a miss.
 */
export function useSolver(p: Pz | null, onDone: (ok: boolean) => void, once = false) {
  const [fens, setFens] = useState<string[]>([]), [n, setN] = useState(0), [phase, setPhase] = useState<Phase>('intro'), [wrong, setWrong] = useState<string | null>(null), [flash, setFlash] = useState<string | null>(null), [tries, setTries] = useState(0), failed = useRef(false), timers = useRef<number[]>([])
  const later = (f: () => void, ms: number) => { timers.current.push(window.setTimeout(f, ms)) }
  const stop = () => { timers.current.forEach(clearTimeout); timers.current = [] }
  useEffect(() => {
    stop(); failed.current = false
    if (!p) return
    setWrong(null); setFlash(null); setTries(0); setPhase('intro'); setN(0); setFens([p.fen])
    later(() => { const m = play(p.fen, p.moves[0])!; setFens([p.fen, m.fen]); setN(1); setPhase('ask'); playSound(soundFor(m.san, false)) }, 450)
    return stop
  }, [p?.id])
  const fail_ = () => { if (!failed.current) { failed.current = true; onDone(false) } }
  const onMove = (u: string) => {
    if (!p || phase !== 'ask') return
    const m = play(fens[n], u)!, ok = u === p.moves[n] || status(m.fen).mate
    stop(); setFlash(null)
    if (!ok) { setWrong(u); setFlash(u); setTries(t => t + 1); later(() => setFlash(null), 900); playSound('wrong'); fail_(); if (once) setPhase('failed'); return }
    const f = [...fens.slice(0, n + 1), m.fen]
    setFens(f); setN(n + 1); setWrong(null); playSound(soundFor(m.san))
    if (n + 1 >= p.moves.length || status(m.fen).mate) { setPhase('solved'); if (!failed.current) onDone(true); later(() => playSound('correct'), 120); return }
    setPhase('wait')
    later(() => { const r = play(m.fen, p.moves[n + 1])!; setFens([...f, r.fen]); setN(n + 2); setPhase('ask'); playSound(soundFor(r.san, false)) }, 380)
  }
  /** Plays the whole line from the start of the puzzle, one move at a time. */
  const solution = () => {
    if (!p) return
    stop(); fail_(); setWrong(null); setFlash(null); setPhase('showing')
    const f = [p.fen, play(p.fen, p.moves[0])!.fen]
    setFens([...f]); setN(1)
    p.moves.slice(1).forEach((u, i, all) => later(() => { const m = play(f.at(-1)!, u)!; f.push(m.fen); setFens([...f]); setN(i + 2); playSound(soundFor(m.san, i % 2 === 0)); if (i === all.length - 1) setPhase('shown') }, 700 + i * 850))
  }
  const go = (d: number) => setN(x => Math.max(0, Math.min(fens.length - 1, x + d)))
  return { fen: fens[Math.min(n, fens.length - 1)] ?? p?.fen ?? '', n, phase, wrong, flash, tries, onMove, solution, go, over: phase === 'solved' || phase === 'shown', last: n && p ? p.moves[n - 1] : null, side: p ? (turnOf(p.fen) === 'w' ? 'b' : 'w') as Color : 'w' }
}
type Solver = ReturnType<typeof useSolver>
const Verdict = ({ s, children }: { s: Solver; children?: React.ReactNode }) => <div key={s.tries} className={`verdict ${s.phase === 'solved' ? 'right' : s.wrong ? 'wrong' : ''}`} aria-live="polite">
  <h2>{s.phase === 'solved' ? 'Solved' : s.phase === 'showing' || s.phase === 'shown' ? 'Here is the solution' : s.wrong ? 'Not that move' : `${s.side === 'w' ? 'White' : 'Black'} to move`}</h2>{!s.over && s.phase !== 'showing' && <p>{s.wrong ? 'Keep looking, it is still your move.' : 'Find the best move.'}</p>}{children}</div>
const Help = ({ hinted, onHint, onShow, busy }: { hinted: boolean; onHint: () => void; onShow: () => void; busy?: boolean }) =>
  <div className="btn-row"><Button disabled={hinted || busy} onClick={onHint}><Lightbulb size={17} strokeWidth={2.4} />Hint</Button><Button disabled={busy} onClick={onShow}><Eye size={17} strokeWidth={2.4} />View solution</Button></div>
function Why({ id }: { id: string }) {
  const [e, setE] = useState<any>(null)
  useEffect(() => { setE(null); get(`/training/puzzles/${id}/explain`).then(setE).catch(() => {}) }, [id])
  return e ? <div className="why"><h3>Why it works</h3><p className="line">{e.line}</p><ul>{e.steps.map((s: any, i: number) => <li key={i}>{s.text}</li>)}</ul><p>{e.result}</p></div> : null
}
export function Puzzles() {
  const [q, setQ] = useSearchParams(), theme = q.get('theme') ?? 'mix', daily = q.get('daily')
  const [p, setP] = useState<Pz | null>(null), [level, setLevel] = useState<'easier' | 'normal' | 'harder'>('normal'), [rating, setRating] = useState<any>(null), [themes, setThemes] = useState<any[]>([]), [hint, setHint] = useState(0), [run, setRun] = useState(0), [err, setErr] = useState(''), t0 = useRef(0), hinted = useRef(false)
  const next = useCallback(() => { setP(null); setErr(''); setHint(0); hinted.current = false; get(daily ? '/training/puzzles/daily' : `/training/puzzles/next?theme=${theme}&level=${level}`).then(x => { setP(x); t0.current = performance.now() }).catch(e => setErr(e.message)) }, [theme, level, daily])
  useEffect(next, [next])
  useEffect(() => { get('/training/themes').then(setThemes).catch(() => {}); get('/stats/overview?days=1').then(o => setRating((r: any) => r ?? { after: o.ratings.puzzle?.rating ?? 1200 })).catch(() => {}) }, [])
  const s = useSolver(p, ok => { const good = ok && !hinted.current; setRun(r => (good ? r + 1 : 0)); post(`/training/puzzles/${p!.id}/answer`, { correct: ok, hint: hinted.current, ms: Math.round(performance.now() - t0.current), mode: daily ? 'daily' : theme }).then(r => { if (r.rating) setRating(r.rating) }).catch(fail) })
  const ann = useAnnotations(`${p?.id}${s.n}`)
  if (err) return <Empty title={err} />
  const target = p?.moves[s.n]
  return <Stage board={{ fen: s.fen || 'k7/8/8/8/8/8/8/K7 w - - 0 1', orientation: s.side, movable: s.phase === 'ask' ? s.side : null, onMove: s.onMove, lastMove: s.last, shapes: ann.shapes, onShapes: ann.setShapes, marks: { ...(hint === s.n && target && s.phase === 'ask' ? { [target.slice(0, 2)]: 'hint' } : {}), ...(s.flash ? { [s.flash.slice(2, 4)]: 'bad' } : {}) } }}
    side={<>
      <div className="game-title"><div><b>{daily ? 'Daily puzzle' : themes.find(t => t.id === theme)?.label ?? 'Puzzles'}</b><span className="muted">Your puzzle rating {rating?.after ?? '…'}{rating?.before !== undefined && <b className={rating.after >= rating.before ? 'up' : 'down'}> {rating.after >= rating.before ? '+' : ''}{rating.after - rating.before}</b>}{run > 1 ? `, ${run} in a row` : ''}</span></div></div>
      {!daily && <div className="row-fields"><label className="field"><span>Theme</span><select value={theme} onChange={e => setQ({ theme: e.target.value })}>{themes.filter(t => t.count).map(t => <option key={t.id} value={t.id}>{t.label}</option>)}</select></label><div className="field"><span>Difficulty</span><Segmented label="Difficulty" value={level} onChange={setLevel} options={[['easier', 'Easier'], ['normal', 'Matched'], ['harder', 'Harder']]} /></div></div>}
      {p ? <Verdict s={s}>{s.over && <p>Puzzle rating {p.rating}</p>}</Verdict> : <div className="verdict"><h2>Choosing a puzzle…</h2></div>}
      {!s.over && p && <Help hinted={hint === s.n} busy={s.phase !== 'ask'} onHint={() => { hinted.current = true; setHint(s.n) }} onShow={s.solution} />}
      {s.over && p && <><Why id={p.id} /><div className="btn-row"><Button onClick={() => s.go(-1)}>Back</Button><Button onClick={() => s.go(1)}>Forward</Button><Link className="btn plain" to={`/analysis?fen=${encodeURIComponent(s.fen)}`}>Analyse</Link></div>
        <Button kind="primary" size="lg" onClick={() => { if (daily) setQ({}); else next() }}>{daily ? 'More puzzles' : 'Next puzzle'}</Button></>}
    </>} />
}
export function PuzzleRun() {
  const { mode } = useParams(), limit = mode === 'rush3' ? 180 : mode === 'rush5' ? 300 : null
  const [list, setList] = useState<Pz[] | null>(null), [i, setI] = useState(0), [score, setScore] = useState(0), [miss, setMiss] = useState(0), [since, setSince] = useState(0), [end, setEnd] = useState<any>(null), t0 = useRef(0)
  const begin = () => { setList(null); setI(0); setScore(0); setMiss(0); setEnd(null); get(`/training/puzzles/run?n=60&start=${mode === 'streak' ? 700 : 600}&step=${mode === 'streak' ? 35 : 30}`).then(l => { setList(l); setSince(performance.now()); t0.current = performance.now() }).catch(fail) }
  useEffect(begin, [mode])
  const finish = (n: number) => { setEnd({ score: n }); post('/training/runs', { mode, score: n }).then(r => setEnd({ score: n, ...r })).catch(fail) }
  const left = useClock({ w: limit, b: null }, limit && list && !end ? 'w' : null, since, () => finish(score))
  const p = end ? null : list?.[i] ?? null
  const s = useSolver(p, ok => {
    if (end || !p) return
    post(`/training/puzzles/${p.id}/answer`, { correct: ok, ms: Math.round(performance.now() - t0.current), mode: mode === 'streak' ? 'streak' : 'rush' }).catch(() => {})
    t0.current = performance.now()
    const n = score + (ok ? 1 : 0), m = miss + (ok ? 0 : 1)
    setScore(n); setMiss(m)
    if ((mode === 'streak' && !ok) || m >= 3 || i + 1 >= list!.length) return void setTimeout(() => finish(n), 700)
    setTimeout(() => setI(x => x + 1), ok ? 450 : 750)
  }, true)
  if (end) return <Empty title={`${end.score} solved`}><p>{end.record ? 'A new personal best.' : end.best !== undefined ? `Your best is ${end.best}.` : ''} Anything you missed is waiting in Failed puzzles.</p><div className="btn-row"><Button kind="primary" onClick={begin}>Go again</Button><Link className="btn plain" to="/train">Back to training</Link></div></Empty>
  if (!list || !p) return <Loading what="Choosing puzzles" />
  return <Stage board={{ fen: s.fen, orientation: s.side, movable: s.phase === 'ask' ? s.side : null, onMove: s.onMove, lastMove: s.last, marks: s.wrong ? { [s.wrong.slice(2, 4)]: 'bad' } : {} }}
    side={<div className="runbox"><div className="hero">{score}</div><p>{mode === 'streak' ? 'in a row' : 'solved'}</p>{left.w !== null && <time className={`clock active${left.w < 20 ? ' low' : ''}`}>{clockText(left.w)}</time>}{mode !== 'streak' && <p className="muted">{miss} of 3 misses</p>}<h2>{s.side === 'w' ? 'White' : 'Black'} to move</h2><p className="muted">Puzzle rating {p.rating}</p></div>} />
}

/** Spaced repetition of the user's own mistakes, or of failed puzzles. */
export function Cards({ kind }: { kind: 'mistake' | 'puzzle' }) {
  const [q, setQ] = useSearchParams(), mode = q.get('mode') ?? 'due', motif = q.get('motif') ?? ''
  const [cards, setCards] = useState<any[] | null>(null), [i, setI] = useState(0)
  useEffect(() => { setCards(null); setI(0); get(`/training/cards?kind=${kind}&mode=${mode}&motif=${motif}&limit=50`).then(setCards).catch(fail) }, [kind, mode, motif])
  const c = cards?.[i], bar = <Segmented label="Which exercises" value={mode} onChange={m => setQ({ mode: m })} options={[['due', 'Due now'], ['failed', 'Failed before'], ['all', 'All']]} />
  if (!cards) return <Loading />
  if (!c) return <div className="page"><header className="page-head"><h1>{kind === 'mistake' ? 'Your own mistakes' : 'Failed puzzles'}</h1>{bar}</header><Empty title={i ? 'That is all of them' : 'Nothing here right now'}><p>{kind === 'mistake' ? 'Review more games to turn their costly moments into exercises. Solved ones return after longer gaps.' : 'Puzzles you miss return after a day.'}</p><Link className="btn primary" to={kind === 'mistake' ? '/library' : '/train/puzzles'}>{kind === 'mistake' ? 'Choose a game to review' : 'Solve puzzles'}</Link></Empty></div>
  const next = () => setI(i + 1), head = <div className="game-title"><div><b>{kind === 'mistake' ? 'Your own mistakes' : 'Failed puzzles'}</b><span className="muted">{i + 1} of {cards.length}</span></div>{bar}</div>
  return kind === 'mistake' ? <Mistake key={c.id} c={c} head={head} next={next} /> : <Retry key={c.id} c={c} head={head} next={next} />
}
function dueText(r: any) { return r.interval < 1 ? 'You will see it again in a few minutes.' : `Next time in ${Math.round(r.interval)} day${r.interval >= 1.5 ? 's' : ''}.${r.mastered ? ' Mastered.' : ''}` }
function Mistake({ c, head, next }: { c: any; head: React.ReactNode; next: () => void }) {
  const d = c.data, me = turnOf(c.fen), [fen, setFen] = useState<string>(c.fen), [last, setLast] = useState<string | null>(null), [st, setSt] = useState<'ask' | 'right' | 'wrong' | 'shown'>('ask'), [res, setRes] = useState<any>(null), [hint, setHint] = useState(false), [bad, setBad] = useState<string | null>(null), t0 = useRef(performance.now()), sent = useRef(false), [hover, setHover] = useState<string | null>(null), ann = useAnnotations(fen)
  const settle = (ok: boolean) => { if (sent.current) return; sent.current = true; post(`/training/cards/${c.id}/answer`, { correct: ok, hint, ms: Math.round(performance.now() - t0.current) }).then(setRes).catch(fail) }
  const onMove = (u: string) => { const m = play(c.fen, u)!; if (d.accept.includes(u) || status(m.fen).mate) { settle(true); setFen(m.fen); setLast(u); setSt('right'); playSound('correct') } else { settle(false); setBad(u); setSt('wrong'); playSound('wrong') } }
  const best = play(c.fen, d.accept[0])
  const show = () => { settle(false); setSt('shown'); if (best) { setFen(best.fen); setLast(d.accept[0]) } }
  return <Stage board={{ fen, variant: d.variant as Variant, orientation: me, movable: st === 'ask' || st === 'wrong' ? me : null, onMove, lastMove: last, shapes: ann.shapes, onShapes: ann.setShapes, hints: hover ? [hover] : [], marks: { ...(hint && (st === 'ask' || st === 'wrong') ? { [d.accept[0].slice(0, 2)]: 'hint' } : {}), ...(bad && st === 'wrong' ? { [bad.slice(2, 4)]: 'bad' } : {}) } }}
    side={<>{head}<p className="muted">{d.white} vs {d.black}, {when(d.played_at)}. {c.reps ? `Seen ${c.reps} time${c.reps > 1 ? 's' : ''}, ${c.streak} right in a row.` : 'First time.'}</p>
      <div className={`verdict ${st === 'right' ? 'right' : st === 'wrong' ? 'wrong' : ''}`} aria-live="polite"><h2>{st === 'ask' ? `You played ${d.played_san} here. Find something better.` : st === 'right' ? 'Correct' : st === 'wrong' ? (bad === d.played ? 'That is the move you played' : 'Not that one') : `The best move is ${best?.san}`}</h2>{res && <p>{dueText(res)}</p>}</div>
      {(st === 'ask' || st === 'wrong') && <Help hinted={hint} onHint={() => setHint(true)} onShow={show} />}
      {(st === 'right' || st === 'shown') && <Explain e={d.explain} cls={d.cls}><Lines fen={c.fen} lines={d.lines} max={8} onHover={setHover} /></Explain>}
      <div className="btn-row">{(st === 'right' || st === 'shown') && <Button kind="primary" onClick={next}>Next</Button>}<Link className="btn plain" to={`/review/${c.game_id}?ply=${d.ply}`}>See it in the game</Link><Button onClick={() => { del(`/training/cards/${c.id}`).catch(fail); next() }}>Stop showing this</Button></div></>} />
}
function Retry({ c, head, next }: { c: any; head: React.ReactNode; next: () => void }) {
  const [res, setRes] = useState<any>(null), [hint, setHint] = useState(0), hinted = useRef(false), p: Pz = { id: c.ref, fen: c.fen, ...c.data }, s = useSolver(p, ok => { post(`/training/cards/${c.id}/answer`, { correct: ok, hint: hinted.current }).then(setRes).catch(fail) }), target = p.moves[s.n]
  return <Stage board={{ fen: s.fen, orientation: s.side, movable: s.phase === 'ask' ? s.side : null, onMove: s.onMove, lastMove: s.last, marks: { ...(hint === s.n && target && s.phase === 'ask' ? { [target.slice(0, 2)]: 'hint' } : {}), ...(s.flash ? { [s.flash.slice(2, 4)]: 'bad' } : {}) } }}
    side={<>{head}<Verdict s={s}>{res && <p>{dueText(res)}</p>}</Verdict>
      {!s.over && <Help hinted={hint === s.n} busy={s.phase !== 'ask'} onHint={() => { hinted.current = true; setHint(s.n) }} onShow={s.solution} />}
      {s.over && <><Why id={c.ref} /><Button kind="primary" onClick={next}>Next</Button></>}</>} />
}
