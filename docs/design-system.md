# Design system: CAVT AI Documentation Officer

The design system lives in `frontend/src/index.css` (tokens and surfaces), `frontend/src/ui.tsx` (shared components),
`frontend/src/overlay.tsx` (drawer, dialog, toasts) and `frontend/src/motion.ts` (GSAP motion).

## Identity

The colours come from the CAVT x 42 kickoff deck. The CAVT logo is also taken from the deck, in crimson and light
versions, and is in `frontend/public/brand/`.

| Token | Value | Use |
|---|---|---|
| `brand-600` | `#AB131C` | CAVT crimson: primary actions, the active state, the brand surface |
| `brand-700` / `brand-800` | `#7E0E15` / `#5C1015` | Maroon: the sidebar gradient, hover states, deep text on tints |
| `brand-100` / `brand-200` | `#F9EBEB` / `#F4D9DA` | Rose tints: icon wells, selection, soft highlights |
| `paper` | `#FBFAF7` | Warm page background, from the deck |
| `muted` | `#7A3438` | Eyebrows and secondary brand text |
| stone (Tailwind) | warm greys | Neutral text and dividers that sit well with the crimson |

Status colours stay semantic and are always shown with an icon and a label, never colour alone:
- approved: emerald
- draft: amber
- superseded: stone, struck through
- unconfirmed: orange

The four classification levels each have an icon:
- globe: public
- building: internal
- lock: confidential
- shield: restricted

The dot grid behind the pages comes from the deck's illustration.

## Type

The typeface is IBM Plex Sans Arabic, which covers both Arabic and Latin, so mixed text keeps one voice. It is
self-hosted through `@fontsource`, so no request leaves the machine.

| Element | Style |
|---|---|
| Page title | 1.7rem, semibold |
| Section title | 0.95rem, semibold |
| Body | 0.875rem |
| Eyebrow | 0.7rem, caps (in Arabic: normal case, 0.75rem) |

Numbers use Latin digits in both languages, as the source documents do.

## Surfaces (glass levels)

| Class | Level | Where |
|---|---|---|
| `.ambient` | Background | Paper with two soft crimson glows and the dot grid |
| `.glass` | Panels | Page cards and tables: white at 66%, 14 px blur, a hairline highlight |
| `.glass-strong` | Floating | Drawer, dialog, composer, toasts, search bar: white at 78%, 24 px blur, a deeper shadow |
| `.glass-tint` | Accent | The AI recommendation card |
| `.surface-brand` | Solid | The one most important thing on a screen: the sidebar, the dashboard total, p95 latency |

Fallbacks:
- Without `backdrop-filter`, surfaces become nearly opaque white.
- With `prefers-contrast: more`, they become white with stronger borders.

Shape:
- Radii: cards 1.25 rem, controls 0.75 rem, chips fully round.
- Buttons: `.btn-primary`, `.btn-ghost`, `.btn-quiet`, `.btn-success`, `.btn-danger`.
- Inputs use `.field` and `.label`.

## Motion (GSAP)

All motion goes through `withMotion()`, which uses `gsap.matchMedia` with `prefers-reduced-motion: no-preference`. With
reduced motion, nothing moves and content is shown at once. Each hook runs in `useGSAP`, which is scoped to the
component and reverted when it unmounts.

| Hook or helper | What it does |
|---|---|
| `useReveal` | Staggered rise and fade of `[data-reveal]` (pages, lists, filter results) |
| `useGrowBars` | Department bars grow, status ring arcs draw, numbers count up |
| `useNavIndicator` | The active pill in the sidebar slides to the selected page (RTL and LTR) |
| `useArrive` | A new chat message or toast arrives; its citations follow |
| `useTypingDots` | The "searching" dots breathe while the assistant works |
| `useOverlayEnter`, `playExit` | Drawer slides from the inline end; dialog scales in; both play an exit before unmounting |

Timings: fast 0.18 s, base 0.32 s, slow 0.6 s. Easing is `power3.out` or `expo.out`. Hover lift is plain CSS, which is
cheaper than GSAP for hover.

## Arabic and English

- Layout uses logical properties only (`ps-`, `pe-`, `ms-`, `me-`, `start-`, `end-`, `border-s`).
- Directional icons flip with `rtl:`.
- Mixed-direction values (titles, names, partners) are wrapped in `<bdi>`, so an English title in the Arabic UI
  (or the reverse) keeps the alignment of the page.
- References and paths are always LTR monospace.

## Accessibility

- Every interactive element is a button or a link, with a visible `:focus-visible` ring in crimson.
- Dialogs use `role="dialog"` or `role="alertdialog"`. They close with Escape and return focus.
- Toasts are announced through `aria-live`.
- Tabs and filters have roles.
- The explorer table rows open with Enter or Space.
