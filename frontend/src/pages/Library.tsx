import { ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { MiniBoard, loadBoardImage } from '../board/Board'
import { NavButtons } from '../components/analysis'
import { Button, Dialog, Empty, Field, Loading, Page, Pager, Segmented, tcText, when, groupBy } from '../components/ui'
import { del, get, post, qs } from '../lib/api'
import { START, lineText } from '../lib/chess'
import { copyPgn, downloadPgn } from '../lib/notation'
import { fail, toast, useStore } from '../lib/store'
import { fenAt, nodeAt, tail } from '../lib/tree'

export function ResultTag({ g }: { g: any }) {
  const mine = g.my_color === 'w' || g.my_color === 'b', r = g.result === '1/2-1/2' ? 'd' : g.result === '*' ? 'x' : !mine ? 'n' : (g.result === '1-0') === (g.my_color === 'w') ? 'w' : 'l'
  return <span className={`rtag ${r}`}>{{ w: 'Won', l: 'Lost', d: 'Draw', x: 'Open', n: g.result }[r]}</span>
}
type Tab = 'games' | 'studies' | 'masters'
export function Library() {
  const [q, setQ] = useSearchParams(), tab = (q.get('tab') ?? 'games') as Tab
  return <Page title="Library" actions={<Segmented<Tab> label="Section" value={tab} onChange={t => setQ({ tab: t })} options={[['games', 'My games'], ['studies', 'Saved studies'], ['masters', 'Master games']]} />}>{tab === 'games' ? <Games /> : tab === 'studies' ? <Studies /> : <Masters />}</Page>
}
function Games() {
  const [q, setQ] = useSearchParams(), nav = useNavigate(), [d, setD] = useState<any>(null), [page, setPage] = useState(0), [f, setF] = useState({ q: '', result: '', tc: '', color: '', kind: '', reviewed: '' }), [imp, setImp] = useState(!!q.get('import')), [sel, setSel] = useState<Set<string>>(new Set()), [sure, setSure] = useState(false)
  const load = () => get('/games?' + qs({ ...f, page })).then(setD).catch(fail)
  useEffect(() => { const h = setTimeout(load, f.q ? 250 : 0); return () => clearTimeout(h) }, [page, JSON.stringify(f)])
  const pick = (k: keyof typeof f, label: string, opts: [string, string][]) => <select aria-label={label} value={f[k]} onChange={e => { setPage(0); setF({ ...f, [k]: e.target.value }) }}><option value="">{label}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
  const each = async (fn: (id: string) => Promise<unknown>, done: string) => { try { for (const id of sel) await fn(id); toast(done); setSel(new Set()); setSure(false); void load() } catch (e) { fail(e); void load() } }
  return <>
    <div className="filters"><input type="search" placeholder="Player, opening or event" aria-label="Search games" value={f.q} onChange={e => { setPage(0); setF({ ...f, q: e.target.value }) }} />
      {pick('result', 'Any result', [['win', 'Won'], ['draw', 'Drawn'], ['loss', 'Lost']])}{pick('color', 'Either colour', [['w', 'White'], ['b', 'Black']])}{pick('tc', 'Any time control', ['bullet', 'blitz', 'rapid', 'classical', 'unlimited'].map(x => [x, x[0].toUpperCase() + x.slice(1)]))}{pick('kind', 'Any source', [['engine', 'Stockfish'], ['lan', 'Friends'], ['local', 'Pass and play'], ['import', 'Imported']])}{pick('reviewed', 'Reviewed or not', [['yes', 'Reviewed'], ['no', 'Not reviewed']])}
      <span className="grow" /><Button kind="primary" onClick={() => setImp(true)}>Import games</Button><a className="btn plain" href="/api/games/export.pgn" download>Export all</a></div>
    {sel.size > 0 && <div className="callout row"><p>{sel.size} selected</p><Button size="sm" kind="primary" onClick={() => void each(id => post(`/games/${id}/review`, { level: 'standard' }), 'Reviews queued. They run one at a time in the background.')}>Review them</Button>{sure ? <><Button size="sm" kind="danger" onClick={() => void each(id => del(`/games/${id}`), 'Games deleted.')}>Delete {sel.size} for good</Button><Button size="sm" onClick={() => setSure(false)}>Keep them</Button></> : <Button size="sm" onClick={() => setSure(true)}>Delete</Button>}<Button size="sm" onClick={() => setSel(new Set())}>Clear</Button></div>}
    {!d ? <Loading /> : !d.games.length ? <Empty title={Object.values(f).some(Boolean) ? 'No games match these filters' : 'No games yet'}><p>Games you play are saved here. You can also import a PGN file, or your games from Lichess or Chess.com.</p></Empty> : <div className="tablewrap"><table className="games"><thead><tr><th><input type="checkbox" aria-label="Select all on this page" checked={d.games.every((g: any) => sel.has(g.id))} onChange={e => setSel(e.target.checked ? new Set(d.games.map((g: any) => g.id)) : new Set())} /></th><th>Result</th><th>Players</th><th>Opening</th><th>Time</th><th>Accuracy</th><th>Date</th></tr></thead><tbody>
      {d.games.map((g: any) => <tr key={g.id} onClick={e => { if (!(e.target as HTMLElement).closest('a,input')) nav(`/review/${g.id}`) }}><td><input type="checkbox" aria-label={`Select ${g.white} vs ${g.black}`} checked={sel.has(g.id)} onChange={() => { const s = new Set(sel); if (!s.delete(g.id)) s.add(g.id); setSel(s) }} /></td><td><ResultTag g={g} /></td>
        <td><Link to={`/review/${g.id}`}><span className={g.my_color === 'w' ? 'me' : ''}>{g.white}</span> <small>{g.white_elo}</small><br /><span className={g.my_color === 'b' ? 'me' : ''}>{g.black}</span> <small>{g.black_elo}</small></Link></td><td>{g.eco ? <><b>{g.eco}</b> {g.opening}</> : <span className="muted">{g.variant === 'chess960' ? 'Chess960' : ''}</span>}</td><td>{tcText(g.tc_initial, g.tc_increment)}</td>
        <td className="num">{g.accuracy ? (g.my_color === 'n' ? `${g.accuracy.w} / ${g.accuracy.b}` : `${g.accuracy[g.my_color]}%`) : g.review_status === 'queued' ? 'Waiting' : g.review_status === 'running' ? `${Math.round(g.review_progress * 100)}%…` : ''}</td><td>{when(g.played_at)}</td></tr>)}</tbody></table></div>}
    {d && <Pager page={page} total={d.total} size={25} onPage={setPage} />}
    {imp && <ImportDialog onClose={() => { setImp(false); setQ({}) }} done={() => { setPage(0); void load() }} />}
  </>
}
function ImportDialog({ onClose, done }: { onClose: () => void; done: () => void }) {
  const user = useStore(s => s.user)!, [src, setSrc] = useState<'pgn' | 'lichess' | 'chesscom'>('pgn'), [text, setText] = useState(''), [names, setNames] = useState(''), [name, setName] = useState(''), [count, setCount] = useState(50), [busy, setBusy] = useState(false), [res, setRes] = useState<any>(null), [err, setErr] = useState('')
  const go = async () => { setBusy(true); setErr(''); try { setRes(src === 'pgn' ? await post('/games/import', { pgn: text, names: names.split(',').map(s => s.trim()).filter(Boolean) }) : await post('/import', { site: src, username: name.trim(), count })); done() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) } }
  const reviewAll = async () => { try { for (const id of res.ids.slice(0, 20)) await post(`/games/${id}/review`, { level: 'quick' }); toast('Reviews queued.'); onClose() } catch (e) { fail(e) } }
  return <Dialog title="Import games" onClose={onClose}><div className="stack">{res ? <><p><b>{res.added}</b> games imported.{res.duplicates ? ` ${res.duplicates} were already here.` : ''}</p>{res.errors.length > 0 && <details><summary>{res.errors.length} could not be read</summary><ul>{res.errors.map((e: string, i: number) => <li key={i}>{e}</li>)}</ul></details>}
    <p>Review your games to get exercises from your mistakes and see your weaknesses. A quick review takes about 30 seconds per game.</p><div className="btn-row">{res.ids.length > 0 && <Button kind="primary" onClick={() => void reviewAll()}>Quick review {Math.min(20, res.ids.length)} games</Button>}<Button onClick={onClose}>Done</Button></div></> : <>
    <Segmented label="Import from" value={src} onChange={setSrc} options={[['pgn', 'PGN'], ['lichess', 'Lichess'], ['chesscom', 'Chess.com']]} />
    {src === 'pgn' ? <><Field label="PGN file"><input type="file" accept=".pgn,text/plain" onChange={async e => { const f = e.target.files?.[0]; if (f) setText(await f.text()) }} /></Field><Field label="Or paste PGN text"><textarea rows={6} spellCheck={false} value={text.length > 60000 ? `${text.slice(0, 2000)}\n…` : text} onChange={e => setText(e.target.value)} /></Field><Field label="Your names in these games" hint={`Separate with commas. ${user.username} is always recognised.`}><input value={names} onChange={e => setNames(e.target.value)} /></Field></>
      : <div className="row-fields"><Field label="Username"><input value={name} autoCapitalize="none" onChange={e => setName(e.target.value)} /></Field><Field label="Most recent games"><select value={count} onChange={e => setCount(+e.target.value)}>{[20, 50, 100, 200, 500].map(n => <option key={n}>{n}</option>)}</select></Field></div>}
    {src !== 'pgn' && <p className="muted small">Needs an internet connection. The username is sent to the site; imported games are then stored here.</p>}{err && <p className="error" role="alert">{err}</p>}
    <Button kind="primary" disabled={busy || (src === 'pgn' ? !text.trim() : name.trim().length < 2)} onClick={() => void go()}>{busy ? 'Importing…' : 'Import'}</Button></>}</div></Dialog>
}
function Studies() {
  const [list, setList] = useState<any[] | null>(null), [kill, setKill] = useState<number | null>(null), [show, setShow] = useState<number | null>(null), load = () => get('/studies').then((l: any[]) => setList(l.filter(s => s.kind !== 'repertoire'))).catch(fail)
  useEffect(() => { void load() }, [])
  if (!list) return <Loading />
  if (!list.length) return <Empty title="No saved studies"><p>Save an analysis or a position from the analysis board to keep it here.</p><Link className="btn primary" to="/analysis">Open the analysis board</Link></Empty>
  return <>{show !== null && <StudyDialog key={show} id={show} onClose={() => setShow(null)} />}{groupBy(list, s => s.folder || 'Unsorted').map(([f, xs]) => <section key={f}><h2>{f}</h2><div className="endgames">{xs!.map(s => <div key={s.id} className="card"><Link to={`/study/${s.id}`} onClick={e => { if (!e.ctrlKey && !e.metaKey && !e.shiftKey) { e.preventDefault(); setShow(s.id) } }}><MiniBoard fen={s.fen} /><b>{s.title}</b></Link><small>{s.size || s.kind !== 'position' ? `${s.size} moves` : 'Position'}, {when(s.updated_at)}</small>{kill === s.id ? <div className="btn-row"><Button size="sm" kind="danger" onClick={() => del(`/studies/${s.id}`).then(load).catch(fail)}>Delete for good</Button><Button size="sm" onClick={() => setKill(null)}>Keep</Button></div> : <button type="button" className="textlink" onClick={() => setKill(s.id)}>Delete</button>}</div>)}</div></section>)}</>
}
/** A look at a saved study before opening it. A study of a set-up position starts there; one of a whole game shows how it ended. */
function StudyDialog({ id, onClose }: { id: number; onClose: () => void }) {
  const [s, setS] = useState<any>(null), [ply, setPly] = useState(0)
  useEffect(() => { let live = true; Promise.all([get(`/studies/${id}`), loadBoardImage()]).then(([x]) => { if (live) { setS(x); setPly(x.tree.fen ? 0 : tail(x.tree, []).length) } }).catch(e => { if (live) { fail(e); onClose() } }); return () => { live = false } }, [id])
  if (!s) return null // the dialog opens once, with everything in it
  const start = s.tree.fen ?? START, line = tail(s.tree, []), path = line.slice(0, ply), comment = nodeAt(s.tree, path)?.c, doc = { tree: s.tree, fen: start, variant: s.tree.variant, title: s.title }
  return <Dialog whole title={s.title} onClose={onClose}><div className="stack study-look">
    <MiniBoard eager fen={fenAt(start, path)} orientation={s.color ?? (start.split(' ')[1] === 'b' ? 'b' : 'w')} lastMove={path.at(-1)} />
    {line.length > 0 && <NavButtons onFirst={() => setPly(0)} onPrev={() => setPly(Math.max(0, ply - 1))} onNext={() => setPly(Math.min(line.length, ply + 1))} onLast={() => setPly(line.length)}><span className="muted">{ply ? lineText(fenAt(start, path.slice(0, -1)), path.slice(-1)) : 'Start'}</span></NavButtons>}
    {comment && <p>{comment}</p>}{s.note && <p className="muted">{s.note}</p>}
    <div className="btn-row"><Link className="btn primary" to={`/study/${s.id}${ply ? `?ply=${ply}` : ''}`}>Analyse <ExternalLink size={17} /></Link><Button onClick={() => void copyPgn(doc).catch(fail)}>Copy PGN</Button><Button onClick={() => void downloadPgn(doc).catch(fail)}>Export PGN</Button></div></div></Dialog>
}
function Masters() {
  const [q, setQ] = useState(''), [famous, setFamous] = useState(true), [page, setPage] = useState(0), [d, setD] = useState<any>(null)
  useEffect(() => { const h = setTimeout(() => get('/openings/library?' + qs({ q, famous: famous && !q, page })).then(setD).catch(fail), q ? 250 : 0); return () => clearTimeout(h) }, [q, famous, page])
  return <><div className="filters"><input type="search" placeholder="Player, event, opening or year" aria-label="Search master games" value={q} onChange={e => { setPage(0); setQ(e.target.value) }} /><Segmented label="Collection" value={famous && !q ? 'f' : 'a'} onChange={v => { setPage(0); setQ(''); setFamous(v === 'f') }} options={[['f', 'Classics'], ['a', 'All games']]} /></div>
    {!d ? <Loading /> : !d.games.length ? <Empty title="No games found" /> : <div className="tablewrap"><table className="games"><thead><tr><th>Players</th><th>Event</th><th>Opening</th><th>Result</th><th></th></tr></thead><tbody>{d.games.map((g: any) => <tr key={g.id}><td>{g.famous && <><b>{g.famous}</b><br /></>}{g.white} <small>{g.white_elo}</small> vs {g.black} <small>{g.black_elo}</small></td><td>{g.event}{g.year && `, ${g.year}`}</td><td>{g.eco && <b>{g.eco}</b>} {g.opening}</td><td>{g.result.replace(/1\/2/g, '½')}</td><td className="nowrap"><Link to={`/analysis?lib=${g.id}`}>Open</Link> · <Link to={`/guess/${g.id}`}>Guess the move</Link></td></tr>)}</tbody></table></div>}
    {d && <Pager page={page} total={d.total} size={30} onPage={setPage} />}<p className="muted small">Tournament games come from Lichess broadcasts (CC BY-SA 4.0).</p></>
}
