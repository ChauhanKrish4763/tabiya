import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { get, qs } from '../lib/api'
import type { Color } from '../lib/chess'
import { WDL } from './charts'
import { Segmented } from './ui'

const BANDS: [number, string][] = [[1, 'Under 1400'], [2, '1400-1799'], [3, '1800-2199'], [4, '2200+']]
export function Explorer({ fen, onPlay, onHover, color }: { fen: string; onPlay: (uci: string) => void; onHover?: (u: string | null) => void; color?: Color }) {
  const [src, setSrc] = useState<'masters' | 'players' | 'mine'>('masters'), [bands, setBands] = useState([1, 2, 3, 4]), [d, setD] = useState<any>(null), [err, setErr] = useState('')
  useEffect(() => {
    let live = true
    const h = setTimeout(() => get('/openings/explore?' + qs({ fen, src, bands: bands.join(','), color: src === 'mine' ? color : '' })).then(x => { if (live) { setD(x); setErr('') } }).catch(e => { if (live) setErr(e.message) }), 60)
    return () => { live = false; clearTimeout(h) }
  }, [fen, src, bands.join(), color])
  return <div className="explorer">
    <Segmented label="Statistics from" value={src} onChange={setSrc} options={[['masters', 'Masters'], ['players', 'Online players'], ['mine', 'My games']]} />
    {src === 'players' && <div className="chips small">{BANDS.map(([n, l]) => <button type="button" key={n} aria-pressed={bands.includes(n)} className={bands.includes(n) ? 'on' : ''} onClick={() => setBands(bands.includes(n) ? (bands.length > 1 ? bands.filter(b => b !== n) : bands) : [...bands, n].sort())}>{l}</button>)}</div>}
    {err && <p className="error">{err}</p>}
    {d && <>
      <p className="opening-name">{d.opening ? <><b>{d.opening.eco}</b> {d.opening.name}</> : <span className="muted">{fen.startsWith('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w') ? 'Starting position' : 'No named opening here'}</span>}</p>
      {!d.available && src !== 'mine' && <p className="muted">The opening database is not installed yet. Run scripts/build_openings.py on the server.</p>}
      {d.moves.length ? <table className="exp"><thead><tr><th>Move</th><th>Games</th><th>White wins, draw, Black wins</th></tr></thead><tbody>{d.moves.slice(0, 14).map((m: any) => <tr key={m.uci} onMouseEnter={() => onHover?.(m.uci)} onMouseLeave={() => onHover?.(null)}>
        <td><button type="button" title={m.name ?? undefined} onClick={() => { onHover?.(null); onPlay(m.uci) }}>{m.san}</button></td><td>{Math.round(m.total / d.total * 100)}%<small>{m.total.toLocaleString()}</small></td><td><WDL w={m.w} d={m.d} l={m.b} names={['White wins', 'Draws', 'Black wins']} /></td></tr>)}</tbody></table>
        : d.available || src === 'mine' ? <p className="muted">{src === 'mine' ? 'None of your games reached this position.' : 'No games in the database reached this position.'}</p> : null}
      {d.games.length > 0 && <><h3>{src === 'mine' ? 'Your games' : 'Top games'}</h3><ul className="list tight">{d.games.map((g: any) => <li key={g.id}><Link to={src === 'mine' ? `/review/${g.id}` : `/analysis?lib=${g.id}`}>{g.white} - {g.black}</Link><span className="muted">{g.result.replace(/1\/2/g, '½')} {g.year ?? ''}</span></li>)}</ul></>}
      <p className="muted small">Game results from the database, not engine evaluations.</p>
    </>}
  </div>
}
