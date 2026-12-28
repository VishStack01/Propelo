/* The board: a helper speaks on the left, the person answers on the right, and work in progress is a note with a bar. */
import * as React from "react"
import { Stamp } from "@/components/ui/stamp"
import { Face } from "@/app/crew"
import { nameOf, useApp } from "@/lib/store"
import { cn } from "@/lib/utils"

/** What one helper says. Each child is its own bubble; the last one has the tail. */
export function Says({ bot, when, children }: { bot: string; when?: string; children: React.ReactNode }) {
  const name = useApp(s => nameOf(s, bot)), all = React.Children.toArray(children)
  return (
    <div className="flex animate-in items-end gap-2.5 duration-300 fade-in slide-in-from-bottom-2" data-says={bot}>
      <Face bot={bot} round className="mb-1 size-9 shadow-[0_0_0_2px_var(--ll-paper)]" />
      <div className="flex min-w-0 max-w-[620px] flex-1 flex-col gap-1.5">
        <div className="pl-1 text-[13px] text-quiet"><b className="font-semibold text-ink">{name}</b>{when ? <span className="ml-2 tabular-nums">{when}</span> : null}</div>
        {all.map((c, i) => React.isValidElement<{ className?: string }>(c) && (c.type as { sheet?: boolean }).sheet ? React.cloneElement(c, { key: i, className: cn(c.props.className, i === all.length - 1 && "tail") }) : <div key={i} className={cn("bubble", i === all.length - 1 && "tail")}>{c}</div>)}
      </div>
    </div>
  )
}

/** The person's own words. */
export const You = ({ children }: { children: React.ReactNode }) => <div className="flex animate-in justify-end pl-14 duration-300 fade-in slide-in-from-bottom-1" data-says="you"><div className="bubble mine tail whitespace-pre-wrap">{children}</div></div>

/** Work in progress, stamped with where it stands. */
export function Note({ title, stamp, ink = "red", value, max, children, className, quiet }: { quiet?: boolean; title: string; stamp?: string; ink?: "red" | "green" | "ink"; value?: number; max?: number; children?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("bubble task w-full! py-4!", className)} role={quiet ? undefined : "status"}>
      <div className="flex min-h-9 items-center justify-between gap-4"><b className="text-[16.5px] leading-snug font-semibold">{title}</b>{stamp ? <Stamp key={stamp} text={stamp} ink={ink} w={118} h={36} tilt={-4} className="-my-1 shrink-0 animate-in duration-200 zoom-in-125 fade-in" /> : null}</div>
      {value !== undefined || max !== undefined ? <Bar value={value} max={max} /> : null}
      {children ? <div className="mt-2.5">{children}</div> : null}
    </div>
  )
}

export function Bar({ value, max }: { value?: number; max?: number }) {
  const known = value !== undefined && !!max
  return <div className={cn("groove mt-3", !known && "wait")} role="progressbar" aria-label="Progress" aria-valuemin={0} {...(known ? { "aria-valuenow": value, "aria-valuemax": max } : {})}><i style={known ? { width: `calc(${Math.max(4, (value! / max!) * 100)}% - 2px)` } : undefined} /></div>
}

/** A sheet of paper on the board, for lists and forms. */
export function Paper({ children, className, label }: { children: React.ReactNode; className?: string; label?: string }) { return <section aria-label={label} className={cn("bubble w-full! p-5! max-[560px]:p-4!", className)}>{children}</section> }

/* These bring their own bubble, so Says only gives the last one its tail. */
Note.sheet = Paper.sheet = true

/** The board itself. Something new is shown from its first line: a long form or list starts at the top, never at its end. */
export function Board({ children, stamp }: { children: React.ReactNode; stamp: string }) {
  const box = React.useRef<HTMLDivElement>(null)
  const first = React.useRef(true)
  React.useEffect(() => {
    const e = box.current, last = e?.firstElementChild?.lastElementChild as HTMLElement | null
    if (e && last) e.scrollTo({ top: Math.min(e.scrollHeight - e.clientHeight, last.offsetTop - 20), behavior: first.current || matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })
    first.current = false
  }, [stamp])
  return <div ref={box} tabIndex={0} role="log" aria-label="This application" className="board relative min-h-0 flex-1 overflow-y-auto"><div className="mx-auto flex min-h-full max-w-[780px] flex-col justify-end gap-5 px-6 py-7 max-[720px]:px-3.5">{children}</div></div>
}
