'use client'

import { useCallback, useEffect, useState } from 'react'
import { leaving } from '@/lib/session'
import { About } from './about'
import { DocumentsFlow } from './documents-flow'
import { Hero } from './hero'
import { useLang } from './hooks'
import { Intro } from './intro'
import { SiteFooter } from './site-footer'
import { SiteNav } from './site-nav'
import { useSmoothScroll } from './smooth-scroll'
import { Tips } from './tips'
import { TopicsStrip } from './topics-strip'

export function CavtExperience() {
  const { lang, dir } = useLang()
  useSmoothScroll()
  // The intro plays on every visit, but not when coming back from the workspace after signing out.
  const [back] = useState(leaving.skipIntro)
  const [expired] = useState(leaving.expired)
  const [revealed, setRevealed] = useState(back)
  const [introDone, setIntroDone] = useState(back)

  useEffect(() => {
    leaving.skipIntro = false
    leaving.expired = false
  }, [])

  const onReveal = useCallback(() => setRevealed(true), [])
  const onDone = useCallback(() => setIntroDone(true), [])

  return (
    <div id="top" lang={lang} dir={dir} className="page-flow min-h-svh">
      {!introDone && <Intro onReveal={onReveal} onDone={onDone} />}
      <SiteNav logoVisible={introDone} ready={revealed} />
      <main>
        <Hero ready={revealed} expired={expired} />
        <TopicsStrip />
        {/* Same order as the menu (SECTIONS in site-nav.tsx). */}
        <About />
        <DocumentsFlow />
        <Tips />
      </main>
      <SiteFooter />
    </div>
  )
}
