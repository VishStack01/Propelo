import * as React from "react"

type Props = React.HTMLAttributes<HTMLElement> & { as?: React.ElementType; enabled?: boolean; allowPinchZoom?: boolean; shards?: unknown; removeScrollBar?: boolean; noIsolation?: boolean; inert?: boolean; gapMode?: string; children?: React.ReactNode }

export const RemoveScroll = React.forwardRef<HTMLElement, Props>(function RemoveScroll({ as: As = "div", enabled: _e, allowPinchZoom: _a, shards: _s, removeScrollBar: _r, noIsolation: _n, inert: _i, gapMode: _g, ...props }, ref) {
  return <As ref={ref} {...props} />
})
