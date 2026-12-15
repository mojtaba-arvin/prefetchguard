import type { Theme } from '@/lib/theme'

import {
  DECISION_COPY,
  DECISION_ORDER,
  SCENARIOS,
  type Decision,
  type RuleMark,
  type Scenario,
} from './scenarios'

/**
 * One renderer for the "How it works" diagram. The page canvas and every GIF
 * frame call `drawFrame`, so the export always matches what visitors see.
 *
 * The scene is designed for social feeds first: few words, large type (24px+
 * at 1200px wide, which is still readable when a feed shrinks the image to
 * phone width), solid high-contrast colors, and no fine lines or textures that
 * GIF compression would smear.
 *
 * Each frame kind has its own fixed coordinate space (`FRAME_SIZES`); callers
 * scale the context so that space maps onto their canvas.
 */

export const SCENARIO_MS = 5600
export const CYCLE_MS = SCENARIO_MS * SCENARIOS.length

/** Fraction of a scenario where everything is resolved and on screen. */
export const RESOLVED_AT = 0.72

export type FrameKind = 'wide' | 'tall' | 'landscape' | 'square'

export const FRAME_SIZES: Record<FrameKind, { width: number; height: number }> = {
  wide: { width: 1200, height: 500 },
  tall: { width: 720, height: 860 },
  landscape: { width: 1200, height: 675 },
  square: { width: 1080, height: 1080 },
}

export const EXPORT_FORMATS = {
  landscape: {
    ...FRAME_SIZES.landscape,
    label: 'Landscape · 1200×675',
    short: '16:9',
    hint: 'X, LinkedIn, Slack',
  },
  square: {
    ...FRAME_SIZES.square,
    label: 'Square · 1080×1080',
    short: '1:1',
    hint: 'Instagram, LinkedIn, Mastodon',
  },
} as const

export type ExportFormat = keyof typeof EXPORT_FORMATS

export interface DiagramPalette {
  bg: string
  card: string
  ink: string
  muted: string
  border: string
  line: string
  allow: string
  deny: string
  defer: string
  onDecision: string
}

// Slightly stronger than the CSS tokens on purpose: GIFs are recompressed and
// shown small, so text and decision colors need extra contrast (all ≥ 4.5:1).
export const PALETTES: Record<Theme, DiagramPalette> = {
  light: {
    bg: '#f6f2ea',
    card: '#fffdf8',
    ink: '#1d1915',
    muted: '#574e44',
    border: '#cfc5b6',
    line: '#9d9284',
    allow: '#1b7a4f',
    deny: '#bf3a20',
    defer: '#9c6100',
    onDecision: '#ffffff',
  },
  dark: {
    bg: '#161412',
    card: '#24211d',
    ink: '#f7f3ec',
    muted: '#c4baac',
    border: '#48423a',
    line: '#7a7266',
    allow: '#5fd69b',
    deny: '#ff7b5e',
    defer: '#ffc04a',
    onDecision: '#161412',
  },
}

const FONT_HEADING = "'Bricolage Grotesque', 'Onest', sans-serif"
const FONT_BODY = "'Onest', system-ui, sans-serif"
const FONT_MONO = "'JetBrains Mono', ui-monospace, monospace"

type Ctx = CanvasRenderingContext2D

interface Rect {
  x: number
  y: number
  w: number
  h: number
}

// ---------------------------------------------------------------- helpers

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))
const range = (t: number, a: number, b: number) => clamp01((t - a) / (b - a))
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)
const mod = (n: number, m: number) => ((n % m) + m) % m

