import { BookOpen, Box, Check, ChessBishop, ChessKing, ChessKnight, ChessPawn, ChessQueen, ChessRook, ChevronDown, Crosshair, Crown, DoorOpen, Eye, Flame, Footprints, Ghost, Gift, Grid3x3, Hammer, Hourglass, KeyRound, Lock, Magnet, Map as MapIcon, Pin as PinIcon, Play as PlayIcon, Route, Scale, Shield, Skull, Sparkles, Split, Star, Sword, Swords, Target, Triangle, Trophy, Video as VideoIcon, Wind, Zap } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { MiniBoard } from '../board/Board'
import { Meter, Stars } from '../components/Learn'
import { Pim } from '../components/Pim'
import { Button, Card, Dialog, Loading, Segmented } from '../components/ui'
import { get, post, put } from '../lib/api'
import { play, turnOf } from '../lib/chess'
import { TRACK, useLearn, type Track } from '../lib/learn'
import { playSound } from '../lib/sound'
import { DEFAULTS, fail, useStore } from '../lib/store'
import { LOOKS } from '../lib/themes'

type L = { id: string; title: string; track: Track; blurb: string; stars: number; times: number; steps: number; has: string[]; opening: string | null }
type R = { n: number; name: string; blurb: string; open: boolean; crown: boolean; tested: boolean; lessons: L[] }
type O = { ranks: R[]; rank: number; next: string | null; quests: { id: string; text: string; target: number; now: number; claimed: boolean }[]; due: number; week: { day: string; xp: number }[]; streak: number; today: number; goal: number; placed: boolean; best: number }

const ICONS: Record<string, typeof Star> = {
  board: Grid3x3, sliders: ChessRook, steppers: ChessKnight, mate: ChessKing, special: Sparkles, mate1: Target, ladder: ChessRook, counting: Scale, loose: Eye, answers: Shield, fork: Split, pin: PinIcon, skewer: Sword, queenmate: ChessQueen, principles: BookOpen,
  scholar: Shield, backrank: DoorOpen, rookmate: ChessRook, opera: Crown, discovered: Wind, double: Swords, defender: Hammer, decoy: Magnet, smothered: Ghost, patterns: Skull, cct: Crosshair, inbetween: Zap, square: Box, opposition: ChessKing, keysquares: KeyRound, breakthrough: ChessPawn,
  philidor: Shield, lucena: Route, rookactivity: ChessRook, minor: ChessBishop, outposts: ChessKnight, bishops: ChessBishop, files: Route, weakpawns: ChessPawn, iqp: ChessPawn, minority: Footprints, greekgift: Gift, opposite: Swords, prophylaxis: Hourglass, candidates: Crosshair, queenend: ChessQueen, sacrifice: Flame, zugzwang: Triangle, rubinstein: Crown,
}
const XS = [0, 74, 100, 74, 0, -74, -100, -74], ROW = 122

