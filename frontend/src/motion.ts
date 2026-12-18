import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import type { RefObject } from 'react'

gsap.registerPlugin(useGSAP)

// Entrance motion for a page: children marked data-reveal rise and fade in, staggered.
// With "reduce motion" set in the OS, nothing moves: content is simply shown.
export function useReveal(scope: RefObject<HTMLElement | null>, deps: unknown[] = []) {
  useGSAP(() => {
    const mm = gsap.matchMedia()
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.from('[data-reveal]', { y: 12, autoAlpha: 0, duration: 0.45, ease: 'power2.out', stagger: 0.05, clearProps: 'all' })
    })
    return () => mm.revert()
  }, { scope, dependencies: deps })
}

// Bars that grow to their value (dashboard). The final width is in the markup, so without motion they are simply drawn.
export function useGrowBars(scope: RefObject<HTMLElement | null>, deps: unknown[] = []) {
  useGSAP(() => {
    const mm = gsap.matchMedia()
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.from('[data-bar]', { scaleX: 0, transformOrigin: 'var(--bar-origin, left) center', duration: 0.7, ease: 'power3.out', stagger: 0.04 })
      gsap.utils.toArray<HTMLElement>('[data-count]').forEach(el => {
        const end = Number(el.dataset.count)
        const obj = { v: 0 }
        gsap.to(obj, { v: end, duration: 0.8, ease: 'power2.out', onUpdate: () => { el.textContent = Math.round(obj.v).toLocaleString('en-US') } })
      })
    })
    return () => mm.revert()
  }, { scope, dependencies: deps })
}
