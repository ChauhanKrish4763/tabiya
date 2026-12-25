/** Variation tree, in the same JSON shape the server stores. All operations return new objects. */
import { play } from './chess'

export type Brush = 'green' | 'red' | 'blue' | 'yellow'
export type Shape = { f: string; t?: string; b: Brush }
export type Node = { u?: string; s?: string; c?: string; n?: number[]; sh?: Shape[]; imp?: boolean; k: Node[]; fen?: string; variant?: string }
export type Path = string[]

export const nodeAt = (t: Node, p: Path): Node | null => {
  let n: Node | undefined = t
  for (const u of p) { n = n.k.find(c => c.u === u); if (!n) return null }
  return n
}
export function update(t: Node, p: Path, fn: (n: Node) => Node): Node {
  if (!p.length) return fn(t)
  return { ...t, k: t.k.map(c => (c.u === p[0] ? update(c, p.slice(1), fn) : c)) }
}
export function add(t: Node, p: Path, uci: string, fen: string): [Node, Path] | null {
  const here = nodeAt(t, p)
  if (!here) return null
  if (here.k.some(c => c.u === uci)) return [t, [...p, uci]]
  const m = play(fen, uci)
  if (!m) return null
  return [update(t, p, n => ({ ...n, k: [...n.k, { u: uci, s: m.san, k: [] }] })), [...p, uci]]
}
export const remove = (t: Node, p: Path): Node => update(t, p.slice(0, -1), n => ({ ...n, k: n.k.filter(c => c.u !== p[p.length - 1]) }))
export const promote = (t: Node, p: Path): Node =>
  update(t, p.slice(0, -1), n => ({ ...n, k: [...n.k.filter(c => c.u === p[p.length - 1]), ...n.k.filter(c => c.u !== p[p.length - 1])] }))
/** From a node, follow first children to the end. */
export function tail(t: Node, p: Path): Path {
  const out = [...p]
  let n = nodeAt(t, p)
  while (n?.k.length) { out.push(n.k[0].u!); n = n.k[0] }
  return out
}
export function fromMoves(moves: string[], fen: string): Node {
  const root: Node = { k: [] }
  let cur = root, f = fen
  for (const u of moves) {
    const m = play(f, u)
    if (!m) break
    const n: Node = { u, s: m.san, k: [] }
    cur.k.push(n); cur = n; f = m.fen
  }
  return root
}
const cache = new Map<string, string>()
export function fenAt(start: string, p: Path): string {
  if (!p.length) return start
  const key = start + p.join('')
  const hit = cache.get(key)
  if (hit) return hit
  const m = play(fenAt(start, p.slice(0, -1)), p[p.length - 1])
  if (cache.size > 5000) cache.clear()
  const fen = m?.fen ?? start
  cache.set(key, fen)
  return fen
}
export const count = (t: Node): number => t.k.reduce((a, c) => a + 1 + count(c), 0)
export const NAGS: Record<number, string> = { 1: '!', 2: '?', 3: '!!', 4: '??', 5: '!?', 6: '?!' }
