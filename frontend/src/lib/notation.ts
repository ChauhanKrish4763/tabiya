import { copy, download, post } from './api'
import { START, type Variant } from './chess'
import { toast } from './store'
import type { Node } from './tree'

/** An analysis as PGN: every line with its comments, symbols and arrows. "Import analysis" reads the same text back. */
export type Notation = { tree: Node; title: string; fen?: string; variant?: Variant; headers?: Record<string, unknown> }
const toPgn = (n: Notation): Promise<string> => post('/studies/pgn/export', {
  tree: n.tree, fen: n.fen ?? START, variant: n.variant ?? 'standard',
  headers: { Event: n.title, ...Object.fromEntries(Object.entries(n.headers ?? {}).filter(([, v]) => v != null && v !== '')) },
})
export const downloadPgn = async (n: Notation) => download(`${n.title.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '').toLowerCase() || 'analysis'}.pgn`, await toPgn(n))
export const copyPgn = async (n: Notation) => { if (await copy(await toPgn(n))) toast('PGN copied, with its comments.'); else toast('This browser did not allow copying. Use Export PGN instead.', true) }