function withAlpha(hex: string, alpha: number) {
  if (!hex.startsWith('#')) return hex
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`
}

function font(ctx: Ctx, family: string, weight: number, size: number) {
  ctx.font = `${weight} ${size}px ${family}`
}

/** Sets the font, shrinking it until `value` fits in `maxWidth`. Returns the size used. */
function fitFont(
  ctx: Ctx,
  family: string,
  weight: number,
  size: number,
  value: string,
  maxWidth: number,
) {
  let s = size
  font(ctx, family, weight, s)
  while (s > size * 0.6 && ctx.measureText(value).width > maxWidth) {
    s -= 1
    font(ctx, family, weight, s)
  }
  return s
}

/** Greedy word wrap into at most `maxLines` lines with the current font. */
function wrap(ctx: Ctx, value: string, maxWidth: number, maxLines: number) {
  const words = value.split(' ')
  const lines: string[] = []
  let line = ''
  for (const word of words) {
    const next = line ? `${line} ${word}` : word
    if (ctx.measureText(next).width <= maxWidth || !line) {
      line = next
    } else {
      lines.push(line)
      line = word
    }
  }
  if (line) lines.push(line)
  if (lines.length > maxLines) {
    const head = lines.slice(0, maxLines - 1)
    head.push(lines.slice(maxLines - 1).join(' '))
    return head
  }
  return lines
}

function rr(ctx: Ctx, x: number, y: number, w: number, h: number, r: number) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function text(
  ctx: Ctx,
  value: string,
  x: number,
  y: number,
  color: string,
  align: CanvasTextAlign = 'left',
) {
  ctx.fillStyle = color
  ctx.textAlign = align
  ctx.textBaseline = 'alphabetic'
  ctx.fillText(value, x, y)
}

function markColor(p: DiagramPalette, mark: RuleMark) {
  return mark === 'pass' ? p.allow : mark === 'fail' ? p.deny : p.defer
}

const DECISION_MARK: Record<Decision, RuleMark> = { allow: 'pass', deny: 'fail', defer: 'wait' }

/** A round badge with a check, cross, or pause glyph. */
function drawMark(
  ctx: Ctx,
  mark: RuleMark,
  cx: number,
  cy: number,
  r: number,
  fg: string,
  bg: string,
) {
  ctx.fillStyle = bg
  ctx.beginPath()
  ctx.arc(cx, cy, r, 0, Math.PI * 2)
  ctx.fill()
  const k = r / 16
  ctx.strokeStyle = fg
  ctx.fillStyle = fg
  ctx.lineWidth = 3.6 * k
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.beginPath()
  if (mark === 'pass') {
    ctx.moveTo(cx - 7 * k, cy + 0.5 * k)
    ctx.lineTo(cx - 2 * k, cy + 5.5 * k)
    ctx.lineTo(cx + 7.5 * k, cy - 5.5 * k)
    ctx.stroke()
  } else if (mark === 'fail') {
    ctx.moveTo(cx - 6 * k, cy - 6 * k)
    ctx.lineTo(cx + 6 * k, cy + 6 * k)
    ctx.moveTo(cx + 6 * k, cy - 6 * k)
    ctx.lineTo(cx - 6 * k, cy + 6 * k)
    ctx.stroke()
  } else {
    rr(ctx, cx - 6 * k, cy - 6.5 * k, 4 * k, 13 * k, 1.5 * k)
    ctx.fill()
    rr(ctx, cx + 2 * k, cy - 6.5 * k, 4 * k, 13 * k, 1.5 * k)
    ctx.fill()
  }
}

function arrowHead(ctx: Ctx, x: number, y: number, angle: number, size: number, color: string) {
  ctx.save()
  ctx.translate(x, y)
  ctx.rotate(angle)
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.moveTo(0, 0)
  ctx.lineTo(-size, -size * 0.55)
  ctx.lineTo(-size, size * 0.55)
  ctx.closePath()
  ctx.fill()
  ctx.restore()
}

type Pt = [number, number]

function bezierPoint(t: number, p0: Pt, p1: Pt, p2: Pt, p3: Pt): Pt {
  const u = 1 - t
  return [
    u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1],
  ]
}

function packet(ctx: Ctx, x: number, y: number, r: number, color: string, alpha = 1) {
  ctx.globalAlpha = alpha
  ctx.fillStyle = withAlpha(color, 0.25)
  ctx.beginPath()
  ctx.arc(x, y, r * 1.9, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.arc(x, y, r, 0, Math.PI * 2)
  ctx.fill()
  ctx.globalAlpha = 1
}

/** The three-signal logo mark: allow, defer, deny lights in a rounded tile. */
export function drawLogo(ctx: Ctx, x: number, y: number, size: number, p: DiagramPalette) {
  rr(ctx, x, y, size, size, size * 0.26)
  ctx.fillStyle = p.ink
  ctx.fill()
  const r = size * 0.1
  const colors = [p.allow, p.defer, p.deny]
  colors.forEach((c, i) => {
    ctx.fillStyle = c
    ctx.beginPath()
    ctx.arc(x + size * (0.27 + i * 0.23), y + size * 0.5, r, 0, Math.PI * 2)
    ctx.fill()
  })
}

// ---------------------------------------------------------------- layouts

interface SceneLayout {
  /** row: guess → gate → outcomes left to right. column: top to bottom. */
  dir: 'row' | 'column'
  /** Type and stroke scale. 1 = sizes designed for a 1200px-wide frame. */
  s: number
  checks: 'stack' | 'inline'
  guess: Rect
  guard: Rect
  outcomes: Record<Decision, Rect>
  log: Rect
  logStacked: boolean
  steps: Array<{ n: number; label: string; x: number; y: number }>
}

function rowLayout(labelY: number): SceneLayout {
  const top = labelY + 24
  const tileH = 92
  const tileGap = 17
  return {
    dir: 'row',
    s: 1,
    checks: 'stack',
    guess: { x: 44, y: top + 55, w: 300, h: 200 },
    guard: { x: 414, y: top, w: 336, h: 310 },
    outcomes: {
      allow: { x: 844, y: top, w: 312, h: tileH },
      defer: { x: 844, y: top + tileH + tileGap, w: 312, h: tileH },
      deny: { x: 844, y: top + 2 * (tileH + tileGap), w: 312, h: tileH },
    },
    log: { x: 44, y: top + 332, w: 1112, h: 64 },
    logStacked: false,
    steps: [
      { n: 1, label: 'AGENT GUESSES', x: 44, y: labelY },
      { n: 2, label: 'PREFETCHGUARD CHECKS', x: 414, y: labelY },
      { n: 3, label: 'ONE DECISION', x: 844, y: labelY },
    ],
  }
}

function columnTiles(x: number, y: number, w: number, h: number, gap: number) {
  const tw = (w - 2 * gap) / 3
  const tiles = {} as Record<Decision, Rect>
  DECISION_ORDER.forEach((d, i) => {
    tiles[d] = { x: x + i * (tw + gap), y, w: tw, h }
  })
  return tiles
}

const LAYOUTS: Record<FrameKind, SceneLayout> = {
  wide: rowLayout(52),
  landscape: rowLayout(152),
  tall: {
    dir: 'column',
    s: 1,
    checks: 'stack',
    guess: { x: 28, y: 56, w: 664, h: 120 },
    guard: { x: 28, y: 240, w: 664, h: 280 },
    outcomes: columnTiles(28, 576, 664, 130, 17),
    log: { x: 28, y: 734, w: 664, h: 100 },
    logStacked: true,
    steps: [
      { n: 1, label: 'AGENT GUESSES', x: 28, y: 40 },
      { n: 2, label: 'PREFETCHGUARD CHECKS', x: 28, y: 224 },
    ],
  },
  square: {
    dir: 'column',
    s: 1.2,
    checks: 'inline',
    guess: { x: 60, y: 272, w: 960, h: 120 },
    guard: { x: 60, y: 452, w: 960, h: 180 },
    outcomes: columnTiles(60, 692, 960, 140, 30),
    log: { x: 60, y: 860, w: 960, h: 84 },
    logStacked: false,
    steps: [
      { n: 1, label: 'AGENT GUESSES', x: 60, y: 252 },
      { n: 2, label: 'PREFETCHGUARD CHECKS', x: 60, y: 436 },
    ],
  },
}

export interface DiagramState {
  /** Indices into SCENARIOS played in order, looping. */
  sequence: number[]
  timeMs: number
}

function scenarioAt(sequence: number[], k: number): Scenario {
  return SCENARIOS[sequence[mod(k, sequence.length)]]
}

// ---------------------------------------------------------------- timeline
//
// Per scenario (fractions of SCENARIO_MS):
//   0.00–0.06  guess fades in
//   0.06–0.24  guess travels to the gate
//   0.27/0.34/0.41  checks appear one by one
//   0.48       decision; packet routes to the chosen outcome (until 0.58)
//   0.56–0.61  outcome lights up
//   0.62–0.67  evidence log line appears
//   0.67–0.94  hold so viewers can read it
//   0.94–1.00  everything fades back to the empty state (seamless loop)

const CHECK_AT = [0.27, 0.34, 0.41]
const DECIDE_AT = 0.48

interface Phase {
  t: number
  out: number
  guessA: number
  travel: number
  decided: boolean
  decA: number
  route: number
  dim: number
  lit: number
  rec: number
}

function phaseAt(t: number): Phase {
  const out = 1 - range(t, 0.94, 1)
  const decided = t >= DECIDE_AT
  return {
    t,
    out,
    guessA: range(t, 0, 0.06) * out,
    travel: range(t, 0.06, 0.24),
    decided,
    decA: decided ? out : 0,
    route: range(t, DECIDE_AT, 0.58),
    dim: range(t, 0.5, 0.56) * out,
    lit: ease(range(t, 0.56, 0.61)) * out,
    rec: range(t, 0.62, 0.67) * out,
  }
}

// ---------------------------------------------------------------- scene

function drawScene(ctx: Ctx, p: DiagramPalette, L: SceneLayout, state: DiagramState) {
  const k = Math.floor(state.timeMs / SCENARIO_MS)
  const sc = scenarioAt(state.sequence, k)
  const ph = phaseAt(mod(state.timeMs, SCENARIO_MS) / SCENARIO_MS)
  const s = L.s

  for (const step of L.steps) drawStep(ctx, p, step, s)
  drawConnectors(ctx, p, L, sc, ph)
  drawGuess(ctx, p, L, sc, ph)
  drawGuard(ctx, p, L, sc, ph)
  for (const d of DECISION_ORDER) drawOutcome(ctx, p, L, d, sc.decision === d, ph)
  drawLog(ctx, p, L, sc, ph)
}

function drawStep(
  ctx: Ctx,
  p: DiagramPalette,
  step: { n: number; label: string; x: number; y: number },
  s: number,
) {
  const r = 14 * s
  const cy = step.y - 7 * s
  ctx.fillStyle = p.ink
  ctx.beginPath()
  ctx.arc(step.x + r, cy, r, 0, Math.PI * 2)
  ctx.fill()
  font(ctx, FONT_MONO, 700, 16 * s)
  ctx.fillStyle = p.bg
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(String(step.n), step.x + r, cy + 1 * s)
  font(ctx, FONT_MONO, 700, 19 * s)
  text(ctx, step.label, step.x + 2 * r + 12 * s, step.y, p.muted)
}

function card(ctx: Ctx, p: DiagramPalette, r: Rect, radius: number) {
  rr(ctx, r.x, r.y, r.w, r.h, radius)
  ctx.fillStyle = p.card
  ctx.fill()
}

function drawGuess(ctx: Ctx, p: DiagramPalette, L: SceneLayout, sc: Scenario, ph: Phase) {
  const { guess: g, s } = L
  card(ctx, p, g, 18 * s)
  // Dashed outline: a guess is speculative until PrefetchGuard decides.
  ctx.strokeStyle = p.line
  ctx.lineWidth = 2.5 * s
  ctx.setLineDash([9 * s, 7 * s])
  ctx.stroke()
  ctx.setLineDash([])

  if (ph.guessA <= 0.01) return
  ctx.globalAlpha = ph.guessA
  const pad = 26 * s
  const chip = `${sc.confidence}% sure`
  font(ctx, FONT_MONO, 700, 19 * s)
  const chipW = ctx.measureText(chip).width + 26 * s
  const chipH = 36 * s
  const lineH = 40 * s

  if (L.dir === 'row') {
    font(ctx, FONT_HEADING, 700, 34 * s)
    const lines = wrap(ctx, sc.guess, g.w - 2 * pad, 2)
    const total = lines.length * lineH + 16 * s + chipH
    let y = g.y + (g.h - total) / 2 + 30 * s
    for (const line of lines) {
      text(ctx, line, g.x + pad, y, p.ink)
      y += lineH
    }
    drawChip(ctx, p, chip, g.x + pad, y - 30 * s + 16 * s, chipW, chipH, s)
  } else {
    const avail = g.w - 3 * pad - chipW
    fitFont(ctx, FONT_HEADING, 700, 34 * s, sc.guess, avail)
    const lines = wrap(ctx, sc.guess, avail, 2)
    let y = g.y + g.h / 2 - ((lines.length - 1) * lineH) / 2 + 12 * s
    for (const line of lines) {
      text(ctx, line, g.x + pad, y, p.ink)
      y += lineH
    }
    drawChip(ctx, p, chip, g.x + g.w - pad - chipW, g.y + (g.h - chipH) / 2, chipW, chipH, s)
  }
  ctx.globalAlpha = 1
}

function drawChip(
  ctx: Ctx,
  p: DiagramPalette,
  label: string,
  x: number,
  y: number,
  w: number,
  h: number,
  s: number,
) {
  rr(ctx, x, y, w, h, h / 2)
  ctx.fillStyle = p.ink
  ctx.fill()
  font(ctx, FONT_MONO, 700, 19 * s)
  ctx.fillStyle = p.card
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(label, x + w / 2, y + h / 2 + 1 * s)
}

function drawGuard(ctx: Ctx, p: DiagramPalette, L: SceneLayout, sc: Scenario, ph: Phase) {
  const { guard: g, s } = L
  const dColor = p[sc.decision]
  const radius = 20 * s

  // "Thinking" halo while the checks run.
  const pulse = ph.t > 0.24 && ph.t < DECIDE_AT ? Math.sin(range(ph.t, 0.24, DECIDE_AT) * Math.PI) : 0
  if (pulse > 0) {
    rr(ctx, g.x - 8 * s, g.y - 8 * s, g.w + 16 * s, g.h + 16 * s, radius + 8 * s)
    ctx.strokeStyle = withAlpha(p.ink, 0.18 * pulse)
    ctx.lineWidth = 8 * s
    ctx.stroke()
  }

  card(ctx, p, g, radius)
  ctx.strokeStyle = p.ink
  ctx.lineWidth = 3 * s
  ctx.stroke()
  if (ph.decA > 0) {
    ctx.globalAlpha = ph.decA
    ctx.strokeStyle = dColor
    ctx.lineWidth = 4 * s
    ctx.stroke()
    ctx.globalAlpha = 1
  }

  const pad = 26 * s
  const logo = 38 * s
  drawLogo(ctx, g.x + pad, g.y + pad, logo, p)
  font(ctx, FONT_HEADING, 800, 30 * s)
  text(ctx, 'PrefetchGuard', g.x + pad + logo + 14 * s, g.y + pad + logo / 2 + 10.5 * s, p.ink)
  const divY = g.y + pad + logo + 18 * s
  ctx.strokeStyle = p.border
  ctx.lineWidth = 2 * s
  ctx.beginPath()
  ctx.moveTo(g.x + pad, divY)
  ctx.lineTo(g.x + g.w - pad, divY)
  ctx.stroke()

  const r = 17 * s
  sc.checks.forEach((check, i) => {
    let cx: number
    let baseline: number
    let maxW: number
    if (L.checks === 'stack') {
      cx = g.x + pad + r
      baseline = divY + 52 * s + i * 58 * s
      maxW = g.w - 2 * pad - 2 * r - 14 * s
    } else {
      const colW = (g.w - 2 * pad) / 3
      cx = g.x + pad + i * colW + r
      baseline = g.y + g.h - pad - 4 * s
      maxW = colW - 2 * r - 26 * s
    }
    const cy = baseline - 9 * s
    const lx = cx + r + 14 * s
    const a = range(ph.t, CHECK_AT[i], CHECK_AT[i] + 0.03) * ph.out
    // Placeholder until the check runs.
    if (a < 1) {
      ctx.globalAlpha = 1 - a
      ctx.strokeStyle = p.border
      ctx.lineWidth = 2.5 * s
      ctx.beginPath()
      ctx.arc(cx, cy, r - 1.25 * s, 0, Math.PI * 2)
      ctx.stroke()
      rr(ctx, lx, cy - 6 * s, Math.min(150 * s, maxW), 12 * s, 6 * s)
      ctx.fillStyle = p.border
      ctx.fill()
    }
    if (a > 0) {
      ctx.globalAlpha = a
      const c = markColor(p, check.mark)
      drawMark(ctx, check.mark, cx, cy, r, p.onDecision, c)
      fitFont(ctx, FONT_BODY, 600, 25 * s, check.label, maxW)
      text(ctx, check.label, lx, baseline, check.mark === 'pass' ? p.ink : c)
    }
    ctx.globalAlpha = 1
  })
}

function outcomeAnchor(L: SceneLayout, d: Decision): { from: Pt; to: Pt; c1: Pt; c2: Pt; angle: number } {
  const g = L.guard
  const o = L.outcomes[d]
  if (L.dir === 'row') {
    const from: Pt = [g.x + g.w, g.y + g.h / 2]
    const to: Pt = [o.x - 2 * L.s, o.y + o.h / 2]
    const dx = (to[0] - from[0]) * 0.5
    return { from, to, c1: [from[0] + dx, from[1]], c2: [to[0] - dx, to[1]], angle: 0 }
  }
  const from: Pt = [g.x + g.w / 2, g.y + g.h]
  const to: Pt = [o.x + o.w / 2, o.y - 2 * L.s]
  const dy = (to[1] - from[1]) * 0.5
  return { from, to, c1: [from[0], from[1] + dy], c2: [to[0], to[1] - dy], angle: Math.PI / 2 }
}

function drawConnectors(ctx: Ctx, p: DiagramPalette, L: SceneLayout, sc: Scenario, ph: Phase) {
  const s = L.s
  const { guess: q, guard: g } = L

  // guess -> gate
  const from: Pt = L.dir === 'row' ? [q.x + q.w, q.y + q.h / 2] : [q.x + q.w / 2, q.y + q.h]
  const to: Pt = L.dir === 'row' ? [g.x - 2 * s, g.y + g.h / 2] : [g.x + g.w / 2, g.y - 2 * s]
  const angle = L.dir === 'row' ? 0 : Math.PI / 2
  const head = 14 * s
  ctx.strokeStyle = p.line
  ctx.lineWidth = 3 * s
  ctx.beginPath()
  ctx.moveTo(...from)
  ctx.lineTo(to[0] - Math.cos(angle) * head * 0.8, to[1] - Math.sin(angle) * head * 0.8)
  ctx.stroke()
  arrowHead(ctx, to[0], to[1], angle, head, p.line)
  if (ph.travel > 0 && ph.travel < 1) {
    const e = ease(ph.travel)
    const alpha = Math.min(range(ph.travel, 0, 0.15), 1 - range(ph.travel, 0.85, 1))
    packet(ctx, from[0] + (to[0] - from[0]) * e, from[1] + (to[1] - from[1]) * e, 9 * s, p.ink, alpha)
  }

  // gate -> outcomes
  for (const d of DECISION_ORDER) {
    const a = outcomeAnchor(L, d)
    const active = d === sc.decision
    const strength = active ? ph.decA : 0
    ctx.globalAlpha = 1 - 0.55 * (active ? 0 : ph.dim)
    ctx.strokeStyle = p.line
    ctx.lineWidth = 3 * s
    ctx.beginPath()
    ctx.moveTo(...a.from)
    ctx.bezierCurveTo(...a.c1, ...a.c2, a.to[0] - Math.cos(a.angle) * head * 0.8, a.to[1] - Math.sin(a.angle) * head * 0.8)
    ctx.stroke()
    arrowHead(ctx, a.to[0], a.to[1], a.angle, head, p.line)
    if (strength > 0) {
      ctx.globalAlpha = strength
      ctx.strokeStyle = p[d]
      ctx.lineWidth = 5 * s
      ctx.stroke()
      arrowHead(ctx, a.to[0], a.to[1], a.angle, head * 1.15, p[d])
    }
    ctx.globalAlpha = 1
    if (active && ph.route > 0 && ph.route < 1) {
      const [x, y] = bezierPoint(ease(ph.route), a.from, a.c1, a.c2, a.to)
      packet(ctx, x, y, 10 * s, p[d])
    }
  }
}

function drawOutcome(
  ctx: Ctx,
  p: DiagramPalette,
  L: SceneLayout,
  d: Decision,
  active: boolean,
  ph: Phase,
) {
  const { s } = L
  const o = L.outcomes[d]
  const c = p[d]
  const copy = DECISION_COPY[d]
  const lit = active ? ph.lit : 0
  const radius = 16 * s

  ctx.save()
  ctx.globalAlpha = active ? 1 : 1 - 0.6 * ph.dim
  if (lit > 0) {
    const scale = 1 + 0.04 * Math.sin(lit * Math.PI) + 0.02 * lit
    ctx.translate(o.x + o.w / 2, o.y + o.h / 2)
    ctx.scale(scale, scale)
    ctx.translate(-(o.x + o.w / 2), -(o.y + o.h / 2))
  }
  card(ctx, p, o, radius)
  ctx.strokeStyle = c
  ctx.lineWidth = 3 * s
  ctx.stroke()
  if (lit > 0) {
    ctx.globalAlpha = lit
    rr(ctx, o.x, o.y, o.w, o.h, radius)
    ctx.fillStyle = c
    ctx.fill()
  }

  // Draw content twice (resting colors, then lit colors) so the swap can fade.
  const layers: Array<[number, string, string, string, string]> = [
    [1 - lit, c, p.ink, p.onDecision, c],
    [lit, p.onDecision, p.onDecision, c, p.onDecision],
  ]
  const baseAlpha = active ? 1 : 1 - 0.6 * ph.dim
  for (const [a, labelColor, verdictColor, markFg, markBg] of layers) {
    if (a <= 0.01) continue
    ctx.globalAlpha = a * baseAlpha
    const r = 18 * s
    if (L.dir === 'row') {
      const pad = 24 * s
      font(ctx, FONT_HEADING, 800, 30 * s)
      text(ctx, copy.label, o.x + pad, o.y + o.h / 2 - 4 * s, labelColor)
      fitFont(ctx, FONT_BODY, 600, 23 * s, copy.verdict, o.w - 2 * pad - 2 * r - 12 * s)
      text(ctx, copy.verdict, o.x + pad, o.y + o.h / 2 + 28 * s, verdictColor)
      drawMark(ctx, DECISION_MARK[d], o.x + o.w - pad - r, o.y + o.h / 2, r, markFg, markBg)
    } else {
      const cx = o.x + o.w / 2
      drawMark(ctx, DECISION_MARK[d], cx, o.y + 34 * s, r, markFg, markBg)
      font(ctx, FONT_HEADING, 800, 30 * s)
      text(ctx, copy.label, cx, o.y + o.h - 42 * s, labelColor, 'center')
      fitFont(ctx, FONT_BODY, 600, 23 * s, copy.verdict, o.w - 24 * s)
      text(ctx, copy.verdict, cx, o.y + o.h - 14 * s, verdictColor, 'center')
    }
  }
  ctx.restore()
  ctx.globalAlpha = 1
}

function drawLog(ctx: Ctx, p: DiagramPalette, L: SceneLayout, sc: Scenario, ph: Phase) {
  const { log: g, s } = L
  const c = p[sc.decision]
  const radius = 16 * s
  card(ctx, p, g, radius)
  ctx.strokeStyle = p.border
  ctx.lineWidth = 2.5 * s
  ctx.stroke()
  if (ph.rec > 0) {
    ctx.globalAlpha = ph.rec
    ctx.fillStyle = withAlpha(c, 0.1)
    ctx.fill()
    ctx.strokeStyle = c
    ctx.lineWidth = 3 * s
    ctx.stroke()
    ctx.globalAlpha = 1
  }

  const pad = 24 * s
  const label = 'EVIDENCE LOG'
  font(ctx, FONT_MONO, 700, 19 * s)
  const labelW = ctx.measureText(label).width
  let tx: number
  let baseline: number
  if (L.logStacked) {
    text(ctx, label, g.x + pad, g.y + pad + 14 * s, p.muted)
    tx = g.x + pad
    baseline = g.y + g.h - pad - 2 * s
  } else {
    const mid = g.y + g.h / 2
    text(ctx, label, g.x + pad, mid + 7 * s, p.muted)
    const divX = g.x + pad + labelW + 22 * s
    ctx.strokeStyle = p.border
    ctx.lineWidth = 2 * s
    ctx.beginPath()
    ctx.moveTo(divX, g.y + 14 * s)
    ctx.lineTo(divX, g.y + g.h - 14 * s)
    ctx.stroke()
    tx = divX + 22 * s
    baseline = mid + 9 * s
  }
  const maxW = g.x + g.w - pad - tx

  if (ph.rec < 1) {
    ctx.globalAlpha = 1 - ph.rec
    fitFont(ctx, FONT_BODY, 500, 24 * s, 'Every decision is recorded, with its outcome', maxW)
    text(ctx, 'Every decision is recorded, with its outcome', tx, baseline, p.muted)
  }
  if (ph.rec > 0) {
    ctx.globalAlpha = ph.rec
    const r = 13 * s
    drawMark(ctx, DECISION_MARK[sc.decision], tx + r, baseline - 8 * s, r, p.onDecision, c)
    const value = `${DECISION_COPY[sc.decision].label} · ${sc.record}`
    fitFont(ctx, FONT_BODY, 600, 25 * s, value, maxW - 2 * r - 12 * s)
    text(ctx, value, tx + 2 * r + 12 * s, baseline, p.ink)
  }
  ctx.globalAlpha = 1
}

// ---------------------------------------------------------------- frames

const REPO = 'github.com/mojtaba-arvin/prefetchguard'

function brand(ctx: Ctx, p: DiagramPalette, x: number, baseline: number, size: number) {
  const logo = size * 1.25
  drawLogo(ctx, x, baseline - logo * 0.8, logo, p)
  font(ctx, FONT_HEADING, 800, size)
  text(ctx, 'PrefetchGuard', x + logo + size * 0.4, baseline, p.ink)
}

/**
 * Draws a complete frame in the coordinate space of `FRAME_SIZES[kind]`.
 * Callers scale the context (devicePixelRatio, CSS size) before calling.
 */
export function drawFrame(ctx: Ctx, kind: FrameKind, p: DiagramPalette, state: DiagramState) {
  const { width, height } = FRAME_SIZES[kind]
  ctx.save()
  ctx.fillStyle = p.bg
  ctx.fillRect(0, 0, width, height)

  if (kind === 'landscape') {
    font(ctx, FONT_HEADING, 800, 46)
    text(ctx, 'Should your AI agent act on its guess?', 44, 84, p.ink)
    brand(ctx, p, 44, 640, 28)
    font(ctx, FONT_MONO, 600, 21)
    text(ctx, REPO, width - 44, 638, p.muted, 'right')
  } else if (kind === 'square') {
    font(ctx, FONT_HEADING, 800, 60)
    text(ctx, 'Your AI agent guessed.', 60, 124, p.ink)
    text(ctx, 'Should it act on it?', 60, 194, p.muted)
    brand(ctx, p, 60, 1016, 32)
    font(ctx, FONT_MONO, 600, 23)
    text(ctx, REPO, width - 60, 1014, p.muted, 'right')
  }

  drawScene(ctx, p, LAYOUTS[kind], state)
  ctx.restore()
}

/** Fonts used by the canvas must be loaded before drawing text. */
export async function ensureDiagramFonts() {
  if (typeof document === 'undefined' || !document.fonts) return
  await Promise.allSettled([
    document.fonts.load(`700 20px ${FONT_HEADING}`),
    document.fonts.load(`800 20px ${FONT_HEADING}`),
    document.fonts.load(`500 14px ${FONT_BODY}`),
    document.fonts.load(`600 14px ${FONT_BODY}`),
    document.fonts.load(`600 12px ${FONT_MONO}`),
    document.fonts.load(`700 12px ${FONT_MONO}`),
  ])
  await document.fonts.ready
}
