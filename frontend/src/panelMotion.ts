import gsap from 'gsap'

// Idle motion for the drawn panels, in the manner of WikiTown's tiles: the drawing labels its
// moving parts with data-anim="kind" and this file decides how each kind moves.
// Keep the kinds in step with MOTIONS in backend/papers/drawing.py.

type Maker = (el: Element, r: number) => gsap.core.Animation

const yoyo = { yoyo: true, repeat: -1, ease: 'sine.inOut' } as const

const MOTIONS: Record<string, Maker> = {
  bob: (el, r) => gsap.to(el, { y: 3, rotation: 2.5, transformOrigin: '50% 100%', duration: 1.4 + r, ...yoyo }),
  sway: (el, r) => gsap.fromTo(el, { rotation: -4 }, { rotation: 4, transformOrigin: '50% 100%', duration: 1.6 + r, ...yoyo }),
  swing: (el, r) => gsap.fromTo(el, { rotation: -7 }, { rotation: 7, transformOrigin: '50% 0%', duration: 1.3 + r * 0.6, ...yoyo }),
  spin: (el, r) => gsap.to(el, { rotation: 360, transformOrigin: '50% 50%', duration: 8 + r * 4, repeat: -1, ease: 'none' }),
  wobble: (el, r) => gsap.fromTo(el, { rotation: -5 }, { rotation: 5, transformOrigin: '50% 50%', duration: 0.5 + r * 0.3, ...yoyo }),
  twinkle: (el, r) => gsap.to(el, { opacity: 0.25, duration: 0.7 + r, ...yoyo }),
  blink: (el, r) =>
    gsap.to(el, { scaleY: 0.1, transformOrigin: '50% 50%', duration: 0.09, yoyo: true, repeat: -1, repeatDelay: 2.6 + r * 2.5 }),
  flicker: (el, r) =>
    gsap.to(el, { scaleY: 0.75, scaleX: 0.88, transformOrigin: '50% 100%', duration: 0.25 + r * 0.2, ...yoyo }),
  drift: (el, r) => gsap.to(el, { x: Number(el.getAttribute('data-dx')) || 10, duration: 3.2 + r * 2, ...yoyo }),
  hop: (el, r) => gsap.to(el, { y: -7, duration: 0.34, ease: 'sine.out', yoyo: true, repeat: -1, repeatDelay: 0.8 + r }),
  pulse: (el, r) => gsap.to(el, { scale: 1.08, transformOrigin: '50% 50%', duration: 0.9 + r * 0.4, ...yoyo }),
  float: (el, r) => gsap.to(el, { y: -8, duration: 2.2 + r, ...yoyo }),
  smoke: (el, r) => {
    const puffs = Array.from(el.children)
    const tl = gsap.timeline({ repeat: -1, delay: r })
    tl.fromTo(
      puffs,
      { y: 0, opacity: 0.9, scale: 0.8, transformOrigin: '50% 50%' },
      { y: -22, opacity: 0, scale: 1.3, duration: 2.2, stagger: 0.45, ease: 'sine.out' },
    )
    return tl
  },
}

/** Start the idle motion inside `root`; returns a function that stops it and pauses offscreen. */
export function animatePanel(root: HTMLElement): () => void {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return () => {}
  const animations: gsap.core.Animation[] = []
  root.querySelectorAll('[data-anim]').forEach((el) => {
    const make = MOTIONS[el.getAttribute('data-anim') ?? '']
    if (make) animations.push(make(el, Math.random()))
  })
  // Nothing moves while the panel is scrolled out of view.
  const observer = new IntersectionObserver(([entry]) => {
    animations.forEach((a) => (entry.isIntersecting ? a.resume() : a.pause()))
  })
  observer.observe(root)
  // A printout shows every drawing at rest: eyes open, nothing half-faded.
  const rest = () => animations.forEach((a) => a.pause(0))
  const resume = () => animations.forEach((a) => a.resume())
  window.addEventListener('beforeprint', rest)
  window.addEventListener('afterprint', resume)
  return () => {
    window.removeEventListener('beforeprint', rest)
    window.removeEventListener('afterprint', resume)
    observer.disconnect()
    animations.forEach((a) => a.kill())
  }
}
