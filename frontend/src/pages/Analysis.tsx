import { Redo2, Undo2 } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { EnginePanel, Explain, MoveTree, NavButtons, useKeys } from '../components/analysis'
import { Explorer } from '../components/Explorer'
import { Stage } from '../components/Stage'
import { Button, Dialog, Field, IconBtn, Loading, Segmented } from '../components/ui'
import { copy, download, get, post, put } from '../lib/api'
import { START, nullMoveFen, status, turnOf, validFen, type Color, type Variant } from '../lib/chess'
import { useEngine } from '../lib/engine'
import { useMoveBadge } from '../lib/classify'
import { playSound, soundFor } from '../lib/sound'
import { fail, toast, useStore } from '../lib/store'
import { NAGS, add, fenAt, fromMoves, nodeAt, promote, remove, tail, update, type Node, type Path } from '../lib/tree'
import { ShareBtn } from './Review'

type Doc = { tree: Node; fen: string; variant: Variant; original: string[] | null; title: string; orientation: Color; game?: any; study?: any; headers: Record<string, unknown>; path?: Path; draft?: boolean }
const blank = (fen = START): Doc => ({ tree: { k: [] }, fen, variant: 'standard', original: null, title: 'Analysis', orientation: turnOf(fen), headers: {} })

// The free analysis board survives moving around the app and reloading, in this browser tab.
const DRAFT = 'analysis-draft'
const loadDraft = (): Doc => { try { const d = JSON.parse(sessionStorage.getItem(DRAFT) ?? 'null'); if (d) return { ...blank(d.fen), ...d, draft: true } } catch { /* start fresh */ } return { ...blank(), draft: true } }

export function Analysis() {
  const { sid } = useParams(), [q] = useSearchParams(), [doc, setDoc] = useState<Doc | null>(null), nav = useNavigate()
  const key = `${sid ?? ''}|${q.get('game') ?? ''}|${q.get('lib') ?? ''}|${q.get('fen') ?? ''}`
  useEffect(() => {
    setDoc(null)
    const g = q.get('game'), lib = q.get('lib'), fen = q.get('fen')
    const bad = (e: unknown) => { fail(e); setDoc(blank()) }
    if (sid) get(`/studies/${sid}`).then(s => { const f = s.tree.fen ?? START; setDoc({ tree: s.tree, fen: f, variant: s.tree.variant ?? 'standard', original: null, title: s.title, orientation: s.color ?? turnOf(f), study: s, headers: {} }) }).catch(e => { fail(e); nav('/library?tab=studies') })
    else if (g) get(`/games/${g}`).then(x => setDoc({ tree: x.tree ?? fromMoves(x.moves, x.initial_fen), fen: x.initial_fen, variant: x.variant, original: x.moves, title: `${x.white} vs ${x.black}`, orientation: x.my_color === 'b' ? 'b' : 'w', game: x, headers: { White: x.white, Black: x.black, Result: x.result, Event: x.event } })).catch(bad)
    else if (lib) get(`/openings/library/${lib}`).then(x => { const mv = x.moves.split(' '); setDoc({ tree: fromMoves(mv, START), fen: START, variant: 'standard', original: mv, title: x.famous ?? `${x.white} vs ${x.black}`, orientation: 'w', headers: { White: x.white, Black: x.black, Result: x.result, Event: x.event, Date: x.year } }) }).catch(bad)
    else setDoc(fen && !validFen(fen) ? blank(fen) : loadDraft())
  }, [key])
  return doc ? <Workspace key={key} doc={doc} startPly={+(q.get('ply') ?? 0)} onOpen={setDoc} /> : <Loading what="Opening the board" />
}

