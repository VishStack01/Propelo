import * as React from "react"
import { Button } from "@/components/ui/button"
import { Head, Nothing } from "@/app/bits"
import { Face } from "@/app/crew"
import { sure } from "@/lib/api"
import { go, oops, useApp } from "@/lib/store"

interface Row { id?: number; at: string; kind: string; text: string; who?: string; bot?: string }

/** Everything Propelo did, newest first, under the day it happened. */
export function ActivityView() {
  const [rows, setRows] = React.useState<Row[] | null>(null), team = useApp(s => s.team), jobs = useApp(s => s.jobs)
  React.useEffect(() => { sure("GET", "/v1/team/activity").then(r => setRows(r.body.activity || []), oops) }, [jobs])
  const days = new Map<string, Row[]>()
  for (const r of rows || []) { const d = new Date(r.at).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }); days.set(d, [...(days.get(d) || []), r]) }
  const idOf = (r: Row) => team?.bots.find(b => b.name === r.who)?.id
  return (
    <>
      <Head title="Activity" sub="Everything Propelo did, and everything you told it. Kept on this computer." />
      <div className="min-h-0 flex-1 overflow-y-auto px-7 pb-8 max-[720px]:px-4">
        {rows && !rows.length ? <Nothing face={<Face bot="tracker" full className="h-40 w-36" />} title="Nothing has happened yet" actions={<Button onClick={() => go("jobs")}>Find jobs</Button>}>Every search, decision and draft is written down here.</Nothing> : null}
        <div data-slot="log" className="flex max-w-[760px] flex-col gap-6">
          {[...days].map(([d, list]) => (
            <section key={d} aria-label={d}>
              <h2 className="mb-1 text-[18px] font-bold">{d}</h2>
              <ol className="flex flex-col">
                {list.map((r, i) => (
                  <li key={r.id ?? i} className="grid grid-cols-[32px_1fr_auto] items-start gap-3 border-t border-line py-2.5">
                    {idOf(r) ? <Face bot={idOf(r)!} className="size-8 rounded-[8px]" /> : <span />}
                    <span className="min-w-0 pt-1">{r.who ? <b className="font-semibold">{r.who}: </b> : null}{r.text}</span>
                    <time dateTime={r.at} className="pt-1 text-[14px] text-quiet tabular-nums">{new Date(r.at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}</time>
                  </li>
                ))}
              </ol>
            </section>
          ))}
        </div>
      </div>
    </>
  )
}
