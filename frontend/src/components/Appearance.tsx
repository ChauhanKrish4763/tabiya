import { Volume2 } from 'lucide-react'
import { MiniBoard } from '../board/Board'
import { SOUND_NAMES, SOUND_PACKS, playSound } from '../lib/sound'
import { useStore } from '../lib/store'
import { BOARDS, LOOKS, PIECE_GROUPS } from '../lib/themes'
import { Field, Segmented, Switch } from './ui'

const DEMO = 'r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 5 4'
export function Appearance() {
  const { prefs: p, setPrefs } = useStore()
  const swatch = (b: (typeof BOARDS)[number]) => {
    const t = b.id === 'custom' ? { ...b, ...p.custom } : b
    return <button type="button" key={b.id} aria-pressed={p.board === b.id} className={p.board === b.id ? 'on' : ''} onClick={() => setPrefs({ board: b.id })}>
      <i style={t.img ? { backgroundImage: `url(${t.img})`, backgroundSize: '400%' } : { background: `repeating-conic-gradient(${t.dark} 0 25%, ${t.light} 0 50%)` }} />{b.name}</button>
  }
  return (
    <div className="appearance">
      <div className="demo"><MiniBoard fen={DEMO} lastMove="e1g1" /></div>
      <div className="stack">
        <fieldset><legend>Complete looks</legend><div className="looks">{LOOKS.map(k => { const on = p.board === k.board && p.pieces === k.pieces && p.sound === k.sound; return <button type="button" key={k.id} aria-pressed={on} className={on ? 'on' : ''} onClick={() => { setPrefs({ board: k.board, pieces: k.pieces, sound: k.sound }); setTimeout(() => playSound('move', k.sound, true)) }}><MiniBoard fen="4k3/8/8/3q4/4N3/8/8/4K3 w - - 0 1" theme={k.board} pieces={k.pieces} />{k.name}</button> })}</div></fieldset>
        <fieldset><legend>Board</legend>{(['Flat', 'Natural', 'Lichess'] as const).map(g => <div key={g} className="stack"><h4>{g}</h4><div className="swatches">{BOARDS.filter(b => b.group === g).map(swatch)}</div></div>)}
          {p.board === 'custom' && <div className="row-fields"><Field label="Light squares"><input type="color" value={p.custom.light} onChange={e => setPrefs({ custom: { ...p.custom, light: e.target.value } })} /></Field><Field label="Dark squares"><input type="color" value={p.custom.dark} onChange={e => setPrefs({ custom: { ...p.custom, dark: e.target.value } })} /></Field></div>}
        </fieldset>
        <fieldset><legend>Pieces</legend>{PIECE_GROUPS.map(([g, sets]) => <div key={g} className="stack"><h4>{g}</h4><div className="sets">{sets.map(([id, name]) => <button type="button" key={id} aria-pressed={p.pieces === id} className={p.pieces === id ? 'on' : ''} onClick={() => setPrefs({ pieces: id })}>
          <span><img src={`/pieces/${id}/wN.svg`} alt="" loading="lazy" /><img src={`/pieces/${id}/bQ.svg`} alt="" loading="lazy" /></span>{name}</button>)}</div></div>)}</fieldset>
        <fieldset><legend>Sounds</legend>
          <div className="packs">{SOUND_PACKS.map(s => <button type="button" key={s.id} aria-pressed={p.sound === s.id} className={p.sound === s.id ? 'on' : ''}
            onClick={() => { setPrefs({ sound: s.id }); playSound('move', s.id, true); setTimeout(() => playSound('capture', s.id, true), 380) }}><Volume2 size={16} /><span><b>{s.name}</b><small>{s.note}</small></span></button>)}</div>
          <div className="try">Try: {SOUND_NAMES.map(([k, n]) => <button type="button" className="textlink" key={k} onClick={() => playSound(k, p.sound, true)}>{n}</button>)}</div>
          <div className="row-fields"><Field label={`Volume ${Math.round(p.volume * 100)}%`}><input type="range" min={0} max={1} step={0.05} value={p.volume} onChange={e => setPrefs({ volume: +e.target.value })} onPointerUp={() => playSound('move')} /></Field><Switch checked={!p.muted} onChange={v => setPrefs({ muted: !v })}>Play sounds</Switch></div>
        </fieldset>
        <fieldset><legend>Board details</legend>
          <Field label="Coordinates"><Segmented label="Coordinates" value={p.coords} onChange={coords => setPrefs({ coords })} options={[['inside', 'Inside'], ['outside', 'Outside'], ['off', 'Off']]} /></Field>
          <Field label="Move animation"><Segmented label="Move animation" value={p.anim} onChange={anim => setPrefs({ anim })} options={[[0, 'Off'], [110, 'Fast'], [180, 'Normal'], [320, 'Slow']]} /></Field>
          <Switch checked={p.playedArrow} onChange={playedArrow => setPrefs({ playedArrow })}>Arrow on every played move</Switch>
          <Switch checked={p.arrowUnder} disabled={!p.playedArrow} onChange={arrowUnder => setPrefs({ arrowUnder })}>Draw that arrow beneath the pieces</Switch>
          <Switch checked={p.showDests} onChange={showDests => setPrefs({ showDests })}>Show legal moves</Switch>
        </fieldset>
      </div>
    </div>
  )
}
