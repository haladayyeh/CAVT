'use client'

import { useEffect, useRef } from 'react'
import nodes from '@/lib/archive-nodes.json'
import { useLang, useReducedMotion } from './hooks'

/* The 133 documents of the synthetic dataset as sheets of paper that gather into the CAVT "C".
   Moving the pointer parts the sheets and lights up the nearest one with the documents related to it. */
const NODES = nodes as { x: number; y: number; links: number[] }[]

const REACH = 30 // pixels around the pointer in which a sheet is picked
const noise = (i: number, k: number) => {
  const v = Math.sin(i * 127.1 + k * 311.7) * 43758.5
  return v - Math.floor(v)
}

export function Archive({ ready }: { ready: boolean }) {
  const { dir } = useLang()
  const reduced = useReducedMotion()
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const stage = canvas?.parentElement
    const c = canvas?.getContext('2d')
    if (!ready || !canvas || !stage || !c) return

    const sheets = NODES.map((n, i) => ({
      ...n, z: noise(i, 1) - 0.5, tilt: (noise(i, 2) - 0.5) * 0.5, fromX: (noise(i, 3) - 0.5) * 2.4, fromY: (noise(i, 4) - 0.5) * 2,
      phase: noise(i, 5) * 6.3, delay: noise(i, 6) * 0.7, glow: 1, on: 0, sx: 0, sy: 0, near: 1, in: 0,
    }))
    let w = 0, h = 0, size = 0, cx = 0, cy = 0
    let mx = -1e4, my = -1e4, over = -1, turnX = 0, turnY = 0
    let pulse: number[] = [], pulseAt = 0, frame = 0, visible = true
    const start = performance.now()
    let color = { tints: [''], gap: '', line: '', lit: '', litLine: '' }

    const readColors = () => {
      const s = getComputedStyle(document.documentElement)
      const get = (k: string) => s.getPropertyValue(k).trim()
      color = { tints: [1, 2, 3, 4].map((k) => get(`--paper-${k}`)), gap: get('--background'), line: get('--paper-line'), lit: get('--paper-lit'), litLine: get('--paper-lit-line') }
    }
    const measure = () => {
      const r = stage.getBoundingClientRect()
      const ratio = Math.min(devicePixelRatio || 1, 2)
      w = r.width
      h = r.height
      canvas.width = w * ratio
      canvas.height = h * ratio
      c.setTransform(ratio, 0, 0, ratio, 0, 0)
      const small = w < 1024
      size = small ? Math.min(w * 0.88, 400) : Math.min(h * 0.72, w * 0.42, 660)
      const aside = Math.min(w * 0.24, 350)
      cx = small ? w / 2 : w / 2 + (dir === 'rtl' ? -aside : aside)
      cy = small ? h - size * 0.5 - 36 : h * 0.53
    }

    const draw = (now: number) => {
      frame = visible ? requestAnimationFrame(draw) : 0
      const time = reduced ? 9 : (now - start) / 1000
      c.clearRect(0, 0, w, h)
      const inside = mx > -1e3
      turnX += ((inside ? (my - cy) / h : 0) * 0.35 - turnX) * 0.06
      turnY += ((inside ? (mx - cx) / w : 0) * 0.5 + (reduced ? 0 : Math.sin(time * 0.35) * 0.16) - turnY) * 0.06

      let best = -1, bestDistance = REACH * REACH
      const push = size * 0.2
      sheets.forEach((n, i) => {
        n.in = reduced ? 1 : 1 - (1 - Math.min(1, Math.max(0, (time - n.delay) / 1.5))) ** 4
        const X = n.fromX + (n.x - n.fromX) * n.in, Y = n.fromY + (n.y - n.fromY) * n.in, Z = n.z * 0.42
        const x1 = X * Math.cos(turnY) + Z * Math.sin(turnY), z1 = Z * Math.cos(turnY) - X * Math.sin(turnY)
        const y1 = Y * Math.cos(turnX) - z1 * Math.sin(turnX), z2 = z1 * Math.cos(turnX) + Y * Math.sin(turnX)
        n.near = 1 / (1 - z2 * 0.45)
        let x = cx + x1 * size * n.near, y = cy + y1 * size * n.near + (reduced ? 0 : Math.sin(time * 0.9 + n.phase) * 2.2)
        const dx = x - mx, dy = y - my, d2 = dx * dx + dy * dy
        if (d2 < bestDistance) {
          bestDistance = d2
          best = i
        }
        if (!reduced && d2 < push * push && i !== over) {
          const d = Math.sqrt(d2) || 1, force = (1 - d / push) ** 2 * 26
          x += (dx / d) * force
          y += (dy / d) * force
        }
        n.sx += (x - n.sx) * (n.sx ? 0.22 : 1)
        n.sy += (y - n.sy) * (n.sy ? 0.22 : 1)
      })
      over = best
      // Left alone, it shows a few related documents every now and then.
      if (over < 0 && !reduced && time > 3 && time - pulseAt > 2.6) {
        pulseAt = time
        const from = Math.floor(Math.random() * sheets.length)
        pulse = [from, ...sheets[from].links.slice(0, 2)]
      }
      const lit = over >= 0 ? [over, ...sheets[over].links] : time - pulseAt < 1.9 ? pulse : []
      sheets.forEach((n, i) => {
        n.on += ((lit.includes(i) ? 1 : 0) - n.on) * 0.16
        n.glow += ((over >= 0 && !lit.includes(i) ? 0.5 : 1) - n.glow) * 0.12
      })

      if (lit.length) {
        const a = sheets[lit[0]]
        c.lineWidth = 1.8
        c.strokeStyle = color.lit
        lit.slice(1).forEach((j) => {
          const b = sheets[j]
          c.globalAlpha = b.on * 0.85
          c.beginPath()
          c.moveTo(a.sx, a.sy)
          c.lineTo(a.sx + (b.sx - a.sx) * b.on, a.sy + (b.sy - a.sy) * b.on)
          c.stroke()
        })
      }
      const order = sheets.map((_, i) => i).sort((a, b) => sheets[a].on - sheets[b].on || sheets[a].near - sheets[b].near)
      for (const i of order) {
        const n = sheets[i], bright = n.on > 0.5
        const sh = size * 0.041 * n.near * (1 + n.on * (i === over ? 0.9 : 0.28)), sw = sh * 0.76, fold = sh * 0.26
        c.save()
        c.translate(n.sx, n.sy)
        c.rotate(n.tilt * (1 - n.on) + (1 - n.in) * 3)
        c.globalAlpha = Math.min(1, n.in * 1.4) * Math.max(n.glow, n.on) 
        c.beginPath()
        c.moveTo(-sw / 2, -sh / 2)
        c.lineTo(sw / 2 - fold, -sh / 2)
        c.lineTo(sw / 2, -sh / 2 + fold)
        c.lineTo(sw / 2, sh / 2)
        c.lineTo(-sw / 2, sh / 2)
        c.closePath()
        // Nearer sheets are deeper red.
        c.fillStyle = bright ? color.lit : color.tints[Math.min(3, Math.floor((n.z + 0.5) * 4))]
        c.fill()
        c.lineWidth = 1
        c.strokeStyle = color.gap
        c.stroke()
        c.strokeStyle = bright ? color.litLine : color.line
        c.beginPath()
        c.globalAlpha *= 0.85
        for (const [y, length] of [[-0.12, 1], [0.08, 1], [0.28, 0.6]]) {
          c.moveTo(sw * 0.3, sh * y)
          c.lineTo(sw * 0.3 - sw * 0.6 * length, sh * y)
        }
        c.stroke()
        c.restore()
      }
    }

    const point = (e: PointerEvent) => {
      const r = stage.getBoundingClientRect()
      // Never while the person is using the sign-in form or a link.
      const busy = (e.target as Element).closest('form, a')
      mx = busy ? -1e4 : e.clientX - r.left
      my = busy ? -1e4 : e.clientY - r.top
    }
    const leave = () => {
      mx = my = -1e4
    }
    const resize = new ResizeObserver(measure)
    const theme = new MutationObserver(readColors)
    const onScreen = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting
      if (visible && !frame) frame = requestAnimationFrame(draw)
    })
    readColors()
    measure()
    resize.observe(stage)
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
    onScreen.observe(stage)
    stage.addEventListener('pointermove', point)
    stage.addEventListener('pointerdown', point)
    stage.addEventListener('pointerleave', leave)
    frame = requestAnimationFrame(draw)
    return () => {
      visible = false
      cancelAnimationFrame(frame)
      resize.disconnect()
      theme.disconnect()
      onScreen.disconnect()
      stage.removeEventListener('pointermove', point)
      stage.removeEventListener('pointerdown', point)
      stage.removeEventListener('pointerleave', leave)
    }
  }, [ready, reduced, dir])

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none absolute inset-0 size-full" />
}
