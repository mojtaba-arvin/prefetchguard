import { createFileRoute } from '@tanstack/react-router'
import { ArrowDown, ArrowUpRight, Check, Minus, ShieldCheck } from 'lucide-react'

import { FlowDiagram } from '@/components/flow-diagram'
import { CodeBlock } from '@/components/site/code-block'
import { CopyCommand } from '@/components/site/copy-command'
import { DecisionStream } from '@/components/site/decision-stream'
import { GitHubIcon, LogoMark } from '@/components/site/logo'
import { ThemeToggle } from '@/components/theme-toggle'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  AUDIENCE,
  CONTRACT_VERSION,
  DECISIONS,
  EVALUATE_PY,
  INSTALL_CMD,
  INTEGRATIONS,
  IS,
  IS_NOT,
  LINKS,
  POLICY_YAML,
  PROBLEMS,
  STEPS,
  VERSION,
} from '@/content/site'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/')({
  component: Home,
})

const NAV = [
  { href: '#problem', label: 'Problem' },
  { href: '#how', label: 'How it works' },
  { href: '#decisions', label: 'Decisions' },
  { href: '#integrations', label: 'Integrations' },
  { href: '#quickstart', label: 'Quickstart' },
]

const DECISION_TONE = {
  allow: { text: 'text-allow', bg: 'bg-allow', border: 'border-allow' },
  deny: { text: 'text-deny', bg: 'bg-deny', border: 'border-deny' },
  defer: { text: 'text-defer', bg: 'bg-defer', border: 'border-defer' },
} as const

function Home() {
  return (
    <div className="min-h-screen overflow-x-clip">
      <SiteHeader />
      <main>
        <Hero />
        <Problem />
        <HowItWorks />
        <Decisions />
        <Boundaries />
        <Integrations />
        <Quickstart />
        <Audience />
        <ClosingCta />
      </main>
      <SiteFooter />
    </div>
  )
}

function SectionLabel({ index, children }: { index: string; children: React.ReactNode }) {
  return (
    <p className="mb-5 flex items-center gap-3 font-mono text-xs tracking-wider text-muted-foreground uppercase">
      <span className="text-foreground">{index}</span>
      <span aria-hidden className="h-px w-8 bg-border" />
      {children}
    </p>
  )
}

