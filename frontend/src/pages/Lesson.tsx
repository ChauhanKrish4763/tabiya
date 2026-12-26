import { ArrowLeft, ArrowRight, Check, Flame, Lightbulb, RotateCcw, X, Zap } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Board, type BoardProps } from '../board/Board'
import { ICON, Md, Stars, Video } from '../components/Learn'
import { Confetti, Pim, useCount, type Mood } from '../components/Pim'
import { useAnnotations } from '../components/Stage'
import { Button, Dialog, Empty, IconBtn, Loading } from '../components/ui'
import { get, post } from '../lib/api'
import { play, status, turnOf } from '../lib/chess'
import { TRACK, refreshLearn, useLearn, type LessonData, type Shape, type Step } from '../lib/learn'
import { playSound, soundFor } from '../lib/sound'
import { fail } from '../lib/store'
import { useSpar } from './Endgames'
import { useSolver } from './Puzzles'

type Of<T extends Step['t']> = Extract<Step, { t: T }>
type Props<T extends Step['t']> = { s: Of<T>; miss: () => void; done: () => void }
type Foot = { state?: 'right' | 'wrong' | 'also'; title?: string; text?: ReactNode; label?: string; go?: () => void; extra?: ReactNode }

const PRAISE = ['Nice!', 'Exactly!', 'Well seen!', 'That is it!', 'Lovely!', 'Spot on!']
const praise = () => PRAISE[Math.floor(Math.random() * PRAISE.length)]

/** The shape every step shares: a board or a video, Pim with something to say, and one clear button at the bottom. */
function Frame({ board, wide, mood = 'idle', act, title, children, foot }: { board?: BoardProps; wide?: ReactNode; mood?: Mood; act?: string; title?: string; children?: ReactNode; foot: Foot }) {
  const ann = useAnnotations(board?.fen ?? ''), go = useRef<() => void>(undefined), ready = useRef(false)
  // A button that has just changed its meaning ignores the second half of a double press.
  useEffect(() => { ready.current = false; const h = setTimeout(() => { ready.current = true }, 250); return () => clearTimeout(h) }, [foot.label])
  go.current = foot.go && (() => { if (ready.current) foot.go!() })
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === 'Enter' && !(e.target as HTMLElement).closest?.('button,a,input,dialog')) { e.preventDefault(); go.current?.() } }
    addEventListener('keydown', h)
    return () => removeEventListener('keydown', h)
  }, [])
  return <>
    <div className={`lesson-body${board ? '' : ' solo'}`}>
      {board && <div className="lesson-board"><Board shapes={ann.shapes} onShapes={ann.setShapes} plain {...board} /></div>}{wide}
      <div className="lesson-side"><div className="says"><Pim mood={mood} act={act} /><div className="bubble">{title && <h2>{title}</h2>}{children}</div></div></div>
    </div>
    <footer className={`lesson-foot ${foot.state ?? ''}`} aria-live="polite"><div>
      <div className="foot-text">{foot.title && <h3>{foot.state === 'right' ? <Check strokeWidth={3.4} /> : foot.state === 'wrong' ? <X strokeWidth={3.4} /> : foot.state === 'also' ? <Lightbulb strokeWidth={2.6} /> : null}{foot.title}</h3>}{foot.text}</div>
      <div className="foot-keys">{foot.extra}{foot.label && <Button kind={foot.state === 'right' ? 'go' : 'primary'} size="lg" disabled={!foot.go} onClick={() => go.current?.()}>{foot.label}</Button>}</div></div></footer>
  </>
}

const Read = ({ s, done }: Props<'read'>) => <Frame board={{ fen: s.fen, orientation: s.side, guides: s.sh }} title={s.title} foot={{ label: 'Continue', go: done }}><Md text={s.text} /></Frame>
const Watch = ({ s, done }: Props<'video'>) => <Frame wide={<Video {...s} note="" />} title="Time for a video" foot={{ label: 'Continue', go: done, text: <p>Optional. Skip it if you prefer to keep playing.</p> }}><p>{s.note}</p></Frame>

