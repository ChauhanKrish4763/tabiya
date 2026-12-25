import { Check, Flag, Flame, Pencil, Plus, Star, Target, Trash2, Zap } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ICON, Meter } from '../components/Learn'
import { useCount } from '../components/Pim'
import { Button, Card, Dialog, Field, IconBtn, Loading, Page } from '../components/ui'
import { del, get, post } from '../lib/api'
import { TRACK, useLearn, type Track } from '../lib/learn'
import { playSound } from '../lib/sound'
import { fail } from '../lib/store'
import { GoalDialog } from './Learn'

const KINDS: [string, string, number[]][] = [['lessons', 'Finish lessons', [10, 25, 61]], ['streak', 'Practise days in a row', [7, 14, 30]], ['rank', 'Complete a rank', [2, 4, 8]], ['puzzles', 'Solve puzzles', [50, 200, 1000]], ['puzzle_rating', 'Reach a puzzle rating', [1300, 1500, 1800]], ['endgames', 'Win endgames', [5, 10, 28]], ['lines', 'Learn opening lines', [5, 15, 39]], ['wins', 'Win games', [5, 20, 100]], ['xp', 'Earn XP', [500, 2000, 10000]], ['own', 'Something of my own', [1]]]

const Big = ({ n, label, icon: I, cls }: { n: number; label: string; icon: typeof Star; cls: string }) => { const v = useCount(n); return <div className={`bigstat ${cls}`}><I size={30} strokeWidth={2.4} /><b className="num">{v.toLocaleString()}</b><span>{label}</span></div> }

