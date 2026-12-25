import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Explorer } from '../components/Explorer'
import { MoveTree, NavButtons, useKeys } from '../components/analysis'
import { WDL } from '../components/charts'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, Card, Dialog, Empty, Field, Segmented, groupBy } from '../components/ui'
import { del, get, post, put } from '../lib/api'
import { START, type Color } from '../lib/chess'
import { playSound } from '../lib/sound'
import { fail, toast } from '../lib/store'
import { fromMoves, type Node } from '../lib/tree'
import { Courses } from './Course'
import { useReplay } from './Game'

export function Openings() {
  const [tab, setTab] = useState<'learn' | 'explore' | 'rep'>(location.hash === '#repertoire' ? 'rep' : 'learn')
  return <div className="page flush"><header className="page-head"><h1>Openings</h1><Segmented label="Section" value={tab} onChange={setTab} options={[['learn', 'Courses'], ['explore', 'Explorer'], ['rep', 'My repertoire']]} /></header>{tab === 'learn' ? <Courses /> : tab === 'explore' ? <Explore /> : <Repertoires />}</div>
}
function Explore() {
  const nav = useNavigate(), [moves, setMoves] = useState<string[]>([]), [full, setFull] = useState<string[]>([]), [flip, setFlip] = useState(false), [hover, setHover] = useState<string | null>(null), [q, setQ] = useState(''), [hits, setHits] = useState<any[]>([]), [save, setSave] = useState(false)
  const { fens, sans } = useReplay(START, moves), fen = fens.at(-1)!, ann = useAnnotations(fen), all = fromMoves(full, START)
  const go = (m: string[]) => { setMoves(m); if (full.slice(0, m.length).join() !== m.join()) setFull(m) }
  const play = (u: string) => { go([...moves, u]); setTimeout(() => playSound('move')) }
  const next = () => { if (moves.length < full.length) setMoves(full.slice(0, moves.length + 1)) }
  useEffect(() => { if (q.trim().length < 2) return setHits([]); const h = setTimeout(() => get('/openings/search?q=' + encodeURIComponent(q)).then(setHits).catch(() => {}), 200); return () => clearTimeout(h) }, [q])
  useKeys({ ArrowLeft: () => go(moves.slice(0, -1)), ArrowRight: next, Home: () => setMoves([]), End: () => setMoves(full), f: () => setFlip(!flip), Escape: () => ann.setShapes([]) })
  return <><Stage onFlip={() => setFlip(!flip)} board={{ fen, orientation: flip ? 'b' : 'w', movable: 'both', onMove: play, lastMove: moves.at(-1), hints: hover ? [hover] : [], shapes: ann.shapes, onShapes: ann.setShapes }}
    side={<><div className="search"><input type="search" placeholder="Find an opening by name or ECO code" aria-label="Find an opening" value={q} onChange={e => setQ(e.target.value)} />
      {hits.length > 0 && <ul>{hits.map((h, i) => <li key={i}><button type="button" onClick={() => { const m = h.moves.split(' '); setFull(m); setMoves(m); setQ('') }}><b>{h.eco}</b> {h.name}</button></li>)}</ul>}</div>
      <Explorer fen={fen} onPlay={play} onHover={setHover} />
      <MoveTree tree={all} path={moves} onGo={setMoves} fen={START} empty="Play moves on the board or pick one from the table." />
      <NavButtons onFirst={() => setMoves([])} onPrev={() => go(moves.slice(0, -1))} onNext={next} onLast={() => setMoves(full)} />
      <div className="btn-row"><Button kind="primary" disabled={!moves.length} onClick={() => setSave(true)}>Add line to repertoire</Button><Button onClick={() => nav('/analysis?fen=' + encodeURIComponent(fen))}>Analyse position</Button></div></>} />
    {save && <AddLine moves={moves} name={sans.join(' ')} onClose={() => setSave(false)} />}</>
}
const merge = (t: Node, moves: Node): Node => { const out = { ...t, k: [...t.k] }; for (const c of moves.k) { const i = out.k.findIndex(x => x.u === c.u); if (i >= 0) out.k[i] = merge(out.k[i], c); else out.k.push(c) } return out }
function AddLine({ moves, name, onClose }: { moves: string[]; name: string; onClose: () => void }) {
  const nav = useNavigate(), [reps, setReps] = useState<any[]>([]), [target, setTarget] = useState('new'), [title, setTitle] = useState(''), [color, setColor] = useState<Color>('w')
  useEffect(() => { get('/studies?kind=repertoire').then(r => { setReps(r); if (r[0]) setTarget(String(r[0].id)) }).catch(fail) }, [])
  const save = async () => { try {
    const line = fromMoves(moves, START)
    if (target === 'new') { const s = await post('/studies', { kind: 'repertoire', title: title.trim() || 'My repertoire', color, tree: line }); nav(`/study/${s.id}`) }
    else { const s = await get(`/studies/${target}`); await put(`/studies/${target}`, { ...s, tree: merge(s.tree, line) }); toast('Line added.'); onClose() }
  } catch (e) { fail(e) } }
  return <Dialog title="Add line to repertoire" onClose={onClose}><div className="stack"><p className="muted">{name}</p>
    <Field label="Repertoire"><select value={target} onChange={e => setTarget(e.target.value)}>{reps.map(r => <option key={r.id} value={r.id}>{r.title} ({r.color === 'w' ? 'White' : 'Black'})</option>)}<option value="new">New repertoire</option></select></Field>
    {target === 'new' && <><Field label="Title"><input value={title} onChange={e => setTitle(e.target.value)} placeholder="My repertoire" /></Field><Field label="You play"><Segmented label="You play" value={color} onChange={setColor} options={[['w', 'White'], ['b', 'Black']]} /></Field></>}
    <Button kind="primary" onClick={() => void save()}>Add line</Button></div></Dialog>
}
function Repertoires() {
  const nav = useNavigate(), [list, setList] = useState<any[] | null>(null), [open, setOpen] = useState(false), [title, setTitle] = useState(''), [folder, setFolder] = useState(''), [color, setColor] = useState<Color>('w'), [dev, setDev] = useState<any>(null), [kill, setKill] = useState<number | null>(null)
  const load = () => get('/studies?kind=repertoire').then(setList).catch(fail)
  useEffect(() => { void load() }, [])
  const due = list?.reduce((a, r) => a + (r.cards?.due ?? 0), 0) ?? 0, groups = groupBy(list ?? [], r => r.folder || 'Unsorted')
  return <div className="stack narrow">
    <div className="btn-row"><Button kind="primary" disabled={!due} onClick={() => nav('/openings/drill')}>{due ? `Practise ${due} due moves` : 'Nothing due right now'}</Button><Button onClick={() => setOpen(true)}>New repertoire</Button></div>
    {list && !list.length && <Empty title="No repertoire yet"><p>Create one, then build it move by move with the opening statistics beside the board. You will be quizzed on every move you add.</p></Empty>}
    {groups.map(([f, rs]) => <section key={f}>{groups.length > 1 && <h2>{f}</h2>}{rs.map(r => <Card key={r.id} className="rep">
      <div className="card-head"><h3><i className={`swatch ${r.color}`} /><Link to={`/study/${r.id}`}>{r.title}</Link></h3><span className="muted">{r.size} moves, {r.cards?.mastered ?? 0} of {r.cards?.total ?? 0} mastered, {r.cards?.due ?? 0} due</span></div>
      <div className="btn-row"><Button size="sm" onClick={() => nav(`/openings/drill?study=${r.id}`)}>Practise all</Button><Button size="sm" onClick={() => nav(`/study/${r.id}`)}>Edit</Button><Button size="sm" onClick={() => get(`/studies/${r.id}/deviations`).then(d => setDev({ ...d, r })).catch(fail)}>Compare with my games</Button>
        {kill === r.id ? <><Button size="sm" kind="danger" onClick={() => del(`/studies/${r.id}`).then(load).catch(fail)}>Delete for good</Button><Button size="sm" onClick={() => setKill(null)}>Keep</Button></> : <Button size="sm" onClick={() => setKill(r.id)}>Delete</Button>}</div></Card>)}</section>)}
    {open && <Dialog title="New repertoire" onClose={() => setOpen(false)}><div className="stack"><Field label="Title"><input autoFocus value={title} maxLength={120} placeholder="e.g. Italian Game" onChange={e => setTitle(e.target.value)} /></Field><Field label="Folder" hint="Optional"><input value={folder} maxLength={60} onChange={e => setFolder(e.target.value)} /></Field><Field label="You play"><Segmented label="You play" value={color} onChange={setColor} options={[['w', 'White'], ['b', 'Black']]} /></Field>
      <Button kind="primary" disabled={!title.trim()} onClick={() => post('/studies', { kind: 'repertoire', title: title.trim(), folder, color, tree: { k: [] } }).then(s => nav(`/study/${s.id}`)).catch(fail)}>Create</Button></div></Dialog>}
    {dev && <Dialog title={`${dev.r.title} in your games`} wide onClose={() => setDev(null)}><div className="stack">
      {dev.games ? <><p>You followed this repertoire in {dev.games} games.</p><WDL w={dev.score[0]} d={dev.score[1]} l={dev.score[2]} /></> : <p>None of your {dev.r.color === 'w' ? 'White' : 'Black'} games followed this repertoire yet.</p>}
      <h3>Where you left it</h3>{dev.mine.length ? <ul className="list">{dev.mine.map((d: any, i: number) => <li key={i}><span>You played <b>{d.played}</b> instead of <b>{d.book.join(' or ')}</b>, {d.count} time{d.count > 1 ? 's' : ''}</span><Link to={`/analysis?game=${d.games[0].id}&ply=${(+d.fen.split(' ')[5] - 1) * 2 + (d.fen.includes(' b ') ? 1 : 0)}`}>Show</Link></li>)}</ul> : <p className="muted">No mistakes against this repertoire.</p>}
      <h3>Replies it does not cover</h3>{dev.gaps.length ? <ul className="list">{dev.gaps.map((d: any, i: number) => <li key={i}><span>Opponents played <b>{d.played}</b>, {d.count} time{d.count > 1 ? 's' : ''}</span><Link to={`/analysis?fen=${encodeURIComponent(d.fen)}`}>Explore</Link></li>)}</ul> : <p className="muted">No gaps found.</p>}</div></Dialog>}
  </div>
}