/** Steps through moves; a press on Next runs on to the next move that has something to say. */
function Walk({ s, done }: Props<'walk'>) {
  const [n, setN] = useState(0), [run, setRun] = useState(false), fens = useMemo(() => s.moves.reduce((a, m) => [...a, play(a.at(-1)!, m.u)!.fen], [s.fen]), [s])
  const m = n ? s.moves[n - 1] : null, end = n >= s.moves.length
  const step = (k: number) => { setN(k); if (k > n) playSound(soundFor(s.moves[k - 1].s, k % 2 === 1)) }
  const next = () => { if (run || end) return; step(n + 1); if (!s.moves[n].c && n + 1 < s.moves.length) setRun(true) }
  useEffect(() => { if (!run) return; const h = setTimeout(() => { step(n + 1); if (s.moves[n].c || n + 1 >= s.moves.length) setRun(false) }, 520); return () => clearTimeout(h) }, [run, n])
  const back = () => { setRun(false); let k = n - 1; while (k > 0 && !s.moves[k - 1].c) k--; setN(Math.max(0, k)) }
  useEffect(() => { const h = (e: KeyboardEvent) => { if (e.key === 'ArrowRight') next(); if (e.key === 'ArrowLeft') back() }; addEventListener('keydown', h); return () => removeEventListener('keydown', h) })
  return <Frame board={{ fen: fens[n], orientation: s.side, lastMove: m?.u, guides: run ? [] : m?.sh }} title={s.title} foot={{ label: end ? 'Continue' : 'Next move', go: end ? done : next, extra: <Button size="lg" disabled={!n} onClick={back} aria-label="Previous move"><ArrowLeft size={20} /></Button> }}>
    <p>{s.text}</p><div className="comment" key={n}>{m ? <><b>{label(s.fen, n, m.s)}</b> {m.c && <Md text={m.c} />}</> : <p className="muted">Press Next to play the first move.</p>}</div><Pips n={n} of={s.moves.length} /></Frame>
}
const label = (fen: string, ply: number, san: string) => { const w = turnOf(fen) === 'w', i = ply - 1 + (w ? 0 : 1); return `${+fen.split(' ')[5] + Math.floor(i / 2)}${i % 2 ? '...' : '.'} ${san}` }
const Pips = ({ n, of }: { n: number; of: number }) => <div className="pips" aria-hidden>{Array.from({ length: of }, (_, i) => <i key={i} className={i < n ? 'f' : ''} />)}</div>