export function Progress() {
  const [p, setP] = useState<any>(null), [add, setAdd] = useState(false), [goal, setGoal] = useState(false)
  const load = () => get('/learn/progress').then(x => { setP(x); useLearn.getState().take(x, true) }).catch(fail)
  useEffect(() => { void load() }, [])
  if (!p) return <Loading />
  const setGoals = (goals: any[]) => setP({ ...p, goals }), got = p.badges.filter((b: any) => b.at).length
  return <Page title="Your progress" sub={`Rank ${p.rank} of 8. Daily goal ${p.goal} XP.`} actions={<div className="btn-row"><Button onClick={() => setGoal(true)}><Pencil size={17} strokeWidth={2.5} />Daily goal</Button><Link to="/insights" className="btn">Game insights</Link></div>}>
    <div className="bigstats"><Big n={p.streak} label={`day streak, best ${p.best}`} icon={Flame} cls="berry" /><Big n={p.xp} label="XP in total" icon={Zap} cls="gold" /><Big n={p.stats.lessons} label="lessons finished" icon={Check} cls="leaf" /><Big n={p.stats.stars} label="stars" icon={Star} cls="clay" /></div>
    <section><div className="section-head"><h2>Milestones</h2><Button kind="primary" onClick={() => setAdd(true)}><Plus size={18} strokeWidth={3} />New milestone</Button></div>
      {p.goals.length ? <ul className="goals">{p.goals.map((g: any) => <li key={g.id} className={g.done_at ? 'done' : ''}><span className="goalflag">{g.done_at ? <Check size={24} strokeWidth={3.4} /> : <Flag size={22} strokeWidth={2.5} />}</span><div><b>{g.title}</b>{g.metric !== 'own' && <Meter now={g.now} max={g.target} cells={12} label={g.title} />}<small>{g.done_at ? `Reached on ${new Date(g.done_at * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'long' })}` : [g.metric !== 'own' && `${g.now.toLocaleString()} of ${g.target.toLocaleString()} ${g.unit}`, g.deadline && until(g.deadline)].filter(Boolean).join('. ') || 'Tick it off when you have done it'}</small></div>
        {!g.done_at && g.metric === 'own' && <Button size="sm" kind="go" onClick={() => post(`/learn/goals/${g.id}/done`).then(x => { playSound('badge'); setGoals(x) }).catch(fail)}>Done</Button>}<IconBtn label={`Remove ${g.title}`} onClick={() => del(`/learn/goals/${g.id}`).then(setGoals).catch(fail)}><Trash2 size={18} /></IconBtn></li>)}</ul>
        : <Card><p>Set yourself something to walk towards: a rating, a rank, a month without a missed day, or beating a friend.</p></Card>}</section>
    <div className="grid two top"><Card title="By subject"><ul className="tracks">{p.tracks.map((t: any) => <li key={t.track} data-track={t.track}><b>{TRACK[t.track as Track]}</b><Meter now={t.done} max={t.total} cells={t.total} label={TRACK[t.track as Track]} /><span className="num">{t.done}/{t.total}</span></li>)}</ul></Card><Card title="The last seventeen weeks"><Heat days={p.days} goal={p.goal} /></Card></div>
    <section><div className="section-head"><h2>Badges</h2><span className="muted">{got} of {p.badges.length}</span></div><ul className="badges">{p.badges.map((b: any) => { const I = ICON[b.icon] ?? Star; return <li key={b.id} className={b.at ? 'on' : ''}><span className={`medal${b.at ? ' on' : ''}`}><I size={32} strokeWidth={2.2} /></span><b>{b.title}</b><small>{b.how}</small>{!b.at && b.target > 1 && <small className="num">{b.now.toLocaleString()} / {b.target.toLocaleString()}</small>}</li> })}</ul></section>
    {add && <NewGoal stats={p.stats} onClose={() => setAdd(false)} onAdd={g => { setGoals(g); setAdd(false); playSound('correct') }} />}{goal && <GoalDialog goal={p.goal} onClose={() => { setGoal(false); void load() }} />}
  </Page>
}
const until = (d: string) => { const n = Math.ceil((new Date(`${d}T23:59`).getTime() - Date.now()) / 86400000); return n < 0 ? 'The date has passed, the goal has not' : n <= 1 ? 'Last day' : `${n} days left` }
function NewGoal({ stats, onClose, onAdd }: { stats: any; onClose: () => void; onAdd: (g: any[]) => void }) {
  const [k, setK] = useState(0), [n, setN] = useState(KINDS[0][2][0]), [title, setTitle] = useState(''), [by, setBy] = useState(''), own = KINDS[k][0] === 'own', pick = (i: number) => { setK(i); setN(KINDS[i][2].find(x => x > (stats[KINDS[i][0]] ?? 0)) ?? KINDS[i][2].at(-1)! * 2) }
  return <Dialog title="New milestone" onClose={onClose}><form className="stack" onSubmit={e => { e.preventDefault(); post('/learn/goals', { metric: KINDS[k][0], target: n, title, deadline: by || null }).then(onAdd).catch(fail) }}>
    <div className="chips small">{KINDS.map(([id, l], i) => <button type="button" key={id} className={i === k ? 'on' : ''} aria-pressed={i === k} onClick={() => pick(i)}>{l}</button>)}</div>
    {!own && <Field label="Target" hint={`You are at ${(stats[KINDS[k][0]] ?? 0).toLocaleString()} now`}><input type="number" min={1} max={KINDS[k][0] === 'rank' ? 8 : 1000000} value={n} onChange={e => setN(+e.target.value)} required /></Field>}
    <Field label={own ? 'What is it?' : 'Name'} hint={own ? undefined : 'Optional'}><input value={title} maxLength={80} required={own} placeholder={own ? 'Beat my friend in a real game' : ''} onChange={e => setTitle(e.target.value)} /></Field>
    <Field label="Until" hint="Optional"><input type="date" value={by} min={new Date().toLocaleDateString('sv')} onChange={e => setBy(e.target.value)} /></Field><Button kind="primary" type="submit" size="lg"><Target size={19} strokeWidth={2.6} />Set milestone</Button></form></Dialog>
}
function Heat({ days, goal }: { days: { day: string; xp: number }[]; goal: number }) {
  const m = new Map(days.map(d => [d.day, d.xp])), end = new Date(), monday = new Date(end); monday.setDate(end.getDate() - ((end.getDay() + 6) % 7) - 16 * 7); monday.setHours(12)
  return <div className="heat" role="img" aria-label="Activity per day">{Array.from({ length: 119 }, (_, i) => { const d = new Date(monday); d.setDate(monday.getDate() + i); const k = d.toLocaleDateString('sv'), x = m.get(k) ?? 0; return <i key={k} title={`${d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}: ${x} XP`} className={d.toLocaleDateString('sv') > end.toLocaleDateString('sv') ? 'no' : x >= goal ? 'l3' : x >= goal / 2 ? 'l2' : x ? 'l1' : ''} /> })}</div>
}
