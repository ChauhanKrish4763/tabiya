import { X } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { soon } from '../lib/images'
import { useToast } from '../lib/store'

export const Button = ({ kind = 'plain', size, className = '', ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { kind?: 'primary' | 'plain' | 'ghost' | 'danger' | 'go'; size?: 'sm' | 'lg' }) =>
  <button type="button" {...p} className={`btn ${kind} ${size ?? ''} ${className}`} />
export const IconBtn = ({ label, on, className = '', ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string; on?: boolean }) =>
  <button type="button" {...p} title={label} aria-label={label} aria-pressed={on} className={`icon-btn ${on ? 'on' : ''} ${className}`} />
export function Segmented<T extends string | number>({ value, onChange, options, label }: { value: T; onChange: (v: T) => void; options: [T, ReactNode][]; label: string }) {
  return <div className="segmented" role="radiogroup" aria-label={label}>{options.map(([v, l]) => <button type="button" role="radio" aria-checked={v === value} key={String(v)} className={v === value ? 'on' : ''} onClick={() => onChange(v)}>{l}</button>)}</div>
}
export const Switch = ({ checked, onChange, children, disabled }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode; disabled?: boolean }) =>
  <label className={`switch ${disabled ? 'off' : ''}`}><span>{children}</span><input type="checkbox" role="switch" checked={checked} disabled={disabled} onChange={e => onChange(e.target.checked)} /><i /></label>
export const Field = ({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) => <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>
export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => <div className="empty"><strong>{title}</strong>{children && <div>{children}</div>}</div>
export const Loading = ({ what = 'Loading' }: { what?: string }) => <div className="loading" role="status"><i><b /><b /><b /></i>{what}…</div>
export const Page = ({ title, actions, children, sub }: { title: string; sub?: ReactNode; actions?: ReactNode; children: ReactNode }) =>
  <div className="page"><header className="page-head"><div><h1>{title}</h1>{sub && <p>{sub}</p>}</div>{actions && <div className="actions">{actions}</div>}</header>{children}</div>
export const Card = ({ title, children, to, className = '', actions }: { title?: ReactNode; children?: ReactNode; to?: string; className?: string; actions?: ReactNode }) => {
  const body = <>{title && <div className="card-head"><h2>{title}</h2>{actions}</div>}{children}</>
  return to ? <Link to={to} className={`card link ${className}`}>{body}</Link> : <section className={`card ${className}`}>{body}</section>
}
export function Dialog({ title, onClose, children, wide, whole }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean; /** Open only once the pictures inside are ready. */ whole?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current!, open = () => { if (live && !d.open) d.showModal() }
    let live = true
    if (whole) void soon([...d.querySelectorAll('img')]).then(open); else open()
    return () => { live = false; d.close() }
  }, [])
  return <dialog ref={ref} className={wide ? 'wide' : ''} onCancel={e => { e.preventDefault(); onClose() }} onClick={e => { if (e.target === ref.current) onClose() }}>
    <div className="dlg"><header><h2>{title}</h2><IconBtn label="Close" onClick={onClose}><X size={18} /></IconBtn></header>{children}</div>
  </dialog>
}
export const Toasts = () => <div className="toasts" role="status" aria-live="polite">{useToast(s => s.items).map(t => <div key={t.id} className={t.bad ? 'bad' : ''}>{t.text}</div>)}</div>
export const Pager = ({ page, total, size, onPage }: { page: number; total: number; size: number; onPage: (p: number) => void }) => total <= size ? null :
  <div className="pager"><Button size="sm" disabled={!page} onClick={() => onPage(page - 1)}>Previous</Button><span>{page * size + 1}-{Math.min(total, (page + 1) * size)} of {total.toLocaleString()}</span><Button size="sm" disabled={(page + 1) * size >= total} onClick={() => onPage(page + 1)}>Next</Button></div>
export const when = (ts: number) => new Date(ts * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: new Date(ts * 1000).getFullYear() === new Date().getFullYear() ? undefined : 'numeric' })
export const tcText = (i: number | null | undefined, inc: number | null | undefined) => !i ? 'No clock' : `${i % 60 ? (i / 60).toFixed(1) : i / 60}+${inc ?? 0}`
export const clockText = (s: number) => { const t = Math.max(0, s), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), x = t % 60; return h ? `${h}:${String(m).padStart(2, '0')}:${String(Math.floor(x)).padStart(2, '0')}` : t < 20 ? `${m}:${x < 10 ? '0' : ''}${(Math.floor(x * 10) / 10).toFixed(1)}` : `${m}:${String(Math.floor(x)).padStart(2, '0')}` }
export function groupBy(xs: any[], key: (x: any) => string): [string, any[]][] {
  const m = new Map<string, any[]>()
  for (const x of xs) { const k = key(x); if (!m.has(k)) m.set(k, []); m.get(k)!.push(x) }
  return [...m]
}
