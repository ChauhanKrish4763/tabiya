export class ApiError extends Error { constructor(public status: number, message: string) { super(message) } }
let onAuthLost = () => {}
export const setAuthLost = (f: () => void) => { onAuthLost = f }

export async function req<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch('/api' + path, { method, credentials: 'same-origin', headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined, body: body !== undefined ? JSON.stringify(body) : undefined })
  } catch { throw new ApiError(0, 'Cannot reach the server. Check that this device is on the same network.') }
  if (!r.ok) {
    let msg = `The server answered with an error (${r.status}).`
    try { const d = (await r.json()).detail; msg = typeof d === 'string' ? d : Array.isArray(d) ? 'Some values are not valid. Check the form and try again.' : msg } catch { /* not JSON */ }
    if (r.status === 401 && !path.startsWith('/auth/')) onAuthLost()
    throw new ApiError(r.status, msg)
  }
  return (r.headers.get('content-type')?.includes('json') ? r.json() : r.text()) as Promise<T>
}
export const get = <T = any>(p: string) => req<T>('GET', p)
export const post = <T = any>(p: string, b: unknown = {}) => req<T>('POST', p, b)
export const put = <T = any>(p: string, b: unknown = {}) => req<T>('PUT', p, b)
export const del = <T = any>(p: string) => req<T>('DELETE', p)
export const qs = (o: Record<string, unknown>) => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== '' && v != null).map(([k, v]) => [k, String(v)])).toString()

export function download(name: string, text: string, type = 'application/x-chess-pgn') {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}
/** Clipboard access needs HTTPS in browsers; a LAN address is plain HTTP, so fall back to a hidden field. */
export async function copy(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true } catch { /* fall through */ }
  const t = document.createElement('textarea')
  t.value = text; t.style.position = 'fixed'; t.style.opacity = '0'
  ;(document.querySelector('dialog[open]') ?? document.body).append(t); t.select() // the page behind an open dialog cannot be focused
  const ok = document.execCommand('copy')
  t.remove()
  return ok
}
