import { Microscope, Share2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { Badge, CLS, EnginePanel, Explain, Lines, MoveTree, NavButtons, useKeys } from '../components/analysis'
import { GameGraph } from '../components/charts'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, Empty, IconBtn, Loading, Segmented, tcText } from '../components/ui'
import { copy, del, download, get, post } from '../lib/api'
import { START, type Color } from '../lib/chess'
import { useMoveBadge } from '../lib/classify'
import { goodMoves, useEngine } from '../lib/engine'
import { useMsg } from '../lib/socket'
import { playSound, soundFor } from '../lib/sound'
import { fail, toast, useStore } from '../lib/store'
import { add, fenAt, fromMoves, nodeAt, tail, type Path } from '../lib/tree'
import { ReviewStart, resultText, useReplay } from './Game'

const COUNTED = ['brilliant', 'great', 'best', 'excellent', 'good', 'book', 'inaccuracy', 'miss', 'mistake', 'blunder']

function Summary({ g, s, onPly, moves }: { g: any; s: any; onPly: (p: number) => void; moves: any[] }) {
  const P = s.players, v = (x: number | null, u = '') => (x === null ? 'n/a' : `${x}${u}`)
  const jump = (list: number[]) => list.map(p => { const m = moves[p - 1]; return <button type="button" key={p} className="jump" onClick={() => onPly(p)}><Badge cls={m.cls} />{Math.ceil(p / 2)}{p % 2 ? '.' : '...'} {m.san}</button> })
  return <div className="summary">
    <table><thead><tr><th scope="col"><span className="sr">Measure</span></th><th scope="col">{g.white}</th><th scope="col">{g.black}</th></tr></thead><tbody>
      {(P.w.rating || P.b.rating) && <tr className="big played" title="The rating whose typical game loses as much as this one, measured on rated Lichess games. One game is a rough guide."><th scope="row">Game rating<small>Played like</small></th><td>{v(P.w.rating)}</td><td>{v(P.b.rating)}</td></tr>}
      <tr className="big"><th scope="row">Accuracy</th><td>{v(P.w.accuracy, '%')}</td><td>{v(P.b.accuracy, '%')}</td></tr>
      <tr><th scope="row">Average centipawn loss</th><td>{v(P.w.acpl)}</td><td>{v(P.b.acpl)}</td></tr>
      {(['opening', 'middlegame', 'endgame'] as const).filter(k => P.w.phases[k] !== null || P.b.phases[k] !== null).map(k => <tr key={k}><th scope="row">{k[0].toUpperCase() + k.slice(1)}</th><td>{v(P.w.phases[k], '%')}</td><td>{v(P.b.phases[k], '%')}</td></tr>)}
      <tr><th scope="row">Missed opportunities</th><td>{P.w.missed}</td><td>{P.b.missed}</td></tr>
      {COUNTED.filter(c => P.w.counts[c] || P.b.counts[c]).map(c => <tr key={c}><th scope="row"><Badge cls={c} /> {CLS[c].label}</th><td>{P.w.counts[c]}</td><td>{P.b.counts[c]}</td></tr>)}
    </tbody></table>
    {s.best.length > 0 && <div><h3>Best moves</h3><div className="jumps">{jump(s.best)}</div></div>}
    {s.worst.length > 0 && <div><h3>Costliest moves</h3><div className="jumps">{jump(s.worst)}</div></div>}
    {s.critical.length > 0 && <div><h3>Critical positions</h3><div className="jumps">{jump(s.critical)}</div></div>}
  </div>
}

