'use client'

import { ArrowDown } from 'lucide-react'
import { Fragment } from 'react'
import { cn } from '@/lib/utils'
import { Archive } from './archive'
import { useLang } from './hooks'
import { LoginForm } from './login-form'

export function Hero({ ready, expired }: { ready: boolean; expired?: boolean }) {
  const { t, lang } = useLang()

  return (
    <section
      id="signin"
      data-ready={ready}
      aria-labelledby="hero-title"
      className="relative flex min-h-svh flex-col overflow-clip px-5 pt-28 pb-112 md:px-10 lg:justify-center lg:pb-16"
    >
      <div aria-hidden="true" className="hero-dots pointer-events-none absolute inset-0" />
      <Archive ready={ready} />
      <div className="pointer-events-none relative mx-auto flex w-full max-w-300 flex-col items-start gap-10 md:gap-12">
        <h1
          id="hero-title"
          className={cn(
            'font-heading font-bold text-balance text-foreground lg:max-w-[54%]',
            lang === 'ar'
              ? 'text-[clamp(2.3rem,5vw,4.6rem)] leading-[1.35]'
              : 'text-[clamp(2.3rem,5vw,4.6rem)] leading-[1.06] tracking-[-0.045em]',
          )}
        >
          {t.hero.words.map((word, i, all) => (
            <Fragment key={word}>
              <span
                className={cn('word-inner', i === all.length - 1 && 'text-primary')}
                style={{ animationDelay: `${120 + i * 140}ms` }}
              >
                {word}
              </span>{' '}
            </Fragment>
          ))}
        </h1>

        <div className="hero-fade pointer-events-auto w-full max-w-sm" style={{ animationDelay: '560ms' }}>
          <LoginForm expired={expired} />
        </div>

        <div className="hero-fade pointer-events-auto" style={{ animationDelay: '720ms' }}>
          <a
            href="#how"
            className="group inline-flex items-center gap-1.5 rounded-sm text-sm font-medium text-foreground/80 transition-colors hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary"
          >
            {t.hero.howLink}
            <ArrowDown
              className="size-4 transition-transform duration-500 group-hover:translate-y-0.5"
              strokeWidth={1.5}
              aria-hidden="true"
            />
          </a>
        </div>
      </div>
    </section>
  )
}
