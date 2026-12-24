'use client'

import { useLang } from './hooks'
import { CavtLockup } from './logo'
import { Reveal } from './reveal'

export function SiteFooter() {
  const { t } = useLang()
  const links = [
    { href: '#about', label: t.nav.about },
    { href: '#how', label: t.nav.how },
    { href: '#tips', label: t.nav.tips },
    { href: '#signin', label: t.nav.signIn },
  ]
  return (
    <footer className="page-end pt-72 pb-14 text-white">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-5 md:px-10">
        <Reveal className="flex flex-col justify-between gap-8 md:flex-row md:items-end">
          <div className="flex flex-col gap-4">
            <span dir="ltr">
              <CavtLockup className="h-20 md:h-24" />
            </span>
            <p className="text-sm text-white/80">{t.footer.tagline}</p>
          </div>
          <nav aria-label={t.nav.menu}>
            <ul className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
              {links.map((l) => (
                <li key={l.href}>
                  <a href={l.href} className="text-white/85 underline-offset-4 transition-colors hover:text-white hover:underline">
                    {l.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </Reveal>
        <div className="flex flex-col justify-between gap-2 border-t border-white/25 pt-6 text-xs text-white/75 sm:flex-row">
          <span>{t.footer.rights}</span>
          <span>{t.footer.challenge}</span>
        </div>
      </div>
    </footer>
  )
}
