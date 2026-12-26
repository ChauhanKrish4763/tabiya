import { Redo2, Undo2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { EnginePanel, Explain, MoveTree, NavButtons, useKeys } from '../components/analysis'
import { Explorer } from '../components/Explorer'
import { FolderPick } from '../components/FolderPick'
import { Stage } from '../components/Stage'
import { Button, Dialog, Empty, Field, IconBtn, Loading, Segmented, when } from '../components/ui'
import { copy, get, post, put } from '../lib/api'
import { START, nullMoveFen, status, turnOf, validFen, type Color, type Variant } from '../lib/chess'
import { goodMoves, useEngine } from '../lib/engine'
import { useMoveBadge } from '../lib/classify'
import { copyPgn, downloadPgn } from '../lib/notation'
import { playSound, soundFor } from '../lib/sound'
import { fail, toast, useStore } from '../lib/store'
import { NAGS, add, fenAt, fromMoves, nodeAt, promote, remove, tail, update, type Node, type Path } from '../lib/tree'
import { ShareBtn } from './Review'

type Doc = { tree: Node; fen: string; variant: Variant; original: string[] | null; title: string; orientation: Color; game?: any; study?: any; headers: Record<string, unknown>; path?: Path; draft?: boolean; /** A study's tree as stored, when `tree` holds changes that are not saved yet. */ saved?: Node }
const blank = (fen = START): Doc => ({ tree: { k: [] }, fen, variant: 'standard', original: null, title: 'Analysis', orientation: turnOf(fen), headers: {} })

// The free analysis board survives moving around the app and reloading, in this browser tab.
const DRAFT = 'analysis-draft'
const loadDraft = (): Doc => { try { const d = JSON.parse(sessionStorage.getItem(DRAFT) ?? 'null'); if (d) return { ...blank(d.fen), ...d, draft: true } } catch { /* start fresh */ } return { ...blank(), draft: true } }
const keep = (key: string, v: unknown) => { try { sessionStorage.setItem(key, JSON.stringify(v)); return true } catch { return false /* too large to keep */ } }
const keepDraft = ({ tree, path, fen, variant, orientation, title, headers, original }: Doc) => keep(DRAFT, { tree, path, fen, variant, orientation, title, headers, original })
// So do changes to a saved study, until they are saved or discarded.
const unsaved = (id: number) => `${DRAFT}-${id}`
const loadUnsaved = (id: number): Node | null => { try { return JSON.parse(sessionStorage.getItem(unsaved(id)) ?? 'null') } catch { return null } }

export function Analysis() {
  const { sid } = useParams(), [q] = useSearchParams(), [open, setOpen] = useState<{ key: string; n: number; doc: Doc } | null>(null), nav = useNavigate()
  const key = `${sid ?? ''}|${q.get('game') ?? ''}|${q.get('lib') ?? ''}|${q.get('fen') ?? ''}`
  useEffect(() => {
    let live = true
    const setDoc = (doc: Doc) => { if (live) setOpen({ key, n: 0, doc }) }
    const g = q.get('game'), lib = q.get('lib'), fen = q.get('fen')
    const bad = (e: unknown) => { if (live) { fail(e); setDoc(blank()) } }
    if (sid) get(`/studies/${sid}`).then(s => { const f = s.tree.fen ?? START; const t = s.kind === 'repertoire' ? null : loadUnsaved(s.id); setDoc({ tree: t ?? s.tree, saved: s.tree, fen: f, variant: s.tree.variant ?? 'standard', original: null, title: s.title, orientation: s.color ?? turnOf(f), study: s, headers: {} }) }).catch(e => { if (live) { fail(e); nav('/library?tab=studies') } })
    else if (g) get(`/games/${g}`).then(x => {
      // `line`: moves tried in the review, starting after `ply`.
      let tree: Node = x.tree ?? fromMoves(x.moves, x.initial_fen), path: Path | undefined
      if (q.get('line')) { path = x.moves.slice(0, +(q.get('ply') ?? 0)) as Path; for (const u of q.get('line')!.split(',')) { const r = add(tree, path, u, fenAt(x.initial_fen, path)); if (!r) break; [tree, path] = r } }
      setDoc({ tree, path, fen: x.initial_fen, variant: x.variant, original: x.moves, title: `${x.white} vs ${x.black}`, orientation: x.my_color === 'b' ? 'b' : 'w', game: x, headers: { White: x.white, Black: x.black, Result: x.result, Event: x.event } }) }).catch(bad)
    else if (lib) get(`/openings/library/${lib}`).then(x => { const mv = x.moves.split(' '); setDoc({ tree: fromMoves(mv, START), fen: START, variant: 'standard', original: mv, title: x.famous ?? `${x.white} vs ${x.black}`, orientation: 'w', headers: { White: x.white, Black: x.black, Result: x.result, Event: x.event, Date: x.year } }) }).catch(bad)
    else setDoc(fen && !validFen(fen) ? blank(fen) : loadDraft())
    return () => { live = false }
  }, [key])
  return open?.key === key ? <Workspace key={`${key}|${open.n}`} doc={open.doc} startPly={+(q.get('ply') ?? 0)} onOpen={doc => setOpen({ key, n: open.n + 1, doc })} /> : <Loading what="Opening the board" />
}

function Workspace({ doc, startPly, onOpen }: { doc: Doc; startPly: number; onOpen: (d: Doc) => void }) {
  const nav = useNavigate(), prefs = useStore(s => s.prefs), rep = doc.study?.kind === 'repertoire'
  const [tree, setTree] = useState(doc.tree), [path, setPath] = useState<Path>(doc.path ?? (doc.original ?? tail(doc.tree, [])).slice(0, startPly)), [undoS, setUndo] = useState<[Node, Path][]>([]), [redoS, setRedo] = useState<[Node, Path][]>([])
  const [on, setOn] = useState(!rep), [tab, setTab] = useState<'moves' | 'explorer' | 'position'>(rep ? 'explorer' : 'moves'), [flip, setFlip] = useState(false), [hover, setHover] = useState<string | null>(null), [threat, setThreat] = useState(false)
  const [ex, setEx] = useState<any>(null), [busy, setBusy] = useState(false), [info, setInfo] = useState<any>(null), [dlg, setDlg] = useState<'save' | 'open' | 'import' | null>(null), [stored, setStored] = useState(doc.saved ?? doc.tree), [saving, setSaving] = useState(false)
  const dirty = !!doc.study && tree !== stored
  const fen = fenAt(doc.fen, path), node = nodeAt(tree, path)!, end = useMemo(() => status(fen).end, [fen])
  const canThreat = !useMemo(() => status(fen).check, [fen]) && !end
  const engineFen = threat && canThreat ? nullMoveFen(fen) : fen
  const { ev, last, deeper } = useEngine(engineFen, doc.variant, on, prefs.engineLines)
  const badge = useMoveBadge(on && !threat, path.length ? fenAt(doc.fen, path.slice(0, -1)) : undefined, path.at(-1), doc.variant)
  const change = (t: Node, p: Path = path) => { if (t !== tree) { setUndo(u => [...u.slice(-99), [tree, path]]); setRedo([]); setTree(t) } setPath(p) }
  const playUci = (u: string) => { const r = add(tree, path, u, fen); if (r) { change(r[0], r[1]); const n = nodeAt(r[0], r[1]); playSound(soundFor(n?.s ?? '')) } }
  const playLine = (us: string[]) => { if (threat) return; let t = tree, p = path; for (const u of us) { const r = add(t, p, u, fenAt(doc.fen, p)); if (!r) break; [t, p] = r } change(t, p) }
  const step = (d: number) => { if (d < 0) setPath(path.slice(0, -1)); else if (node.k[0]) { setPath([...path, node.k[0].u!]); playSound(soundFor(node.k[0].s!)) } }
  const undo = () => { const u = undoS.at(-1); if (u) { setRedo(r => [...r, [tree, path]]); setUndo(undoS.slice(0, -1)); setTree(u[0]); setPath(u[1]) } }
  const redo = () => { const r = redoS.at(-1); if (r) { setUndo(u => [...u, [tree, path]]); setRedo(redoS.slice(0, -1)); setTree(r[0]); setPath(r[1]) } }
  const edit = (f: (n: Node) => Node) => change(update(tree, path, f))
  // How far the current line still follows the game as played.
  const common = doc.original ? path.findIndex((u, i) => doc.original![i] !== u) : -1, off = doc.original && (common >= 0 || path.length > doc.original.length) ? (common >= 0 ? common : doc.original.length) : null
  const isOriginal = doc.original && off === null && path.length > 0

  useEffect(() => { setEx(null); setThreat(false) }, [path.join()])
  useEffect(() => { if (tab !== 'position') return; let live = true; setInfo(null); post('/analysis/position', { fen, variant: doc.variant }).then(x => { if (live) setInfo(x) }).catch(fail); return () => { live = false } }, [tab, fen])
  // Save writes over the opened study; anything not saved before becomes a new one.
  const save = async () => { const s = doc.study, t = tree; if (!s) return setDlg('save'); if (!dirty || saving) return; setSaving(true); try { await put(`/studies/${s.id}`, { kind: s.kind, title: s.title, folder: s.folder, color: s.color, note: s.note, tree: { ...t, fen: doc.fen === START ? undefined : doc.fen, variant: doc.variant === 'standard' ? undefined : doc.variant } }); setStored(t); if (!rep) toast('Saved.') } catch (e) { fail(e) } finally { setSaving(false) } }
  const discard = () => { let p = path; while (!nodeAt(stored, p)) p = p.slice(0, -1); change(stored, p) }
  // Repertoires save themselves shortly after each change, because practice uses the stored copy.
  useEffect(() => { if (!rep || !dirty || saving) return; const h = setTimeout(() => void save(), 900); return () => clearTimeout(h) }, [tree, stored, saving])
  useEffect(() => { if (!doc.study || rep) return; if (dirty) keep(unsaved(doc.study.id), tree); else sessionStorage.removeItem(unsaved(doc.study.id)) }, [tree, stored])
  useEffect(() => { if (!dirty) return; const h = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener('beforeunload', h); return () => removeEventListener('beforeunload', h) }, [dirty])
  useEffect(() => { if (doc.draft) keepDraft({ ...doc, tree, path }) }, [tree, path, doc])
  const explainNow = async () => { setBusy(true); try { setEx(await post('/analysis/explain', { fen: fenAt(doc.fen, path.slice(0, -1)), uci: path.at(-1), variant: doc.variant, depth: 16 })) } catch (e) { fail(e) } finally { setBusy(false) } }
  const openHere = (d: Doc) => { setDlg(null); if (doc.draft || !keepDraft(d)) onOpen({ ...d, draft: doc.draft }); else nav('/analysis') } // imports belong on the free board
  useKeys({ ArrowLeft: () => step(-1), ArrowRight: () => step(1), Home: () => setPath([]), ArrowUp: () => setPath([]), End: () => setPath(tail(tree, path)), ArrowDown: () => setPath(tail(tree, path)), f: () => setFlip(!flip), 'mod+z': undo, 'mod+shift+z': redo, 'mod+y': redo, 'mod+s': () => void save(), 'mod+shift+s': () => setDlg('save'), x: () => { if (canThreat) setThreat(!threat) }, ' ': () => setOn(!on), Escape: () => { if (node.sh?.length) edit(n => ({ ...n, sh: undefined })) } })
  const orient: Color = (doc.orientation === 'b') !== flip ? 'b' : 'w'
  const hints = hover ? [hover] : on && prefs.engineArrows && ev && !ev.over ? goodMoves(ev).slice(0, threat ? 1 : 2) : []
  return <>
    <Stage score={threat ? null : ev?.lines[0] ?? (last?.fen === fen ? last.lines[0] : null)} showEval={prefs.evalBar && on} onFlip={() => setFlip(!flip)}
      board={{ fen, variant: doc.variant, orientation: orient, movable: 'both', onMove: playUci, lastMove: path.at(-1), badge, hints, keepShapes: !!doc.study, shapes: node.sh ?? [], onShapes: s => edit(n => ({ ...n, sh: s.length ? s : undefined })) }}
      tools={<><IconBtn label="Undo change (Ctrl+Z)" disabled={!undoS.length} onClick={undo}><Undo2 size={17} /></IconBtn><IconBtn label="Redo change (Ctrl+Y)" disabled={!redoS.length} onClick={redo}><Redo2 size={17} /></IconBtn></>}
      side={<>
        <div className="game-title"><div><b>{doc.title}</b>{doc.study && <span className="muted">{saving || (rep && dirty) ? 'Saving…' : dirty ? 'Unsaved changes' : 'Saved'}</span>}{doc.original && !doc.study && <span className="muted">Your changes here never alter the original game</span>}</div>{doc.study && <ShareBtn id={doc.study.id} kind="studies" />}</div>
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
          {!rep && <Button kind="primary" title="Save (Ctrl+S)" disabled={saving || (!!doc.study && !dirty)} onClick={() => void save()}>Save</Button>}
          <Button title="Save as a new entry (Ctrl+Shift+S)" onClick={() => setDlg('save')}>Save as</Button>
          {!rep && dirty && !saving && <Button kind="ghost" onClick={discard}>Discard changes</Button>}
          {rep && <Button kind="primary" onClick={() => nav(`/openings/drill?study=${doc.study.id}`)}>Practise</Button>}
        </div>
        <div className="btn-row">
          <Button size="sm" onClick={() => setDlg('open')}>Open saved</Button><Button size="sm" onClick={() => setDlg('import')}>Import analysis</Button><Button size="sm" onClick={() => void copyPgn({ ...doc, tree }).catch(fail)}>Copy PGN</Button><Button size="sm" onClick={() => void downloadPgn({ ...doc, tree }).catch(fail)}>Export PGN</Button><Button size="sm" onClick={async () => toast((await copy(fen)) ? 'FEN copied.' : fen)}>Copy FEN</Button>
          {doc.draft && tree.k.length > 0 && <Button size="sm" onClick={() => { if (doc.title === blank().title) change({ k: [] }, []); else onOpen({ ...blank(), draft: true }) }}>Clear board</Button>}
        </div>
      </>} />
    {dlg === 'save' && <SaveDialog doc={doc} tree={tree} fen={fen} onClose={() => setDlg(null)} />}
    {dlg === 'open' && <SavedDialog current={doc.study?.id} onClose={() => setDlg(null)} />}
    {dlg === 'import' && <ImportDialog onClose={() => setDlg(null)} onOpen={openHere} />}
  </>
  function setTreeComment(c: string) { const t = update(tree, path, n => ({ ...n, c: c || undefined })); setTree(t) }
}

function SaveDialog({ doc, tree, fen, onClose }: { doc: Doc; tree: Node; fen: string; onClose: () => void }) {
  const nav = useNavigate(), [kind, setKind] = useState<'analysis' | 'position' | 'repertoire'>('analysis'), [title, setTitle] = useState(doc.title), [folder, setFolder] = useState<string>(doc.study?.folder ?? ''), [color, setColor] = useState<Color>(doc.study?.color ?? 'w'), [note, setNote] = useState<string>(doc.study?.note ?? '')
  const okRep = doc.fen === START && doc.variant === 'standard'
  const save = async () => {
    try {
      const t = kind === 'position' ? { k: [], fen, variant: doc.variant === 'standard' ? undefined : doc.variant } : { ...tree, fen: doc.fen === START ? undefined : doc.fen, variant: doc.variant === 'standard' ? undefined : doc.variant }
      const s = await post('/studies', { kind, title: title.trim() || 'Untitled', folder, color: kind === 'repertoire' ? color : null, note, game_id: doc.game?.id ?? doc.study?.game_id ?? null, tree: t })
      if (doc.study) sessionStorage.removeItem(unsaved(doc.study.id)) // the changes went into the new entry
      toast(`Saved as “${s.title}”.`); nav(`/study/${s.id}`)
    } catch (e) { fail(e) }
  }
  return <Dialog title="Save as" onClose={onClose}><div className="stack">
    <Segmented label="What to save" value={kind} onChange={setKind} options={[['analysis', 'Whole analysis'], ['position', 'This position'], ...(okRep ? [['repertoire', 'Repertoire'] as ['repertoire', string]] : [])]} />
    <Field label="Title"><input value={title} maxLength={120} onChange={e => setTitle(e.target.value)} autoFocus /></Field>
    <FolderPick value={folder} onChange={setFolder} />
    {kind === 'repertoire' && <Field label="You play"><Segmented label="You play" value={color} onChange={setColor} options={[['w', 'White'], ['b', 'Black']]} /></Field>}
    <Field label="Note"><textarea rows={3} value={note} onChange={e => setNote(e.target.value)} /></Field>
    <Button kind="primary" onClick={() => void save()}>Save</Button></div></Dialog>
}
function SavedDialog({ current, onClose }: { current?: number; onClose: () => void }) {
  const nav = useNavigate(), [list, setList] = useState<any[] | null>(null), [q, setQ] = useState('')
  useEffect(() => { get('/studies').then((l: any[]) => setList(l.sort((a, b) => b.updated_at - a.updated_at))).catch(e => { fail(e); onClose() }) }, [])
  if (!list) return null // opens once there is something to show
  const hits = list.filter(s => `${s.title} ${s.folder}`.toLowerCase().includes(q.trim().toLowerCase()))
  return <Dialog title="Open saved" onClose={onClose}><div className="stack">
    {!list.length ? <Empty title="Nothing saved yet"><p>Use Save to keep an analysis here.</p></Empty> : <>
      <Field label="Search"><input type="search" value={q} placeholder="Title or folder" onChange={e => setQ(e.target.value)} autoFocus /></Field>
      {hits.length ? <ul className="list scroll">{hits.map(s => <li key={s.id}><button type="button" className="textlink" onClick={() => { onClose(); if (s.id !== current) nav(`/study/${s.id}`) }}>{s.title}</button>
        <span className="muted small">{[s.id === current ? 'Open now' : s.folder, s.kind === 'repertoire' ? 'Repertoire' : s.size ? `${s.size} moves` : 'Position', when(s.updated_at)].filter(Boolean).join(', ')}</span></li>)}</ul> : <p className="muted">Nothing matches.</p>}</>}</div></Dialog>
}
function ImportDialog({ onClose, onOpen }: { onClose: () => void; onOpen: (d: Doc) => void }) {
  const [text, setText] = useState(''), [games, setGames] = useState<any[]>([]), [err, setErr] = useState('')
  const [busyBoard] = useState(() => loadDraft().tree.k.length > 0)
  // Without players it is somebody's analysis rather than a game that was played.
  const named = (g: any) => [g.white, g.black].some(x => x && x !== '?'), label = (g: any) => named(g) ? `${g.white} vs ${g.black}` : g.event && g.event !== '?' ? g.event : 'Imported analysis'
  const make = (g: any): Doc => ({ tree: g.tree, fen: g.initial_fen, variant: g.variant, original: named(g) && g.moves.length ? g.moves : null, title: label(g).slice(0, 120), orientation: named(g) ? 'w' : turnOf(g.initial_fen), headers: { White: g.white, Black: g.black, Result: g.result, Event: g.event } })
  const open = async () => { setErr(''); const t = text.trim(); if (!t) return; if (!t.includes('\n') && t.split('/').length === 8) { const b = validFen(t); return b ? setErr(b) : onOpen(blank(t)) }
    try { const r = await post('/studies/pgn/parse', { pgn: t }); if (r.length === 1) onOpen(make(r[0])); else setGames(r) } catch (e) { setErr((e as Error).message) } }
  return <Dialog title="Import analysis" onClose={onClose}><div className="stack">
    {games.length ? <><p>{games.length} games found. Choose one:</p><ul className="list scroll">{games.map((g, i) => <li key={i}><button type="button" className="textlink" onClick={() => onOpen(make(g))}>{label(g)}</button><span className="muted">{g.result}</span></li>)}</ul></> : <>
      <p className="muted small">Comments, side lines, symbols and arrows in a PGN are kept.{busyBoard && ' This replaces what is on the free analysis board.'}</p>
      <Field label="Paste a PGN or a FEN"><textarea rows={8} spellCheck={false} value={text} onChange={e => setText(e.target.value)} autoFocus /></Field>
      <Field label="Or choose a PGN file"><input type="file" accept=".pgn,text/plain" onChange={async e => { const f = e.target.files?.[0]; if (f) setText(await f.text()) }} /></Field>
      {err && <p className="error" role="alert">{err}</p>}<Button kind="primary" disabled={!text.trim()} onClick={() => void open()}>Import</Button></>}</div></Dialog>
}
