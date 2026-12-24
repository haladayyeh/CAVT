import { useEffect } from 'react'
import { useReducedMotion } from './hooks'

/* Smooth scrolling for the welcome page: the mouse wheel glides to a stop instead of jumping in steps, and links
   inside the page travel to their section with a soft start and landing. Touch and the keyboard stay as they are. */
const GLIDE = 7.5 // how quickly the page catches up with the wheel; lower is softer
const NAV = 96 // same as scroll-padding-top in globals.css

let travel: ((top: number, done?: () => void) => void) | null = null

const maxScroll = () => document.documentElement.scrollHeight - innerHeight
const clamp = (y: number) => Math.min(maxScroll(), Math.max(0, y))

/** Goes to a place on the page, in pixels from its top. */
export function glideToY(top: number) {
  if (travel) travel(top)
  else scrollTo({ top })
}

/** Goes to an element; without the smooth scroller (reduced motion) the browser does it. */
export function glideTo(el: HTMLElement, done?: () => void) {
  if (travel) travel(el.getBoundingClientRect().top + scrollY - NAV, done)
  else {
    el.scrollIntoView({ block: 'start' })
    done?.()
  }
}

/** True when something between the pointer and the page can still scroll by itself. */
function scrollsInside(target: EventTarget | null, dy: number) {
  for (let el = target as HTMLElement | null; el && el !== document.body; el = el.parentElement) {
    if (el.scrollHeight <= el.clientHeight + 1) continue
    if (!/auto|scroll/.test(getComputedStyle(el).overflowY)) continue
    if (dy > 0 ? el.scrollTop + el.clientHeight < el.scrollHeight - 1 : el.scrollTop > 0) return true
  }
  return false
}

export function useSmoothScroll() {
  const reduced = useReducedMotion()

  useEffect(() => {
    if (reduced) return
    let frame = 0, now = 0, y = 0, goal = 0
    const go = (top: number) => scrollTo({ top, behavior: 'instant' })
    const stop = () => {
      cancelAnimationFrame(frame)
      frame = 0
    }

    const glide = (time: number) => {
      const dt = Math.min(0.05, (time - now) / 1000)
      now = time
      y += (goal - y) * (1 - Math.exp(-GLIDE * dt))
      const landed = Math.abs(goal - y) < 0.5
      go(landed ? goal : y)
      frame = landed ? 0 : requestAnimationFrame(glide)
    }
    let gliding = false
    const wheel = (e: WheelEvent) => {
      // Zooming, sideways scrolling, a locked page (the intro) and inner scroll areas are left to the browser.
      if (e.defaultPrevented || e.ctrlKey || e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return
      if (document.documentElement.style.overflow === 'hidden' || scrollsInside(e.target, e.deltaY)) return
      e.preventDefault()
      if (!frame || !gliding) {
        stop()
        y = goal = scrollY
        now = performance.now()
        gliding = true
      }
      goal = clamp(goal + e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? innerHeight * 0.9 : 1))
      if (!frame) frame = requestAnimationFrame(glide)
    }

    travel = (top, done) => {
      stop()
      gliding = false
      const from = scrollY, to = clamp(top), start = performance.now()
      const time = Math.min(1500, 650 + Math.abs(to - from) * 0.3)
      const step = (t: number) => {
        const p = Math.min(1, Math.max(0, (t - start) / time))
        go(from + (to - from) * (p < 0.5 ? 8 * p ** 4 : 1 - (2 - 2 * p) ** 4 / 2))
        frame = p < 1 ? requestAnimationFrame(step) : 0
        if (p === 1) done?.()
      }
      frame = requestAnimationFrame(step)
    }
    const click = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
      const hash = (e.target as Element).closest?.('a[href^="#"]')?.getAttribute('href')
      const el = hash && document.getElementById(hash.slice(1))
      if (!el) return
      e.preventDefault()
      // Setting the address at the end also moves keyboard focus to the section, as a normal link does.
      glideTo(el, () => {
        const at = scrollY
        location.hash = hash
        go(at)
      })
    }

    addEventListener('wheel', wheel, { passive: false })
    addEventListener('pointerdown', stop)
    addEventListener('touchstart', stop, { passive: true })
    addEventListener('keydown', stop)
    document.addEventListener('click', click)
    return () => {
      stop()
      travel = null
      removeEventListener('wheel', wheel)
      removeEventListener('pointerdown', stop)
      removeEventListener('touchstart', stop)
      removeEventListener('keydown', stop)
      document.removeEventListener('click', click)
    }
  }, [reduced])
}
