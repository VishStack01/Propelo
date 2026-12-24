import * as React from "react"
import { Button } from "@/components/ui/button"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Icon } from "@/components/ui/icon"
import { Head, LinkButton, Nothing } from "@/app/bits"
import { Face } from "@/app/crew"
import { go, move, openJob, useApp, type Job } from "@/lib/store"
import { clock, day } from "@/lib/words"
import { cn } from "@/lib/utils"

const COLUMNS: [string, string][] = [["approved", "Ready to apply"], ["applied", "Applied"], ["interview", "Interview"], ["offer", "Offer"], ["rejected", "Turned down"]]
/* The same moves the local service allows. It has the last word. */
const MOVES: Record<string, [string, string][]> = {
  approved: [["applied", "I applied"], ["found", "Put back in Jobs"], ["skipped", "Skip it"]], applied: [["interview", "Got an interview"], ["offer", "Got an offer"], ["rejected", "Turned down"], ["approved", "I haven't applied yet"]],
  interview: [["offer", "Got an offer"], ["rejected", "Turned down"], ["applied", "Back to applied"]], offer: [["interview", "Back to interview"], ["rejected", "Turned down"]], rejected: [["applied", "Back to applied"]],
}

export function AppsView() {
  const jobs = useApp(s => s.jobs), [drag, setDrag] = React.useState<Job | null>(null), [over, setOver] = React.useState("")
  const skipped = jobs.filter(j => j.stage === "skipped").reverse(), any = jobs.some(j => j.stage in MOVES)
  const may = (to: string) => !!drag && MOVES[drag.stage].some(m => m[0] === to)
  return (
    <>
      <Head title="Applications" sub={any ? "Propelo doesn't fill in forms yet. Open an application, send it yourself, then say you applied." : undefined} />
      <div className="flex min-h-0 flex-1 flex-col gap-6 overflow-auto px-7 pb-8 max-[720px]:px-4">
        {any ? (
          <div className="flex gap-3 max-[720px]:min-w-0 max-[720px]:flex-col">
            {COLUMNS.map(([stage, title]) => {
              const mine = jobs.filter(j => j.stage === stage)
              return (
                <section key={stage} aria-label={title} data-column={stage} onDragOver={e => { if (may(stage)) { e.preventDefault(); setOver(stage) } }} onDragLeave={() => setOver("")}
                  onDrop={e => { e.preventDefault(); const j = drag; setDrag(null); setOver(""); if (j && may(stage)) void move(j.id, stage) }}
                  className={cn("flex min-w-0 flex-col gap-2 rounded-[14px] bg-paper-shade p-2.5 transition-colors max-[720px]:w-full", mine.length ? "min-w-[210px] flex-1" : "w-[122px] max-[720px]:hidden", drag && !may(stage) && drag.stage !== stage && "opacity-45", over === stage && "bg-selected")}>
                  <h2 className="flex justify-between px-1.5 pt-1 text-[17px] font-bold">{title}<span className="font-sans text-[14px] font-medium text-quiet tabular-nums">{mine.length || ""}</span></h2>
                  {mine.map(j => <Card key={j.id} job={j} onDrag={setDrag} />)}
                  {!mine.length ? <p className="px-1.5 pb-2 text-[13.5px] text-quiet">{may(stage) ? "Drop it here" : "None yet"}</p> : null}
                </section>
              )
            })}
          </div>
        ) : <Nothing face={<Face bot="tracker" full className="h-40 w-36" />} title="Nothing here yet" actions={<Button onClick={() => go("jobs")}>See jobs</Button>}>Approve a job and it moves here, ready for you to apply.</Nothing>}
        {skipped.length ? (
          <details className="max-w-[760px]"><summary className="w-fit cursor-pointer text-quiet">Skipped, {skipped.length}</summary>
            <ul className="mt-2 flex flex-col">{skipped.map(j => <li key={j.id} data-job={j.id} className="flex items-center gap-4 border-t border-line py-2.5"><span className="min-w-0 flex-1 truncate">{j.title} <span className="text-quiet">{j.company}</span></span><Button size="sm" variant="ghost" onClick={() => void move(j.id, "found")}>Put back</Button></li>)}</ul>
          </details>
        ) : null}
      </div>
    </>
  )
}

function Card({ job: j, onDrag }: { job: Job; onDrag: (j: Job | null) => void }) {
  const opened = j.stage === "approved" && !!j.openedAt
  return (
    <article draggable onDragStart={e => { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", j.title); onDrag(j) }} onDragEnd={() => onDrag(null)} data-job={j.id} aria-label={`${j.title} at ${j.company}`}
      className="flex cursor-grab flex-col gap-2 rounded-[10px] bg-paper p-3 shadow-[0_1px_2px_rgb(var(--ll-shade)/.16)] active:cursor-grabbing">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1"><h3 className="font-sans text-[15px] leading-snug font-semibold">{j.title}</h3><p className="truncate text-[14px] text-quiet">{j.company}</p></div>
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label={`Move ${j.title} at ${j.company}`} className="-mt-1 -mr-1"><Icon name="ellipsis" /></Button></DropdownMenuTrigger>
          <DropdownMenuContent align="end"><DropdownMenuGroup>{MOVES[j.stage].map(([to, label]) => <DropdownMenuItem key={to} onSelect={() => void move(j.id, to)}>{label}</DropdownMenuItem>)}</DropdownMenuGroup></DropdownMenuContent>
        </DropdownMenu>
      </div>
      {j.risk.level === "high" && j.stage === "approved" ? <p className="text-[13.5px] font-semibold text-bad">This looks like a scam. {j.risk.reasons[0]?.why}</p> : null}
      {opened ? <p className="text-[13.5px]"><b className="font-semibold">Did you send it?</b> Opened {clock(j.openedAt)}.</p> : null}
      {j.stage === "applied" ? <p className="text-[13.5px] text-quiet">You said you applied on {day(j.appliedAt)}. Not checked with the employer.</p> : null}
      {j.stage === "approved" ? (
        <div className="flex flex-wrap items-center gap-2">
          {opened ? <><Button size="sm" onClick={() => void move(j.id, "applied")}>I applied</Button><LinkButton className="text-[14px]" onClick={() => void openJob(j.id)}>Open again</LinkButton></> : <Button size="sm" onClick={() => void openJob(j.id)}>Open application</Button>}
        </div>
      ) : j.stage === "interview" ? <LinkButton className="self-start text-[14px]" onClick={() => go("team", { bot: "coach", task: "drill" })}>Practise</LinkButton>
        : j.stage === "offer" ? <LinkButton className="self-start text-[14px]" onClick={() => go("team", { bot: "analyst", task: "offer" })}>Check the offer</LinkButton> : null}
    </article>
  )
}
