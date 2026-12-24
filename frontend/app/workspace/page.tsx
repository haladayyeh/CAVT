import type { Metadata } from 'next'
import { Workspace } from '@/components/workspace/shell'

export const metadata: Metadata = { title: 'CAVT AI — Workspace' }

export default function Page() {
  return <Workspace />
}
