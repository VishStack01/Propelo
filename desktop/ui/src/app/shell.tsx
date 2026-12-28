import * as React from "react"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Face } from "@/app/crew"
import { cn } from "@/lib/utils"
import { AccountCard } from "@/app/account"
import { go, nameOf, running, set, stopFind, useApp, type View } from "@/lib/store"
import { key } from "@/lib/words"

const NAV: [View, string, string][] = [["today", "Today", "sun"], ["ask", "Ask", "sparkles"], ["jobs", "Jobs", "search"], ["apps", "Applications", "clipboard"], ["team", "Team", "users"], ["activity", "Activity", "list"], ["chat", "Chat", "message-square"]]
const COUNTED = ["approved", "applied", "interview", "offer", "rejected"]

export function Shell({ children }: { children: React.ReactNode }) {
  const view = useApp(s => s.view), counts = useApp(s => s.hunt?.counts), waiting = useApp(s => s.today?.items.length || 0)
  const n: Partial<Record<View, number>> = { today: waiting, jobs: counts?.found || 0, apps: COUNTED.reduce((t, k) => t + (counts?.[k] || 0), 0) }
  const at = view === "me" ? "apps" : view
  const item = (v: View, label: string, icon: string) => (
    <button key={v} type="button" className="rail-item" aria-current={at === v ? "page" : undefined} onClick={() => go(v)}>
      <Icon name={icon} size={19} /><span className="truncate">{label}</span>{n[v] ? <span className="count">{n[v]}</span> : null}
    </button>
  )
  return (
    <div className="grid h-full grid-cols-[204px_minmax(0,1fr)] max-[720px]:grid-cols-1 max-[720px]:grid-rows-[auto_minmax(0,1fr)]">
      <a href="#work" className="fixed top-2 -left-[999px] z-50 rounded-lg bg-ink px-3 py-2 text-paper focus:left-2" onClick={e => { e.preventDefault(); document.querySelector<HTMLElement>("main h1")?.focus() }}>Skip to content</a>
      <aside className="flex min-h-0 flex-col gap-1 py-3 pl-3 max-[720px]:hidden" aria-label="Propelo">
        <div className="flex items-center gap-2.5 px-2 pt-1 pb-4" data-drag>
          <img src="./icon.png" width={30} height={30} alt="" className="rounded-[8px]" />
          <span className="text-[20px] font-[650] tracking-[-0.02em]">propelo<span className="text-[#b42d6a] dark:text-[#ff85ba]">.</span></span>
        </div>
        <nav aria-label="Sections" className="flex flex-col gap-0.5">{NAV.map(a => item(...a))}</nav>
        <div className="mt-auto flex flex-col gap-2">
          <Working />
          <AccountCard />
          <button type="button" className="rail-item" onClick={() => set({ command: true })}><Icon name="command" size={19} /><span className="truncate">Find</span><kbd className="mr-3 ml-auto font-sans text-[13px]">{key("K")}</kbd></button>
          {item("settings", "Settings", "settings")}
        </div>
      </aside>
      <nav aria-label="Sections" className="hidden items-center justify-between px-2 py-1.5 max-[720px]:flex">
        {[...NAV, ["settings", "Settings", "settings"] as [View, string, string]].map(([v, label, icon]) => (
          <button key={v} type="button" aria-current={at === v ? "page" : undefined} onClick={() => go(v)} className="flex min-w-11 flex-col items-center gap-0.5 rounded-[10px] px-1 py-1.5 text-[11.5px] font-medium aria-[current=page]:bg-paper">
            <Icon name={icon} size={20} /><span>{label === "Applications" ? "Apply" : label}</span>
          </button>
        ))}
      </nav>
      <main id="work" className="sheet m-2.5 ml-0 flex min-h-0 min-w-0 flex-col overflow-hidden max-[720px]:m-0 max-[720px]:rounded-b-none">{children}</main>
    </div>
  )
}

/** While a bot is working it says so here, on every screen, and can be stopped here. */
function Working() {
  const run = useApp(s => s.hunt?.run), on = useApp(running), name = useApp(s => nameOf(s, "scout")), view = useApp(s => s.view)
  if (!on || view === "jobs") return null
  return (
    <div className="mr-3 flex items-center gap-2.5 rounded-[12px] bg-paper p-2" role="status">
      <Face bot="scout" className="size-9" />
      <div className="min-w-0 flex-1 text-[13px] leading-snug"><b className="font-semibold">{name}</b><div className="truncate text-quiet">{run?.text}</div></div>
      <Button size="icon-sm" variant="ghost" aria-label="Stop the search" onClick={stopFind}><Icon name="x" /></Button>
    </div>
  )
}

export function Note() {
  const n = useApp(s => s.note)
  const view = useApp(s => s.view)
  return (
    <div role="status" aria-live="polite" className={cn("pointer-events-none fixed right-6 z-40 max-[720px]:right-3 max-[720px]:left-3", view === "apps" ? "top-6 max-[720px]:top-17" : "bottom-6 max-[720px]:bottom-3")}>
      {n ? (
        <div key={n.id} data-slot="note" className="pointer-events-auto flex max-w-[430px] animate-in items-center gap-3 rounded-[12px] bg-ink py-2.5 pr-2.5 pl-4 text-[14.5px] text-paper shadow-lg duration-200 fade-in slide-in-from-bottom-2">
          <span className="min-w-0 flex-1 py-0.5">{n.text}</span>
          {n.undo ? <button type="button" className="cursor-pointer rounded-md px-2.5 py-1 font-semibold underline underline-offset-3 hover:bg-white/10" onClick={() => { n.undo!(); set({ note: null }) }}>Undo</button> : null}
          <button type="button" aria-label="Close message" className="cursor-pointer rounded-md p-1.5 hover:bg-white/10" onClick={() => set({ note: null })}><Icon name="x" size={14} /></button>
        </div>
      ) : null}
    </div>
  )
}
