'use client'

import { usePathname } from 'next/navigation'
import StackAiEmbed from '@/components/StackAiEmbed'

/** Chat widget only on authenticated app surfaces — keep /login free of overlays. */
export default function StackAiEmbedGate() {
  const pathname = usePathname() || ''
  if (pathname === '/login' || pathname.startsWith('/login/')) {
    return null
  }
  return <StackAiEmbed />
}
