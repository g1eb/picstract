import { useEffect, useRef } from 'react'

// A field of paper planes behind the page, flying from the bottom left to the top right.
// Each plane turns its nose a little towards the pointer, more the closer it is.

const SPACING = 150 // distance between planes, in CSS pixels
const SPEED = 14 // pixels per second along the diagonal
const HEADING = -45 // degrees: up and to the right
const MAX_TURN = 55 // how far a plane will turn towards the pointer
const REACH = 420 // pixels: the pointer's pull halves roughly every this far
const STROKE = '#555'
const SVG_NS = 'http://www.w3.org/2000/svg'

// A dart seen from above, nose along +x, drawn around its centre.
const PLANE = `
  <path d="M15 0 L-12 -10 L-6 0 L-12 10 Z" fill="#fffbf2" />
  <path d="M15 0 L-12 -10 L-6 0 L-12 10 Z M15 0 L-6 0 M-6 0 L-10 4" fill="none" />`

interface Plane {
  el: SVGGElement
  x: number // home position in the repeating grid
  y: number
  scale: number
  phase: number
  angle: number // current heading, eased towards the target
}

/** Deterministic noise, so the field looks the same on every visit and resize. */
function noise(i: number, j: number, salt: number) {
  const s = Math.sin(i * 127.1 + j * 311.7 + salt * 74.7) * 43758.5453
  return s - Math.floor(s)
}

function angleDiff(a: number, b: number) {
  return ((((a - b) % 360) + 540) % 360) - 180
}

export default function PaperPlanes() {
  const svgRef = useRef<SVGSVGElement>(null)

  useEffect(() => {
    const svg = svgRef.current
    if (!svg) return
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const pointer = { x: 0, y: 0, active: false }
    let planes: Plane[] = []
    let width = 0
    let height = 0

    const build = () => {
      const cols = Math.ceil(window.innerWidth / SPACING) + 2
      // An even number of rows keeps the staggered rows lined up when the field wraps.
      const rows = 2 * Math.ceil((window.innerHeight / SPACING + 2) / 2)
      width = cols * SPACING
      height = rows * SPACING
      svg.replaceChildren()
      planes = []
      for (let j = 0; j < rows; j++) {
        for (let i = 0; i < cols; i++) {
          const el = document.createElementNS(SVG_NS, 'g')
          el.innerHTML = PLANE
          svg.appendChild(el)
          planes.push({
            el,
            x: i * SPACING + (j % 2) * (SPACING / 2) + (noise(i, j, 1) - 0.5) * 50,
            y: j * SPACING + (noise(i, j, 2) - 0.5) * 50,
            scale: 0.8 + noise(i, j, 3) * 0.45,
            phase: noise(i, j, 4) * Math.PI * 2,
            angle: HEADING,
          })
        }
      }
    }

    const wrap = (v: number, size: number) => ((v % size) + size) % size

    let frame = 0
    let last = performance.now()
    let travelled = 0
    const draw = (now: number) => {
      const dt = Math.min(now - last, 100) / 1000
      last = now
      if (!still) travelled += SPEED * dt
      const shift = travelled / Math.SQRT2
      const ease = 1 - Math.exp(-dt * 3)
      for (const p of planes) {
        const x = wrap(p.x + shift, width) - SPACING
        const y = wrap(p.y - shift, height) - SPACING
        let target = HEADING + (still ? 0 : Math.sin(now / 1400 + p.phase) * 4)
        if (pointer.active) {
          const dx = pointer.x - x
          const dy = pointer.y - y
          const towards = (Math.atan2(dy, dx) * 180) / Math.PI
          const pull = Math.exp(-Math.hypot(dx, dy) / REACH)
          target += Math.max(-MAX_TURN, Math.min(MAX_TURN, angleDiff(towards, HEADING))) * pull
        }
        p.angle += angleDiff(target, p.angle) * (still ? 1 : ease)
        p.el.setAttribute(
          'transform',
          `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${p.angle.toFixed(1)}) scale(${p.scale.toFixed(2)})`,
        )
      }
      if (!still) frame = requestAnimationFrame(draw)
    }

    const onPointer = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') return
      pointer.x = e.clientX
      pointer.y = e.clientY
      pointer.active = true
      if (still) draw(performance.now())
    }
    const onLeave = () => {
      pointer.active = false
    }
    const onResize = () => {
      build()
      if (still) draw(performance.now())
    }

    build()
    frame = requestAnimationFrame(draw)
    window.addEventListener('pointermove', onPointer, { passive: true })
    document.documentElement.addEventListener('pointerleave', onLeave)
    window.addEventListener('resize', onResize)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', onPointer)
      document.documentElement.removeEventListener('pointerleave', onLeave)
      window.removeEventListener('resize', onResize)
    }
  }, [])

  return (
    <svg
      ref={svgRef}
      aria-hidden="true"
      style={{
        position: 'fixed',
        inset: 0,
        width: '100%',
        height: '100%',
        zIndex: 0,
        pointerEvents: 'none',
        opacity: 0.32,
        stroke: STROKE,
        strokeWidth: 1.4,
        strokeLinejoin: 'round',
        strokeLinecap: 'round',
      }}
    />
  )
}
