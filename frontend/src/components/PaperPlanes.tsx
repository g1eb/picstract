import { useEffect, useRef } from 'react'

// A field of paper planes parked behind the page, all pointing up and to the right. Each plane
// turns its nose a little towards the mouse, more the closer it is, and settles back when the
// mouse leaves. Nothing moves otherwise.
//
// Every plane is its own small layer that only ever rotates, so the browser can turn them
// without repainting the page, and the animation loop runs only while planes are turning.

const SPACING = 150 // distance between planes, in CSS pixels
const HEADING = -45 // degrees: up and to the right
const MAX_TURN = 55 // how far a plane will turn towards the pointer
const REACH = 420 // pixels: the pointer's pull fades over roughly this distance
const SIZE = 32

// A dart seen from above, nose along +x, centred in a 32 x 32 box.
const PLANE = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-16 -16 32 32" width="${SIZE}" height="${SIZE}"
  fill="#fffbf2" stroke="#555" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round">
  <path d="M15 0 L-12 -10 L-6 0 L-12 10 Z" />
  <path d="M15 0 L-6 0 M-6 0 L-10 4" fill="none" />
</svg>`

interface Plane {
  el: HTMLDivElement
  x: number // centre, in viewport pixels
  y: number
  scale: number
  angle: number
  target: number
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
  const fieldRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const field = fieldRef.current
    if (!field) return
    const instant = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let planes: Plane[] = []
    let pointer: { x: number; y: number } | null = null
    let frame = 0
    let last = 0

    const place = (p: Plane) => {
      p.el.style.transform = `translate(${p.x - SIZE / 2}px, ${p.y - SIZE / 2}px) rotate(${p.angle.toFixed(1)}deg) scale(${p.scale})`
    }

    const build = () => {
      const cols = Math.ceil(window.innerWidth / SPACING) + 1
      const rows = Math.ceil(window.innerHeight / SPACING) + 1
      field.replaceChildren()
      planes = []
      for (let j = 0; j < rows; j++) {
        for (let i = 0; i < cols; i++) {
          const el = document.createElement('div')
          el.innerHTML = PLANE
          el.style.cssText = `position:absolute;left:0;top:0;width:${SIZE}px;height:${SIZE}px;will-change:transform`
          field.appendChild(el)
          const plane = {
            el,
            x: i * SPACING + (j % 2) * (SPACING / 2) + (noise(i, j, 1) - 0.5) * 50,
            y: j * SPACING + SPACING / 3 + (noise(i, j, 2) - 0.5) * 50,
            scale: 0.8 + noise(i, j, 3) * 0.45,
            angle: HEADING,
            target: HEADING,
          }
          place(plane)
          planes.push(plane)
        }
      }
      aim()
    }

    // Where each plane wants to point, given the pointer.
    const aim = () => {
      for (const p of planes) {
        p.target = HEADING
        if (pointer) {
          const dx = pointer.x - p.x
          const dy = pointer.y - p.y
          const towards = (Math.atan2(dy, dx) * 180) / Math.PI
          const pull = Math.exp(-Math.hypot(dx, dy) / REACH)
          p.target += Math.max(-MAX_TURN, Math.min(MAX_TURN, angleDiff(towards, HEADING))) * pull
        }
      }
    }

    // Ease every plane towards its target; stop the loop once they have all settled.
    const turn = (now: number) => {
      const dt = Math.min(now - (last || now), 100) / 1000
      last = now
      const ease = instant ? 1 : 1 - Math.exp(-dt * 6)
      let moving = false
      for (const p of planes) {
        const gap = angleDiff(p.target, p.angle)
        if (Math.abs(gap) < 0.2) continue
        p.angle += gap * ease
        place(p)
        moving = true
      }
      frame = moving ? requestAnimationFrame(turn) : 0
      if (!moving) last = 0
    }

    const start = () => {
      if (!frame) frame = requestAnimationFrame(turn)
    }

    let pending = false
    const onPointer = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') return
      pointer = { x: e.clientX, y: e.clientY }
      // Aim at most once per frame, however fast the mouse events arrive.
      if (pending) return
      pending = true
      requestAnimationFrame(() => {
        pending = false
        aim()
        start()
      })
    }
    const onLeave = () => {
      pointer = null
      aim()
      start()
    }

    build()
    window.addEventListener('pointermove', onPointer, { passive: true })
    document.documentElement.addEventListener('pointerleave', onLeave)
    window.addEventListener('resize', build)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', onPointer)
      document.documentElement.removeEventListener('pointerleave', onLeave)
      window.removeEventListener('resize', build)
    }
  }, [])

  return (
    <div
      ref={fieldRef}
      aria-hidden="true"
      style={{ position: 'fixed', inset: 0, overflow: 'hidden', zIndex: 0, pointerEvents: 'none', opacity: 0.25 }}
    />
  )
}
