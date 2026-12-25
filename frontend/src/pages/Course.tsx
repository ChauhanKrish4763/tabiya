import { Check, Map as MapIcon, Play as PlayIcon, Repeat } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Board, MiniBoard } from '../board/Board'
import { Md, Meter, Video } from '../components/Learn'
import { useAnnotations } from '../components/Stage'
import { Button, Card, Loading } from '../components/ui'
import { get, post } from '../lib/api'
import { fail, toast } from '../lib/store'
import { Player } from './Lesson'

/** The list of opening courses, for the Openings page. */
export function Courses() {
  const [l, setL] = useState<any[] | null>(null)
  useEffect(() => { get('/learn/openings').then(setL).catch(fail) }, [])
  if (!l) return <Loading />
  return <div className="stack courses-wrap">{([['w', 'When you play White', 'Pick one and stay with it for a while.'], ['b', 'When you play Black', 'One answer to 1.e4 and one to 1.d4 is all you need.']] as const).map(([c, t, s]) => <section key={c}><h2>{t}</h2><p className="muted sub-line">{s}</p><div className="courses">{l.filter(o => o.side === c).map(o => <Link key={o.id} to={`/openings/course/${o.id}`} className="card link"><MiniBoard fen={o.fen} orientation={o.side} /><h3>{o.name}</h3><p className="muted">{o.blurb}</p><div className="coursefoot"><Meter now={o.learned} max={o.lines} cells={o.lines} label="Lines learned" /><small>{o.learned} of {o.lines} lines</small></div></Link>)}</div></section>)}</div>
}
export function Course() {
  const { id, line } = useParams(), nav = useNavigate(), [o, setO] = useState<any>(null), ann = useAnnotations('idea')
  const load = () => get(`/learn/openings/${id}`).then(setO).catch(e => { fail(e); nav('/openings') })
  useEffect(() => { void load() }, [id])
  if (!o) return <Loading />
  const back = `/openings/course/${id}`
  if (line !== undefined && (line === 'quiz' || o.lines[+line])) {
    const steps = line === 'quiz' ? o.quizzes : [{ ...o.lines[+line], ref: `course:${id}:${line}` }]
    return <Player key={line} quit={back} lesson={{ id: `${id}-${line}`, title: o.name, track: 'opening', blurb: '', rank: 0, more: [], opening: id!, times: 0, steps }} onFinish={() => { void load(); const n = +line + 1; if (line !== 'quiz' && o.lines[n] && !o.lines[n].done) toast(`Next line: ${o.lines[n].title}`); nav(back) }} />
  }
  return <div className="page" data-track="opening"><header className="page-head"><div><h1>{o.name}</h1><p>{o.blurb}</p></div><Link to="/openings" className="btn">All openings</Link></header>
    <div className="course-top"><div className="lesson-board"><Board fen={o.fen} orientation={o.side} guides={o.idea.sh} shapes={ann.shapes} onShapes={ann.setShapes} /></div>
      <div className="stack"><Card title="The idea"><div className="prose"><Md text={o.idea.text} /></div></Card><Card title="Your plans"><ol className="plans">{o.plans.map((p: string, i: number) => <li key={i}><i>{i + 1}</i>{p}</li>)}</ol></Card></div></div>
    <section><h2>Lines</h2><ul className="linelist">{o.lines.map((l: any, i: number) => <li key={i} className={l.done ? 'done' : ''}><button type="button" onClick={() => nav(`${back}/${i}`)}><span className="linekey">{l.done ? <Check size={24} strokeWidth={3.4} /> : <PlayIcon size={22} fill="currentColor" />}</span><span><b>{l.title}</b><small>{l.moves.slice(0, 10).map((m: any, k: number) => (k % 2 ? m.s : `${k / 2 + 1}.${m.s}`)).join(' ')}{l.moves.length > 10 ? ' …' : ''}</small></span><em>{l.done ? 'Recall again' : 'Learn'}</em></button></li>)}
      {o.quizzes.length > 0 && <li><button type="button" onClick={() => nav(`${back}/quiz`)}><span className="linekey"><MapIcon size={22} strokeWidth={2.5} /></span><span><b>Do you know why?</b><small>A quick question about the ideas</small></span><em>Answer</em></button></li>}</ul></section>
    <div className="grid two top"><Card title="Make it stick"><p>Put every line of this course into your repertoire. Its moves then come back for review just before you would forget them.</p>{o.study ? <Link className="btn" to={`/openings/drill?study=${o.study}`}><Repeat size={18} strokeWidth={2.6} />Practise it</Link> : <Button kind="primary" onClick={() => post(`/learn/openings/${id}/repertoire`).then(r => { setO({ ...o, study: r.id }); toast('Added to your repertoire.') }).catch(fail)}>Add to my repertoire</Button>}</Card><Card><Video {...o.video} compact /></Card></div>
  </div>
}
