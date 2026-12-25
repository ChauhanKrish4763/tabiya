/** One reconnecting WebSocket per tab. */
import { create } from 'zustand'
import { useEffect, useRef } from 'react'

type Msg = { t: string; [k: string]: any }
type Handler = (m: Msg) => void
const handlers = new Map<string, Set<Handler>>()
let ws: WebSocket | null = null
let wanted = false, retry = 0, timer: number | undefined
export const useConn = create<{ up: boolean; epoch: number }>(() => ({ up: false, epoch: 0 }))

function open() {
  if (!wanted || ws) return
  ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`)
  ws.onopen = () => { retry = 0; useConn.setState(s => ({ up: true, epoch: s.epoch + 1 })) }
  ws.onmessage = e => { const m = JSON.parse(e.data) as Msg; handlers.get(m.t)?.forEach(h => h(m)) }
  ws.onclose = () => {
    ws = null
    useConn.setState({ up: false })
    if (wanted) { clearTimeout(timer); timer = window.setTimeout(open, Math.min(8000, 400 * 2 ** retry++)) }
  }
}
export function connect() { wanted = true; open() }
export function disconnect() { wanted = false; clearTimeout(timer); ws?.close() }
export function send(m: Msg): boolean { if (ws?.readyState !== WebSocket.OPEN) return false; ws.send(JSON.stringify(m)); return true }
document.addEventListener('visibilitychange', () => { if (!document.hidden && wanted && !ws) { clearTimeout(timer); retry = 0; open() } })

export function useMsg(type: string, fn: Handler) {
  const ref = useRef(fn)
  ref.current = fn
  useEffect(() => {
    const h: Handler = m => ref.current(m)
    if (!handlers.has(type)) handlers.set(type, new Set())
    handlers.get(type)!.add(h)
    return () => { handlers.get(type)!.delete(h) }
  }, [type])
}
