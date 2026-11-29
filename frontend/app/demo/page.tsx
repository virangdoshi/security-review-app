import Link from 'next/link'
import {
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  AlertCircle,
  Download,
  FileText,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'

type Scene = 'intake' | 'remediation' | 'report'

const scenes: Record<Scene, { label: string; title: string; subtitle: string }> = {
  intake: {
    label: '01 · Design review',
    title: 'From design document to review',
    subtitle: 'Synthetic workspace — no customer data or credentials',
  },
  remediation: {
    label: '02 · Remediation',
    title: 'Turn a finding into an engineering plan',
    subtitle: 'Evidence, impact, and actionable mitigation in one view',
  },
  report: {
    label: '03 · Reporting',
    title: 'Share the security decision',
    subtitle: 'An executive-ready brief with a technical appendix',
  },
}

function Nav({ active }: { active: Scene }) {
  return (
    <nav className="flex items-center gap-1 rounded-xl border border-white/10 bg-white/[0.04] p-1 text-xs text-slate-300">
      {(Object.keys(scenes) as Scene[]).map((scene) => (
        <Link
          key={scene}
          href={`/demo?scene=${scene}`}
          className={`rounded-lg px-3 py-2 transition ${scene === active ? 'bg-cyan-400/15 text-cyan-200 ring-1 ring-cyan-300/20' : 'hover:bg-white/5'}`}
        >
          {scenes[scene].label}
        </Link>
      ))}
    </nav>
  )
}

function Metric({ label, value, tone = 'text-slate-100' }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.035] px-4 py-3">
      <p className="text-[11px] uppercase tracking-[0.14em] text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${tone}`}>{value}</p>
    </div>
  )
}

