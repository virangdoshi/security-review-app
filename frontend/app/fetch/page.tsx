'use client'

import RedirectSplash from '@/components/RedirectSplash'

export default function FetchRedirectPage() {
  return <RedirectSplash to="/documents?mode=fetch" label="Opening document fetch…" />
}