/** An opening line: first with arrows and explanations, then again from memory. */
export function LineStep({ s, miss, done }: Props<'line'>) {
  const fens = useMemo(() => s.moves.reduce((a, m) => [...a, play(a.at(-1)!, m.u)!.fen], [s.fen]), [s])
  const [phase, setPhase] = useState<'learn' | 'recall' | 'end'>('learn'), [n, setN] = useState(0), [bad, setBad] = useState<string | null>(null), [slips, setSlips] = useState(0), t0 = useRef(performance.now())
  const mine = n < s.moves.length && turnOf(fens[n]) === s.side, m = s.moves[n], last = n ? s.moves[n - 1] : null
  useEffect(() => {
    if (phase === 'end') return
    if (n >= s.moves.length) {
      if (phase === 'learn') return
      setPhase('end'); playSound('correct')
      if (s.ref) post('/training/attempt/opening', { ref: s.ref, correct: slips === 0, ms: Math.round(performance.now() - t0.current), mode: 'course' }).then(() => refreshLearn(600)).catch(() => {})
      return
    }
    if (mine) return
    const h = setTimeout(() => { playSound(soundFor(m.s, false)); setN(n + 1) }, last?.c && phase === 'learn' ? 1500 : 480)
    return () => clearTimeout(h)
  }, [n, phase])
  const onMove = (u: string) => {
    if (u === m.u) { setBad(null); playSound(soundFor(m.s)); setN(n + 1) }
    else { setBad(u); playSound('wrong'); if (phase === 'recall') { setSlips(x => x + 1); miss() } }
  }
  const again = () => { setPhase('recall'); setN(0); setBad(null); setSlips(0); t0.current = performance.now() }
  const learnt = phase === 'learn' && n >= s.moves.length, show = phase === 'learn' || !!bad
  // The latest comment stays up while the opponent's silent reply is played.
  const said = last?.c ? last : s.moves[n - 2]?.c ? s.moves[n - 2] : null, at = said === last ? n : n - 1
  return <Frame mood={phase === 'end' ? 'cheer' : bad ? 'sad' : 'idle'} title={s.title}
    board={{ fen: fens[n], orientation: s.side, movable: mine ? s.side : null, onMove, lastMove: last?.u, guides: mine && show ? [{ f: m.u.slice(0, 2), t: m.u.slice(2, 4), b: 'green' }] : said === last && phase === 'learn' ? last?.sh : [], marks: bad ? { [bad.slice(2, 4)]: 'bad' } : {} }}
    foot={phase === 'end' ? { state: slips ? 'also' : 'right', title: slips ? `Finished with ${slips} slip${slips > 1 ? 's' : ''}` : 'Remembered perfectly!', text: slips ? <p>Once more without help makes it stick.</p> : undefined, label: 'Continue', go: done, extra: slips ? <Button size="lg" onClick={again}>Again</Button> : undefined }
      : learnt ? { title: 'Now without the arrows', text: <p>Play your moves from memory. The replies come by themselves.</p>, label: 'I am ready', go: again }
      : { title: phase === 'learn' ? (mine ? `Play ${m.s}` : 'Watch the reply') : bad ? `The move is ${m.s}` : mine ? 'What do you play here?' : 'Watch the reply', text: bad && phase === 'recall' ? <p>Play it on the board to go on.</p> : undefined, extra: phase === 'recall' && mine && !bad ? <Button size="lg" onClick={() => { setBad('none'); setSlips(x => x + 1); miss() }}>Remind me</Button> : undefined }}>
    {s.text && <p>{s.text}</p>}<div className="comment" key={at}>{said && phase !== 'recall' ? <><b>{label(s.fen, at, said.s)}</b> <Md text={said.c} /></> : phase === 'recall' ? <p className="muted">From memory: {s.side === 'w' ? 'you are White' : 'you are Black'}.</p> : <p className="muted">Follow the green arrow. You play {s.side === 'w' ? 'White' : 'Black'}.</p>}</div><Pips n={n} of={s.moves.length} /></Frame>
}