function Intake() {
  return (
    <div className="grid grid-cols-[1.05fr_0.95fr] gap-5">
      <section className="rounded-2xl border border-white/10 bg-slate-950/70 p-5 shadow-2xl shadow-cyan-950/20">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-cyan-200">Submitted design document</p>
            <h2 className="mt-1 text-xl font-semibold text-white">Payments API v2 — technical design</h2>
          </div>
          <span className="rounded-full bg-emerald-400/10 px-3 py-1 text-xs font-medium text-emerald-300">Indexed</span>
        </div>
        <div className="mt-5 rounded-xl border border-dashed border-cyan-300/25 bg-cyan-400/[0.04] p-5">
          <div className="flex items-start gap-3">
            <div className="rounded-lg bg-cyan-300/15 p-2"><FileText className="h-5 w-5 text-cyan-200" /></div>
            <div className="flex-1">
              <p className="font-medium text-slate-100">payments-api-v2.md</p>
              <p className="mt-1 text-sm text-slate-400">Architecture, trust boundaries, data flows, and rollout plan</p>
            </div>
            <CheckCircle2 className="h-5 w-5 text-emerald-300" />
          </div>
        </div>
        <div className="mt-5 grid grid-cols-3 gap-3">
          <Metric label="Components" value="12" />
          <Metric label="Threats mapped" value="18" />
          <Metric label="Review time" value="2m 14s" />
        </div>
        <div className="mt-5 flex items-center justify-between rounded-xl bg-gradient-to-r from-cyan-400/15 to-blue-500/10 px-4 py-3 ring-1 ring-cyan-300/15">
          <span className="flex items-center gap-2 text-sm font-medium text-cyan-100"><Sparkles className="h-4 w-4" /> Review complete — findings prioritized by impact</span>
          <ArrowRight className="h-4 w-4 text-cyan-200" />
        </div>
      </section>
      <section className="rounded-2xl border border-white/10 bg-slate-950/70 p-5">
        <p className="text-xs font-medium text-slate-400">Review history</p>
        <div className="mt-4 space-y-3">
          {[
            ['Payments API v2', 'Completed just now', '4 high'],
            ['Identity gateway refresh', 'Completed yesterday', '2 high'],
            ['Partner webhook design', 'Completed Nov 25', '1 medium'],
          ].map(([name, when, risk]) => (
            <div key={name} className="flex items-center gap-3 rounded-xl border border-white/5 bg-white/[0.025] px-3 py-3">
              <div className="rounded-lg bg-slate-800 p-2"><ShieldCheck className="h-4 w-4 text-cyan-200" /></div>
              <div className="flex-1"><p className="text-sm font-medium text-slate-100">{name}</p><p className="text-xs text-slate-500">{when}</p></div>
              <span className="text-xs font-medium text-amber-300">{risk}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

function Remediation() {
  return (
    <div className="grid grid-cols-[1.12fr_0.88fr] gap-5">
      <section className="rounded-2xl border border-rose-300/20 bg-slate-950/75 p-5 shadow-2xl shadow-rose-950/20">
        <div className="flex items-start justify-between gap-4">
          <div><p className="text-xs font-medium text-rose-300">High-risk finding · AUTHZ-004</p><h2 className="mt-1 text-xl font-semibold text-white">Object-level authorization is missing on statement retrieval</h2></div>
          <span className="rounded-full bg-rose-400/15 px-3 py-1 text-xs font-semibold text-rose-200">HIGH</span>
        </div>
        <p className="mt-4 text-sm leading-6 text-slate-300">An authenticated account can vary the statement identifier and access another customer&apos;s financial records. The route crosses a trust boundary without confirming ownership.</p>
        <div className="mt-5 grid grid-cols-3 gap-3"><Metric label="Likelihood" value="High" tone="text-rose-200" /><Metric label="Business impact" value="Severe" tone="text-amber-200" /><Metric label="Confidence" value="0.91" tone="text-cyan-200" /></div>
        <div className="mt-5 rounded-xl border border-white/10 bg-white/[0.025] p-4"><p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">Evidence</p><p className="mt-2 font-mono text-xs leading-5 text-cyan-100">GET /v2/statements/:statementId → statements-service → object store</p><p className="mt-2 text-sm text-slate-400">The design specifies authentication, but no subject-to-resource ownership check.</p></div>
      </section>
      <section className="rounded-2xl border border-emerald-300/15 bg-slate-950/75 p-5">
        <p className="text-xs font-medium text-emerald-300">Recommended remediation</p>
        <h3 className="mt-1 text-lg font-semibold text-white">Enforce ownership at the service boundary</h3>
        <ol className="mt-5 space-y-4">
          {['Resolve account ownership from the signed session before loading the statement.', 'Reject cross-tenant requests and emit an authorization audit event.', 'Add negative authorization cases to the API contract tests.'].map((item, index) => (
            <li key={item} className="flex gap-3"><span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-400/15 text-xs font-semibold text-emerald-200">{index + 1}</span><span className="text-sm leading-6 text-slate-300">{item}</span></li>
          ))}
        </ol>
        <div className="mt-6 rounded-xl bg-emerald-400/10 p-4 text-sm text-emerald-100 ring-1 ring-emerald-300/15"><CheckCircle2 className="mr-2 inline h-4 w-4" /> Maps to OWASP API1:2023 and STRIDE elevation of privilege.</div>
      </section>
    </div>
  )
}

function Report() {
  return (
    <div className="grid grid-cols-[1.08fr_0.92fr] gap-5">
      <section className="rounded-2xl border border-white/10 bg-slate-950/75 p-5">
        <div className="flex items-center justify-between"><div><p className="text-xs font-medium text-cyan-200">Executive security brief</p><h2 className="mt-1 text-xl font-semibold text-white">Payments API v2 — release decision</h2></div><span className="rounded-full bg-amber-400/15 px-3 py-1 text-xs font-semibold text-amber-200">Conditional approval</span></div>
        <div className="mt-5 grid grid-cols-3 gap-3"><Metric label="Overall posture" value="68 / 100" tone="text-amber-200" /><Metric label="Open high risks" value="4" tone="text-rose-200" /><Metric label="Controls mapped" value="27" tone="text-emerald-200" /></div>
        <div className="mt-5 rounded-xl border border-white/10 bg-white/[0.025] p-4"><p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">Decision summary</p><p className="mt-2 text-sm leading-6 text-slate-300">Proceed to implementation after the four high-risk authorization and secrets-management items have named owners and testable acceptance criteria.</p></div>
        <div className="mt-5 flex items-center gap-2 text-sm text-slate-400"><ChevronRight className="h-4 w-4 text-cyan-300" /> Scope, architecture, threat model, findings, and mitigation plan are included.</div>
      </section>
      <section className="rounded-2xl border border-cyan-300/20 bg-gradient-to-b from-cyan-400/[0.09] to-slate-950/80 p-5">
        <div className="rounded-xl border border-white/10 bg-slate-950/60 p-4"><div className="flex items-center justify-between"><FileText className="h-6 w-6 text-cyan-200" /><span className="text-xs text-slate-500">SECURITY REVIEW</span></div><h3 className="mt-7 text-lg font-semibold text-white">Payments API v2</h3><p className="mt-1 text-sm text-slate-400">Executive brief · Technical appendix</p><div className="mt-7 space-y-2">{['Risk posture and release recommendation', 'Prioritized engineering actions', 'Evidence and framework mappings'].map((item) => <div key={item} className="h-2 rounded-full bg-white/10"><div className="h-2 rounded-full bg-cyan-300/50" style={{ width: item.length % 2 ? '76%' : '88%' }} /></div>)}</div></div>
        <button className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950"><Download className="h-4 w-4" /> Export PDF report</button>
        <p className="mt-3 text-center text-xs text-slate-500">Synthetic example — export does not contain live review data.</p>
      </section>
    </div>
  )
}

export default async function DemoPage({ searchParams }: { searchParams: Promise<{ scene?: string }> }) {
  const params = await searchParams
  const active: Scene = params.scene === 'remediation' || params.scene === 'report' ? params.scene : 'intake'
  const scene = scenes[active]
  return (
    <main className="min-h-screen overflow-hidden bg-[#07111f] text-slate-100">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_12%_0%,rgba(34,211,238,0.16),transparent_32%),radial-gradient(circle_at_88%_100%,rgba(59,130,246,0.14),transparent_34%)]" />
      <div className="relative mx-auto max-w-[1180px] px-8 py-8">
        <header className="flex items-center justify-between"><Link href="/demo" className="flex items-center gap-2 text-sm font-semibold text-white"><span className="flex h-7 w-7 items-center justify-center rounded-lg bg-cyan-300 text-slate-950"><ShieldCheck className="h-4 w-4" /></span> Security Design Review</Link><Nav active={active} /></header>
        <div className="mb-6 mt-10"><p className="text-xs font-semibold uppercase tracking-[0.18em] text-cyan-200">{scene.label}</p><h1 className="mt-2 text-3xl font-semibold tracking-tight text-white">{scene.title}</h1><p className="mt-2 text-sm text-slate-400">{scene.subtitle}</p></div>
        {active === 'intake' ? <Intake /> : active === 'remediation' ? <Remediation /> : <Report />}
        <footer className="mt-6 flex items-center gap-2 text-xs text-slate-500"><AlertCircle className="h-3.5 w-3.5" /> All names, documents, findings, and metrics shown here are synthetic.</footer>
      </div>
    </main>
  )
}