function Workspace({ doc, startPly, onOpen }: { doc: Doc; startPly: number; onOpen: (d: Doc) => void }) {
  const nav = useNavigate(), prefs = useStore(s => s.prefs), rep = doc.study?.kind === 'repertoire'
  const [tree, setTree] = useState(doc.tree), [path, setPath] = useState<Path>(doc.path ?? (doc.original ?? []).slice(0, startPly)), [undoS, setUndo] = useState<[Node, Path][]>([]), [redoS, setRedo] = useState<[Node, Path][]>([])
  const [on, setOn] = useState(!rep), [tab, setTab] = useState<'moves' | 'explorer' | 'position'>(rep ? 'explorer' : 'moves'), [flip, setFlip] = useState(false), [hover, setHover] = useState<string | null>(null), [threat, setThreat] = useState(false)
  const [ex, setEx] = useState<any>(null), [busy, setBusy] = useState(false), [info, setInfo] = useState<any>(null), [dlg, setDlg] = useState<'save' | 'open' | null>(null), [state, setState] = useState<'saved' | 'dirty' | 'saving'>('saved')
  const fen = fenAt(doc.fen, path), node = nodeAt(tree, path)!, end = useMemo(() => status(fen).end, [fen])
  const canThreat = !useMemo(() => status(fen).check, [fen]) && !end
  const engineFen = threat && canThreat ? nullMoveFen(fen) : fen
  const { ev, last, deeper } = useEngine(engineFen, doc.variant, on, prefs.engineLines)
  const badge = useMoveBadge(on && !threat, path.length ? fenAt(doc.fen, path.slice(0, -1)) : undefined, path.at(-1), doc.variant)
  const change = (t: Node, p: Path = path) => { if (t !== tree) { setUndo(u => [...u.slice(-99), [tree, path]]); setRedo([]); setTree(t); setState('dirty') } setPath(p) }
  const playUci = (u: string) => { const r = add(tree, path, u, fen); if (r) { change(r[0], r[1]); const n = nodeAt(r[0], r[1]); playSound(soundFor(n?.s ?? '')) } }
  const playLine = (us: string[]) => { if (threat) return; let t = tree, p = path; for (const u of us) { const r = add(t, p, u, fenAt(doc.fen, p)); if (!r) break; [t, p] = r } change(t, p) }
  const step = (d: number) => { if (d < 0) setPath(path.slice(0, -1)); else if (node.k[0]) { setPath([...path, node.k[0].u!]); playSound(soundFor(node.k[0].s!)) } }
  const undo = () => { const u = undoS.at(-1); if (u) { setRedo(r => [...r, [tree, path]]); setUndo(undoS.slice(0, -1)); setTree(u[0]); setPath(u[1]); setState('dirty') } }
  const redo = () => { const r = redoS.at(-1); if (r) { setUndo(u => [...u, [tree, path]]); setRedo(redoS.slice(0, -1)); setTree(r[0]); setPath(r[1]); setState('dirty') } }
  const edit = (f: (n: Node) => Node) => change(update(tree, path, f))
  // How far the current line still follows the game as played.
  const common = doc.original ? path.findIndex((u, i) => doc.original![i] !== u) : -1, off = doc.original && (common >= 0 || path.length > doc.original.length) ? (common >= 0 ? common : doc.original.length) : null
  const isOriginal = doc.original && off === null && path.length > 0

  useEffect(() => { setEx(null); setThreat(false) }, [path.join()])
  useEffect(() => { if (tab !== 'position') return; let live = true; setInfo(null); post('/analysis/position', { fen, variant: doc.variant }).then(x => { if (live) setInfo(x) }).catch(fail); return () => { live = false } }, [tab, fen])
  // Saved studies and repertoires save themselves shortly after each change.
  const latest = useRef(tree); latest.current = tree
  const save = async (t = latest.current) => { const s = doc.study; setState('saving'); try { await put(`/studies/${s.id}`, { kind: s.kind, title: s.title, folder: s.folder, color: s.color, note: s.note, tree: { ...t, fen: doc.fen === START ? undefined : doc.fen, variant: doc.variant === 'standard' ? undefined : doc.variant } }); setState(latest.current === t ? 'saved' : 'dirty') } catch (e) { setState('dirty'); fail(e) } }
  useEffect(() => { if (!doc.study || state !== 'dirty') return; const h = setTimeout(() => void save(), 900); return () => clearTimeout(h) }, [tree, state])
  useEffect(() => { if (doc.draft) try { sessionStorage.setItem(DRAFT, JSON.stringify({ tree, path, fen: doc.fen, variant: doc.variant, orientation: doc.orientation })) } catch { /* too large to keep */ } }, [tree, path, doc])
  const explainNow = async () => { setBusy(true); try { setEx(await post('/analysis/explain', { fen: fenAt(doc.fen, path.slice(0, -1)), uci: path.at(-1), variant: doc.variant, depth: 16 })) } catch (e) { fail(e) } finally { setBusy(false) } }
  const exportPgn = async () => { try { download('analysis.pgn', await post('/studies/pgn/export', { tree, fen: doc.fen, variant: doc.variant, headers: { Event: doc.title, ...doc.headers } })) } catch (e) { fail(e) } }
  useKeys({ ArrowLeft: () => step(-1), ArrowRight: () => step(1), Home: () => setPath([]), ArrowUp: () => setPath([]), End: () => setPath(tail(tree, path)), ArrowDown: () => setPath(tail(tree, path)), f: () => setFlip(!flip), 'mod+z': undo, 'mod+shift+z': redo, 'mod+y': redo, x: () => { if (canThreat) setThreat(!threat) }, ' ': () => setOn(!on), Escape: () => { if (node.sh?.length) edit(n => ({ ...n, sh: undefined })) } })
  const orient: Color = (doc.orientation === 'b') !== flip ? 'b' : 'w'
  const hints = hover ? [hover] : on && prefs.engineArrows && ev && !ev.over ? ev.lines.slice(0, threat ? 1 : 2).map(l => l.pv[0]).filter(Boolean) : []
  return <>
    <Stage score={threat ? null : ev?.lines[0] ?? (last?.fen === fen ? last.lines[0] : null)} showEval={prefs.evalBar && on} onFlip={() => setFlip(!flip)}
      board={{ fen, variant: doc.variant, orientation: orient, movable: 'both', onMove: playUci, lastMove: path.at(-1), badge, hints, keepShapes: !!doc.study, shapes: node.sh ?? [], onShapes: s => edit(n => ({ ...n, sh: s.length ? s : undefined })) }}
      tools={<><IconBtn label="Undo change (Ctrl+Z)" disabled={!undoS.length} onClick={undo}><Undo2 size={17} /></IconBtn><IconBtn label="Redo change (Ctrl+Y)" disabled={!redoS.length} onClick={redo}><Redo2 size={17} /></IconBtn></>}
      side={<>
        <div className="game-title"><div><b>{doc.title}</b>{doc.study && <span className="muted">{state === 'saved' ? 'Saved' : 'Saving…'}</span>}{doc.original && !doc.study && <span className="muted">Your changes here never alter the original game</span>}</div>{doc.study && <ShareBtn id={doc.study.id} kind="studies" />}</div>
        <EnginePanel ev={ev} on={on} setOn={setOn} deeper={deeper} fen={engineFen} variant={doc.variant} onPlay={playLine} onHover={setHover} />
        {off !== null && <div className="callout row"><p>You left the game after move {Math.ceil(off / 2)}.</p><Button size="sm" onClick={() => setPath(path.slice(0, off))}>Return to the game</Button></div>}
        <Segmented label="Panel" value={tab} onChange={setTab} options={[['moves', 'Moves'], ['explorer', 'Openings'], ['position', 'Position']]} />
        {tab === 'explorer' && <Explorer fen={fen} onPlay={playUci} onHover={setHover} color={doc.study?.color} />}
        {tab === 'position' && <div className="insight">
          {canThreat && <Button size="sm" onClick={() => setThreat(!threat)} aria-pressed={threat}>{threat ? 'Hide the threat' : 'Show the threat with the engine (X)'}</Button>}
          {info ? <>{info.threat && <p>If the side to move passed, the opponent would play {info.threat.text}.</p>}
            {(['w', 'b'] as const).map(c => <div key={c}><h3>{c === 'w' ? 'White' : 'Black'}</h3>{info.weaknesses[c].length ? <ul>{info.weaknesses[c].map((w: any, i: number) => <li key={i}>{w.text}</li>)}</ul> : <p className="muted">No structural weaknesses found.</p>}{info.plans[c].length > 0 && <p>Possible plans: {info.plans[c].join('; ')}.</p>}</div>)}
            <p className="muted small">Weaknesses are read from the board. Plans are an interpretation of the pawn structure, not engine output.</p></> : <Loading />}
        </div>}
        {(tab === 'moves' || rep) && <>
          <MoveTree tree={tree} path={path} onGo={setPath} fen={doc.fen} original={doc.original?.length} />
          {ex && <Explain e={ex.explain} cls={ex.cls} />}
        </>}
        <NavButtons onFirst={() => setPath([])} onPrev={() => step(-1)} onNext={() => step(1)} onLast={() => setPath(tail(tree, path))}>
          {path.length > 0 && <Button size="sm" disabled={busy} onClick={() => void explainNow()}>{busy ? 'Thinking…' : `Explain ${node.s}`}</Button>}</NavButtons>
        {(tab === 'moves' || rep) && <div className="annot">
          <textarea rows={2} placeholder={path.length ? `Comment on ${node.s}` : 'Comment on the starting position'} aria-label="Comment" value={node.c ?? ''} onChange={e => setTreeComment(e.target.value)} />
          {path.length > 0 && <div className="btn-row tight">{Object.entries(NAGS).map(([k, g]) => <button type="button" key={k} className={`nag ${node.n?.includes(+k) ? 'on' : ''}`} aria-pressed={node.n?.includes(+k)} onClick={() => edit(n => ({ ...n, n: n.n?.includes(+k) ? undefined : [+k] }))}>{g}</button>)}<span className="grow" />
            <Button size="sm" onClick={() => edit(n => ({ ...n, imp: n.imp ? undefined : true }))}>{node.imp ? 'Unmark' : 'Mark important'}</Button>
            {nodeAt(tree, path.slice(0, -1))!.k[0]?.u !== path.at(-1) && <Button size="sm" onClick={() => change(promote(tree, path))}>Make main line</Button>}
            {!isOriginal && <Button size="sm" onClick={() => change(remove(tree, path), path.slice(0, -1))}>Delete from here</Button>}</div>}
        </div>}
        <div className="btn-row">
          {!doc.study && <Button kind="primary" onClick={() => setDlg('save')}>Save</Button>}
          {rep && <Button kind="primary" onClick={() => nav(`/openings/drill?study=${doc.study.id}`)}>Practise</Button>}
          <Button onClick={() => setDlg('open')}>Open FEN or PGN</Button>{doc.draft && tree.k.length > 0 && <Button onClick={() => { change({ k: [] }, []) }}>Clear board</Button>}<Button onClick={() => void exportPgn()}>Export PGN</Button><Button onClick={async () => toast((await copy(fen)) ? 'FEN copied.' : fen)}>Copy FEN</Button>
        </div>
      </>} />
    {dlg === 'save' && <SaveDialog doc={doc} tree={tree} fen={fen} onClose={() => setDlg(null)} />}
    {dlg === 'open' && <OpenDialog onClose={() => setDlg(null)} onOpen={d => { setDlg(null); onOpen({ ...d, draft: doc.draft }); setTree(d.tree); setPath([]); setUndo([]); setRedo([]) }} />}
  </>
  function setTreeComment(c: string) { const t = update(tree, path, n => ({ ...n, c: c || undefined })); setTree(t); setState('dirty') }
}

