import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { useLayoutEffect, type RefObject } from 'react'

gsap.registerPlugin(useGSAP)

// One motion vocabulary for the whole app. Every animation goes through gsap.matchMedia with
// MOTION_OK, so with "reduce motion" set in the OS nothing moves and content is simply shown.
// useGSAP scopes selectors to a component and reverts everything on unmount (no leaks, no conflicts).
export const MOTION_OK = '(prefers-reduced-motion: no-preference)'
export const DUR = { fast: 0.18, base: 0.32, slow: 0.6 }
export const EASE = { out: 'power3.out', soft: 'power2.out', inOut: 'power2.inOut', back: 'back.out(1.6)' }

export function withMotion(fn: () => void | (() => void)) {
  const mm = gsap.matchMedia()
  mm.add(MOTION_OK, fn)
  return () => mm.revert()
}

// Entrance for a page or a list: children marked data-reveal rise and fade in, staggered.
export function useReveal(scope: RefObject<HTMLElement | null>, deps: unknown[] = []) {
  useGSAP(() => withMotion(() => {
    const items = gsap.utils.toArray<HTMLElement>('[data-reveal]', scope.current)
    if (items.length) gsap.from(items, { y: 14, autoAlpha: 0, duration: DUR.base + 0.1, ease: EASE.out, stagger: { each: 0.045, amount: 0.4 }, clearProps: 'all' })
  }), { scope, dependencies: deps })
}

// Bars grow to their value and [data-count] numbers count up. Final values are in the markup.
export function useGrowBars(scope: RefObject<HTMLElement | null>, deps: unknown[] = []) {
  useGSAP(() => withMotion(() => {
    gsap.from('[data-bar]', { scaleX: 0, transformOrigin: 'var(--bar-origin, left) center', duration: 0.9, ease: 'expo.out', stagger: 0.04, delay: 0.15 })
    gsap.utils.toArray<SVGElement>('[data-ring]').forEach((el, i) => {
      gsap.from(el, { attr: { 'stroke-dasharray': `0 ${el.dataset.ringLen}` }, duration: 1.1, ease: 'expo.out', delay: 0.2 + i * 0.08 })
    })
    gsap.utils.toArray<HTMLElement>('[data-count]').forEach(el => {
      const end = Number(el.dataset.count)
      const obj = { v: 0 }
      gsap.to(obj, { v: end, duration: 1, ease: EASE.soft, delay: 0.1, onUpdate: () => { el.textContent = Math.round(obj.v).toLocaleString('en-US') } })
    })
  }), { scope, dependencies: deps })
}

const placed = new WeakSet<HTMLElement>()

// The sliding "you are here" pill of the sidebar. It follows the active item, in RTL and LTR alike.
export function useNavIndicator(nav: RefObject<HTMLElement | null>, indicator: RefObject<HTMLElement | null>, active: string, deps: unknown[] = []) {
  useLayoutEffect(() => {
    const el = nav.current?.querySelector<HTMLElement>(`[data-nav="${active}"]`)
    const pill = indicator.current
    if (!el || !pill) return
    const to = { x: el.offsetLeft, y: el.offsetTop, width: el.offsetWidth, height: el.offsetHeight }
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduce || !placed.has(pill)) { gsap.set(pill, { ...to, autoAlpha: 1 }); placed.add(pill) }
    else gsap.to(pill, { ...to, duration: 0.45, ease: 'expo.out' })
  }, [active, ...deps])  // eslint-disable-line react-hooks/exhaustive-deps
}

// The last element of a list arrives (chat messages, toasts).
export function useArrive(scope: RefObject<HTMLElement | null>, selector: string, deps: unknown[]) {
  useGSAP(() => withMotion(() => {
    const items = gsap.utils.toArray<HTMLElement>(selector, scope.current)
    const last = items[items.length - 1]
    if (!last) return
    gsap.from(last, { y: 16, autoAlpha: 0, scale: 0.985, duration: DUR.base + 0.08, ease: EASE.out, clearProps: 'all' })
    const inner = last.querySelectorAll('[data-arrive-child]')
    if (inner.length) gsap.from(inner, { y: 8, autoAlpha: 0, duration: DUR.base, ease: EASE.soft, stagger: 0.06, delay: 0.15, clearProps: 'all' })
  }), { scope, dependencies: deps })
}

// Three dots that breathe while the assistant works.
export function useTypingDots(scope: RefObject<HTMLElement | null>, active: boolean) {
  useGSAP(() => {
    if (!active) return
    return withMotion(() => {
      gsap.to('[data-dot]', { y: -4, opacity: 1, duration: 0.42, ease: 'sine.inOut', stagger: { each: 0.14, repeat: -1, yoyo: true } })
    })
  }, { scope, dependencies: [active] })
}

// Overlay + panel enter. Returns nothing: exit is played by playExit before unmounting.
export function useOverlayEnter(scope: RefObject<HTMLElement | null>, from: 'side' | 'center', rtl: boolean) {
  useGSAP(() => withMotion(() => {
    const tl = gsap.timeline()
    tl.from('[data-backdrop]', { autoAlpha: 0, duration: DUR.base, ease: 'none' })
    if (from === 'side') tl.from('[data-panel]', { xPercent: rtl ? -100 : 100, duration: 0.5, ease: 'expo.out' }, 0)
    else tl.from('[data-panel]', { y: 18, scale: 0.96, autoAlpha: 0, duration: DUR.base + 0.08, ease: EASE.back }, 0.04)
    tl.from('[data-panel] [data-reveal]', { y: 10, autoAlpha: 0, duration: DUR.base, ease: EASE.soft, stagger: 0.04, clearProps: 'all' }, 0.18)
  }), { scope })
}

export function playExit(scope: HTMLElement | null, from: 'side' | 'center', rtl: boolean, done: () => void) {
  if (!scope || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return done()
  const tl = gsap.timeline({ onComplete: done })
  tl.to(scope.querySelector('[data-backdrop]'), { autoAlpha: 0, duration: DUR.fast + 0.06, ease: 'none' })
  const panel = scope.querySelector('[data-panel]')
  if (from === 'side') tl.to(panel, { xPercent: rtl ? -100 : 100, duration: 0.32, ease: 'power3.in' }, 0)
  else tl.to(panel, { y: 10, scale: 0.97, autoAlpha: 0, duration: DUR.fast, ease: 'power2.in' }, 0)
}

// A soft change in a value: flash the element once (e.g. a badge after a status change).
export function flash(el: Element | null) {
  if (!el || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  gsap.fromTo(el, { scale: 0.92 }, { scale: 1, duration: 0.5, ease: 'elastic.out(1, 0.5)' })
}
