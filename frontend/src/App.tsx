import { Dumbbell, Ellipsis, Footprints, Library as LibIcon, Map as MapIcon, Microscope, Settings as Cog, Swords, Trophy, Users } from 'lucide-react'
import { Component, lazy, Suspense, useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Meta, MuteButton, Party, ThemeButton } from './components/Learn'
import { Button, Dialog, Loading, Toasts } from './components/ui'
import { refreshLearn, useLearn } from './lib/learn'
import { useConn, useMsg } from './lib/socket'
import { useCurrent } from './lib/resume'
import { toast, useStore } from './lib/store'
import { Auth } from './pages/Auth'
import { Learn } from './pages/Learn'

const page = <K extends string>(f: () => Promise<Record<K, React.ComponentType<any>>>, k: K) => lazy(() => f().then(m => ({ default: m[k] })))
const Play = page(() => import('./pages/Play'), 'Play')
const Game = page(() => import('./pages/Game'), 'Game')
const Review = page(() => import('./pages/Review'), 'Review')
const Analysis = page(() => import('./pages/Analysis'), 'Analysis')
const Openings = page(() => import('./pages/Openings'), 'Openings')
const Drill = page(() => import('./pages/Drill'), 'Drill')
const Train = page(() => import('./pages/Train'), 'Train')
const Puzzles = page(() => import('./pages/Puzzles'), 'Puzzles')
const PuzzleRun = page(() => import('./pages/Puzzles'), 'PuzzleRun')
const Cards = page(() => import('./pages/Puzzles'), 'Cards')
const Positional = page(() => import('./pages/Positional'), 'Positional')
const Endgames = page(() => import('./pages/Endgames'), 'Endgames')
const Library = page(() => import('./pages/Library'), 'Library')
const Guess = page(() => import('./pages/Guess'), 'Guess')
const Lan = page(() => import('./pages/Lan'), 'Lan')
const Insights = page(() => import('./pages/Insights'), 'Insights')
const Settings = page(() => import('./pages/Settings'), 'Settings')
const Lesson = page(() => import('./pages/Lesson'), 'Lesson')
const Progress = page(() => import('./pages/Progress'), 'Progress')
const Course = page(() => import('./pages/Course'), 'Course')
const Shared = page(() => import('./pages/Review'), 'Shared')

const NAV: [string, string, typeof Cog, boolean?][] = [['/', 'Learn', Footprints], ['/train', 'Practise', Dumbbell], ['/play', 'Play', Swords], ['/openings', 'Openings', MapIcon], ['/lan', 'Friends', Users, true], ['/analysis', 'Analyse', Microscope, true], ['/library', 'Library', LibIcon, true], ['/progress', 'Progress', Trophy, true], ['/settings', 'Settings', Cog, true]]

class Boundary extends Component<{ children: ReactNode; k: string }, { bad: boolean }> {
  state = { bad: false }
  static getDerivedStateFromError() { return { bad: true } }
  componentDidUpdate(p: { k: string }) { if (p.k !== this.props.k && this.state.bad) this.setState({ bad: false }) }
  render() { return this.state.bad ? <div className="empty"><strong>This page stopped working</strong><div><p>Your games and progress are saved on the server.</p><Button onClick={() => location.reload()}>Reload</Button></div></div> : this.props.children }
}

