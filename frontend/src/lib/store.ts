import { create } from 'zustand'
import { get, post, put, setAuthLost } from './api'
import { connect, disconnect } from './socket'
import { configureSound, type Pack } from './sound'

export type Level = 'beginner' | 'intermediate' | 'advanced'
export type Prefs = {
  theme: 'dark' | 'light' | 'system'; board: string; custom: { light: string; dark: string }; pieces: string
  sound: Pack; volume: number; muted: boolean; anim: number; coords: 'inside' | 'outside' | 'off'
  playedArrow: boolean; arrowUnder: boolean; showDests: boolean; autoQueen: boolean; premove: boolean
  evalBar: boolean; evalNumbers: boolean; moveSymbols: boolean; evalSide: 'left' | 'right'; evalStyle: 'classic' | 'contrast'; engineLines: number; engineArrows: boolean; level: Level
}
export const DEFAULTS: Prefs = {
  theme: 'light', board: 'clay', custom: { light: '#e9e4d4', dark: '#6b7f8c' }, pieces: 'rhosgfx', sound: 'toy', volume: 0.7, muted: false, anim: 180,
  coords: 'inside', playedArrow: true, arrowUnder: false, showDests: true, autoQueen: false, premove: true, evalBar: true, evalNumbers: true, moveSymbols: true,
  evalSide: 'left', evalStyle: 'classic', engineLines: 3, engineArrows: true, level: 'intermediate',
}
export type User = { id: number; username: string; guest: boolean; admin: boolean; prefs: Partial<Prefs>; created_at: number }
type S = { user: User | null; ready: boolean; prefs: Prefs; setPrefs: (p: Partial<Prefs>) => void; enter: (u: User) => void; logout: () => Promise<void>; load: () => Promise<void> }

let saveTimer: number | undefined
const isDark = (t: Prefs['theme']) => t === 'dark' || (t === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
function apply(p: Prefs) {
  const dark = isDark(p.theme)
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  document.querySelector<HTMLMetaElement>('meta[name=theme-color]')!.content = dark ? '#2b1420' : '#f7d7ae'
  configureSound({ pack: p.sound, volume: p.volume, muted: p.muted })
}
/** Switch between light and dark, with the new theme growing out of the button that was pressed. */
export function flipTheme(from: Element) {
  const root = document.documentElement, set = () => useStore.getState().setPrefs({ theme: root.dataset.theme === 'dark' ? 'light' : 'dark' })
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return set()
  const r = from.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, R = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))
  document.startViewTransition(set).ready.then(() => root.animate({ clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${R}px at ${x}px ${y}px)`] }, { duration: 600, easing: 'cubic-bezier(.6,0,.2,1)', pseudoElement: '::view-transition-new(root)' })).catch(() => {})
}
export const useStore = create<S>((set, getState) => ({
  user: null, ready: false, prefs: DEFAULTS,
  setPrefs: patch => {
    const prefs = { ...getState().prefs, ...patch }
    apply(prefs)
    set({ prefs })
    localStorage.setItem('theme', prefs.theme)
    clearTimeout(saveTimer)
    if (getState().user) saveTimer = window.setTimeout(() => put('/auth/prefs', prefs).catch(() => {}), 500)
  },
  enter: user => { const prefs = { ...DEFAULTS, theme: (localStorage.getItem('theme') as Prefs['theme']) ?? DEFAULTS.theme, ...user.prefs }; localStorage.setItem('theme', prefs.theme); apply(prefs); set({ user, prefs, ready: true }); connect() },
  logout: async () => { await post('/auth/logout').catch(() => {}); disconnect(); Object.keys(sessionStorage).filter(k => k.startsWith('analysis-draft')).forEach(k => sessionStorage.removeItem(k)); set({ user: null }) },
  load: async () => {
    apply({ ...DEFAULTS, theme: (localStorage.getItem('theme') as Prefs['theme']) ?? 'system' })
    try { getState().enter(await get<User>('/auth/me')) } catch { set({ ready: true, user: null }) }
  },
}))
setAuthLost(() => { disconnect(); useStore.setState({ user: null }) })
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => apply(useStore.getState().prefs))

export const useToast = create<{ items: { id: number; text: string; bad?: boolean }[] }>(() => ({ items: [] }))
let tid = 0
export function toast(text: string, bad = false) {
  const id = ++tid
  useToast.setState(s => ({ items: [...s.items.slice(-2), { id, text, bad }] }))
  setTimeout(() => useToast.setState(s => ({ items: s.items.filter(i => i.id !== id) })), bad ? 6000 : 3200)
}
export const fail = (e: unknown) => toast(e instanceof Error ? e.message : 'Something went wrong.', true)
