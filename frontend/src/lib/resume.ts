/** The game in progress, so the Play tab returns to it, and the clock as it stood when the page was left. */
import { create } from 'zustand'

const read = <T,>(k: string): T | null => { try { return JSON.parse(localStorage.getItem(k) ?? 'null') } catch { return null } }
const write = (k: string, v: unknown) => { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, JSON.stringify(v)) } catch { /* storage is full or blocked: the moves are on the server anyway */ } }

type Current = { user: number; id: string }
export const useCurrent = create<{ game: Current | null }>(() => ({ game: read<Current>('current-game') }))
export const setCurrent = (game: Current | null) => { write('current-game', game); useCurrent.setState({ game }) }
export const dropCurrent = (id: string) => { write(`clock-${id}`, null); if (useCurrent.getState().game?.id === id) setCurrent(null) }

export const saveClock = (id: string, plies: number, left: number) => write(`clock-${id}`, { plies, left })
/** Seconds the player to move had left, if the game has not moved on since. */
export const savedClock = (id: string, plies: number): number | null => { const s = read<{ plies: number; left: number }>(`clock-${id}`); return s && s.plies === plies ? s.left : null }
