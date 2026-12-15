import { useEffect, useState } from 'react'

import { STREAM, type StreamDecision } from '@/content/site'
import { cn } from '@/lib/utils'

const TONE: Record<StreamDecision, string> = {
  allow: 'text-allow',
  deny: 'text-deny',
  defer: 'text-defer',
}
const DOT: Record<StreamDecision, string> = {
  allow: 'bg-allow',
  deny: 'bg-deny',
  defer: 'bg-defer',
}

const VISIBLE = 6

/** Hero card: an illustrative live feed of governed prefetch decisions. */
export function DecisionStream() {
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const id = setInterval(() => setTick((t) => t + 1), 1900)
    return () => clearInterval(id)
  }, [])

  const rows = Array.from({ length: VISIBLE }, (_, i) => {
    const n = tick - i
    return { n, record: STREAM[((n % STREAM.length) + STREAM.length) % STREAM.length] }
  })

  const totals = { allow: 0, deny: 0, defer: 0 }
  for (let n = 0; n <= tick + 40; n++) totals[STREAM[n % STREAM.length].decision]++
  const total = totals.allow + totals.deny + totals.defer

  return (
    <div className="relative rounded-2xl border bg-card shadow-[0_1px_0_0_var(--border),0_24px_60px_-30px_oklch(0.2_0.01_60/0.35)]">
      <div className="flex items-center justify-between border-b px-5 py-3.5">
        <div className="flex items-center gap-2">
          <span className="relative flex size-2">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-allow opacity-60 motion-reduce:animate-none" />
            <span className="relative inline-flex size-2 rounded-full bg-allow" />
          </span>
          <span className="font-mono text-xs font-medium">speculative.decisions</span>
        </div>
        <span className="font-mono text-[11px] text-muted-foreground">illustrative feed</span>
      </div>

      <ol className="divide-y overflow-hidden font-mono text-[12.5px]" aria-label="Recent decisions">
        {rows.map(({ n, record }, i) => (
          <li
            key={n}
            className={cn(
              'grid grid-cols-[4.2rem_1fr_auto] items-center gap-3 px-5 py-2.5',
              i === 0 && 'log-in bg-accent/60',
            )}
          >
            <span className={cn('flex items-center gap-1.5 font-semibold uppercase', TONE[record.decision])}>
              <span aria-hidden className={cn('size-1.5 rounded-full', DOT[record.decision])} />
              {record.decision}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-foreground">{record.candidate}</span>
              <span className="block truncate text-[11px] text-muted-foreground">{record.reason}</span>
            </span>
            <span className="text-[11px] text-muted-foreground tabular-nums">{record.latency}</span>
          </li>
        ))}
      </ol>

      <div className="border-t px-5 py-4">
        <div className="mb-2.5 flex h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden>
          <div className="bg-allow transition-[width] duration-700" style={{ width: `${(totals.allow / total) * 100}%` }} />
          <div className="bg-defer transition-[width] duration-700" style={{ width: `${(totals.defer / total) * 100}%` }} />
          <div className="bg-deny transition-[width] duration-700" style={{ width: `${(totals.deny / total) * 100}%` }} />
        </div>
        <dl className="grid grid-cols-3 gap-2 font-mono text-[11px]">
          {(['allow', 'defer', 'deny'] as const).map((d) => (
            <div key={d}>
              <dt className="text-muted-foreground">{d}</dt>
              <dd className={cn('text-sm font-semibold tabular-nums', TONE[d])}>{totals[d]}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  )
}
