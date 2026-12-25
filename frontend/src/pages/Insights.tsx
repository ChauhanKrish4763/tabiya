import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, CLS } from '../components/analysis'
import { Bars, LineChart, WDL, WDLKey } from '../components/charts'
import { Card, Empty, Loading, Page, Segmented, when } from '../components/ui'
import { get } from '../lib/api'
import { fail } from '../lib/store'

const cap = (s: string) => s[0].toUpperCase() + s.slice(1)
const link = (a: any) => a.type === 'puzzles' ? `/train/puzzles?theme=${a.theme}` : a.type === 'endgames' ? '/train/endgames' : a.type === 'rush' ? '/train/run/rush3' : '/openings'
function Table({ rows, head }: { rows: any[]; head: string }) {
  return rows.length ? <table className="stat"><thead><tr><th>{head}</th><th>Games</th><th>Score</th><th>Results</th></tr></thead><tbody>{rows.map(r => <tr key={r.k}><td>{({ w: 'White', b: 'Black' } as any)[r.k] ?? cap(r.k)}</td><td className="num">{r.n}</td><td className="num">{r.score}%</td><td><WDL w={r.w} d={r.d} l={r.l} /></td></tr>)}</tbody></table> : <p className="muted">No games in this period.</p>
}
export function Insights() {
  const [days, setDays] = useState(0), [o, setO] = useState<any>(null), [w, setW] = useState<any>(null), [p, setP] = useState<any>(null), [kind, setKind] = useState('')
  useEffect(() => { get(`/stats/overview?days=${days}`).then(setO).catch(fail) }, [days])
  useEffect(() => { get('/stats/weaknesses').then(setW).catch(fail); get('/stats/progress').then(setP).catch(fail) }, [])
  if (!o || !w || !p) return <Loading what="Reading your games" />
  const kinds = Object.keys(o.ratings), k = kind && kinds.includes(kind) ? kind : kinds[0], hist = o.rating_history.filter((r: any) => r.kind === k), t = o.total
  const trend = o.trend.filter((x: any) => x.accuracy !== null)
  const Delta = ({ a, b, up = true, u = '' }: { a: number | null; b: number | null; up?: boolean; u?: string }) => <><b>{a === null ? 'n/a' : `${a}${u}`}</b>{a !== null && b !== null && a !== b && <span className={(a > b) === up ? 'up' : 'down'}> {a > b ? '+' : ''}{(a - b).toFixed(1)}</span>}</>
  return <Page title="Insights" actions={<Segmented label="Period" value={days} onChange={setDays} options={[[30, '30 days'], [90, '90 days'], [365, 'Year'], [0, 'All time']]} />}>
    <section><h2>What to work on</h2>{w.items.length ? <div className="grid two">{w.items.map((x: any) => <Card key={x.id} className="weak"><h3>{x.title}</h3><p>{x.detail}</p><Link className="btn plain" to={link(x.action)}>{x.action.label}</Link></Card>)}</div>
      : <Empty title={w.enough ? 'No recurring problem stands out' : 'Not enough reviewed games yet'}><p>{w.enough ? `Based on ${w.reviewed} reviewed games. Keep reviewing and this list will sharpen.` : `Review at least 3 games to see patterns. You have reviewed ${w.reviewed}.`}</p><Link className="btn primary" to="/library">Choose games to review</Link></Empty>}</section>
    <section><h2>Last 30 days, against the 30 before</h2><dl className="figures"><div><dt>Accuracy</dt><dd><Delta a={p.now.accuracy} b={p.before.accuracy} u="%" /></dd></div><div><dt>Centipawn loss</dt><dd><Delta a={p.now.acpl} b={p.before.acpl} up={false} /></dd></div><div><dt>Blunders per 100 moves</dt><dd><Delta a={p.now.blunder_rate} b={p.before.blunder_rate} up={false} /></dd></div><div><dt>Puzzles solved</dt><dd><Delta a={p.now.puzzle_rate} b={p.before.puzzle_rate} u="%" /></dd></div><div><dt>Own mistakes solved</dt><dd><Delta a={p.now.mistake_rate} b={p.before.mistake_rate} u="%" /></dd></div></dl></section>
    <div className="grid two top">
      <Card title="Results"><p className="lead">{t.n} games{t.n ? `, ${Math.round((t.w + t.d / 2) / t.n * 100)}% score` : ''}</p>{t.n > 0 && <><WDL w={t.w} d={t.d} l={t.l} /><WDLKey /></>}</Card>
      <Card title="Rating" actions={kinds.length > 1 && <select aria-label="Rating type" value={k} onChange={e => setKind(e.target.value)}>{kinds.map(x => <option key={x} value={x}>{cap(x)}</option>)}</select>}>{k ? <><p className="lead">{o.ratings[k].rating}{o.ratings[k].provisional ? ' (provisional)' : ''}</p><LineChart title={`${cap(k)} rating`} points={hist.map((h: any, i: number) => ({ x: i, y: Math.round(h.rating), label: when(h.ts) }))} /></> : <p className="muted">Play a rated game or solve a puzzle to get a rating.</p>}</Card>
      <Card title="Accuracy by game">{o.accuracy !== null && <p className="lead">{o.accuracy}% average, {o.acpl} centipawns lost per move</p>}<LineChart title="Accuracy" unit="%" points={trend.map((x: any, i: number) => ({ x: i, y: x.accuracy, label: when(x.played_at) }))} /></Card>
      <Card title="Mistakes and blunders by game"><LineChart title="Mistakes and blunders" points={o.trend.map((x: any, i: number) => ({ x: i, y: x.mistakes + x.blunders, label: when(x.played_at) }))} /></Card>
      <Card title="Accuracy by phase">{o.phases.length ? <Bars unit="%" rows={['opening', 'middlegame', 'endgame'].map(x => o.phases.find((y: any) => y.k === x)).filter(Boolean).map((x: any) => ({ k: cap(x.k), v: x.accuracy, note: `${x.n} moves, ${x.blunders} blunders` }))} /> : <p className="muted">Review a game to see this.</p>}</Card>
      <Card title="Move quality">{Object.keys(o.classes).length ? <ul className="clslist">{Object.keys(CLS).filter(c => o.classes[c]).map(c => <li key={c}><Badge cls={c} />{CLS[c].label}<b>{o.classes[c]}</b></li>)}</ul> : <p className="muted">Review a game to see this.</p>}</Card>
      <Card title="By time control"><Table head="Time control" rows={o.by_time} /></Card><Card title="By colour"><Table head="Colour" rows={o.by_color} /></Card>
      <Card title="Openings as White"><Table head="Opening" rows={o.openings.w} /></Card><Card title="Openings as Black"><Table head="Opening" rows={o.openings.b} /></Card>
      <Card title="Endgames reached">{o.endgames.length ? <Bars unit="%" rows={o.endgames.map((e: any) => ({ k: `${e.k} (${e.n})`, v: e.score, note: `${e.n} games, ${e.score}% score` }))} /> : <p className="muted">No games in this period reached an endgame.</p>}</Card>
      <Card title="Training"><p className="lead">{o.puzzles.n ? `${o.puzzles.n} puzzles, ${Math.round(o.puzzles.ok / o.puzzles.n * 100)}% solved` : 'No puzzles in this period'}</p>{o.training_days.length > 0 && <LineChart title="Exercises per day" points={o.training_days.map((x: any, i: number) => ({ x: i, y: x.n, label: x.day }))} />}</Card>
    </div></Page>
}
