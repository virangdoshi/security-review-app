'use client'

import { useEffect, useRef } from 'react'

/** Stack’s embed route can 404 or mis-route without a trailing slash on the path. */
function normalizeStackEmbedUrl(url: string): string {
  const u = url.trim()
  if (!u) return u
  try {
    const parsed = new URL(u)
    if (!parsed.pathname.endsWith('/')) {
      parsed.pathname = `${parsed.pathname}/`
    }
    return parsed.toString()
  } catch {
    return u.endsWith('/') ? u : `${u}/`
  }
}

const DEFAULT_EMBED_URL = normalizeStackEmbedUrl(
  'https://www.stackai.com/embed/6fe64bd6-6554-4144-9e0d-4fbbda3fd993/dfd930a3-3627-4e11-9c47-d7511c968980/69ad0848f56b4cf81cffcac2'
)

/** Resolve embed URL; ignore invalid/empty NEXT_PUBLIC_STACK_AI_PROJECT_URL so a bad env does not break the iframe. */
function getStackEmbedUrl(): string {
  const raw = process.env.NEXT_PUBLIC_STACK_AI_PROJECT_URL
  if (typeof raw === 'string' && /^https?:\/\//i.test(raw.trim())) {
    return normalizeStackEmbedUrl(raw)
  }
  return DEFAULT_EMBED_URL
}

/** Stack AI “Website Chatbot” export URL (from Stack flow → Export). */
export const STACK_AI_PROJECT_URL = getStackEmbedUrl()

function isStackEmbedOrigin(origin: string): boolean {
  try {
    const { hostname } = new URL(origin)
    return (
      hostname === 'www.stackai.com' ||
      hostname === 'stackai.com' ||
      hostname === 'www.stack-ai.com' ||
      hostname === 'stack-ai.com' ||
      hostname.endsWith('.stackai.com') ||
      hostname.endsWith('.stack-ai.com')
    )
  } catch {
    return false
  }
}

const IFRAME_ID = 'responsiveIframe'
const COLLAPSED = '100px'
const MOBILE_BREAKPOINT = 1000
const PANEL_HEIGHT = '40rem'

type StackAiEmbedProps = {
  fixed?: boolean
  width?: string
}

function clampWidth(raw: string): string {
  const min = '15rem'
  const match = raw.match(/(rem|px|em|%)$/)
  if (!match) return '35rem'
  const n = parseFloat(raw)
  if (Number.isNaN(n)) return '35rem'
  const minN = parseFloat(min)
  return n < minN ? min : raw
}

function applyExpandedSize(iframe: HTMLIFrameElement, widthProp: string) {
  if (typeof window === 'undefined') return
  if (window.innerWidth < MOBILE_BREAKPOINT) {
    iframe.style.width = '100vw'
    iframe.style.height = PANEL_HEIGHT
  } else {
    iframe.style.width = clampWidth(widthProp)
    iframe.style.height = PANEL_HEIGHT
  }
}

function postReferrerReply(ev: MessageEvent) {
  const payload = { type: 'stack-referrer', href: window.location.href }
  const target = ev.source as Window | null
  if (!target?.postMessage) return
  try {
    target.postMessage(payload, isStackEmbedOrigin(ev.origin) ? ev.origin : '*')
  } catch {
    try {
      target.postMessage(payload, '*')
    } catch {
      /* ignore */
    }
  }
}

/**
 * Stack AI Website Chatbot: declarative iframe (avoids Strict Mode tearing down an
 * imperative iframe before navigation completes) + postMessage resize / referrer handshake.
 */
export default function StackAiEmbed({ fixed = true, width = '35rem' }: StackAiEmbedProps) {
  const iframeRef = useRef<HTMLIFrameElement>(null)
  const embedUrl = getStackEmbedUrl()

  useEffect(() => {
    if (!fixed) return

    const iframe = iframeRef.current
    let collapseTimer: ReturnType<typeof setTimeout> | null = null

    const onMessage = (ev: MessageEvent) => {
      if (!isStackEmbedOrigin(ev.origin)) return

      const el = iframeRef.current
      if (!el) return

      const t = ev.data?.type
      if (t === 'stack-referrer-request') {
        postReferrerReply(ev)
        return
      }

      if (t === 'chatbotStateChange') {
        if (ev.data.isClosed) {
          if (collapseTimer) clearTimeout(collapseTimer)
          collapseTimer = setTimeout(() => {
            el.style.width = COLLAPSED
            el.style.height = COLLAPSED
          }, 300)
        } else {
          if (collapseTimer) {
            clearTimeout(collapseTimer)
            collapseTimer = null
          }
          applyExpandedSize(el, width)
        }
      }
    }

    window.addEventListener('message', onMessage)
    return () => {
      window.removeEventListener('message', onMessage)
      if (collapseTimer) clearTimeout(collapseTimer)
    }
  }, [fixed, width])

  if (!fixed) {
    return (
      <div className="flex w-full min-h-[42rem] justify-center">
        <iframe
          src={embedUrl}
          title="AI assistant"
          className="max-w-full rounded-lg border-0 shadow-sm"
          style={{ width: 'min(100%, 35rem)', height: PANEL_HEIGHT }}
          allow="microphone; camera; clipboard-read; clipboard-write"
        />
      </div>
    )
  }

  return (
    <iframe
      ref={iframeRef}
      id={IFRAME_ID}
      src={embedUrl}
      className="chatbot-container pointer-events-auto"
      title="AI assistant"
      allow="microphone; camera; clipboard-read; clipboard-write"
      style={{
        position: 'fixed',
        zIndex: 99999,
        overflow: 'hidden',
        bottom: 0,
        right: 0,
        border: 'none',
        borderRadius: 10,
        width: COLLAPSED,
        height: COLLAPSED,
      }}
    />
  )
}
