/** Pim, a pawn who wants to be a queen. Reacts to what the learner does. */
import { memo, useEffect, useRef, useState, type ReactNode } from 'react'

export type Mood = 'idle' | 'happy' | 'cheer' | 'sad' | 'think' | 'sleep'
const festive = (d => d.getMonth() === 11 && d.getDate() >= 20 && d.getDate() <= 26)(new Date())
const TRICKS = ['jump', 'spin', 'squish', 'wave'] as const

export const Pim = memo(function Pim({ mood = 'idle', act, crown, poke = true, onPoke }: { mood?: Mood; act?: string; crown?: boolean; poke?: boolean; onPoke?: () => void }) {
  const [trick, setTrick] = useState(''), n = useRef(0), eyes = useRef<SVGGElement>(null), svg = useRef<SVGSVGElement>(null)
  useEffect(() => {
    let raf = 0
    const look = (e: PointerEvent) => {
      if (raf) return
      raf = requestAnimationFrame(() => {
        raf = 0
        const r = svg.current?.getBoundingClientRect()
        if (!r || !eyes.current) return
        const dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height * 0.3), d = Math.hypot(dx, dy) || 1, k = Math.min(3.4, d / 40)
        eyes.current.style.transform = `translate(${(dx / d) * k}px, ${(dy / d) * k}px)`
      })
    }
    addEventListener('pointermove', look, { passive: true })
    return () => { removeEventListener('pointermove', look); cancelAnimationFrame(raf) }
  }, [])
  const run = (t: string) => { setTrick(''); requestAnimationFrame(() => setTrick(t)) }
  useEffect(() => { if (act) run(act) }, [act])
  return (
    <span className={`pim ${mood} ${trick}`} onAnimationEnd={e => { if (e.target === svg.current || (e.target as Element).classList.contains('body')) setTrick('') }}
      onClick={poke ? () => { run(TRICKS[n.current++ % TRICKS.length]); onPoke?.() } : undefined}>
      <svg ref={svg} viewBox="0 0 100 128" aria-hidden>
        <g className="legs"><path className="limb la" d="M40 106v15h-8" /><path className="limb lb" d="M60 106v15h8" /></g>
        <g className="body">
          <path className="limb al" d="M28 74q-13 3-15 14" /><path className="limb ar" d="M72 74q13 3 15 14" />
          <path className="p2" d="M22 108c0-12 13-17 15-42h26c2 25 15 30 15 42 0 3-2 5-5 5H27c-3 0-5-2-5-5z" />
          <path className="p1" d="M26 104c2-10 14-17 15-38h16c1 21 5 30 9 38z" />
          <rect className="p3" x="27" y="60" width="46" height="11" rx="5.5" />
          <circle className="p2" cx="50" cy="36" r="27" /><path className="p1" d="M50 9a27 27 0 0 0-22 42.600A29 29 0 0 0 66 14.300 27 27 0 0 0 50 9z" />
          <g className="face">
            <g className="eyes"><circle className="ew" cx="40" cy="35" r="8" /><circle className="ew" cx="61" cy="35" r="8" /><g ref={eyes} className="pupils"><circle className="ep" cx="40" cy="35" r="4" /><circle className="ep" cx="61" cy="35" r="4" /></g></g>
            <path className="shut" d="M33 36q7 5.500 14 0M54 36q7 5.500 14 0" /><path className="mouth m-smile" d="M44 47q6.500 6 13 0" /><path className="mouth m-open" d="M43.500 46q7 12 14 0z" /><path className="mouth m-flat" d="M45 50q5.500-5 11 0" />
            <circle className="cheek" cx="32" cy="44" r="3.600" /><circle className="cheek" cx="69" cy="44" r="3.600" />
          </g>
          {crown ? <path className="crown" d="M33 14 30-2l10 7 10-11 10 11 10-7-3 16q-17-6-34 0z" /> : festive ? <g><path className="hr" d="M29 18C31-2 48-9 74-3 67 2 72 11 74 19z" /><rect className="hw" x="25" y="13" width="52" height="9" rx="4.500" /><circle className="hw" cx="76" cy="-1" r="6" /></g> : null}
        </g>
        <g className="zzz"><path d="M80 16h8l-8 9h8" /><path d="M90 2h6l-6 7h6" /></g>
      </svg>
    </span>
  )
})
export const Says = ({ children, mood, act, crown, small }: { children: ReactNode; mood?: Mood; act?: string; crown?: boolean; small?: boolean }) =>
  <div className={`says${small ? ' small' : ''}`}><Pim mood={mood} act={act} crown={crown} /><div className="bubble">{children}</div></div>

const COLOURS = ['#c22a51', '#eda32f', '#46804a', '#d8643a', '#fff3e2']
/** Flat paper confetti. Purely decorative, so it renders nothing when motion is reduced. */
export function Confetti({ n = 60 }: { n?: number }) {
  const [bits] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches ? [] : Array.from({ length: n }, (_, i) => ({ x: Math.random() * 100, d: Math.random() * 0.5, t: 1.9 + Math.random() * 1.5, r: Math.random() * 900 - 450, s: (Math.random() - 0.5) * 200, w: 8 + Math.random() * 8, c: COLOURS[i % COLOURS.length], o: Math.random() < 0.35 })))
  return <div className="confetti" aria-hidden>{bits.map((b, i) => <i key={i} style={{ left: `${b.x}%`, width: b.w, height: b.o ? b.w : b.w * 0.55, borderRadius: b.o ? '50%' : 2, background: b.c, animationDelay: `${b.d}s`, animationDuration: `${b.t}s`, ['--r' as string]: `${b.r}deg`, ['--x' as string]: `${b.s}px` }} />)}</div>
}
export function useCount(to: number, ms = 800, delay = 0) {
  const [v, setV] = useState(matchMedia('(prefers-reduced-motion: reduce)').matches ? to : 0)
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return setV(to)
    let raf = 0
    const t0 = performance.now() + delay, f = (t: number) => { const k = Math.max(0, Math.min(1, (t - t0) / ms)); setV(Math.round(to * (1 - (1 - k) ** 3))); if (k < 1) raf = requestAnimationFrame(f) }
    raf = requestAnimationFrame(f)
    return () => cancelAnimationFrame(raf)
  }, [to])
  return v
}
