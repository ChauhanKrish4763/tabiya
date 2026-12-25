/** Small shared pieces of the learning side of the app. */
import { BookOpen, ChessKing, ChessPawn, ChessQueen, ChessRook, Flame, Flag, Gem, Map as MapIcon, Moon, Play as PlayIcon, Star, Sun, Swords, Trophy, Volume2, VolumeX, Zap } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useLearn } from '../lib/learn'
import { playSound } from '../lib/sound'
import { flipTheme, useStore } from '../lib/store'
import { Button } from './ui'
import { Confetti, Pim } from './Pim'

export const ICON: Record<string, typeof Star> = { pawn: ChessPawn, book: BookOpen, crown: ChessKing, star: Star, flame: Flame, bolt: Zap, flag: Flag, map: MapIcon, sword: Swords, gem: Gem, rook: ChessRook, queen: ChessQueen, trophy: Trophy }

/** The two marks authors use: **bold**, and blank or single line breaks. */
export function Md({ text }: { text: string }) {
  return <>{text.split('\n\n').map((p, i) => <p key={i}>{p.split('\n').map((l, j) => <span key={j}>{j > 0 && <br />}{l.split('**').map((x, k) => (k % 2 ? <b key={k}>{x}</b> : x))}</span>)}</p>)}</>
}
export const Stars = ({ n, size = 18, pop }: { n: number; size?: number; pop?: boolean }) => <span className={`stars${pop ? ' pop' : ''}`} role="img" aria-label={`${n} of 3 stars`}>{[1, 2, 3].map(i => <Star key={i} size={size} className={i <= n ? 'on' : ''} strokeWidth={2.4} />)}</span>
export const Meter = ({ now, max, cells = 10, label }: { now: number; max: number; cells?: number; label?: string }) =>
  <div className="meter" role="meter" aria-valuenow={now} aria-valuemax={max} aria-label={label}>{Array.from({ length: cells }, (_, i) => <i key={i} className={now / max >= (i + 1) / cells - 1e-9 || (i === 0 && now > 0) ? 'f' : ''} style={{ transitionDelay: `${i * 35}ms` }} />)}</div>

export function ThemeButton() {
  const dark = useStore(s => s.prefs.theme) && document.documentElement.dataset.theme === 'dark'
  return <button type="button" className="round" aria-label={dark ? 'Switch to the light theme' : 'Switch to the dark theme'} title={dark ? 'Light theme' : 'Dark theme'} onClick={e => flipTheme(e.currentTarget)}>{dark ? <Sun size={20} strokeWidth={2.4} /> : <Moon size={20} strokeWidth={2.4} />}</button>
}
export function MuteButton() {
  const muted = useStore(s => s.prefs.muted), set = useStore(s => s.setPrefs)
  return <button type="button" className="round" aria-label={muted ? 'Turn sounds on' : 'Turn sounds off'} title={muted ? 'Sounds on' : 'Sounds off'} onClick={() => { set({ muted: !muted }); if (muted) setTimeout(() => playSound('correct')) }}>{muted ? <VolumeX size={20} strokeWidth={2.4} /> : <Volume2 size={20} strokeWidth={2.4} />}</button>
}
export function Meta() {
  const b = useLearn(s => s.brief), gain = useLearn(s => s.gain)
  if (!b) return null
  return <Link to="/progress" className="meta" title={`${b.today} of ${b.goal} XP today`}>
    <span className={b.active ? 'lit' : ''}><Flame size={21} strokeWidth={2.5} /><b>{b.streak}</b></span><span className="xp"><Zap size={20} strokeWidth={2.5} /><b>{b.xp.toLocaleString()}</b>{gain && <em key={gain.key}>+{gain.n}</em>}</span></Link>
}
/** Badges and milestones, one at a time. */
export function Party() {
  const p = useLearn(s => s.party[0]), next = useLearn(s => s.next), busy = useLearn(s => s.busy)
  useEffect(() => { if (p && !busy) playSound('badge') }, [p?.key, busy])
  if (!p || busy) return null
  const Icon = ICON[p.icon] ?? Trophy
  return <div className="party" role="dialog" aria-modal aria-label={p.title} key={p.key} onClick={next}><Confetti n={46} /><div className="party-card" onClick={e => e.stopPropagation()}><span className="medal big on"><Icon size={52} strokeWidth={2.2} /></span><small>{p.kind === 'badge' ? 'New badge' : 'Milestone reached'}</small><h2>{p.title}</h2><p>{p.text}</p><Button kind="primary" size="lg" autoFocus onClick={next}>Nice</Button></div></div>
}
/** Nothing is requested from YouTube until the learner presses play. */
export function Video({ id, title, by, note, compact }: { id: string; title: string; by: string; note?: string; compact?: boolean }) {
  const [on, setOn] = useState(false)
  return <figure className={`video${compact ? ' compact' : ''}`}>
    <div className="screen">{on ? <iframe src={`https://www.youtube-nocookie.com/embed/${id}?autoplay=1&rel=0`} title={title} allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
      : <button type="button" onClick={() => setOn(true)} aria-label={`Play the video: ${title}`}><span className="playkey"><PlayIcon size={34} fill="currentColor" /></span><b>{title}</b><span>{by}</span></button>}</div>
    <figcaption>{note && <span>{note} </span>}<a href={`https://www.youtube.com/watch?v=${id}`} target="_blank" rel="noreferrer">Open on YouTube</a></figcaption></figure>
}
export const Greeting = ({ children }: { children: ReactNode }) => <div className="greeting"><Pim act="wave" /><div className="bubble">{children}</div></div>