function SaveDialog({ doc, tree, fen, onClose }: { doc: Doc; tree: Node; fen: string; onClose: () => void }) {
  const nav = useNavigate(), [kind, setKind] = useState<'analysis' | 'position' | 'repertoire'>('analysis'), [title, setTitle] = useState(doc.title), [folder, setFolder] = useState(''), [color, setColor] = useState<Color>('w'), [note, setNote] = useState(''), [folders, setFolders] = useState<string[]>([])
  useEffect(() => { get('/studies').then((s: any[]) => setFolders([...new Set(s.map(x => x.folder).filter(Boolean))])).catch(() => {}) }, [])
  const okRep = doc.fen === START && doc.variant === 'standard'
  const save = async () => {
    try {
      const t = kind === 'position' ? { k: [], fen, variant: doc.variant === 'standard' ? undefined : doc.variant } : { ...tree, fen: doc.fen === START ? undefined : doc.fen, variant: doc.variant === 'standard' ? undefined : doc.variant }
      const s = await post('/studies', { kind, title: title.trim() || 'Untitled', folder, color: kind === 'repertoire' ? color : null, note, game_id: doc.game?.id ?? null, tree: t })
      toast('Saved.'); nav(`/study/${s.id}`)
    } catch (e) { fail(e) }
  }
  return <Dialog title="Save" onClose={onClose}><div className="stack">
    <Segmented label="What to save" value={kind} onChange={setKind} options={[['analysis', 'Whole analysis'], ['position', 'This position'], ...(okRep ? [['repertoire', 'Repertoire'] as ['repertoire', string]] : [])]} />
    <Field label="Title"><input value={title} maxLength={120} onChange={e => setTitle(e.target.value)} autoFocus /></Field>
    <Field label="Folder" hint="Optional"><input value={folder} list="folders" maxLength={60} onChange={e => setFolder(e.target.value)} /><datalist id="folders">{folders.map(f => <option key={f} value={f} />)}</datalist></Field>
    {kind === 'repertoire' && <Field label="You play"><Segmented label="You play" value={color} onChange={setColor} options={[['w', 'White'], ['b', 'Black']]} /></Field>}
    <Field label="Note"><textarea rows={3} value={note} onChange={e => setNote(e.target.value)} /></Field>
    <Button kind="primary" onClick={() => void save()}>Save</Button></div></Dialog>
}
function OpenDialog({ onClose, onOpen }: { onClose: () => void; onOpen: (d: Doc) => void }) {
  const [text, setText] = useState(''), [games, setGames] = useState<any[]>([]), [err, setErr] = useState('')
  const make = (g: any): Doc => ({ tree: g.tree, fen: g.initial_fen, variant: g.variant, original: g.moves, title: `${g.white} vs ${g.black}`, orientation: 'w', headers: { White: g.white, Black: g.black, Result: g.result, Event: g.event } })
  const open = async () => { setErr(''); const t = text.trim(); if (!t) return; if (!t.includes('\n') && t.split('/').length === 8) { const b = validFen(t); return b ? setErr(b) : onOpen(blank(t)) }
    try { const r = await post('/studies/pgn/parse', { pgn: t }); if (r.length === 1) onOpen(make(r[0])); else setGames(r) } catch (e) { setErr((e as Error).message) } }
  return <Dialog title="Open a position or game" onClose={onClose}><div className="stack">
    {games.length ? <><p>{games.length} games found. Choose one:</p><ul className="list scroll">{games.map((g, i) => <li key={i}><button type="button" className="textlink" onClick={() => onOpen(make(g))}>{g.white} vs {g.black}</button><span className="muted">{g.result}</span></li>)}</ul></> : <>
      <Field label="FEN or PGN"><textarea rows={8} spellCheck={false} value={text} onChange={e => setText(e.target.value)} autoFocus /></Field>
      <Field label="Or choose a PGN file"><input type="file" accept=".pgn,text/plain" onChange={async e => { const f = e.target.files?.[0]; if (f) setText(await f.text()) }} /></Field>
      {err && <p className="error" role="alert">{err}</p>}<Button kind="primary" onClick={() => void open()}>Open</Button></>}</div></Dialog>
}
