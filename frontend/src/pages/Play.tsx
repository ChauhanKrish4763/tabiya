import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button, Card, Field, Page, Segmented, Switch, tcText } from '../components/ui'
import { del, get, post } from '../lib/api'
import { validFen, type Variant } from '../lib/chess'
import { dropCurrent } from '../lib/resume'
import { playSound } from '../lib/sound'
import { fail } from '../lib/store'

export const PRESETS: [string, number, number][] = [['Bullet', 60, 0], ['Bullet', 120, 1], ['Blitz', 180, 2], ['Blitz', 300, 3], ['Rapid', 600, 5], ['Rapid', 900, 10], ['Classical', 1800, 20], ['Classical', 5400, 30]]
export type Tc = { initial: number | null; increment: number }
export const ASSIST: [number, string, string][] = [[1, 'No help', 'Just you and the board. Counts for your rating.'], [2, 'Evaluation bar', 'See who is better, and take moves back.'], [3, 'Full analysis', 'Evaluation, engine lines and an explanation of each move, with undo.']]
const LEVELS: [number, string][] = [[700, 'New to chess'], [1000, 'Beginner'], [1400, 'Casual player'], [1700, 'Club player'], [2000, 'Strong club player'], [2300, 'Master'], [2600, 'Grandmaster'], [3190, 'Full strength']]
export const levelName = (e: number) => LEVELS.reduce((a, l) => (e >= l[0] ? l : a), [0, 'First steps'] as [number, string])[1]

export function TimePicker({ value, onChange }: { value: Tc; onChange: (t: Tc) => void }) {
  const isPreset = value.initial === null || PRESETS.some(p => p[1] === value.initial && p[2] === value.increment)
  const [custom, setCustom] = useState(!isPreset)
  return <div><div className="chips">
    <button type="button" className={value.initial === null && !custom ? 'on' : ''} onClick={() => { setCustom(false); onChange({ initial: null, increment: 0 }) }}>No clock</button>
    {PRESETS.map(([n, i, inc]) => <button type="button" key={i + '+' + inc} className={!custom && value.initial === i && value.increment === inc ? 'on' : ''} onClick={() => { setCustom(false); onChange({ initial: i, increment: inc }) }}><b>{i / 60}+{inc}</b> {n}</button>)}
    <button type="button" className={custom ? 'on' : ''} onClick={() => { setCustom(true); if (value.initial === null) onChange({ initial: 1200, increment: 0 }) }}>Custom</button></div>
    {custom && <div className="row-fields"><Field label="Minutes each"><input type="number" min={0.5} max={600} step={0.5} value={(value.initial ?? 600) / 60} onChange={e => onChange({ ...value, initial: Math.max(10, Math.min(36000, Math.round(+e.target.value * 60))) })} /></Field><Field label="Seconds added per move"><input type="number" min={0} max={600} value={value.increment} onChange={e => onChange({ ...value, increment: Math.max(0, Math.min(600, +e.target.value)) })} /></Field></div>}
  </div>
}

