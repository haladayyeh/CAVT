import type { Metadata, Viewport } from 'next'
import { IBM_Plex_Sans_Arabic, Plus_Jakarta_Sans } from 'next/font/google'
import { LangProvider } from '@/components/cavt/lang-provider'
import './globals.css'

const jakarta = Plus_Jakarta_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-jakarta',
  display: 'swap',
})

const plex = IBM_Plex_Sans_Arabic({
  subsets: ['arabic'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-plex',
  display: 'swap',
})

/* Runs before the first paint, so a saved dark theme never flashes white. */
const themeScript = `try{if(localStorage.getItem('cavt-theme')==='dark')document.documentElement.classList.add('dark')}catch(e){}`

export const metadata: Metadata = {
  title: 'CAVT AI — Find your way through CAVT',
  description:
    'Ask in Arabic or English and get answers from the documents you are allowed to open, with their sources.',
  icons: {
    icon: [
      { url: '/cavt-icon-32.png', sizes: '32x32', type: 'image/png' },
      { url: '/cavt-icon-192.png', sizes: '192x192', type: 'image/png' },
    ],
    apple: '/cavt-apple-icon.png',
  },
}

export const viewport: Viewport = {
  colorScheme: 'light dark',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" dir="ltr" suppressHydrationWarning className={`${jakarta.variable} ${plex.variable} bg-background`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="antialiased">
        <LangProvider>{children}</LangProvider>
      </body>
    </html>
  )
}
