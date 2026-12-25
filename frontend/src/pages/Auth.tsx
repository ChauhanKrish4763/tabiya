import { useEffect, useState } from 'react'
import { MiniBoard } from '../board/Board'
import { Pim } from '../components/Pim'
import { Button, Field } from '../components/ui'
import { get, post } from '../lib/api'
import { useStore, type User } from '../lib/store'

export function Auth() {
  const enter = useStore(s => s.enter)
  const [mode, setMode] = useState<'login' | 'register'>('login'), [name, setName] = useState(''), [pw, setPw] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const [conf, setConf] = useState({ guests: false, registration: true, first_run: false })
  useEffect(() => { get('/auth/config').then(c => { setConf(c); if (c.first_run) setMode('register') }).catch(e => setErr(e.message)) }, [])
  const go = async (path: string, body?: unknown) => { setBusy(true); setErr(''); try { enter(await post<User>(path, body)) } catch (e) { setErr((e as Error).message) } finally { setBusy(false) } }
  return (
    <div className="auth">
      <div className="auth-art"><MiniBoard fen="r1bqr1k1/pp1nbppp/2p2n2/3p4/3P1B2/2NBPN2/PPQ2PPP/R4RK1 b - - 0 10" lastMove="e1g1" theme="clay" pieces="rhosgfx" /></div>
      <form onSubmit={e => { e.preventDefault(); void go(`/auth/${mode}`, { username: name, password: pw }) }}>
        <Pim act="wave" />
        <h1>Tabiya</h1>
        <p>{conf.first_run ? 'Create the first account. It will also manage this server.' : mode === 'login' ? 'Welcome back. The path is where you left it.' : 'Your games and training stay on this server.'}</p>
        <Field label="Username"><input value={name} onChange={e => setName(e.target.value)} autoComplete="username" autoCapitalize="none" autoFocus required /></Field>
        <Field label="Password" hint={mode === 'register' ? 'At least 8 characters' : undefined}><input type="password" value={pw} onChange={e => setPw(e.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required /></Field>
        {err && <p className="error" role="alert">{err}</p>}
        <Button kind="primary" size="lg" type="submit" disabled={busy}>{mode === 'login' ? 'Log in' : 'Create account'}</Button>
        <div className="auth-alt">
          {conf.registration && !conf.first_run && <button type="button" className="textlink" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setErr('') }}>{mode === 'login' ? 'Create an account' : 'I already have an account'}</button>}
          {conf.guests && !conf.first_run && <button type="button" className="textlink" disabled={busy} onClick={() => void go('/auth/guest')}>Continue as guest</button>}
        </div>
      </form>
    </div>
  )
}