export function ReviewBoard({ g, review, shared, reload }: { g: any; review: any; shared?: boolean; reload?: () => void }) {
  const [q] = useSearchParams(), prefs = useStore(s => s.prefs)
  const [ply, setPly] = useState(Math.min(+(q.get('ply') ?? 0), g.moves.length)), [flip, setFlip] = useState(false), [tab, setTab] = useState<'summary' | 'moves'>(q.get('ply') ? 'moves' : 'summary'), [hover, setHover] = useState<string | null>(null), [auto, setAuto] = useState(false)
  const { sans } = useReplay(g.initial_fen, g.moves), moves: any[] = review?.moves ?? [], done = !!review?.summary
  // Moves tried from a position of the game. While there are any, the board leaves the game and Stockfish answers live.
  const [alt, setAlt] = useState<string[]>([]), [on, setOn] = useState(true), exploring = alt.length > 0
  const [tree, setTree] = useState(() => fromMoves(g.moves, g.initial_fen)), path: Path = [...g.moves.slice(0, ply), ...alt], fen = fenAt(g.initial_fen, path)
  const { ev, last, deeper } = useEngine(fen, g.variant, exploring && on, prefs.engineLines)
  const altBadge = useMoveBadge(exploring && on, exploring ? fenAt(g.initial_fen, path.slice(0, -1)) : undefined, path.at(-1), g.variant)
  const m = ply && !exploring ? moves[ply - 1] : null, ann = useAnnotations(path.join())
  const classes = useMemo(() => Object.fromEntries(moves.map((x, i) => [i + 1, x.cls])), [moves])
  const go = (n: number) => { const v = Math.max(0, Math.min(g.moves.length, n)); if (v === ply + 1) playSound(soundFor(sans[v - 1])); setPly(v); setAlt([]) }
  /** Show any position of the tree: on the game while the moves are the game's, off it from the first that differs. */
  const show = (p: Path) => { let i = 0; while (i < p.length && p[i] === g.moves[i]) i++; setPly(i); setAlt(p.slice(i)) }
  const playLine = (us: string[]) => { let t = tree, p = path; for (const u of us) { const r = add(t, p, u, fenAt(g.initial_fen, p)); if (!r) break; [t, p] = r } setAuto(false); setHover(null); setTab('moves'); setTree(t); show(p); const n = nodeAt(t, p); if (n?.s) playSound(soundFor(n.s)) }
  const back = () => { if (exploring) setAlt(alt.slice(0, -1)); else go(ply - 1) }
  const fwd = () => { if (!exploring) return go(ply + 1); const k = nodeAt(tree, path)?.k[0]; if (k) { show([...path, k.u!]); playSound(soundFor(k.s!)) } }
  const toEnd = () => { if (exploring) show(tail(tree, path)); else go(g.moves.length) }
  const nextKey = (d: number) => { const k: number[] = review?.summary?.critical ?? []; const t = d > 0 ? k.find(p => p > ply) : [...k].reverse().find(p => p < ply); if (t) { setTab('moves'); go(t) } }
  useKeys({ ArrowLeft: back, ArrowRight: fwd, Home: () => go(0), ArrowUp: () => go(0), End: toEnd, ArrowDown: toEnd, f: () => setFlip(!flip), n: () => nextKey(1), p: () => nextKey(-1), Escape: () => { if (ann.shapes.length) ann.setShapes([]); else setAlt([]) } })
  useEffect(() => { if (!auto) return; const h = setInterval(() => setPly(p => { if (p >= g.moves.length) { setAuto(false); return p } playSound(soundFor(sans[p])); return p + 1 }), 1400); return () => clearInterval(h) }, [auto])
  const score = exploring ? ev?.lines[0] ?? (last?.fen === fen ? last.lines[0] : null) : m ? m.detail.after : moves[0]?.detail.lines[0] ?? null
  const o: Color = ((g.my_color === 'b') !== flip) ? 'b' : 'w', best = m && !['best', 'forced', 'brilliant', 'great'].includes(m.cls) && prefs.engineArrows ? m.detail.lines[0].pv[0] : null
  const clock = (c: Color) => { if (!g.clocks) return undefined; const first = g.initial_fen.split(' ')[1] === 'w' ? 0 : 1; let t: number | null = g.tc_initial; g.clocks.slice(0, ply).forEach((x: number | null, i: number) => { if (x !== null && ((i + first) % 2 === 0) === (c === 'w')) t = x }); return t }
  const board = `/analysis?game=${g.id}&ply=${ply}${exploring ? `&line=${alt.join()}` : ''}`
  return (
    <Stage start={g.initial_fen} white={{ name: g.white, rating: g.white_elo, clock: clock('w') }} black={{ name: g.black, rating: g.black_elo, clock: clock('b') }} score={score} dim={exploring} showEval={(exploring ? on : done) && prefs.evalBar} onFlip={() => setFlip(!flip)}
      board={{ fen, variant: g.variant, orientation: o, movable: shared ? null : 'both', onMove: u => playLine([u]), lastMove: path.at(-1), hints: hover ? [hover] : exploring && on && prefs.engineArrows && ev && !ev.over ? goodMoves(ev) : [], shapes: ann.shapes, onShapes: ann.setShapes, badge: exploring ? altBadge : m ? { sq: m.uci.slice(2, 4), cls: m.cls, glyph: CLS[m.cls].glyph } : null }}
      tools={!shared && <Link className="icon-btn" title="Explore on the analysis board" aria-label="Explore on the analysis board" to={board}><Microscope size={17} /></Link>}
      side={<>
        <div className="game-title"><div><b>{resultText(g.result, g.termination)}</b><span className="muted">{[g.opening && `${g.eco} ${g.opening}`, tcText(g.tc_initial, g.tc_increment), g.event !== '?' && g.event].filter(Boolean).join(' · ')}</span></div>{!shared && <ShareBtn id={g.id} kind="games" />}</div>
        {done && <GameGraph graph={review.summary.graph} classes={classes} ply={ply} onPly={p => { setTab('moves'); go(p) }} />}
        {!shared && <ReviewState g={g} review={review} reload={reload!} />}
        {done && <Segmented label="View" value={tab} onChange={setTab} options={[['summary', 'Summary'], ['moves', 'Moves']]} />}
        {done && tab === 'summary' ? <Summary g={g} s={review.summary} moves={moves} onPly={p => { setTab('moves'); go(p) }} /> : <>
          {exploring && <><div className="callout row exploring-note"><p><b>Analysis.</b> {ply ? `You left the game after ${Math.ceil(ply / 2)}${ply % 2 ? '.' : '...'} ${sans[ply - 1]}.` : 'You left the game at the start.'}</p><Button size="sm" kind="primary" onClick={() => setAlt([])}>Back to the game</Button><Link className="btn plain sm" to={board}>Open on the analysis board</Link></div>
            <EnginePanel ev={ev} on={on} setOn={setOn} deeper={deeper} fen={fen} variant={g.variant} onPlay={playLine} onHover={setHover} /></>}
          {m && <Explain e={m.detail.explain} cls={m.cls}>
            <Lines fen={m.detail.fen} lines={m.detail.lines} max={prefs.level === 'advanced' ? 12 : 7} onHover={setHover} />
            {best && <button type="button" className="textlink" onPointerDown={() => setHover(best)} onPointerUp={() => setHover(null)} onPointerLeave={() => setHover(null)}>Hold to show the better move</button>}
          </Explain>}
          <MoveTree tree={tree} path={path} onGo={show} fen={g.initial_fen} classes={classes} original={g.moves.length} />
          {!shared && !exploring && <p className="muted small">Play any move on the board to see what Stockfish thinks of it.</p>}
        </>}
        <NavButtons onFirst={() => go(0)} onPrev={back} onNext={() => { if (done) setTab('moves'); fwd() }} onLast={toEnd}>
          {done && <><Button size="sm" onClick={() => nextKey(-1)}>Previous key moment</Button><Button size="sm" onClick={() => nextKey(1)}>Next key moment</Button></>}
          <Button size="sm" onClick={() => { setAlt([]); setAuto(!auto) }}>{auto ? 'Stop' : 'Autoplay'}</Button></NavButtons>
        {!shared && <div className="btn-row"><Button size="sm" onClick={() => get(`/games/${g.id}/pgn`).then(t => download(`game-${g.id}.pgn`, t)).catch(fail)}>Download PGN</Button>{done && <Button size="sm" onClick={() => get(`/games/${g.id}/pgn?annotated=true`).then(t => download(`game-${g.id}-annotated.pgn`, t)).catch(fail)}>Annotated PGN</Button>}</div>}
      </>} />
  )
}
export function ShareBtn({ id, kind }: { id: string | number; kind: 'games' | 'studies' }) {
  return <IconBtn label="Copy a link for others on this network" onClick={async () => { try { const { token } = await post(`/${kind}/${id}/share`); const url = `${location.origin}/s/${token}`; toast((await copy(url)) ? 'Link copied. Anyone on your network can open it.' : url) } catch (e) { fail(e) } }}><Share2 size={17} /></IconBtn>
}
function ReviewState({ g, review, reload }: { g: any; review: any; reload: () => void }) {
  if (!review || review.status === 'done' || g.moves.length < 2) return null
  if (review.status === 'none') return <div className="callout"><p>This game has not been reviewed. A standard review takes one to two minutes and runs in the background.</p><ReviewStart id={g.id} /></div>
  if (review.status === 'failed') return <div className="callout bad"><p>{review.error || 'The review stopped.'}</p><ReviewStart id={g.id} /></div>
  const pct = Math.round((review.progress ?? 0) * 100)
  return <div className="callout"><p>{review.status === 'queued' ? (review.position ? `Waiting for ${review.position} other review${review.position > 1 ? 's' : ''}` : 'Starting the review') : `Reviewing: ${pct}%${review.waiting ? `, ${review.waiting}` : ''}`}</p><progress max={100} value={pct} /><Button size="sm" onClick={() => del(`/games/${g.id}/review`).then(reload).catch(fail)}>Cancel</Button></div>
}
export function Review() {
  const { id } = useParams(), [g, setG] = useState<any>(null), [r, setR] = useState<any>(null), [err, setErr] = useState('')
  const load = () => get(`/games/${id}/review`).then(setR).catch(() => {})
  useEffect(() => { setG(null); setR(null); get(`/games/${id}`).then(setG).catch(e => setErr(e.message)); void load() }, [id])
  useMsg('review', m => { if (m.game_id === id) { if (m.status === 'done' || m.status === 'cancelled') void load(); else setR((o: any) => ({ ...o, ...m })) } })
  if (err) return <Empty title={err} />
  return g && r ? <ReviewBoard key={id} g={g} review={r} reload={() => void load()} /> : <Loading what="Opening the game" />
}
export function Shared() {
  const { token } = useParams(), [d, setD] = useState<any>(null), [err, setErr] = useState('')
  useEffect(() => { useStore.getState().setPrefs({}); get(`/shared/${token}`).then(setD).catch(e => setErr(e.message)) }, [token])
  if (err) return <Empty title={err} />
  if (!d) return <Loading />
  if (d.type === 'game') return <ReviewBoard g={d.game} review={d.review.summary ? d.review : null} shared />
  return <StudyView s={d.study} />
}
function StudyView({ s }: { s: any }) {
  const [path, setPath] = useState<string[]>([]), start = s.tree.fen ?? START, { fens } = useReplay(start, path)
  let n = s.tree; for (const u of path) n = n.k.find((c: any) => c.u === u) ?? n
  const step = () => { if (n.k[0]) setPath([...path, n.k[0].u]) }
  useKeys({ ArrowLeft: () => setPath(path.slice(0, -1)), ArrowRight: step, Home: () => setPath([]) })
  return <Stage board={{ fen: fens.at(-1)!, variant: s.tree.variant ?? 'standard', orientation: s.color ?? 'w', lastMove: path.at(-1), shapes: n.sh ?? [] }} side={<><div className="game-title"><b>{s.title}</b></div>{s.note && <p>{s.note}</p>}<MoveTree tree={s.tree} path={path} onGo={setPath} fen={start} /><NavButtons onFirst={() => setPath([])} onPrev={() => setPath(path.slice(0, -1))} onNext={step} onLast={() => { let x = n; const p = [...path]; while (x.k[0]) { x = x.k[0]; p.push(x.u) } setPath(p) }} /></>} />
}
