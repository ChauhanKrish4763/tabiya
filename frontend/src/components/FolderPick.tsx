import { useEffect, useRef, useState } from 'react'
import { get } from '../lib/api'
import { Field } from './ui'

/** Choose one of the folders in use, or name a new one. */
export function FolderPick({ value, onChange }: { value: string; onChange: (folder: string) => void }) {
  const [folders, setFolders] = useState<string[]>([]), [fresh, setFresh] = useState(false), box = useRef<HTMLInputElement>(null)
  useEffect(() => { get('/studies').then((s: any[]) => setFolders(s.map(x => x.folder).filter(Boolean))).catch(() => {}) }, [])
  useEffect(() => { if (fresh) box.current?.focus() }, [fresh])
  const all = [...new Set([...folders, ...(value && !fresh ? [value] : [])])].sort((a, b) => a.localeCompare(b))
  return <>
    <Field label="Folder" hint="Optional"><select value={fresh ? '+' : value} onChange={e => { const v = e.target.value; setFresh(v === '+'); onChange(v === '+' ? '' : v) }}>
      <option value="">No folder</option>{all.map(f => <option key={f} value={f}>{f}</option>)}<option value="+">Create a new folder +</option></select></Field>
    {fresh && <Field label="New folder"><input ref={box} value={value} maxLength={60} placeholder="Name of the folder" onChange={e => onChange(e.target.value)} /></Field>}
  </>
}
