import type { Theme } from '@/lib/theme'

import {
  CYCLE_MS,
  EXPORT_FORMATS,
  PALETTES,
  drawFrame,
  ensureDiagramFonts,
  type ExportFormat,
} from './render'
import { SCENARIOS } from './scenarios'

const FPS = 15

export interface GifResult {
  blob: Blob
  filename: string
  width: number
  height: number
}

/**
 * Renders one full allow → deny → defer cycle (a seamless loop) and encodes it
 * as an animated GIF in the browser. Uses one shared palette and only stores
 * pixels that changed between frames, which keeps files share-friendly.
 */
export async function exportDiagramGif(
  format: ExportFormat,
  theme: Theme,
  onProgress?: (fraction: number) => void,
): Promise<GifResult> {
  const { GIFEncoder, quantize, applyPalette } = await import('gifenc')
  await ensureDiagramFonts()

  const { width, height } = EXPORT_FORMATS[format]
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) throw new Error('Canvas is not available in this browser.')

  const palette = PALETTES[theme]
  const sequence = SCENARIOS.map((_, i) => i)
  const frameCount = Math.round((CYCLE_MS / 1000) * FPS)
  const delay = Math.round(1000 / FPS)

  const render = (i: number) => {
    drawFrame(ctx, format, palette, {
      sequence,
      timeMs: (i * CYCLE_MS) / frameCount,
    })
    return ctx.getImageData(0, 0, width, height).data
  }

  // 1. Build one palette from frames sampled across the loop.
  const samples = 12
  const stride = 3
  const pixelsPerSample = Math.ceil((width * height) / stride)
  const sample = new Uint8ClampedArray(samples * pixelsPerSample * 4)
  let offset = 0
  for (let s = 0; s < samples; s++) {
    const data = render(Math.floor((s * frameCount) / samples) + 3)
    for (let px = 0; px < width * height; px += stride) {
      const o = px * 4
      sample[offset++] = data[o]
      sample[offset++] = data[o + 1]
      sample[offset++] = data[o + 2]
      sample[offset++] = 255
    }
  }
  const colors = quantize(sample.subarray(0, offset), 255)
  const transparentIndex = colors.length
  const gifPalette = [...colors, [255, 0, 255]]
  onProgress?.(0.04)

  // 2. Encode frames; unchanged pixels become transparent (kept from the previous frame).
  const gif = GIFEncoder()
  let previous: Uint8Array | null = null
  for (let i = 0; i < frameCount; i++) {
    const index = applyPalette(render(i), colors)
    if (!previous) {
      gif.writeFrame(index, width, height, {
        palette: gifPalette,
        delay,
        repeat: 0,
        dispose: 1,
      })
    } else {
      const delta = new Uint8Array(index.length)
      for (let p = 0; p < index.length; p++) {
        delta[p] = index[p] === previous[p] ? transparentIndex : index[p]
      }
      gif.writeFrame(delta, width, height, {
        delay,
        transparent: true,
        transparentIndex,
        dispose: 1,
      })
    }
    previous = index
    if (i % 3 === 2) {
      onProgress?.(0.04 + 0.96 * ((i + 1) / frameCount))
      // Yield so the progress indicator can paint.
      await new Promise((resolve) => setTimeout(resolve, 0))
    }
  }
  gif.finish()
  onProgress?.(1)

  const bytes = gif.bytes()
  const blob = new Blob([bytes.slice().buffer as ArrayBuffer], { type: 'image/gif' })
  return {
    blob,
    width,
    height,
    filename: `prefetchguard-how-it-works-${width}x${height}-${theme}.gif`,
  }
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 4000)
}