function Find({ s, miss, done }: Props<'find'>) {
  const [fens, setFens] = useState([s.fen]), [moves, setMoves] = useState<string[]>([]), [st, setSt] = useState<'ask' | 'wait' | 'judge' | 'bad' | 'right' | 'shown'>('ask'), [bad, setBad] = useState<{ u: string; fen: string; text: string; good: boolean; reply: string | null } | null>(null), [hint, setHint] = useState(0), [say] = useState(praise), live = useRef(true), timers = useRef<number[]>([])
  useEffect(() => { live.current = true; return () => { live.current = false; timers.current.forEach(clearTimeout) } }, [])
  const later = (f: () => void, ms: number) => timers.current.push(window.setTimeout(() => live.current && f(), ms))
  const n = moves.length, fen = fens.at(-1)!, want = s.line[n]
  const over = (ok: boolean) => { setSt(ok ? 'right' : 'shown'); if (ok) later(() => playSound('correct'), 130) }
  const push = (fs: string[], ms: string[], u: string, mine: boolean) => { const m = play(fs.at(-1)!, u)!; playSound(soundFor(m.san, mine)); const f = [...fs, m.fen], v = [...ms, u]; setFens(f); setMoves(v); return [f, v] as const }
  const onMove = (u: string) => {
    if (st !== 'ask') return
    const m = play(fen, u)!, other = n === 0 && u !== want && s.accept.includes(u)
    if (u === want || other || status(m.fen).mate) {
      setHint(0)
      const [f, v] = push(fens, moves, u, true)
      if (other || u !== want || n + 1 >= s.line.length) return over(true)
      setSt('wait'); later(() => { push(f, v, s.line[n + 1], false); setSt('ask') }, 450)
      return
    }
    playSound(soundFor(m.san))
    const show = (text: string, good: boolean, reply: string | null) => { if (!live.current) return; if (!good) miss(); playSound(good ? 'tap' : 'wrong'); setBad({ u, fen: m.fen, text, good, reply }); setSt('bad') }
    if (n === 0 && s.wrong[u]) return show(s.wrong[u], false, null)
    setBad({ u, fen: m.fen, text: '', good: false, reply: null }); setSt('judge')
    post('/learn/judge', { fen, uci: u }).then(r => show(r.text, r.good, r.reply)).catch(() => show('', false, null))
  }
  const reveal = () => { miss(); setBad(null); setSt('wait'); const run = (f: string[], v: string[]) => { if (v.length >= s.line.length) return over(false); const [a, b] = push(f, v, s.line[v.length], v.length % 2 === 0); later(() => run(a, b), 750) }; run(fens, moves) }
  const showing = st === 'judge' || st === 'bad', end = st === 'right' || st === 'shown'
  return <Frame mood={st === 'right' ? 'cheer' : st === 'bad' ? (bad!.good ? 'think' : 'sad') : st === 'judge' ? 'think' : 'idle'}
    board={{ fen: showing ? bad!.fen : fen, orientation: s.side, movable: st === 'ask' ? s.side : null, onMove, lastMove: showing ? bad!.u : moves.at(-1), marks: { ...(hint && st === 'ask' ? { [want.slice(0, 2)]: 'hint' } : {}), ...(st === 'bad' && !bad!.good ? { [bad!.u.slice(2, 4)]: 'bad' } : {}) }, guides: st === 'bad' && bad!.reply && !bad!.good ? [{ f: bad!.reply.slice(0, 2), t: bad!.reply.slice(2, 4), b: 'red' }] : st === 'ask' && !n ? s.sh : [] }}
    foot={end ? { state: st === 'right' ? 'right' : 'also', title: st === 'right' ? say : `The move was ${s.san[0]}`, text: <Md text={s.why} />, label: 'Continue', go: done }
      : st === 'judge' ? { title: 'Let me look at that…' }
      : st === 'bad' ? { state: bad!.good ? 'also' : 'wrong', title: bad!.good ? 'Good move, but there is something more instructive' : 'Not quite', text: bad!.good ? undefined : <Md text={bad!.text || 'There is something better here.'} />, label: 'Try again', go: () => { setBad(null); setSt('ask') }, extra: <Button size="lg" onClick={reveal}>Show me</Button> }
      : { title: st === 'wait' ? 'Watch the reply' : n ? 'And now?' : `${s.side === 'w' ? 'White' : 'Black'} to move`, text: hint > 0 && s.hint && !n ? <p>{s.hint}</p> : undefined, extra: st === 'ask' ? <Button size="lg" onClick={() => setHint(h => h + 1)} disabled={!!hint}><Lightbulb size={19} strokeWidth={2.4} />Hint</Button> : undefined }}>
    <h2>{s.prompt}</h2>{s.lesson && <p className="muted">From: {s.lesson}</p>}</Frame>
}

