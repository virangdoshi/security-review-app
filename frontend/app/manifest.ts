import type { MetadataRoute } from 'next'

/**
 * Web App Manifest — same-origin scope/start_url only; no broad permissions or share targets.
 * display: browser avoids presenting as a standalone app surface (reduces install-phishing surface).
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Security Design Review Assistant',
    short_name: 'SDR Assistant',
    description: 'AI-powered automated security architecture review system',
    start_url: '/',
    scope: '/',
    display: 'browser',
    orientation: 'portrait-primary',
    lang: 'en',
    dir: 'ltr',
    background_color: '#ffffff',
    theme_color: '#0f172a',
  }
}
