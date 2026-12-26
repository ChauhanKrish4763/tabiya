import { useEffect, useRef, useState } from 'react'
import { turnOf, winPct, type Score, type Variant } from './chess'
import { send, useConn, useMsg } from './socket'

export type Eval = { fen: string; depth: number; lines: Score[]; nps: number; done: boolean; error?: string; over?: boolean; cached?: boolean }
/**
 * Moves worth an arrow: the best one, and the second only if it is safe too. Safe means that it gives away almost none of the winning
 * chances (under 5 points, what a review still calls good) and does not leave the player losing. Very shallow searches are not trusted.
 */
export function goodMoves(ev: Eval): string[] {
  const [best, second] = ev.lines, mine = (s: Score) => (turnOf(ev.fen) === 'w' ? winPct(s) : 100 - winPct(s))
  if (!best?.pv[0]) return []
  const safe = second?.pv[0] && ev.depth >= 10 && mine(best) - mine(second) < 5 && mine(second) >= 35
  return safe ? [best.pv[0], second.pv[0]] : [best.pv[0]]
}
let seq = 0
/** Live analysis of one position. The server runs one search per tab and cancels the previous one. */
export function useEngine(fen: string, variant: Variant, on: boolean, multipv = 1) {
  const [ev, setEv] = useState<Eval | null>(null)
  const id = useRef(0)
  const epoch = useConn(s => s.epoch)
  const [deep, setDeep] = useState(0)
  useEffect(() => { setDeep(0) }, [fen])
  useEffect(() => {
    if (!on) { send({ t: 'stop' }); id.current = 0; return }
    const h = window.setTimeout(() => { // skip positions the user is only scrolling past
      id.current = ++seq
      send({ t: 'analyse', id: id.current, fen, variant, multipv, deeper: deep > 0 })
    }, 90)
    return () => clearTimeout(h)
  }, [fen, variant, on, multipv, epoch, deep])
  useEffect(() => () => { send({ t: 'stop' }) }, [])
  useMsg('eval', m => { if (m.id === id.current && id.current) setEv({ fen, depth: m.depth ?? 0, lines: m.lines ?? [], nps: m.nps ?? 0, done: m.done, error: m.error, over: m.over, cached: m.cached }) })
  const current = ev && ev.fen === fen ? ev : null
  return { ev: current, last: ev, deeper: () => setDeep(d => d + 1) }
}