function Tap({ s, miss, done }: Props<'tap'>) {
  const [on, setOn] = useState<string[]>([]), [st, setSt] = useState<'ask' | 'right' | 'wrong'>('ask'), one = s.squares.length === 1, [say] = useState(praise)
  const check = (p: string[]) => { const ok = p.length === s.squares.length && p.every(x => s.squares.includes(x)); setSt(ok ? 'right' : 'wrong'); playSound(ok ? 'correct' : 'wrong'); if (!ok) miss() }
  const onSquare = (q: string) => { if (st !== 'ask') return; if (one) { setOn([q]); return check([q]) } playSound('tap'); setOn(on.includes(q) ? on.filter(x => x !== q) : [...on, q]) }
  const marks = Object.fromEntries(st === 'ask' ? on.map(q => [q, 'pick']) : [...on.map(q => [q, 'bad']), ...s.squares.map(q => [q, 'good'])])
  return <Frame mood={st === 'right' ? 'cheer' : st === 'wrong' ? 'sad' : 'idle'} board={{ fen: s.fen, orientation: s.side, onSquare, marks }}
    foot={st === 'ask' ? { title: one ? 'Tap a square' : on.length ? `${on.length} selected` : 'Tap the squares', label: one ? undefined : 'Check', go: on.length ? () => check(on) : undefined } : { state: st, title: st === 'right' ? say : one ? 'It is the green one' : 'The green ones are right', text: <Md text={s.why} />, label: 'Continue', go: done }}>
    <h2>{s.prompt}</h2>{s.lesson && <p className="muted">From: {s.lesson}</p>}</Frame>
}

function Quiz({ s, miss, done }: Props<'quiz'>) {
  const [pick, setPick] = useState<number | null>(null), [say] = useState(praise), right = pick === s.answer
  const choose = (i: number) => { if (pick !== null) return; setPick(i); const ok = i === s.answer; playSound(ok ? 'correct' : 'wrong'); if (!ok) miss() }
  useEffect(() => { const h = (e: KeyboardEvent) => { const i = +e.key - 1; if (i >= 0 && i < s.options.length) choose(i) }; addEventListener('keydown', h); return () => removeEventListener('keydown', h) })
  return <Frame mood={pick === null ? 'think' : right ? 'cheer' : 'sad'} board={{ fen: s.fen, orientation: s.side, guides: s.sh }}
    foot={pick === null ? { title: 'Choose an answer' } : { state: right ? 'right' : 'wrong', title: right ? say : 'Not quite', text: <Md text={s.why} />, label: 'Continue', go: done }}>
    <h2>{s.prompt}</h2>{s.lesson && <p className="muted">From: {s.lesson}</p>}<div className="answers">{s.options.map((o, i) => <button type="button" key={o} disabled={pick !== null} className={pick === null ? '' : i === s.answer ? 'right' : i === pick ? 'wrong' : 'dim'} onClick={() => choose(i)}><i>{i + 1}</i>{o}</button>)}</div></Frame>
}