export function Learn() {
  const [o, setO] = useState<O | null>(null), [sel, setSel] = useState<string | null>(null), [open, setOpen] = useState<Record<number, boolean>>({}), user = useStore(s => s.user)!, here = useRef<HTMLDivElement>(null)
  const load = () => get('/learn').then(x => { setO(x); useLearn.getState().take(x) }).catch(fail)
  useEffect(() => { void load() }, [])
  // Bring the current lesson into view once, below the fold on long paths.
  useEffect(() => { const el = here.current; if (o && el && el.getBoundingClientRect().bottom > innerHeight - 60) el.scrollIntoView({ block: 'center', behavior: 'smooth' }) }, [!!o])
  if (!o) return <Loading what="Setting out the board" />
  if (!o.placed) return <Welcome onDone={load} />
  const first = o.ranks.every(r => r.lessons.every(l => !l.times)), h = new Date().getHours()
  const nxt = o.ranks.flatMap(r => r.lessons).find(l => l.id === o.next)
  const line = o.today >= o.goal ? 'Goal reached. Everything from here is a bonus.' : first ? 'Your first lesson is waiting on the path.' : o.due > 4 ? `${o.due} old mistakes would like a word.` : nxt ? `Next up: ${nxt.title}.` : 'Every lesson done. Keep your edge in Practise.'
  return <div className="page learn" onClick={() => setSel(null)}>
    <div className="path-col">
      <div className="greeting"><Pim act="wave" crown={o.ranks.at(-1)!.crown} /><div className="bubble"><h1>{h < 5 ? 'Up late' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'}, {user.username}</h1><p>{line}</p></div></div>
      {o.ranks.map(r => { const show = open[r.n] ?? (r.open && (!r.crown || r.lessons.some(l => l.id === o.next))); return <section key={r.n} className={`rank${r.open ? '' : ' locked'}${r.crown ? ' crowned' : ''}`}>
        <Banner r={r} show={show} toggle={() => setOpen({ ...open, [r.n]: !show })} />
        {show && (r.open ? <Path r={r} next={o.next} sel={sel} onSel={setSel} here={here} /> : <ul className="peek">{r.lessons.map(l => <li key={l.id} data-track={l.track}><i />{l.title}</li>)}</ul>)}
      </section> })}
    </div>
    <aside className="rail"><Today o={o} /><Quests o={o} reload={load} /><Due o={o} /><Continue /><Daily /></aside>
  </div>
}

function Banner({ r, show, toggle }: { r: R; show: boolean; toggle: () => void }) {
  const n = r.lessons.filter(l => l.times).length, nav = useNavigate()
  return <header className="banner"><button type="button" className="banner-main" aria-expanded={show} onClick={e => { e.stopPropagation(); toggle() }}><span className="rankno">{r.crown ? <Crown size={34} strokeWidth={2.3} /> : r.open ? r.n : <Lock size={28} strokeWidth={2.6} />}</span><span className="banner-text"><small>Rank {r.n}{r.tested && n < r.lessons.length ? ', tested out' : ''}</small><h2>{r.name}</h2><span>{r.blurb}</span></span><ChevronDown className={show ? 'flip' : ''} strokeWidth={2.8} /></button>
    <div className="banner-foot"><Meter now={n} max={r.lessons.length} cells={r.lessons.length} label="Lessons finished" /><b className="num">{n}/{r.lessons.length}</b>{!r.open && <Button size="sm" onClick={() => nav(`/learn/checkpoint/${r.n - 1}`)}>Jump here</Button>}</div></header>
}

function Path({ r, next, sel, onSel, here }: { r: R; next: string | null; sel: string | null; onSel: (id: string | null) => void; here: React.RefObject<HTMLDivElement | null> }) {
  const nav = useNavigate(), all = r.lessons.length + 1, pt = (i: number) => [220 + XS[i % XS.length], 52 + i * ROW], end = r.lessons.length
  const d = (a: number, b: number) => { let s = ''; for (let i = a; i < b; i++) { const [x, y] = pt(i), [u, v] = pt(i + 1); s += `${s ? '' : `M${x} ${y}`}C${x} ${y + 62} ${u} ${v - 62} ${u} ${v}` } return s }
  let reach = 0
  while (reach < end && r.lessons[reach].times) reach++
  return <div className="path" style={{ height: all * ROW + 10 }}>
    <svg className="trail" viewBox={`0 0 440 ${all * ROW + 10}`} preserveAspectRatio="none" aria-hidden><path d={d(0, end)} />{reach > 0 && <path className="walked" d={d(0, Math.min(reach, end))} pathLength={1} />}</svg>
    {r.lessons.map((l, i) => { const [x, y] = pt(i), Icon = l.opening ? MapIcon : ICONS[l.id] ?? Star, cur = l.id === next, left = x > 220; return <div key={l.id} ref={cur ? here : undefined} className={`node${l.times ? ' done' : ''}${cur ? ' cur' : ''}${left ? ' left' : ''}`} data-track={l.track} style={{ left: `${x / 4.4}%`, top: y, animationDelay: `${Math.min(i, 10) * 45}ms` }}>
      {cur && <span className="start">Start</span>}
      <button type="button" className="nodekey" aria-label={`${l.title}, ${TRACK[l.track]}${l.times ? `, ${l.stars} stars` : ''}`} aria-expanded={sel === l.id} onClick={e => { e.stopPropagation(); playSound('tap'); onSel(sel === l.id ? null : l.id) }}><Icon size={36} strokeWidth={2.3} />{l.times > 0 && <i className="tick"><Check size={15} strokeWidth={4} /></i>}</button>
      <div className="nodetext"><b>{l.title}</b>{l.times ? <Stars n={l.stars} size={16} /> : <small>{TRACK[l.track]}</small>}</div>
      {cur && <div className="pathpim"><Pim act="jump" /></div>}
      {sel === l.id && <Pop l={l} x={x} close={() => onSel(null)} />}
    </div> })}
    <div className={`node checkpoint${r.crown ? ' done' : ''}${pt(end)[0] > 220 ? ' left' : ''}`} style={{ left: `${pt(end)[0] / 4.4}%`, top: pt(end)[1] }}><button type="button" className="nodekey" aria-label={`Checkpoint for rank ${r.n}`} onClick={() => nav(`/learn/checkpoint/${r.n}`)}><Trophy size={38} strokeWidth={2.2} /></button><div className="nodetext"><b>Checkpoint</b><small>{r.crown ? 'Passed. Take it again?' : 'Twelve questions, two mistakes'}</small></div></div>
  </div>
}
const HAS: Record<string, [typeof Star, string]> = { video: [VideoIcon, 'video'], drill: [Target, 'puzzles'], spar: [Swords, 'Stockfish'], line: [MapIcon, 'lines'], walk: [Footprints, 'move by move'] }
function Pop({ l, x, close }: { l: L; x: number; close: () => void }) {
  const nav = useNavigate()
  return <div className="nodepop" style={{ ['--px' as string]: `${220 - x}px` }} onClick={e => e.stopPropagation()} onKeyDown={e => e.key === 'Escape' && close()}><h3>{l.title}</h3><p>{l.blurb}</p><div className="has">{l.has.map(h => { const [I, t] = HAS[h]; return <span key={h}><I size={15} strokeWidth={2.6} />{t}</span> })}</div>
    <button type="button" autoFocus className="btn onc lg" onClick={() => nav(`/learn/${l.id}`)}><PlayIcon size={19} fill="currentColor" />{l.times ? 'Play again' : 'Start'}<em>+{l.times ? 5 : 20} XP</em></button></div>
}

function Today({ o }: { o: O }) {
  const today = new Date().toLocaleDateString('sv')
  return <Card className="today"><div className="card-head"><h2>Today</h2><span className="num">{o.today} / {o.goal} XP</span></div><Meter now={o.today} max={o.goal} label="Daily goal" />
    <ul className="week">{o.week.map(d => <li key={d.day} className={`${d.xp ? 'lit' : ''}${d.day === today ? ' now' : ''}`} title={`${d.xp} XP`}><span>{d.xp ? <Flame size={19} strokeWidth={2.6} /> : null}</span>{new Date(`${d.day}T12:00`).toLocaleDateString(undefined, { weekday: 'narrow' })}</li>)}</ul>
    <p className="muted">{o.streak ? `${o.streak} day${o.streak > 1 ? 's' : ''} in a row. Best: ${o.best}.` : 'Do anything today to light the first flame.'}</p></Card>
}
function Quests({ o, reload }: { o: O; reload: () => void }) {
  return <Card title="Daily quests"><ul className="quests">{o.quests.map(q => { const ready = q.now >= q.target && !q.claimed; return <li key={q.id} className={q.claimed ? 'claimed' : ready ? 'ready' : ''}><div><b>{q.text}</b><Meter now={q.now} max={q.target} cells={Math.min(8, q.target)} label={q.text} /></div>
    <button type="button" className="chest" disabled={!ready} aria-label={q.claimed ? 'Reward collected' : ready ? 'Collect 10 XP' : `${q.now} of ${q.target}`} onClick={() => post(`/learn/quests/${q.id}/claim`).then(() => { playSound('streak'); reload() }).catch(fail)}>{q.claimed ? <Check size={22} strokeWidth={3.4} /> : <Gift size={24} strokeWidth={2.3} />}</button></li> })}</ul></Card>
}
const Due = ({ o }: { o: O }) => o.due ? <Card to="/learn/practice" className="due"><div className="card-head"><h2>Practise your mistakes</h2></div><p><b>{o.due}</b> {o.due > 1 ? 'are' : 'is'} due. Ten at a time.</p></Card> : null
function Continue() {
  const [g, setG] = useState<any>(null)
  useEffect(() => { get('/games?status=active').then(r => setG(r.games.find((x: any) => x.kind !== 'lan') ?? null)).catch(() => {}) }, [])
  return g ? <Card to={`/game/${g.id}`} title="Unfinished game"><p>{g.white} vs {g.black}, {Math.ceil(g.ply_count / 2)} moves in.</p></Card> : null
}
function Daily() {
  const [d, setD] = useState<any>(null)
  useEffect(() => { get('/training/puzzles/daily').then(setD).catch(() => {}) }, [])
  const m = d && play(d.fen, d.moves[0])
  return m ? <Link to="/train/puzzles?daily=1" className="card link daily"><MiniBoard fen={m.fen} lastMove={d.moves[0]} orientation={turnOf(m.fen)} /><div><h2>Daily puzzle</h2><p className="muted">{d.done ? (d.solved ? 'Solved' : 'Attempted') : `${turnOf(m.fen) === 'w' ? 'White' : 'Black'} to move`}</p></div></Link> : null
}

const LEVELS: [number, typeof Star, string, string][] = [[2, ChessPawn, 'I am new to chess', 'Start with how the pieces move'], [3, ChessKnight, 'I know the rules', 'Stop losing pieces for free'], [4, ChessBishop, 'I play now and then', 'Openings, mates and first plans'], [5, ChessRook, 'I play a lot', 'Straight to serious tactics']]
/** First visit: where to start, how much a day, and which board. */
function Welcome({ onDone }: { onDone: () => void }) {
  const [i, setI] = useState(0), [start, setStart] = useState(2), [goal, setGoal] = useState(40), { prefs, setPrefs, user } = useStore(), had = useRef({ board: prefs.board, pieces: prefs.pieces, sound: prefs.sound })
  const toy = LOOKS[0], old = had.current, changed = old.board !== DEFAULTS.board || old.pieces !== DEFAULTS.pieces
  const finish = () => put('/learn/setup', { start, goal }).then(b => { useLearn.getState().take(b, true); playSound('finish'); onDone() }).catch(fail)
  const pages: [string, ReactNode][] = [
    [`Hi ${user!.username}, I am Pim. I am a pawn, and I want to cross the board. Walk with me?`, <div className="choices levels" key="l">{LEVELS.map(([n, I, t, s]) => <button type="button" key={n} aria-pressed={start === n} className={start === n ? 'on' : ''} onClick={() => { setStart(n); playSound('tap') }}><I size={34} strokeWidth={2.2} /><b>{t}</b><small>{s}</small></button>)}</div>],
    ['How much each day? Small and steady beats a lot and never.', <div className="choices levels" key="g">{[[20, 'Relaxed', 'One lesson'], [40, 'Regular', 'Two lessons'], [60, 'Serious', 'Three lessons'], [100, 'Intense', 'Five lessons']].map(([n, t, s]) => <button type="button" key={n} aria-pressed={goal === n} className={goal === n ? 'on' : ''} onClick={() => { setGoal(+n); playSound('tap') }}><b className="bignum">{n} XP</b><b>{t}</b><small>{s}</small></button>)}</div>],
    ...(changed ? [['There is a new set of toys in the box. Shall we use them?', <div className="choices two" key="k">{[{ ...toy, name: 'The new look' }, { id: 'old', name: 'Keep what I had', ...old }].map(k => <button type="button" key={k.id} aria-pressed={prefs.board === k.board && prefs.pieces === k.pieces} className={prefs.board === k.board && prefs.pieces === k.pieces ? 'on' : ''} onClick={() => { setPrefs({ board: k.board, pieces: k.pieces, sound: k.sound as any }); setTimeout(() => playSound('move')) }}><MiniBoard fen="r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3" theme={k.board} pieces={k.pieces} /><b>{k.name}</b></button>)}</div>] as [string, ReactNode]] : []),
  ]
  return <div className="welcome"><div className="greeting" key={i}><Pim act={i ? 'jump' : 'wave'} /><div className="bubble"><h1>{pages[i][0]}</h1></div></div><div className="welcome-body" key={`b${i}`}>{pages[i][1]}</div>
    <div className="btn-row float">{i > 0 && <Button size="lg" onClick={() => setI(i - 1)}>Back</Button>}<Button kind="primary" size="lg" onClick={() => (i + 1 < pages.length ? setI(i + 1) : void finish())}>{i + 1 < pages.length ? 'Continue' : 'Start walking'}</Button></div>
    {i === 0 && <p className="muted">Not sure? Later you can jump ahead with a checkpoint, or go back to any lesson.</p>}</div>
}
export function GoalDialog({ goal, onClose }: { goal: number; onClose: () => void }) {
  const [g, setG] = useState(goal)
  return <Dialog title="Daily goal" onClose={onClose}><div className="stack"><Segmented label="Daily goal" value={g} onChange={setG} options={[[20, '20 XP'], [40, '40 XP'], [60, '60 XP'], [100, '100 XP']]} /><p className="muted">A lesson gives 10 to 20 XP. Puzzles, endgames, old mistakes and full games count too.</p><Button kind="primary" onClick={() => put('/learn/setup', { goal: g }).then(b => { useLearn.getState().take(b, true); onClose() }).catch(fail)}>Save</Button></div></Dialog>
}
