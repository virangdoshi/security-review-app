'use client'

import RedirectSplash from '@/components/RedirectSplash'

export default function UploadRedirectPage() {
  return <RedirectSplash to="/documents?mode=upload" label="Opening document upload…" />
}
