/** Sounds. The first group is synthesised with Web Audio; the second plays recordings from Lichess. */
export const SOUND_PACKS = [
  { id: 'toy', name: 'Toy box', note: 'Round, bouncy wooden toys' }, { id: 'wood', name: 'Wood', note: 'Weighted pieces on a wooden board' }, { id: 'marble', name: 'Marble', note: 'Bright, hard click' },
  { id: 'felt', name: 'Felt', note: 'Low and muffled' }, { id: 'digital', name: 'Digital', note: 'Short electronic blips' }, { id: 'soft', name: 'Soft', note: 'Gentle plucked notes' },
  { id: 'bubble', name: 'Bubbles', note: 'Little pops' }, { id: 'marimba', name: 'Marimba', note: 'Warm wooden bars' },
  { id: 'sfx', name: 'Lichess SFX', note: 'From Lichess' }, { id: 'piano', name: 'Piano', note: 'From Lichess' }, { id: 'nes', name: 'NES', note: 'From Lichess, 8-bit' },
  { id: 'futuristic', name: 'Futuristic', note: 'From Lichess' }, { id: 'lisp', name: 'Lisp', note: 'From Lichess, spoken' },
] as const
export type Pack = (typeof SOUND_PACKS)[number]['id']
export type Sound = 'move' | 'opponent' | 'capture' | 'castle' | 'check' | 'promote' | 'start' | 'end' | 'low' | 'correct' | 'wrong' | 'tap' | 'star' | 'finish' | 'rankup' | 'streak' | 'badge' | 'xp'
export const SOUND_NAMES: [Sound, string][] = [['move', 'Move'], ['capture', 'Capture'], ['castle', 'Castling'], ['check', 'Check'], ['promote', 'Promotion'], ['end', 'Game over'], ['correct', 'Correct'], ['wrong', 'Wrong'], ['finish', 'Lesson done'], ['rankup', 'Rank up'], ['streak', 'Streak']]

let ctx: AudioContext | null = null
let noise: AudioBuffer | null = null
let cfg: { pack: Pack; volume: number; muted: boolean } = { pack: 'toy', volume: 0.7, muted: false }
export const configureSound = (c: typeof cfg) => { cfg = c; if (ctx) preload(c.pack) }

/** Recorded packs: which file answers to which sound. Anything missing falls back to the synthesiser. */
const FILES: Partial<Record<Sound, string>> = { move: 'move', opponent: 'move', capture: 'capture', castle: 'castle', check: 'check', promote: 'notify', start: 'notify', end: 'notify', low: 'low' }
const RECORDED: Partial<Record<Pack, string[]>> = Object.fromEntries((['sfx', 'piano', 'nes', 'futuristic', 'lisp'] as Pack[]).map(p => [p, ['move', 'capture', 'check', 'notify', 'win', 'low', ...(p === 'lisp' ? ['castle'] : [])]]))
const clips = new Map<string, Promise<AudioBuffer | null>>()
function clip(pack: Pack, file: string) {
  const k = `${pack}/${file}`
  if (!clips.has(k)) clips.set(k, fetch(`/sounds/${k}.mp3`).then(r => (r.ok ? r.arrayBuffer() : Promise.reject())).then(b => audio().decodeAudioData(b)).catch(() => { clips.delete(k); return null }))
  return clips.get(k)!
}
const preload = (p: Pack) => RECORDED[p]?.forEach(f => void clip(p, f))

function audio(): AudioContext {
  if (!ctx) {
    ctx = new AudioContext()
    noise = ctx.createBuffer(1, ctx.sampleRate / 4, ctx.sampleRate)
    const d = noise.getChannelData(0)
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
  }
  if (ctx.state === 'suspended') void ctx.resume()
  return ctx
}
// Browsers only allow audio after a gesture; unlock on the first one.
addEventListener('pointerdown', () => { audio(); preload(cfg.pack) }, { once: true })

