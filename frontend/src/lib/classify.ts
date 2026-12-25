import { useEffect, useState } from 'react'
import { CLS } from '../components/analysis'
import { post } from './api'
import type { Variant } from './chess'
import { useStore } from './store'

const seen = new Map<string, string>()
/** Rates the move that led to the position on show, as a badge for its destination square. */
export function useMoveBadge(on: boolean, before: string | undefined, uci: string | undefined, variant: Variant) {
  const wanted = useStore(s => s.prefs.moveSymbols) && on && !!before && !!uci, key = `${variant}|${before}|${uci}`
  const [, redraw] = useState(0)
  useEffect(() => {
    if (!wanted || seen.has(key)) return
    let live = true
    // A short pause, so holding an arrow key does not queue a search for every move passed.
    const h = setTimeout(() => post('/analysis/classify', { fen: before, uci, variant, depth: 13 }).then(r => { seen.set(key, r.cls); if (live) redraw(n => n + 1) }).catch(() => {}), 180)
    return () => { live = false; clearTimeout(h) }
  }, [key, wanted])
  const cls = wanted ? seen.get(key) : undefined
  if (!cls || !uci) return null
  return { sq: uci.slice(2, 4), cls, glyph: CLS[cls].glyph }
}
