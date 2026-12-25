import { Flag, Handshake, Undo2 } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { EnginePanel, MoveTree, NavButtons, useKeys } from '../components/analysis'
import { Stage, useAnnotations } from '../components/Stage'
import { Button, Card, Field, Loading, Page, Segmented, tcText } from '../components/ui'
import { START, play, turnOf, type Color, type Variant } from '../lib/chess'
import { useEngine } from '../lib/engine'
import { useMoveBadge } from '../lib/classify'
import { send, useConn, useMsg } from '../lib/socket'
import { playSound, soundFor } from '../lib/sound'
import { useStore } from '../lib/store'
import { fromMoves } from '../lib/tree'
import { ReviewStart, resultText, useClock, useReplay } from './Game'
import { ASSIST, TimePicker, type Tc } from './Play'

export function Lan() {
  const user = useStore(s => s.user)!, epoch = useConn(s => s.epoch), up = useConn(s => s.up)
  const [room, setRoom] = useState<any>(undefined), [lobby, setLobby] = useState<any>({ rooms: [], online: [] })
  useEffect(() => { if (up) send({ t: 'lobby' }) }, [epoch, up])
  useMsg('lobby', setLobby)
  useMsg('room', m => {
    if (m.event === 'closed') return setRoom(null)
    setRoom((old: any) => {
      const r = m.room
      if (r) { r.at = performance.now(); r.tab = m.event }
      if (r && old && r.game_id === old.game_id && r.moves.length > old.moves.length && r.moves.length - (old.pending ? 1 : 0) > old.moves.length) { let f = r.initial_fen, s = ''; for (const u of r.moves) { const p = play(f, u)!; f = p.fen; s = p.san } if (!r.over) playSound(soundFor(s, false)) }
      return r
    })
    if (m.event === 'start') playSound('start')
    if (m.event === 'end') playSound('end')
  })
  if (room === undefined) return <Loading what="Connecting" />
  if (room?.started) return <LanGame key={room.game_id} room={room} me={user.id} leave={() => { send({ t: 'room.action', code: room.code, what: 'leave' }); setRoom(null); send({ t: 'lobby' }) }} />
  return <Lobby lobby={lobby} room={room} />
}
const describe = (o: any) => [tcText(o.initial, o.increment), o.variant === 'chess960' ? 'Chess960' : null, o.assistance > 1 ? ASSIST[o.assistance - 1][1] : null].filter(Boolean).join(', ')
function Lobby({ lobby, room }: { lobby: any; room: any }) {
  const [code, setCode] = useState(''), [tc, setTc] = useState<Tc>({ initial: 600, increment: 5 }), [color, setColor] = useState<'white' | 'black' | 'random'>('random'), [assistance, setAssist] = useState(1), [invite, setInvite] = useState(''), [variant, setVariant] = useState<Variant>('standard'), [priv, setPriv] = useState(false)
  if (room) return <Page title="Waiting for your opponent"><div className="waiting"><p>They can join from any device on this network by logging in and opening Friends.</p><div className="code" aria-label={`Room code ${room.code}`}>{room.code}</div><p className="muted">{describe(room.opts)}{room.opts.invite ? `. Invited: ${room.opts.invite}` : ''}</p><Button onClick={() => send({ t: 'room.action', code: room.code, what: 'cancel' })}>Cancel</Button></div></Page>
  return <Page title="Play a friend" sub="Both players connect to this server from their own device.">
    <div className="grid two top"><Card title="Join a game">
      <form className="join" onSubmit={e => { e.preventDefault(); if (code.trim()) send({ t: 'room.join', code }) }}><Field label="Room code"><input className="codein" value={code} maxLength={5} autoCapitalize="characters" spellCheck={false} onChange={e => setCode(e.target.value.toUpperCase())} /></Field><Button kind="primary" type="submit" disabled={code.length < 5}>Join</Button></form>
      {lobby.rooms.length > 0 ? <ul className="list">{lobby.rooms.map((r: any) => <li key={r.code}><span><b>{r.host.name}</b> <small className="muted">{describe(r.opts)}{r.opts.invite ? ', invited you' : ''}</small></span><Button size="sm" kind="primary" onClick={() => send({ t: 'room.join', code: r.code })}>Play</Button></li>)}</ul> : <p className="muted">No open games. Create one, or enter a code.</p>}
      <p className="muted small">{lobby.online.length ? `Online now: ${lobby.online.join(', ')}` : 'Nobody else is online.'}</p></Card>
      <Card title="Create a game"><div className="stack"><div className="field"><span>Time control</span><TimePicker value={tc} onChange={setTc} /></div><Field label="Your colour"><Segmented label="Your colour" value={color} onChange={setColor} options={[['white', 'White'], ['random', 'Random'], ['black', 'Black']]} /></Field>
        <Field label="Help allowed for both players" hint={assistance === 1 ? 'Engine help is locked for both of you until the game ends.' : 'Your opponent sees this before joining. Not rated.'}><select value={assistance} onChange={e => setAssist(+e.target.value)}>{ASSIST.map(([n, t]) => <option key={n} value={n}>{t}</option>)}</select></Field>
        <Field label="Rules"><Segmented label="Rules" value={variant} onChange={setVariant} options={[['standard', 'Standard'], ['chess960', 'Chess960']]} /></Field>
        <Field label="Who can join"><select value={invite || (priv ? '*code' : '')} onChange={e => { setPriv(e.target.value === '*code'); setInvite(e.target.value === '*code' ? '' : e.target.value) }}><option value="">Anyone on this server</option><option value="*code">Only people with the code</option>{lobby.online.map((n: string) => <option key={n}>{n}</option>)}</select></Field>
        <Button kind="primary" size="lg" onClick={() => send({ t: 'room.create', opts: { ...tc, color, assistance, variant, invite: invite || null, private: priv } })}>Create game</Button></div></Card></div></Page>
}
function LanGame({ room: r, me: uid, leave }: { room: any; me: number; leave: () => void }) {
  const me: Color = r.players.w.id === uid ? 'w' : 'b', other: Color = me === 'w' ? 'b' : 'w', prefs = useStore(s => s.prefs), up = useConn(s => s.up)
  const [opt, setOpt] = useState<string | null>(null), [view, setView] = useState<number | null>(null), [flip, setFlip] = useState(false), [sure, setSure] = useState(false), [on, setOn] = useState(true), sentAt = useRef(0)
  useEffect(() => { setOpt(null); setView(null) }, [r])
  const moves: string[] = useMemo(() => (opt ? [...r.moves, opt] : r.moves), [r.moves, opt]), { fens } = useReplay(r.initial_fen ?? START, moves), ply = view ?? moves.length, fen = fens[ply] ?? fens.at(-1)!, head = fens.at(-1)!, ann = useAnnotations(moves.slice(0, ply).join())
  const left = useClock(r.clock, r.running && !opt ? turnOf(head) : null, r.at), assist = r.over ? 1 : r.opts.assistance
  const { ev, deeper } = useEngine(fen, r.opts.variant, assist >= 2 && on, assist === 3 ? prefs.engineLines : 1)
  const badge = useMoveBadge(!!r.over || (assist >= 2 && !opt), ply ? fens[ply - 1] : undefined, ply ? moves[ply - 1] : undefined, r.opts.variant)
  const act = (what: string) => send({ t: 'room.action', code: r.code, what })
  const onMove = (u: string) => { const m = play(head, u); if (!m) return; if (!send({ t: 'room.move', code: r.code, uci: u, ply: r.moves.length })) return; sentAt.current = performance.now(); r.pending = true; setOpt(u); playSound(soundFor(m.san)) }
  const go = (n: number) => { const v = Math.max(0, Math.min(moves.length, n)); setView(v === moves.length ? null : v) }
  useKeys({ ArrowLeft: () => go(ply - 1), ArrowRight: () => go(ply + 1), Home: () => go(0), End: () => go(moves.length), f: () => setFlip(!flip), Escape: () => ann.setShapes([]) })
  const goneFor = r.gone[other] !== undefined ? r.gone[other] + (performance.now() - r.at) / 1000 : null
  const [, tick] = useState(0); useEffect(() => { if (goneFor === null || r.over) return; const h = setInterval(() => tick(x => x + 1), 1000); return () => clearInterval(h) }, [goneFor === null, r.over])
  const info = (c: Color) => ({ name: r.players[c].name, rating: r.players[c].rating, clock: left[c], active: r.running && turnOf(head) === c, note: r.gone[c] !== undefined ? <span className="muted">reconnecting…</span> : undefined })
  const offer = (k: string) => r.offers[k] === other, asked = (k: string) => r.offers[k] === me, rc = r.over?.rating?.[me], name = r.players[other].name
  return <Stage start={r.initial_fen} white={info('w')} black={info('b')} score={ev?.lines[0]} showEval={assist >= 2} onFlip={() => setFlip(!flip)}
    board={{ fen, variant: r.opts.variant, orientation: (me === 'b') !== flip ? 'b' : 'w', movable: r.over || view !== null || opt || !up ? null : me, premovable: !r.over && view === null, onMove, lastMove: ply ? moves[ply - 1] : null, badge, shapes: ann.shapes, onShapes: ann.setShapes }}
    banner={r.over ? <div className="result"><h2>{r.over.reason === 'aborted' ? 'Game cancelled' : resultText(r.over.result, r.over.reason)}</h2>{rc && <p>Rating {rc.after} <b className={rc.after >= rc.before ? 'up' : 'down'}>{rc.after >= rc.before ? '+' : ''}{rc.after - rc.before}</b></p>}{moves.length >= 2 && <ReviewStart id={r.game_id} />}<div className="btn-row"><Button kind={offer('rematch') ? 'primary' : 'plain'} disabled={asked('rematch')} onClick={() => act('rematch')}>{offer('rematch') ? `Accept rematch from ${name}` : asked('rematch') ? 'Rematch offered' : 'Offer rematch'}</Button><Button onClick={leave}>Leave</Button><Link className="btn plain" to={`/analysis?game=${r.game_id}`}>Analyse</Link></div></div> : null}
    side={<>
      {assist === 3 && <EnginePanel ev={ev} on={on} setOn={setOn} deeper={deeper} fen={fen} variant={r.opts.variant} onPlay={() => {}} />}
      {(offer('draw') || offer('takeback')) && <div className="callout row"><p>{name} {offer('draw') ? 'offers a draw' : 'asks to take back a move'}.</p><Button size="sm" kind="primary" onClick={() => act(offer('draw') ? 'draw' : 'takeback')}>Accept</Button><Button size="sm" onClick={() => act('decline')}>Decline</Button></div>}
      {goneFor !== null && !r.over && <div className="callout row"><p>{name} lost connection{goneFor < 60 ? `. You can claim the game in ${Math.ceil(60 - goneFor)} seconds.` : '.'}</p>{goneFor >= 60 && <Button size="sm" kind="primary" onClick={() => act('claim')}>Claim the win</Button>}</div>}
      <MoveTree tree={fromMoves(moves, r.initial_fen)} path={moves.slice(0, ply)} onGo={p => go(p.length)} fen={r.initial_fen} empty={me === 'w' ? 'Your move. The clocks start after both first moves.' : 'White moves first. The clocks start after both first moves.'} />
      <NavButtons onFirst={() => go(0)} onPrev={() => go(ply - 1)} onNext={() => go(ply + 1)} onLast={() => go(moves.length)} />
      {!r.over && <div className="btn-row"><Button disabled={asked('draw')} onClick={() => act('draw')}><Handshake size={16} /> {asked('draw') ? 'Draw offered' : 'Offer draw'}</Button>{r.opts.assistance >= 2 && <Button disabled={asked('takeback') || !moves.length} onClick={() => act('takeback')}><Undo2 size={16} /> {asked('takeback') ? 'Asked' : 'Take back'}</Button>}
        {sure ? <><Button kind="danger" onClick={() => { setSure(false); act('resign') }}>{moves.length < 2 ? 'Yes, cancel game' : 'Yes, resign'}</Button><Button onClick={() => setSure(false)}>Keep playing</Button></> : <Button onClick={() => setSure(true)}><Flag size={16} /> {moves.length < 2 ? 'Cancel game' : 'Resign'}</Button>}</div>}
      <p className="muted small">{describe(r.opts)}{r.opts.assistance === 1 && !r.over ? '. Engine help is locked for both players.' : ''}</p></>} />
}