const NAMES: Record<string, string> = { mateIn1: 'Mate in one', mateIn2: 'Mate in two', mateIn3: 'Mate in three', hangingPiece: 'Something is loose', defensiveMove: 'Defend', fork: 'Find the fork', pin: 'Use a pin', skewer: 'Skewer', backRankMate: 'Back rank', discoveredAttack: 'Discovered attack', doubleCheck: 'Double check', capturingDefender: 'Remove the defender', deflection: 'Deflection', attraction: 'Lure a piece', smotheredMate: 'Smothered mate', intermezzo: 'In-between move', pawnEndgame: 'Pawn endgame', rookEndgame: 'Rook endgame', bishopEndgame: 'Bishop endgame', kingsideAttack: 'Attack the king', exposedKing: 'The king is exposed', quietMove: 'A quiet move', sacrifice: 'Sacrifice', clearance: 'Clear the way', zugzwang: 'Zugzwang', mix: 'Find the best move' }
function Puzzle({ s, miss, done }: Props<'puzzle'>) {
  const [hint, setHint] = useState(0), [why, setWhy] = useState<any>(null), [note, setNote] = useState(''), [say] = useState(praise), t0 = useRef(performance.now()), hinted = useRef(false)
  const v = useSolver(s, ok => { if (!ok) miss(); if (!s.card) post(`/training/puzzles/${s.id}/answer`, { correct: ok, hint: hinted.current, ms: Math.round(performance.now() - t0.current), mode: 'lesson' }).catch(() => {}) })
  const over = v.over
  useEffect(() => { if (over) get(`/training/puzzles/${s.id}/explain`).then(setWhy).catch(() => {}) }, [over])
  useEffect(() => { setNote(''); if (v.wrong) post('/learn/judge', { fen: v.fen, uci: v.wrong }).then(r => setNote(r.good ? 'Playable, but there is something much stronger.' : r.text)).catch(() => {}) }, [v.wrong, v.tries])
  const key = <Button size="lg" disabled={hint === v.n} onClick={() => { setHint(v.n); hinted.current = true }}><Lightbulb size={19} strokeWidth={2.4} />Hint</Button>
  const target = s.moves[v.n], me = v.side === 'w' ? 'White' : 'Black'
  return <Frame mood={v.phase === 'solved' ? 'cheer' : v.wrong ? 'sad' : 'idle'}
    board={{ fen: v.fen, orientation: v.side, movable: v.phase === 'ask' ? v.side : null, onMove: v.onMove, lastMove: v.last, marks: { ...(hint === v.n && v.phase === 'ask' && target ? { [target.slice(0, 2)]: 'hint' } : {}), ...(v.flash ? { [v.flash.slice(2, 4)]: 'bad' } : {}) } }}
    foot={over ? { state: v.phase === 'solved' ? 'right' : 'also', title: v.phase === 'solved' ? say : 'Here is the solution', text: why && <><p>{why.steps.slice(0, 2).map((x: any) => x.text).join(' ')}</p><p>{why.result}</p></>, label: 'Continue', go: done }
      : v.wrong ? { state: 'wrong', title: 'Not that move', text: <p>{note || 'Look again, it is still your move.'}</p>, extra: <>{key}<Button size="lg" onClick={v.solution}>View solution</Button></> }
      : v.phase === 'showing' ? { title: 'Watch the solution' } : { title: `${me} to move`, extra: v.phase === 'ask' ? key : undefined }}>
    <h2>{NAMES[s.theme ?? ''] ?? 'Find the best move'}</h2><p>{s.text || 'From a real game. Every move of the answer is forced.'}</p><p className="muted small">Puzzle rating {s.rating}</p></Frame>
}

function Spar({ s, miss, done }: Props<'spar'>) {
  const v = useSpar(s, ok => { if (!ok) miss() }), me = s.color === 'w' ? 'White' : 'Black'
  return <Frame mood={v.end ? (v.end.ok ? 'cheer' : 'sad') : v.busy ? 'think' : 'idle'} board={{ fen: v.fen, orientation: s.color, movable: v.end || v.busy ? null : s.color, onMove: u => void v.onMove(u), lastMove: v.moves.at(-1) }}
    foot={v.end ? { state: v.end.ok ? 'right' : 'wrong', title: v.end.ok ? 'You did it against Stockfish!' : 'So close', text: <p>{v.end.text}</p>, label: v.end.ok ? 'Continue' : 'Try again', go: v.end.ok ? done : () => v.reset(), extra: v.end.ok ? undefined : <Button size="lg" onClick={done}>Move on</Button> }
      : { title: v.busy ? 'Stockfish is thinking' : 'Your move', extra: <><Button size="lg" disabled={v.moves.length < 2 || v.busy} onClick={v.undo} aria-label="Take back"><RotateCcw size={19} strokeWidth={2.4} /></Button><Button size="lg" kind="ghost" onClick={() => { miss(); done() }}>Skip</Button></> }}>
    <h2>{s.goal === 'win' ? 'Win this against Stockfish' : 'Hold the draw against Stockfish'}</h2><p>{s.tip}</p><p className="muted small">{s.title}. You are {me}.</p></Frame>
}

const VIEW: { [K in Step['t']]: React.ComponentType<Props<K>> } = { read: Read, walk: Walk, line: LineStep, find: Find, tap: Tap, quiz: Quiz, video: Watch, puzzle: Puzzle, spar: Spar }

