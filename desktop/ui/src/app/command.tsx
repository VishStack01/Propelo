import * as React from "react"
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command"
import { Icon } from "@/components/ui/icon"
import { Face } from "@/app/crew"
import { find, go, set, useApp, type View } from "@/lib/store"

const PLACES: [View, string, string][] = [["today", "Today", "sun"], ["jobs", "Jobs", "search"], ["ask", "Ask", "sparkles"], ["apps", "Applications", "clipboard"], ["mail", "Mail", "mail"], ["me", "My details", "user"], ["team", "Team", "users"], ["activity", "Activity", "list"], ["chat", "Chat", "message-square"], ["settings", "Settings", "settings"]]

/** Every screen, every bot's task and every job, one search away. */
export function CommandMenu() {
  const open = useApp(s => s.command), team = useApp(s => s.team), jobs = useApp(s => s.jobs), ready = useApp(s => !!s.hunt?.profile)
  // A new one each time it opens: the last one may still be fading out with the last search in it.
  const [turn, setTurn] = React.useState(0), was = React.useRef(open)
  if (open !== was.current) { was.current = open; if (open) setTurn(turn + 1) }
  return (
    <CommandDialog key={turn} open={open} onOpenChange={command => set({ command })} title="Find anything" description="Search screens, tasks and jobs">
      <CommandInput placeholder="Find a screen, a task or a job…" />
      <CommandList className="max-h-[380px]">
        <CommandEmpty mascot={false}>Nothing matches that.</CommandEmpty>
        <CommandGroup heading="Do">
          {ready ? <CommandItem value="find new jobs scout" onSelect={() => { go("jobs"); void find() }}><Icon name="search" />Find new jobs</CommandItem> : null}
          {team?.bots.flatMap(b => b.tasks.filter(t => !t.id.startsWith("go:")).map(t => (
            <CommandItem key={b.id + t.id} value={`${t.label} ${b.name} ${b.part}`} onSelect={() => go("team", { bot: b.id, task: t.id })}><Face bot={b.id} className="size-6 rounded-md" /><span className="min-w-0 flex-1 truncate">{t.label}</span><span className="text-[13px] text-quiet">{b.name}</span></CommandItem>
          )))}
        </CommandGroup>
        <CommandGroup heading="Go to">{PLACES.map(([v, l, i]) => <CommandItem key={v} value={"go to " + l} onSelect={() => go(v)}><Icon name={i} />{l}</CommandItem>)}</CommandGroup>
        {jobs.length ? <CommandGroup heading="Jobs">{jobs.slice(0, 200).map(j => (
          <CommandItem key={j.id} value={`${j.title} ${j.company} ${j.location} ${j.id}`} onSelect={() => (j.stage === "found" ? go("jobs", { picked: j.id }) : go("apps", { app: j.id }))}><span className="min-w-0 flex-1 truncate">{j.title} <span className="text-quiet">{j.company}</span></span></CommandItem>
        ))}</CommandGroup> : null}
      </CommandList>
    </CommandDialog>
  )
}
