import { Flame, RotateCcw, ScanEye, Target, Timer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Page } from '../components/ui'
import { get } from '../lib/api'

export const POSITIONAL: Record<string, [string, string]> = {
  plan: ['Find the plan', 'A quiet move improves the position. Which one?'], piece: ['Improve a piece', 'One piece belongs on a better square.'], weakness: ['Spot the weak pawn', 'Click the pawn that needs constant care.'],
  exchange: ['Trade or keep?', 'Decide whether an exchange helps you.'], evaluate: ['Who is better?', 'Judge a balanced-looking position.'], defence: ['Hold the position', 'Only one move keeps you in the game.'],
}
export function Train() {
  const [themes, setThemes] = useState<any[]>([]), [cards, setCards] = useState<any>({ kinds: {}, motifs: [] }), [runs, setRuns] = useState<any>({}), [pos, setPos] = useState<any[]>([]), [end, setEnd] = useState<any[]>([])
  useEffect(() => { get('/training/themes').then(setThemes).catch(() => {}); get('/training/cards/summary').then(setCards).catch(() => {}); get('/training/runs').then(setRuns).catch(() => {}); get('/training/positional/kinds').then(setPos).catch(() => {}); get('/training/endgames').then(setEnd).catch(() => {}) }, [])
  const k = cards.kinds, due = (k.lesson?.due ?? 0) + (k.puzzle?.due ?? 0), mine = k.mistake
  const subject = (track: string, title: string, body: React.ReactNode) => <section className="subject" data-track={track}><h2><i />{title}</h2><div className="tiles">{body}</div></section>
  const list = (g: string) => themes.filter(t => t.group === g && t.count > 0).map(t => <Link key={t.id} to={`/train/puzzles?theme=${t.id}`}><b>{t.label}</b><small>{t.tried ? `${t.solved} of ${t.tried} solved` : `${t.count.toLocaleString()} puzzles`}</small></Link>)
  const Mode = ({ to, icon: I, title, track, children }: { to: string; icon: typeof Target; title: string; track: string; children: React.ReactNode }) => <Link to={to} className="mode" data-track={track}><I size={38} strokeWidth={2.2} /><b>{title}</b><span>{children}</span></Link>
  return <Page title="Practise" sub="Lessons teach it. This is where it sticks.">
    <div className="modes">
      <Mode to="/learn/practice" icon={RotateCcw} title="Old mistakes" track="middlegame">{due ? `${due} due now` : 'Nothing due right now'}</Mode>
      <Mode to="/train/mistakes" icon={ScanEye} title="From your games" track="endgame">{mine ? `${mine.due} due, ${mine.mastered} of ${mine.total} mastered` : 'Review a game to fill this'}</Mode>
      <Mode to="/train/puzzles" icon={Target} title="Puzzles" track="tactics">Matched to your rating</Mode>
      <Mode to="/train/run/streak" icon={Flame} title="Streak" track="opening">One miss ends it. Best: {runs.streak?.best ?? 0}</Mode>
      <Mode to="/train/run/rush3" icon={Timer} title="Three-minute rush" track="opening">Best: {runs.rush3?.best ?? 0}</Mode>
      <Mode to="/train/run/rush5" icon={Timer} title="Five-minute rush" track="opening">Best: {runs.rush5?.best ?? 0}</Mode>
    </div>
    {subject('tactics', 'Tactics', <>{list('Mixed')}{list('Tactics')}{list('Mates')}</>)}
    {subject('opening', 'Openings', <><Link to="/openings/drill"><b>Your repertoire</b><small>{k.repertoire ? `${k.repertoire.due} moves due` : 'Add a course to begin'}</small></Link><Link to="/openings"><b>Opening courses</b><small>Ideas, lines and traps</small></Link></>)}
    {subject('middlegame', 'Middlegame', <>{pos.map(p => <Link key={p.kind} to={`/train/positional/${p.kind}`}><b>{POSITIONAL[p.kind]?.[0] ?? p.kind}</b><small>{p.tried ? `${p.solved} of ${p.tried} solved` : POSITIONAL[p.kind]?.[1]}</small></Link>)}<Link to="/library?tab=masters"><b>Guess the move</b><small>Predict a master's moves</small></Link>{list('Middlegame')}</>)}
    {subject('endgame', 'Endgames', <><Link to="/train/endgames"><b>Play against Stockfish</b><small>{end.filter(e => e.solved).length} of {end.length} positions completed</small></Link>{list('Endgames')}</>)}
  </Page>
}
