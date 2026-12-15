import { useCallback, useEffect, useRef, useState } from 'react'
import { Download, Loader2, Pause, Play, RotateCcw } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  EXPORT_FORMATS,
  FRAME_SIZES,
  PALETTES,
  SCENARIO_MS,
  drawFrame,
  ensureDiagramFonts,
  type ExportFormat,
} from '@/lib/diagram/render'
import { SCENARIOS, type Decision } from '@/lib/diagram/scenarios'
import { useTheme } from '@/lib/theme'
import { cn } from '@/lib/utils'

type Mode = 'all' | Decision

const MODES: Array<{ id: Mode; label: string }> = [
  { id: 'all', label: 'Full loop' },
  { id: 'allow', label: 'Allow' },
  { id: 'deny', label: 'Deny' },
  { id: 'defer', label: 'Defer' },
]

const STORIES: Record<Decision, string> = {
  allow:
    'A high-confidence guess for a public catalog document passes every rule. PrefetchGuard allows it, the retriever runs once, and the log later records a hit.',
  deny: 'The predictor proposes a tool call that writes to an outbound system. PrefetchGuard denies it before the side effect, so nothing runs, no tokens are spent, and the user’s own request still completes.',
  defer:
    'The guess is reasonable, but data-saver mode is on. PrefetchGuard defers it, so nothing runs now and the reason is recorded for later.',
}

const DOT: Record<Decision, string> = {
  allow: 'bg-allow',
  deny: 'bg-deny',
  defer: 'bg-defer',
}

function sequenceFor(mode: Mode) {
  if (mode === 'all') return SCENARIOS.map((_, i) => i)
  return [SCENARIOS.findIndex((s) => s.decision === mode)]
}

