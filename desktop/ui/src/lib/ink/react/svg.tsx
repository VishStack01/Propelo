import * as React from "react"

import { inkViewBox } from "@/lib/ink/builder"
import type { Frame } from "@/lib/ink/react/cache"

/** Sets the custom properties the drawing asked for through the DOM, which the security policy allows. */
const setVars = (g: SVGGElement | null) => {
  for (const el of g?.querySelectorAll<SVGElement>("[data-vars]") ?? []) for (const v of el.dataset.vars!.split(";")) { const [k, x] = v.split(":"); el.style.setProperty(k, x) }
}

export function InkSvg({ kind, frame, still, ref }: { kind: string; frame: Frame | null; still?: boolean; ref?: React.Ref<SVGSVGElement> }) {
  const pad = frame?.pad ?? 0
  return (
    <svg
      ref={ref}
      data-ink={kind}
      data-still={still ? "" : undefined}
      aria-hidden="true"
      focusable="false"
      className="pointer-events-none absolute"
      viewBox={frame ? inkViewBox(frame) : undefined}
      preserveAspectRatio="none"
      style={{
        position: "absolute",
        pointerEvents: "none",
        left: -pad,
        top: -pad,
        width: `calc(100% + ${2 * pad}px)`,
        height: `calc(100% + ${2 * pad}px)`,
        overflow: "visible",
        zIndex: -1,
      }}
    >
      {frame?.layers.map((name) => (
        <g key={name} data-layer={name} suppressHydrationWarning ref={setVars} dangerouslySetInnerHTML={{ __html: frame.parts[name] ?? "" }} />
      ))}
    </svg>
  )
}
