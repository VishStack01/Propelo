"use client"

import * as React from "react"

import { GRAINS } from "@/lib/ink/builder"
import { PAPER_TILES, inkDefsSvg, svgMaskDefs, svgPatternDefs, type GrainMaskKind, type PaperTileName } from "@/lib/ink/textures"

export function InkDefs({
  kinds = GRAINS,
  patterns,
}: {
  kinds?: readonly GrainMaskKind[]
  patterns?: boolean | readonly PaperTileName[]
}) {
  const token = React.useRef<object>({})
  const [hidden, setHidden] = React.useState(false)
  const tiles = patterns === true ? "all" : patterns ? patterns.join(",") : ""
  const html = React.useMemo(() => defsMarkup(kinds, tiles), [kinds, tiles])

  React.useLayoutEffect(() => {
    ensureInkFonts()
    const me = token.current
    const recheck = () => setHidden(first() !== me || hasInjected())
    instances.set(me, recheck)
    recheck()
    return () => {
      instances.delete(me)
      for (const other of instances.values()) queueMicrotask(other)
    }
  }, [])

  if (hidden) return null
  return (
    <svg data-ll-defs="" width={0} height={0} style={{ position: "absolute" }} aria-hidden="true" focusable="false">
      <defs dangerouslySetInnerHTML={{ __html: html }} />
    </svg>
  )
}

// Propelo draws on flat paper. The textures were added as <style> elements, which the window's security policy refuses.
export function InkTiles(_: { tiles: readonly PaperTileName[] | true }) {
  return null
}

const instances = new Map<object, () => void>()
const first = () => instances.keys().next().value

const hasInjected = () => document.querySelector('[data-ll-defs="injected"]') !== null

const markupCache = new Map<string, string>()
function defsMarkup(kinds: readonly GrainMaskKind[], tiles: string): string {
  const key = `${kinds.join(",")}|${tiles}`
  let s = markupCache.get(key)
  if (s === undefined) {
    s = svgMaskDefs({ kinds })
    if (tiles) s += svgPatternDefs(tiles === "all" ? {} : { tiles: tiles.split(",") as PaperTileName[] })
    markupCache.set(key, s)
  }
  return s
}

// Propelo: the fonts ship with the app. The original fetched them from its author's site when they were missing.
export function ensureInkFonts(): void {}

export function ensureInkDefs(): void {
  ensureInkFonts()
  if (typeof document === "undefined" || instances.size > 0) return
  if (document.querySelector("[data-ll-defs]") || document.getElementById("ll-felt-0")) return
  const holder = document.createElement("div")
  holder.innerHTML = inkDefsSvg({ kinds: GRAINS })
  const svg = holder.firstElementChild
  if (!svg) return
  svg.setAttribute("data-ll-defs", "injected")
  document.body.appendChild(svg)
}