/** Runs a list of steps. Missed questions come round once more at the end. */
export function Player({ lesson, onFinish, quit, exam }: { lesson: LessonData; onFinish: (r: { mistakes: number; missed: number[]; ms: number }) => void; quit: string; exam?: number }) {
  const [queue, setQueue] = useState<{ s: Step; again?: boolean }[]>(() => lesson.steps.map(s => ({ s }))), [i, setI] = useState(0), [combo, setCombo] = useState(0), [mist, setMist] = useState(0), [ask, setAsk] = useState(false)
  const flag = useRef(false), missed = useRef(new Set<number>()), t0 = useRef(performance.now()), nav = useNavigate(), cur = queue[i], over = useRef(false)
  const miss = () => { if (flag.current) return; flag.current = true; setCombo(0); if (!cur.again) { setMist(m => m + 1); if (cur.s.src !== undefined) missed.current.add(cur.s.src) } }
  const done = () => {
    if (over.current) return
    const { s, again } = cur, bad = flag.current, asks = ['find', 'tap', 'quiz', 'puzzle'].includes(s.t)
    if (s.card && !again) post(`/training/cards/${s.card}/answer`, { correct: !bad }).then(() => refreshLearn()).catch(() => {})
    const q = bad && asks && exam === undefined && !again ? [...queue, { s: s.t === 'puzzle' ? { ...s, card: s.card ?? -1 } : s, again: true }] : queue
    if (asks && !bad) setCombo(c => c + 1)
    flag.current = false
    if (i + 1 >= q.length) { over.current = true; return onFinish({ mistakes: mist, missed: [...missed.current], ms: Math.round(performance.now() - t0.current) }) }
    setQueue(q); setI(i + 1)
  }
  // Badges earned on the way are shown after the stars have landed.
  useEffect(() => { useLearn.setState({ busy: true }); return () => { setTimeout(() => useLearn.setState({ busy: false }), 2600) } }, [])
  const View = VIEW[cur.s.t] as React.ComponentType<Props<any>>
  return <div className="lesson" data-track={lesson.track}>
    <header className="lesson-bar"><IconBtn label="Leave the lesson" onClick={() => (i ? setAsk(true) : nav(quit))}><X strokeWidth={2.8} /></IconBtn>
      <div className="track" role="progressbar" aria-valuenow={i} aria-valuemax={queue.length} aria-label="Lesson progress"><i style={{ transform: `scaleX(${i / queue.length})` }} /></div>
      {exam !== undefined ? <span className="tally">{Math.max(0, exam - mist + 1) ? `${mist} of ${exam} mistakes` : 'Too many mistakes'}</span> : combo >= 3 ? <span className="tally hot" key={combo}><Flame size={19} strokeWidth={2.6} />{combo} in a row</span> : <span className="tally">{cur.again ? 'Once more' : ''}</span>}</header>
    <View key={i} s={cur.s} miss={miss} done={done} />
    {ask && <Dialog title="Leave this lesson?" onClose={() => setAsk(false)}><div className="stack"><p>You will start it from the beginning next time.</p><div className="btn-row"><Button kind="primary" onClick={() => setAsk(false)}>Keep going</Button><Button onClick={() => nav(quit)}>Leave</Button></div></div></Dialog>}
  </div>
}

export function Lesson() {
  const { id = '', n } = useParams(), exam = n ? +n : null, practice = !exam && !id
  const [l, setL] = useState<LessonData | null>(null), [err, setErr] = useState(''), [res, setRes] = useState<any>(null), [run, setRun] = useState(0), before = useRef(0)
  const path = exam ? `/learn/checkpoint/${exam}` : practice ? '/learn/practice' : `/learn/lesson/${id}`
  useEffect(() => { setL(null); setRes(null); setErr(''); before.current = useLearn.getState().brief?.xp ?? 0; get(path).then(setL).catch(e => setErr(e.message)) }, [path, run])
  if (err) return <Empty title="Not yet"><p>{err}</p><Link className="btn primary" to="/">Back to the path</Link></Empty>
  if (!l) return <Loading what="Setting up the board" />
  if (!l.steps.length) return <Empty title="Nothing to practise right now"><Pim mood="happy" /><p>Mistakes from lessons and puzzles come back here when it is time to see them again.</p><Link className="btn primary" to="/">Back to the path</Link></Empty>
  if (res) return <Result l={l} r={res} again={() => setRun(run + 1)} />
  return <Player key={run + path} lesson={l} quit="/" exam={exam ? l.allowed : undefined} onFinish={r => {
    if (practice) return void setTimeout(() => get('/learn/brief').then(b => { useLearn.getState().take(b, true); setRes({ ...b, passed: true, practice: true, gained: b.xp - before.current, mistakes: r.mistakes, total: l.steps.length, crowns: [] }) }).catch(fail), 350)
    post(`/learn/lesson/${l.id}/done`, r).then(x => { setRes({ ...x, mistakes: r.mistakes }); useLearn.getState().take(x, true) }).catch(fail)
  }} />
}

