import * as React from "react"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { cn } from "@/lib/utils"

/** The top of every screen: its name, one line under it, and its actions. */
export function Head({ title, sub, children, face }: { title: string; sub?: React.ReactNode; children?: React.ReactNode; face?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-center gap-x-4 gap-y-3 px-7 pt-6 pb-4 max-[720px]:px-4 max-[720px]:pt-4" data-drag>
      {face}
      <div className="min-w-0 flex-1 basis-[220px]">
        <h1 tabIndex={-1} className="text-[27px] leading-[1.15] font-bold outline-none">{title}</h1>
        {sub ? <div className="mt-1 text-[14.5px] text-quiet">{sub}</div> : null}
      </div>
      {children ? <div className="flex flex-wrap items-center gap-2">{children}</div> : null}
    </header>
  )
}

/** What to show when there is nothing: who would help, what happened, and the one thing to do. */
export function Nothing({ face, title, children, actions }: { face?: React.ReactNode; title: string; children?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <div className="mx-auto flex max-w-[430px] flex-col items-center gap-3 px-6 py-14 text-center" data-slot="nothing">
      {face}
      <h2 className="text-[22px] leading-tight font-bold">{title}</h2>
      {children ? <div className="text-quiet">{children}</div> : null}
      {actions ? <div className="mt-2 flex flex-wrap justify-center gap-2">{actions}</div> : null}
    </div>
  )
}

export function Problem({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div role="alert" data-slot="problem" className="flex items-center gap-3 rounded-[10px] bg-bad-soft px-4 py-3">
      <Icon name="ban" size={18} className="shrink-0 text-bad" />
      <div className="min-w-0 flex-1">{children}</div>
      {action}
    </div>
  )
}

/** The words that decided it, marked the way you would on paper. */
export const Said = ({ children }: { children: React.ReactNode }) => <q className="quotes-none"><span className="said">{children}</span></q>

export function LinkButton({ children, className, ...p }: React.ComponentProps<"button">) {
  return <button type="button" className={cn("cursor-pointer font-medium underline decoration-1 underline-offset-3 hover:decoration-2", className)} {...p}>{children}</button>
}

export function Copy({ text }: { text: string }) {
  const [done, set] = React.useState("")
  return <Button variant="outline" size="sm" onClick={async () => { try { await navigator.clipboard.writeText(text); set("Copied") } catch { set("Select and copy") } setTimeout(() => set(""), 1600) }}><Icon name="copy" />{done || "Copy"}</Button>
}