type Out = { c: AudioContext; to: AudioNode; t: number }
function tone(o: Out, freq: number, at: number, dur: number, gain: number, type: OscillatorType = 'sine', bend = 1) {
  const osc = o.c.createOscillator(), g = o.c.createGain(), t = o.t + at
  osc.type = type
  osc.frequency.setValueAtTime(freq * bend, t)
  osc.frequency.exponentialRampToValueAtTime(freq, t + 0.02)
  g.gain.setValueAtTime(0.0001, t)
  g.gain.exponentialRampToValueAtTime(gain, t + 0.002)
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  osc.connect(g).connect(o.to)
  osc.start(t); osc.stop(t + dur + 0.02)
}
function burst(o: Out, at: number, dur: number, gain: number, freq: number, q: number, type: BiquadFilterType = 'bandpass') {
  const s = o.c.createBufferSource(), f = o.c.createBiquadFilter(), g = o.c.createGain(), t = o.t + at
  s.buffer = noise; f.type = type; f.frequency.value = freq; f.Q.value = q
  g.gain.setValueAtTime(gain, t)
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  s.connect(f).connect(g).connect(o.to)
  s.start(t, Math.random() * 0.1, dur + 0.02)
}
/** One piece touching the board. `w` is weight (1 = normal), `p` shifts pitch. */
const HIT: Partial<Record<Pack, (o: Out, at: number, w: number, p: number) => void>> = {
  toy: (o, at, w, p) => { burst(o, at, 0.02, 0.5 * w, 1400 * p, 1.4); tone(o, 330 * p, at, 0.11, 0.8 * w, 'sine', 1.9); tone(o, 880 * p, at, 0.05, 0.22 * w, 'triangle') },
  bubble: (o, at, w, p) => { tone(o, 620 * p, at, 0.07, 0.6 * w, 'sine', 0.45); tone(o, 930 * p, at + 0.03, 0.05, 0.2 * w, 'sine', 0.6) },
  marimba: (o, at, w, p) => { tone(o, 262 * p, at, 0.32, 0.7 * w); tone(o, 1048 * p, at, 0.09, 0.26 * w); burst(o, at, 0.012, 0.3 * w, 2200, 1) },
  wood: (o, at, w, p) => { burst(o, at, 0.035, 0.9 * w, 1900 * p, 0.9); tone(o, 235 * p, at, 0.09, 0.75 * w, 'sine', 1.5); tone(o, 610 * p, at, 0.055, 0.4 * w); tone(o, 1340 * p, at, 0.03, 0.16 * w) },
  marble: (o, at, w, p) => { burst(o, at, 0.014, 0.8 * w, 5200 * p, 1.2); tone(o, 1750 * p, at, 0.07, 0.34 * w); tone(o, 2930 * p, at, 0.05, 0.22 * w); tone(o, 4480 * p, at, 0.03, 0.12 * w); tone(o, 320 * p, at, 0.04, 0.3 * w) },
  felt: (o, at, w, p) => { burst(o, at, 0.06, 0.55 * w, 480 * p, 0.6, 'lowpass'); tone(o, 118 * p, at, 0.12, 0.95 * w, 'sine', 1.6) },
  digital: (o, at, w, p) => { tone(o, 660 * p, at, 0.05, 0.2 * w, 'square'); tone(o, 990 * p, at + 0.025, 0.05, 0.14 * w, 'square') },
  soft: (o, at, w, p) => { tone(o, 392 * p, at, 0.22, 0.42 * w, 'triangle'); tone(o, 784 * p, at, 0.12, 0.12 * w) },
}
export function playSound(name: Sound, pack: Pack = cfg.pack, force = false) {
  if (cfg.muted && !force) return
  try {
    const c = audio(), master = c.createGain()
    master.gain.value = Math.max(0.0001, (force ? Math.max(cfg.volume, 0.3) : cfg.volume) * 0.8)
    master.connect(c.destination)
    setTimeout(() => master.disconnect(), 6000)
    const file = FILES[name], has = RECORDED[pack]
    if (file && has) {
      void clip(pack, has.includes(file) ? file : 'move').then(b => { if (!b) return synth(name, 'toy', c, master); const s = c.createBufferSource(); s.buffer = b; s.connect(master); s.start() })
      return
    }
    synth(name, pack, c, master)
  } catch { /* audio is never essential */ }
}
function synth(name: Sound, pack: Pack, c: AudioContext, master: GainNode) {
    const o: Out = { c, to: master, t: c.currentTime + 0.005 }, hit = HIT[pack] ?? HIT.toy!
    const chime = (notes: number[], gap = 0.09, g = 0.22) => notes.forEach((f, i) => tone(o, f, i * gap, 0.35, g, 'triangle'))
    switch (name) {
      case 'move': hit(o, 0, 0.9, 1); break
      case 'opponent': hit(o, 0, 0.8, 0.88); break
      case 'capture': hit(o, 0, 0.75, 1.25); hit(o, 0.055, 1.1, 0.82); break
      case 'castle': hit(o, 0, 0.8, 1); hit(o, 0.12, 0.9, 0.92); break
      case 'check': hit(o, 0, 1, 1.05); tone(o, 880, 0.03, 0.25, 0.2, 'triangle'); break
      case 'promote': hit(o, 0, 0.9, 1); chime([523, 659, 784], 0.07); break
      case 'start': hit(o, 0, 0.8, 0.9); hit(o, 0.13, 0.9, 1.1); break
      case 'end': hit(o, 0, 1, 0.8); chime([392, 494, 587], 0.12, 0.2); break
      case 'low': tone(o, 1200, 0, 0.06, 0.25, 'square'); tone(o, 1200, 0.12, 0.06, 0.25, 'square'); break
      case 'correct': chime([659, 988], 0.09); tone(o, 1319, 0.18, 0.3, 0.1, 'triangle'); break
      case 'wrong': tone(o, 196, 0, 0.22, 0.35, 'triangle'); tone(o, 185, 0.09, 0.25, 0.3, 'triangle'); break
      case 'tap': tone(o, 520, 0, 0.05, 0.22, 'sine', 1.4); break
      case 'xp': tone(o, 1175, 0, 0.12, 0.13, 'triangle'); tone(o, 1568, 0.05, 0.16, 0.13, 'triangle'); break
      case 'star': tone(o, 988, 0, 0.3, 0.24, 'triangle'); tone(o, 1319, 0.06, 0.35, 0.2, 'triangle'); burst(o, 0, 0.05, 0.12, 6000, 1); break
      case 'streak': burst(o, 0, 0.3, 0.3, 700, 0.6, 'lowpass'); chime([440, 554, 659, 880], 0.07, 0.2); break
      case 'badge': chime([587, 740, 880, 1175], 0.08, 0.2); tone(o, 294, 0, 0.5, 0.2, 'triangle'); break
      case 'finish': chime([523, 659, 784, 1047], 0.1, 0.24); [262, 330, 392].forEach(f => tone(o, f, 0.4, 0.7, 0.14, 'triangle')); break
      case 'rankup': chime([392, 523, 659, 784, 1047, 1319], 0.09, 0.22); [262, 392, 523].forEach(f => tone(o, f, 0.62, 1, 0.18, 'triangle')); tone(o, 65, 0.6, 0.5, 0.6, 'sine', 2); break
    }
}
export function soundFor(san: string, mine = true): Sound {
  if (san.includes('#')) return 'end'
  if (san.includes('+')) return 'check'
  if (san.includes('=')) return 'promote'
  if (san.startsWith('O-O')) return 'castle'
  if (san.includes('x')) return 'capture'
  return mine ? 'move' : 'opponent'
}
