/** Progress shown on every page: XP, streak and today's goal, and the queue of things worth celebrating. */
import { create } from 'zustand'
import { get } from './api'
import { playSound } from './sound'

export type Track = 'basics' | 'tactics' | 'opening' | 'middlegame' | 'endgame'
export const TRACK: Record<Track, string> = { basics: 'Basics', tactics: 'Tactics', opening: 'Opening', middlegame: 'Middlegame', endgame: 'Endgame' }
export type Brief = { xp: number; today: number; goal: number; streak: number; best: number; active: boolean; placed: boolean }
export type News = { badges: { id: string; title: string; how: string; icon: string }[]; goals: { id: number; title: string }[] }
export type Shape = { f: string; t?: string; b: 'green' | 'red' | 'blue' | 'yellow' }
export type LineMove = { u: string; s: string; c: string; sh: Shape[] }
type Base = { src?: number; card?: number; lesson?: string }
export type Step = Base & (
  | { t: 'read'; title: string; text: string; fen: string; side: 'w' | 'b'; sh: Shape[] }
  | { t: 'walk'; title: string; text: string; fen: string; side: 'w' | 'b'; moves: LineMove[] }
  | { t: 'line'; title: string; text: string; fen: string; side: 'w' | 'b'; moves: LineMove[]; ref?: string }
  | { t: 'find'; prompt: string; fen: string; side: 'w' | 'b'; line: string[]; san: string[]; accept: string[]; why: string; hint: string; wrong: Record<string, string>; sh: Shape[]; loose?: boolean }
  | { t: 'tap'; prompt: string; fen: string; side: 'w' | 'b'; squares: string[]; why: string }
  | { t: 'quiz'; prompt: string; options: string[]; answer: number; why: string; fen: string; side: 'w' | 'b'; sh: Shape[] }
  | { t: 'video'; id: string; title: string; by: string; note: string }
  | { t: 'puzzle'; id: string; fen: string; moves: string[]; rating: number; themes: string[]; text: string; theme?: string }
  | { t: 'spar'; id: string; title: string; fen: string; goal: 'win' | 'draw'; tip: string; color: 'w' | 'b'; group: string })
export type LessonData = { id: string; title: string; track: Track; blurb: string; rank: number; steps: Step[]; more: { to: string; label: string }[]; opening: string | null; times: number; allowed?: number }

type Party = { key: number; kind: 'badge' | 'goal'; title: string; text: string; icon: string }
type S = { brief: Brief | null; gain: { n: number; key: number } | null; party: Party[]; /** A lesson is running, so celebrations wait. */ busy: boolean; take: (b: Partial<Brief> & { news?: News }, quiet?: boolean) => void; next: () => void }
let k = 0
export const useLearn = create<S>((set, getState) => ({
  brief: null, gain: null, party: [], busy: false,
  take: (b, quiet) => {
    const old = getState().brief, news = b.news
    if (b.xp !== undefined) {
      const { xp, today, goal, streak, best, active, placed } = b as Brief
      set({ brief: { xp, today, goal, streak, best, active, placed } })
      if (old && xp > old.xp && !quiet) { set({ gain: { n: xp - old.xp, key: ++k } }); playSound('xp') }
    }
    if (news?.badges.length || news?.goals.length) set(s => ({ party: [...s.party, ...news.badges.map(x => ({ key: ++k, kind: 'badge' as const, title: x.title, text: x.how, icon: x.icon })), ...news.goals.map(x => ({ key: ++k, kind: 'goal' as const, title: x.title, text: 'You reached your milestone', icon: 'trophy' }))] }))
  },
  next: () => set(s => ({ party: s.party.slice(1) })),
}))
let pending = 0
/** Ask the server for the latest numbers. Several calls close together become one. */
export function refreshLearn(ms = 250) { clearTimeout(pending); pending = window.setTimeout(() => { get('/learn/brief').then(b => useLearn.getState().take(b)).catch(() => {}) }, ms) }