function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-content items-center gap-6 px-4 sm:px-6">
        <a href="#top" className="flex items-center gap-2.5 rounded-md focus-visible:outline-2 focus-visible:outline-ring">
          <LogoMark />
          <span className="font-display text-lg font-bold tracking-tight">PrefetchGuard</span>
          <span className="hidden rounded-full border px-2 py-0.5 font-mono text-[11px] text-muted-foreground sm:inline">
            v{VERSION}
          </span>
        </a>
        <nav aria-label="Sections" className="ml-auto hidden items-center gap-1 lg:flex">
          {NAV.map((n) => (
            <a
              key={n.href}
              href={n.href}
              className="rounded-md px-3 py-2 text-sm text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              {n.label}
            </a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2 lg:ml-2">
          <Button asChild variant="outline" size="sm">
            <a href={LINKS.github} target="_blank" rel="noreferrer">
              <GitHubIcon />
              <span className="hidden sm:inline">GitHub</span>
            </a>
          </Button>
          <ThemeToggle />
        </div>
      </div>
    </header>
  )
}

function Hero() {
  return (
    <section id="top" className="relative border-b">
      <div aria-hidden className="bg-grid absolute inset-0 [mask-image:linear-gradient(to_bottom,black_40%,transparent)]" />
      <div className="relative mx-auto grid max-w-content gap-14 px-4 pt-16 pb-20 sm:px-6 lg:grid-cols-[1.2fr_0.8fr] lg:gap-12 lg:pt-24 lg:pb-28">
        <div>
          <p className="rise mb-6 inline-flex items-center gap-2 rounded-full border bg-card px-3 py-1 font-mono text-xs text-muted-foreground">
            <ShieldCheck className="size-3.5 text-allow" />
            Governance for speculative AI operations
          </p>
          <h1
            className="rise font-display text-[2.9rem] leading-[0.95] font-extrabold tracking-[-0.035em] sm:text-6xl lg:text-[5.4rem]"
            style={{ animationDelay: '60ms' }}
          >
            Your agent guessed.
            <span className="block text-muted-foreground">Should it act on the guess?</span>
          </h1>
          <p
            className="rise mt-8 max-w-xl text-lg leading-relaxed text-muted-foreground"
            style={{ animationDelay: '140ms' }}
          >
            PrefetchGuard sits between <em className="text-foreground not-italic">prediction</em> and{' '}
            <em className="text-foreground not-italic">execution</em>. It doesn’t predict anything. It decides
            whether a speculative prefetch may run, then records whether the prefetch was actually useful,
            with privacy and full traceability.
          </p>

          <div className="rise mt-8 flex flex-wrap gap-2" style={{ animationDelay: '200ms' }}>
            {(['allow', 'deny', 'defer'] as const).map((d) => (
              <span
                key={d}
                className={cn(
                  'inline-flex items-center gap-2 rounded-md border bg-card px-3 py-1.5 font-mono text-sm font-semibold uppercase',
                  DECISION_TONE[d].text,
                )}
              >
                <span aria-hidden className={cn('size-2 rounded-full', DECISION_TONE[d].bg)} />
                {d}
              </span>
            ))}
          </div>

          <div className="rise mt-10 flex max-w-xl flex-col gap-3" style={{ animationDelay: '260ms' }}>
            <CopyCommand command={INSTALL_CMD} />
            <div className="flex flex-wrap gap-3">
              <Button asChild size="lg">
                <a href="#how">
                  See how it works
                  <ArrowDown />
                </a>
              </Button>
              <Button asChild size="lg" variant="outline">
                <a href={LINKS.github} target="_blank" rel="noreferrer">
                  <GitHubIcon />
                  View on GitHub
                </a>
              </Button>
            </div>
          </div>
        </div>

        <div className="rise lg:pt-10" style={{ animationDelay: '320ms' }}>
          <DecisionStream />
          <p className="mt-4 px-1 font-mono text-xs leading-relaxed text-muted-foreground">
            Not a RAG library. Not a predictor. A framework-neutral governance layer for speculative operations.
          </p>
        </div>
      </div>
    </section>
  )
}

function Problem() {
  return (
    <section id="problem" className="border-b">
      <div className="mx-auto grid max-w-content gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[0.9fr_1.1fr] lg:py-28">
        <div className="lg:sticky lg:top-28 lg:self-start">
          <SectionLabel index="01">The problem</SectionLabel>
          <h2 className="font-display text-4xl leading-[1.02] font-bold tracking-tight sm:text-5xl">
            Prefetching cuts latency. Until the guess is wrong.
          </h2>
          <p className="mt-6 max-w-md text-lg leading-relaxed text-muted-foreground">
            Agents that prefetch guess what the user needs next and fetch it early. When the prediction misses,
            you pay for it, often with almost no visibility into why it happened.
          </p>
          <p className="mt-8 max-w-md border-l-2 border-deny pl-4 font-display text-xl leading-snug font-semibold">
            This isn’t just a performance problem. It’s a control, security, and observability problem.
          </p>
        </div>

        <ol className="divide-y border-y">
          {PROBLEMS.map((p) => (
            <li key={p.n} className="group grid grid-cols-[auto_1fr] gap-6 py-9 sm:gap-10">
              <span className="font-display text-5xl leading-none font-extrabold text-muted-foreground/40 tabular-nums transition-colors group-hover:text-deny sm:text-6xl">
                {p.n}
              </span>
              <div>
                <h3 className="font-display text-2xl font-bold tracking-tight">{p.title}</h3>
                <p className="mt-3 leading-relaxed text-muted-foreground">{p.body}</p>
                <p className="mt-4 font-mono text-xs text-muted-foreground uppercase">{p.stat}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function HowItWorks() {
  return (
    <section id="how" className="relative border-b bg-muted/40">
      <div className="mx-auto max-w-content px-4 py-20 sm:px-6 lg:py-28">
        <div className="grid gap-6 lg:grid-cols-[1fr_auto] lg:items-end">
          <div>
            <SectionLabel index="02">How it works</SectionLabel>
            <h2 className="max-w-3xl font-display text-4xl leading-[1.02] font-bold tracking-tight sm:text-5xl">
              One checkpoint between the guess and the side effect.
            </h2>
          </div>
          <p className="max-w-sm text-muted-foreground lg:text-right">
            Pick a scenario or watch the full loop. Export it as a GIF sized for social posts, in the theme you’re
            viewing.
          </p>
        </div>

        <div className="mt-10 overflow-hidden rounded-2xl border bg-card shadow-[0_30px_80px_-50px_oklch(0.2_0.01_60/0.45)]">
          <FlowDiagram />
        </div>

        <ol className="mt-14 grid gap-px overflow-hidden rounded-2xl border bg-border sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.title} className="bg-background p-6">
              <p className="font-mono text-xs text-muted-foreground">step {String(i + 1).padStart(2, '0')}</p>
              <h3 className="mt-3 font-display text-2xl font-bold tracking-tight">{s.title}</h3>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{s.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function Decisions() {
  return (
    <section id="decisions" className="border-b">
      <div className="mx-auto max-w-content px-4 py-20 sm:px-6 lg:py-28">
        <SectionLabel index="03">Three outcomes</SectionLabel>
        <h2 className="max-w-3xl font-display text-4xl leading-[1.02] font-bold tracking-tight sm:text-5xl">
          Every speculative candidate gets exactly one answer.
        </h2>

        <div className="mt-12 divide-y border-y">
          {DECISIONS.map((d) => (
            <div
              key={d.id}
              className="group grid gap-3 py-8 md:grid-cols-[14rem_1fr_1fr] md:items-baseline md:gap-10"
            >
              <p
                className={cn(
                  'flex items-center gap-3 font-display text-5xl font-extrabold tracking-tight lowercase',
                  DECISION_TONE[d.id].text,
                )}
              >
                <span aria-hidden className={cn('size-3 rounded-full', DECISION_TONE[d.id].bg)} />
                {d.id}
              </p>
              <p className="text-lg">{d.meaning}</p>
              <p className="font-mono text-sm text-muted-foreground">
                <span className="mr-2 text-xs uppercase">enforce →</span>
                <span className="text-foreground">{d.enforcement}</span>
              </p>
            </div>
          ))}
        </div>

        <div className="mt-10 grid gap-4 md:grid-cols-[auto_1fr] md:items-center">
          <span className="inline-flex w-fit items-center gap-2 rounded-md bg-primary px-3 py-1.5 font-mono text-xs font-semibold text-primary-foreground uppercase">
            fails closed
          </span>
          <p className="max-w-3xl text-muted-foreground">
            Missing or invalid facts, malformed policy, evaluator failures, and timeouts never let speculative work
            through. Mandatory retrieval and anything else the current user request needs is never gated.
          </p>
        </div>
      </div>
    </section>
  )
}

function Boundaries() {
  return (
    <section className="border-b bg-muted/40">
      <div className="mx-auto grid max-w-content gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[0.8fr_1.2fr] lg:py-24">
        <div>
          <SectionLabel index="04">Clear boundaries</SectionLabel>
          <h2 className="font-display text-4xl leading-[1.02] font-bold tracking-tight sm:text-5xl">
            It doesn’t predict. It governs.
          </h2>
          <p className="mt-6 max-w-md leading-relaxed text-muted-foreground">
            The candidate producer is yours: a recommendation or routing model, a query-intent predictor, or plain
            application logic. PrefetchGuard is the governance and enforcement layer around it.
          </p>
        </div>
        <div className="grid gap-px overflow-hidden rounded-2xl border bg-border sm:grid-cols-2">
          <div className="bg-card p-7">
            <h3 className="mb-5 font-mono text-xs font-semibold tracking-wider text-allow uppercase">What it is</h3>
            <ul className="space-y-4">
              {IS.map((item) => (
                <li key={item} className="flex gap-3">
                  <Check className="mt-0.5 size-4 shrink-0 text-allow" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="bg-card p-7">
            <h3 className="mb-5 font-mono text-xs font-semibold tracking-wider text-deny uppercase">What it isn’t</h3>
            <ul className="space-y-4">
              {IS_NOT.map((item) => (
                <li key={item} className="flex gap-3 text-muted-foreground">
                  <Minus className="mt-0.5 size-4 shrink-0 text-deny" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  )
}

function Integrations() {
  return (
    <section id="integrations" className="border-b">
      <div className="mx-auto max-w-content px-4 py-20 sm:px-6 lg:py-28">
        <div className="grid gap-6 lg:grid-cols-[1fr_auto] lg:items-end">
          <div>
            <SectionLabel index="05">Integrations</SectionLabel>
            <h2 className="max-w-3xl font-display text-4xl leading-[1.02] font-bold tracking-tight sm:text-5xl">
              Framework-neutral core. Adapters where you already work.
            </h2>
          </div>
          <a
            href={LINKS.compatibility}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-sm font-medium underline-offset-4 hover:underline"
          >
            Compatibility matrix <ArrowUpRight className="size-4" />
          </a>
        </div>

        <ul className="mt-12 divide-y border-y">
          {INTEGRATIONS.map((it) => (
            <li
              key={it.name}
              className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-1 py-5 transition-colors hover:bg-muted/40 md:grid-cols-[12rem_9rem_14rem_1fr] md:items-center md:px-2"
            >
              <span className="font-display text-xl font-bold">{it.name}</span>
              <span className="font-mono text-xs text-muted-foreground md:order-none">{it.lang}</span>
              <span className="text-sm text-muted-foreground">{it.kind}</span>
              <span className="col-span-2 text-sm md:col-span-1">{it.governs}</span>
            </li>
          ))}
        </ul>
        <p className="mt-6 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          An adapter is an enforcement seam, not a predictor. Each integration protects only the operations
          deliberately routed through it. Direct vector-store calls and other bypass paths are not intercepted
          automatically.
        </p>
      </div>
    </section>
  )
}

function Quickstart() {
  return (
    <section id="quickstart" className="border-b bg-muted/40">
      <div className="mx-auto grid max-w-content gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[0.85fr_1.15fr] lg:py-28">
        <div>
          <SectionLabel index="06">Quickstart</SectionLabel>
          <h2 className="font-display text-4xl leading-[1.02] font-bold tracking-tight sm:text-5xl">
            Evaluate your first policy in a minute.
          </h2>
          <p className="mt-6 max-w-md leading-relaxed text-muted-foreground">
            The core SDK and policy evaluator are on PyPI. No central service is required for local evaluation or
            adapter use. The optional collector, dashboard, and audit tooling come later, when you want them.
          </p>
          <CopyCommand command={INSTALL_CMD} className="mt-8" />
          <ul className="mt-8 space-y-3 text-sm">
            {[
              { href: LINKS.gettingStarted, label: 'Getting started guide' },
              { href: LINKS.endToEnd, label: 'Candidate producer → usefulness, end to end' },
              { href: LINKS.dataset, label: 'Synthetic ERP prefetch dataset on Hugging Face' },
              { href: LINKS.threatModel, label: 'Threat model' },
            ].map((l) => (
              <li key={l.href}>
                <a
                  href={l.href}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 font-medium underline-offset-4 hover:underline"
                >
                  {l.label}
                  <ArrowUpRight className="size-3.5 text-muted-foreground" />
                </a>
              </li>
            ))}
          </ul>
        </div>

        <Tabs defaultValue="policy" className="min-w-0 gap-0">
          <div className="overflow-hidden rounded-2xl border border-[#2e2b27] bg-[#1c1a17] shadow-[0_30px_80px_-50px_oklch(0.2_0.01_60/0.6)]">
            <div className="flex items-center justify-between border-b border-[#2e2b27] px-3 py-2">
              <TabsList className="bg-transparent">
                <TabsTrigger
                  value="policy"
                  className="font-mono text-xs text-[#a69d90] data-[state=active]:bg-[#2c2925] data-[state=active]:text-[#ece7dd] dark:data-[state=active]:bg-[#2c2925]"
                >
                  policy.yaml
                </TabsTrigger>
                <TabsTrigger
                  value="evaluate"
                  className="font-mono text-xs text-[#a69d90] data-[state=active]:bg-[#2c2925] data-[state=active]:text-[#ece7dd] dark:data-[state=active]:bg-[#2c2925]"
                >
                  evaluate.py
                </TabsTrigger>
              </TabsList>
              <span aria-hidden className="flex gap-1.5 pr-2">
                <span className="size-2.5 rounded-full bg-allow" />
                <span className="size-2.5 rounded-full bg-defer" />
                <span className="size-2.5 rounded-full bg-deny" />
              </span>
            </div>
            <TabsContent value="policy">
              <CodeBlock code={POLICY_YAML} lang="yaml" />
            </TabsContent>
            <TabsContent value="evaluate">
              <CodeBlock code={EVALUATE_PY} lang="python" />
            </TabsContent>
          </div>
        </Tabs>
      </div>
    </section>
  )
}

function Audience() {
  return (
    <section className="border-b">
      <div className="mx-auto max-w-content px-4 py-20 sm:px-6 lg:py-24">
        <SectionLabel index="07">Who it’s for</SectionLabel>
        <ul className="grid gap-10 sm:grid-cols-2 lg:grid-cols-4">
          {AUDIENCE.map((a) => (
            <li key={a.role} className="border-t-2 border-foreground pt-5">
              <h3 className="font-display text-xl font-bold tracking-tight">{a.role}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{a.need}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

function ClosingCta() {
  return (
    <section className="relative">
      <div aria-hidden className="bg-grid absolute inset-0 [mask-image:linear-gradient(to_top,black_30%,transparent)]" />
      <div className="relative mx-auto max-w-content px-4 py-24 sm:px-6 lg:py-32">
        <h2 className="max-w-4xl font-display text-5xl leading-[0.95] font-extrabold tracking-[-0.03em] sm:text-7xl">
          Put a checkpoint in front of every guess.
        </h2>
        <p className="mt-6 max-w-xl text-lg text-muted-foreground">
          If you work on AI infrastructure or platform architecture, PrefetchGuard is worth a look. It’s open source
          and MIT licensed.
        </p>
        <div className="mt-10 flex flex-wrap gap-3">
          <Button asChild size="lg">
            <a href={LINKS.github} target="_blank" rel="noreferrer">
              <GitHubIcon />
              Star on GitHub
            </a>
          </Button>
          <Button asChild size="lg" variant="outline">
            <a href={LINKS.pypi} target="_blank" rel="noreferrer">
              PyPI package
              <ArrowUpRight />
            </a>
          </Button>
        </div>
      </div>
    </section>
  )
}

function SiteFooter() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex max-w-content flex-col gap-6 px-4 py-10 text-sm text-muted-foreground sm:px-6 md:flex-row md:items-center md:justify-between">
        <div className="flex items-center gap-2.5">
          <LogoMark className="size-6" />
          <span className="font-display font-bold text-foreground">PrefetchGuard</span>
          <span className="font-mono text-xs">
            package {VERSION} · contract {CONTRACT_VERSION}
          </span>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-6 gap-y-2">
          <a href={LINKS.github} target="_blank" rel="noreferrer" className="hover:text-foreground">
            GitHub
          </a>
          <a href={LINKS.pypi} target="_blank" rel="noreferrer" className="hover:text-foreground">
            PyPI
          </a>
          <a href={LINKS.release} target="_blank" rel="noreferrer" className="hover:text-foreground">
            Release notes
          </a>
          <a href={LINKS.dataset} target="_blank" rel="noreferrer" className="hover:text-foreground">
            Dataset
          </a>
          <a href={LINKS.license} target="_blank" rel="noreferrer" className="hover:text-foreground">
            MIT License
          </a>
        </nav>
      </div>
    </footer>
  )
}