function Result({ l, r, again }: { l: LessonData; r: any; again: () => void }) {
  const nav = useNavigate(), xp = useCount(r.gained, 900, 900), [nxt, setNxt] = useState<{ id: string; title: string } | null>(null), Crown = ICON.crown
  useEffect(() => {
    playSound(!r.passed ? 'wrong' : r.crowns.length ? 'rankup' : 'finish')
    const hs = r.passed && r.stars ? [1, 2, 3].slice(0, r.stars).map(i => setTimeout(() => playSound('star'), 550 + i * 230)) : []
    if (r.streakUp) hs.push(setTimeout(() => playSound('streak'), 1900))
    get('/learn').then(o => setNxt(o.ranks.flatMap((x: any) => x.lessons).find((x: any) => x.id === o.next) ?? null)).catch(() => {})
    return () => hs.forEach(clearTimeout)
  }, [])
  if (!r.passed) return <div className="result-page"><Pim mood="sad" /><h1>Not this time</h1><p>A checkpoint allows two mistakes, and you made {r.mistakes}. The lessons in this rank cover everything it asked.</p><div className="btn-row"><Button kind="primary" size="lg" onClick={() => nav('/')}>Back to the path</Button><Button size="lg" onClick={again}>Try again</Button></div></div>
  const up = r.crowns.length > 0
  return <div className="result-page" data-track={l.track}><Confetti n={up ? 130 : 70} />
    {up ? <span className="medal big on"><Crown size={56} strokeWidth={2.2} /></span> : <Pim mood="cheer" act="jump" />}
    <h1>{up ? `Rank ${r.crowns.at(-1)} complete!` : r.practice ? 'Practice done!' : r.mistakes === 0 ? 'Flawless!' : 'Lesson complete!'}</h1>
    {!r.practice && <Stars n={r.stars} size={58} pop />}
    <p>{up ? (r.opened ? `Rank ${r.opened} is open. Pim marches on.` : 'You have reached the far side of the board.') : l.title}</p>
    <div className="scores"><div><small>Earned</small><b className="gold"><Zap size={26} strokeWidth={2.6} />{xp} XP</b></div><div><small>{r.mistakes ? 'To review' : 'Mistakes'}</small><b className={r.mistakes ? '' : 'leaf'}>{r.mistakes}</b></div><div className={r.streakUp ? 'hot' : ''}><small>Streak</small><b className="berry"><Flame size={26} strokeWidth={2.6} />{r.streak}</b></div></div>
    {r.goalHit && <p className="lead">That was today's goal. See you tomorrow, or keep going.</p>}
    {!r.practice && r.mistakes > 0 && <p className="muted">What you missed will come back in Practise tomorrow.</p>}
    <div className="btn-row">{nxt && !r.practice ? <Button kind="primary" size="lg" autoFocus onClick={() => nav(`/learn/${nxt.id}`)}>Next: {nxt.title}<ArrowRight size={20} strokeWidth={2.6} /></Button> : null}<Button size="lg" kind={nxt && !r.practice ? 'plain' : 'primary'} onClick={() => nav('/')}>Back to the path</Button></div>
    <div className="btn-row">{l.more.map(m => <Link key={m.to} to={m.to} className="textlink">{m.label}</Link>)}<button type="button" className="textlink" onClick={again}>{r.practice ? 'Practise more' : 'Play it again'}</button><span className="muted small">{TRACK[l.track]}</span></div>
  </div>
}
export type { Shape }