function Unfinished() {
  const [list, setList] = useState<any[]>([]), [sure, setSure] = useState<string | null>(null)
  const load = () => get('/games?status=active').then(d => setList(d.games.filter((g: any) => g.kind !== 'lan'))).catch(() => {})
  useEffect(() => { void load() }, [])
  const discard = async (id: string) => { try { await del(`/games/${id}`); dropCurrent(id); void load() } catch (e) { fail(e) } }
  if (!list.length) return null
  return <Card title="Unfinished games" className="unfinished"><ul className="list">{list.slice(0, 6).map(g => <li key={g.id}><span><b>{g.white} vs {g.black}</b> <small>{tcText(g.tc_initial, g.tc_increment)}, move {Math.max(1, Math.ceil(g.ply_count / 2))}</small></span>
    <span className="btn-row">{sure === g.id ? <><Button size="sm" kind="danger" onClick={() => void discard(g.id)}>Delete game</Button><Button size="sm" onClick={() => setSure(null)}>Keep</Button></> : <><Link className="btn primary sm" to={`/game/${g.id}`}>Continue</Link><Button size="sm" onClick={() => setSure(g.id)}>Discard</Button></>}</span></li>)}</ul></Card>
}
export function Play() {
  const nav = useNavigate()
  const saved = JSON.parse(localStorage.getItem('setup') ?? '{}')
  const [kind, setKind] = useState<'engine' | 'local'>(saved.kind ?? 'engine'), [elo, setElo] = useState<number>(saved.elo ?? 1200), [color, setColor] = useState<'white' | 'black' | 'random'>(saved.color ?? 'random')
  const [tc, setTc] = useState<Tc>(saved.tc ?? { initial: 600, increment: 5 }), [assist, setAssist] = useState<number>(saved.assist ?? 1), [variant, setVariant] = useState<Variant>('standard')
  const [speed, setSpeed] = useState(6), [depth, setDepth] = useState(0), [practice, setPractice] = useState(false), [fen, setFen] = useState(''), [names, setNames] = useState(['White', 'Black']), [busy, setBusy] = useState(false)
  const bad = fen.trim() ? validFen(fen) : null
  const start = async () => {
    setBusy(true)
    localStorage.setItem('setup', JSON.stringify({ kind, elo, color, tc, assist }))
    try { const g = await post('/games', { kind, elo, color, variant, fen: fen.trim() || null, ...(kind === 'engine' ? { speed, depth: depth || null } : tc), assistance: assist, practice, white: names[0] || 'White', black: names[1] || 'Black' }); playSound('start'); nav(`/game/${g.id}`) } catch (e) { fail(e); setBusy(false) }
  }
  return (
    <Page title="Play">
      <Unfinished />
      <div className="setup">
        <Segmented label="Opponent" value={kind} onChange={setKind} options={[['engine', 'Against Stockfish'], ['local', 'Pass and play']]} />
        {kind === 'engine' ? <>
          <div className="elo"><div><output>{elo}</output><span>{levelName(elo)}</span></div><input type="range" aria-label="Engine rating" min={400} max={3190} step={10} value={elo} onChange={e => setElo(+e.target.value)} />
            <small className="muted">{elo < 1320 ? "Below 1320 is an approximation: Stockfish's calibrated scale starts there." : elo >= 3190 ? 'No strength limit.' : "Uses Stockfish's calibrated rating limit."}</small></div>
          <Field label="Your colour"><Segmented label="Your colour" value={color} onChange={setColor} options={[['white', 'White'], ['random', 'Random'], ['black', 'Black']]} /></Field>
        </> : <div className="row-fields"><Field label="White"><input value={names[0]} maxLength={40} onChange={e => setNames([e.target.value, names[1]])} /></Field><Field label="Black"><input value={names[1]} maxLength={40} onChange={e => setNames([names[0], e.target.value])} /></Field></div>}
        {kind === 'local' ? <div className="field"><span>Time control</span><TimePicker value={tc} onChange={setTc} /></div>
          : <div className="sliders">
            <label className="field"><span>Bot speed <output>{speed === 0 ? 'Instant' : `About ${speed} s a move`}</output></span><input type="range" min={0} max={30} value={speed} onChange={e => setSpeed(+e.target.value)} />
              <small className="muted">How long the bot seems to think. Openings and recaptures come faster, hard positions slower. There is no clock.</small></label>
            <label className="field"><span>Bot depth <output>{depth === 0 ? 'Auto' : `${depth} half-move${depth > 1 ? 's' : ''}`}</output></span><input type="range" min={0} max={20} value={depth} onChange={e => setDepth(+e.target.value)} />
              <small className="muted">{depth === 0 ? 'The rating above decides how far ahead the bot looks.' : 'How far ahead the bot looks. Lower is more short-sighted. The bot no longer plays exactly at its rating, so the game is not rated.'}</small></label>
            {(speed !== 6 || depth !== 0) && <button type="button" className="textlink" onClick={() => { setSpeed(6); setDepth(0) }}>Back to defaults</button>}</div>}
        <div className="field"><span>Assistance</span><div className="choices" role="radiogroup" aria-label="Assistance">{ASSIST.map(([n, t, s]) => <button type="button" role="radio" aria-checked={assist === n} key={n} className={assist === n ? 'on' : ''} onClick={() => setAssist(n)}><b>{t}</b><small>{kind === 'local' && n === 1 ? 'Just the two of you and the board.' : s}</small></button>)}</div></div>
        <details><summary>More options</summary><div className="stack">
          {kind === 'engine' && <Switch checked={practice} onChange={setPractice}>Practice game: unlimited undo, not rated</Switch>}
          <Field label="Rules"><Segmented label="Rules" value={variant} onChange={setVariant} options={[['standard', 'Standard'], ['chess960', 'Chess960']]} /></Field>
          <Field label="Start from a position (FEN)" hint={bad ?? 'Optional. Games from a set position are not rated.'}><input value={fen} onChange={e => setFen(e.target.value)} placeholder="Paste a FEN" spellCheck={false} aria-invalid={!!bad} /></Field>
        </div></details>
        <Button kind="primary" size="lg" disabled={busy || !!bad} onClick={() => void start()}>Start game</Button>
      </div>
    </Page>
  )
}