export function FlowDiagram() {
  const { theme } = useTheme()
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const timeRef = useRef(0)
  const sequenceRef = useRef(sequenceFor('all'))
  const themeRef = useRef(theme)
  const [mode, setMode] = useState<Mode>('all')
  const [playing, setPlaying] = useState(true)
  const [visible, setVisible] = useState(false)
  const [current, setCurrent] = useState<Decision>('allow')
  const [exporting, setExporting] = useState<ExportFormat | null>(null)
  const [progress, setProgress] = useState(0)

  const draw = useCallback(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const rect = canvas.getBoundingClientRect()
    if (rect.width === 0) return
    const dpr = Math.min(window.devicePixelRatio || 1, 2.5)
    const w = Math.round(rect.width * dpr)
    const h = Math.round(rect.height * dpr)
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w
      canvas.height = h
    }
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const k0 = (dpr * rect.width) / FRAME_SIZES.wide.width
    ctx.setTransform(k0, 0, 0, k0, 0, 0)
    drawFrame(ctx, 'wide', PALETTES[themeRef.current], {
      sequence: sequenceRef.current,
      timeMs: timeRef.current,
    })
    const seq = sequenceRef.current
    const k = Math.floor(timeRef.current / SCENARIO_MS)
    const decision = SCENARIOS[seq[k % seq.length]].decision
    setCurrent((prev) => (prev === decision ? prev : decision))
  }, [])

  // Initial paint, reduced motion, fonts, resize.
  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduce) {
      setPlaying(false)
      timeRef.current = SCENARIO_MS * 0.92
    }
    draw()
    void ensureDiagramFonts().then(draw)
    const canvas = canvasRef.current
    if (!canvas) return
    const ro = new ResizeObserver(() => draw())
    ro.observe(canvas)
    const io = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), {
      threshold: 0.05,
    })
    io.observe(canvas)
    return () => {
      ro.disconnect()
      io.disconnect()
    }
  }, [draw])

  useEffect(() => {
    themeRef.current = theme
    draw()
  }, [theme, draw])

  // Animation loop, paused when off-screen or paused by the visitor.
  useEffect(() => {
    if (!playing || !visible) return
    let raf = 0
    let last = performance.now()
    const tick = (now: number) => {
      timeRef.current += Math.min(now - last, 100)
      last = now
      draw()
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [playing, visible, draw])

  const selectMode = (next: Mode) => {
    setMode(next)
    sequenceRef.current = sequenceFor(next)
    timeRef.current = 0
    setPlaying(true)
    draw()
  }

  const replay = () => {
    timeRef.current = 0
    setPlaying(true)
    draw()
  }

  const runExport = async (format: ExportFormat) => {
    setExporting(format)
    setProgress(0)
    try {
      const { exportDiagramGif, downloadBlob } = await import('@/lib/diagram/export-gif')
      const result = await exportDiagramGif(format, theme, setProgress)
      downloadBlob(result.blob, result.filename)
      const mb = (result.blob.size / 1024 / 1024).toFixed(1)
      toast.success('GIF ready', {
        description: `${result.width}×${result.height}, ${mb} MB, ${theme} theme. Check your downloads.`,
      })
    } catch (error) {
      console.error(error)
      toast.error('Could not create the GIF', {
        description:
          error instanceof Error ? error.message : 'Try again, or use a recent desktop browser.',
      })
    } finally {
      setExporting(null)
    }
  }

  return (
    <div className="relative">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3 sm:px-5">
        <div
          role="radiogroup"
          aria-label="Scenario"
          className="inline-flex rounded-full border bg-background p-1"
        >
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              role="radio"
              aria-checked={mode === m.id}
              onClick={() => selectMode(m.id)}
              className={cn(
                'flex items-center gap-1.5 rounded-full px-3 py-1.5 font-mono text-xs font-medium transition-colors motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-ring',
                mode === m.id
                  ? 'bg-primary text-primary-foreground'
                  : 'text-muted-foreground hover:text-foreground',
              )}
            >
              {m.id !== 'all' && (
                <span aria-hidden className={cn('size-2 rounded-full', DOT[m.id])} />
              )}
              {m.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="icon"
            onClick={() => setPlaying((p) => !p)}
            aria-label={playing ? 'Pause animation' : 'Play animation'}
          >
            {playing ? <Pause /> : <Play />}
          </Button>
          <Button variant="outline" size="icon" onClick={replay} aria-label="Replay from start">
            <RotateCcw />
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button disabled={exporting !== null} className="min-w-36">
                {exporting ? (
                  <>
                    <Loader2 className="animate-spin" />
                    Encoding {Math.round(progress * 100)}%
                  </>
                ) : (
                  <>
                    <Download />
                    Export GIF
                  </>
                )}
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-64">
              <DropdownMenuLabel className="font-mono text-xs font-normal text-muted-foreground">
                Full loop · {theme} theme · 15 fps
              </DropdownMenuLabel>
              <DropdownMenuSeparator />
              {(Object.keys(EXPORT_FORMATS) as ExportFormat[]).map((f) => (
                <DropdownMenuItem
                  key={f}
                  onSelect={() => void runExport(f)}
                  className="flex-col items-start gap-0.5"
                >
                  <span className="font-medium">{EXPORT_FORMATS[f].label}</span>
                  <span className="text-xs text-muted-foreground">{EXPORT_FORMATS[f].hint}</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {exporting && (
        <div className="h-0.5 w-full bg-muted" aria-hidden>
          <div
            className="h-full bg-allow transition-[width] duration-150"
            style={{ width: `${progress * 100}%` }}
          />
        </div>
      )}

      <p className="px-4 pt-3 font-mono text-[11px] text-muted-foreground md:hidden">
        Swipe sideways to see the full diagram →
      </p>
      <div className="overflow-x-auto">
        <canvas
          ref={canvasRef}
          role="img"
          aria-label="Diagram: a predictor proposes a speculative candidate; PrefetchGuard evaluates it against policy and routes it to allow (execute once), defer (hold), or deny (blocked), while mandatory user-request work bypasses the gate. Every decision is written to an evidence log with its outcome."
          className="block aspect-[12/5] w-full min-w-[760px]"
        />
      </div>

      <div className="flex items-start gap-3 border-t px-4 py-4 sm:px-5" aria-live="polite">
        <span
          aria-hidden
          className={cn('mt-1.5 size-2.5 shrink-0 rounded-full', DOT[current])}
        />
        <p className="text-sm leading-relaxed text-muted-foreground">
          <span className="font-mono text-xs font-semibold tracking-wide text-foreground uppercase">
            {current}
          </span>{' '}
          — {STORIES[current]}
        </p>
      </div>
    </div>
  )
}