export function App() {
  const { user, ready, load } = useStore()
  const up = useConn(s => s.up), loc = useLocation(), nav = useNavigate()
  const current = useCurrent(s => s.game), resume = current && current.user === user?.id ? `/game/${current.id}` : null
  const [slow, setSlow] = useState(false), [more, setMore] = useState(false)
  useEffect(() => { void load() }, [])
  useEffect(() => { if (up) return setSlow(false); const t = setTimeout(() => setSlow(true), 2500); return () => clearTimeout(t) }, [up])
  useEffect(() => { if (user) refreshLearn(500); else useLearn.setState({ brief: null, party: [] }) }, [user?.id, loc.pathname])
  useEffect(() => { setMore(false); scrollTo(0, 0) }, [loc.pathname])
  useMsg('error', m => toast(m.message, true))
  useMsg('room', m => { if (m.event === 'start' && !location.pathname.startsWith('/lan')) nav('/lan') })
  useMsg('review', m => { if (m.status === 'done' && !location.pathname.includes(m.game_id)) toast('A game review is ready.') })
  if (loc.pathname.startsWith('/s/')) return <Suspense fallback={<Loading />}><main className="solo"><Routes><Route path="/s/:token" element={<Shared />} /></Routes></main><Toasts /></Suspense>
  if (!ready) return <Loading />
  if (!user) return <><Auth /><Toasts /></>
  // Lessons take the whole screen, so nothing competes with the board.
  if (/^\/learn\/|^\/openings\/course\/[^/]+\/./.test(loc.pathname)) return <><Boundary k={loc.pathname}><Suspense fallback={<Loading />}><Routes>
    <Route path="/learn/practice" element={<Lesson key="p" />} /><Route path="/learn/checkpoint/:n" element={<Lesson key="c" />} /><Route path="/learn/:id" element={<Lesson key="l" />} /><Route path="/openings/course/:id/:line" element={<Course />} />
  </Routes></Suspense></Boundary><Party /><Toasts /></>
  const link = ([to, label, Icon, wide]: (typeof NAV)[number]) => <NavLink key={to} to={to === '/play' && resume ? resume : to} end={to === '/'} className={({ isActive }) => `${isActive || (to === '/play' && /^\/(play|game)/.test(loc.pathname)) || (to === '/progress' && loc.pathname === '/insights') || (to === '/analysis' && loc.pathname.startsWith('/study/')) ? 'active' : ''}${wide ? ' wide-only' : ''}`} title={to === '/play' && resume ? 'Back to your game' : label}><span className="nav-icon"><Icon size={23} strokeWidth={2.3} />{to === '/play' && resume && <i />}</span><span>{label}</span></NavLink>
  return (
    <div className="app">
      <header className="topbar"><Link to="/" className="brand"><img src="/icon.svg" alt="" width={32} height={32} />Tabiya</Link><Meta /><ThemeButton /></header>
      <nav className="side" aria-label="Main">
        <NavLink to="/" className="brand"><img src="/icon.svg" alt="" width={38} height={38} /><span>Tabiya</span></NavLink>
        {NAV.map(link)}
        <button type="button" className="mobile-more" onClick={() => setMore(true)}><Ellipsis size={23} strokeWidth={2.6} /><span>More</span></button>
        <div className="side-foot"><Meta /><div className="foot-row"><ThemeButton /><MuteButton /></div></div>
      </nav>
      {more && <Dialog title="More" onClose={() => setMore(false)}><div className="tiles">{NAV.filter(n => n[3]).map(([to, label, Icon]) => <Link key={to} to={to}><Icon size={24} strokeWidth={2.3} /><b>{label}</b></Link>)}</div></Dialog>}
      <main>
        {slow && <div className="offline" role="status">Connection to the server lost. Reconnecting…</div>}
        <Boundary k={loc.pathname}><Suspense fallback={<Loading />}>
          <Routes>
            <Route path="/" element={<Learn />} /><Route path="/progress" element={<Progress />} /><Route path="/openings/course/:id" element={<Course />} /><Route path="/play" element={<Play />} /><Route path="/game/:id" element={<Game />} />
            <Route path="/review/:id" element={<Review />} /><Route path="/analysis" element={<Analysis />} /><Route path="/study/:sid" element={<Analysis />} />
            <Route path="/openings" element={<Openings />} /><Route path="/openings/drill" element={<Drill />} />
            <Route path="/train" element={<Train />} /><Route path="/train/puzzles" element={<Puzzles />} /><Route path="/train/run/:mode" element={<PuzzleRun />} />
            <Route path="/train/mistakes" element={<Cards kind="mistake" />} /><Route path="/train/retry" element={<Cards kind="puzzle" />} />
            <Route path="/train/positional/:kind" element={<Positional />} /><Route path="/train/endgames" element={<Endgames />} /><Route path="/train/endgames/:id" element={<Endgames />} />
            <Route path="/library" element={<Library />} /><Route path="/guess/:id" element={<Guess />} /><Route path="/lan" element={<Lan />} />
            <Route path="/insights" element={<Insights />} /><Route path="/settings" element={<Settings />} />
            <Route path="*" element={<div className="empty"><strong>There is nothing at this address</strong></div>} />
          </Routes>
        </Suspense></Boundary>
      </main>
      <Party /><Toasts />
    </div>
  )
}
