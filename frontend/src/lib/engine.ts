import { useEffect, useRef, useState } from 'react'
import type { Score, Variant } from './chess'
import { send, useConn, useMsg } from './socket'

export type Eval = { fen: string; depth: number; lines: Score[]; nps: number; done: boolean; error?: string; over?: boolean; cached?: boolean }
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
