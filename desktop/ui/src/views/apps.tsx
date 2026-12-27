/* Applications: the list on the left says where each one stands; the board on the right is one application from "found" to
   the answer, and the tray under it always holds the one thing the person can do next. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Icon } from "@/components/ui/icon"
import { Head, LinkButton, Nothing } from "@/app/bits"
import { Face } from "@/app/crew"
import { Tray, Thread } from "@/views/apply"
import { JobSheet } from "@/views/jobs"
import { write } from "@/views/mail"
import { go, move, openJob, set, useApp, type ApplyRun, type Job } from "@/lib/store"
import { day } from "@/lib/words"
import { cn } from "@/lib/utils"

/* The same moves the local service allows. It has the last word. */
const MOVES: Record<string, [string, string][]> = {
  approved: [["applied", "I applied"], ["found", "Put back in Jobs"], ["skipped", "Skip it"]], applied: [["interview", "I have an interview"], ["offer", "I have an offer"], ["rejected", "They turned me down"], ["approved", "I haven't applied yet"]],
  interview: [["offer", "I have an offer"], ["rejected", "They turned me down"], ["applied", "Back to applied"]], offer: [["interview", "Back to interview"], ["rejected", "They turned me down"]], rejected: [["applied", "Back to applied"]],
}
const GROUPS: [string, string, (j: Job, r: ApplyRun | null) => boolean][] = [
  ["now", "Needs you", (j, r) => j.stage === "approved" && (r?.id === j.id || !!j.openedAt && !j.apply || j.apply?.state === "unsure")],
  ["ready", "Ready to apply", j => j.stage === "approved"],
  ["applied", "Applied", j => j.stage === "applied"], ["interview", "Interview", j => j.stage === "interview"], ["offer", "Offer", j => j.stage === "offer"], ["rejected", "Turned down", j => j.stage === "rejected"],
]
export function standing(j: Job, r: ApplyRun | null): [string, "you" | "busy" | "good" | ""] {
  if (r?.id === j.id) return r.state === "opening" ? ["Reading the form", "busy"] : r.state === "filling" ? [`Typing, ${r.done} of ${r.total}`, "busy"] : r.state === "asking" ? [r.left ? `${r.left} question${r.left === 1 ? "" : "s"} for you` : "Check it, then fill it in", "you"] : r.state === "yours" ? [r.sending ? "Sending" : r.hold ? "Yours to finish in Chrome" : "Shall I send it?", r.sending ? "busy" : "you"] : r.state === "unsure" ? ["Did it go through?", "you"] : [r.why === "closed" ? "Looks closed" : "Needs a hand", "you"]
  if (j.stage === "approved") return j.apply?.state === "unsure" ? ["Did it go through?", "you"] : j.openedAt && !j.apply ? ["Did you send it?", "you"] : ["Not started", ""]
  if (j.stage === "applied") return j.apply?.state === "sent" ? [`Confirmed, ${day(j.appliedAt)}`, "good"] : [`You said so, ${day(j.appliedAt)}`, ""]
  return [j.appliedAt ? `Applied ${day(j.appliedAt)}` : "", ""]
}

export function AppsView() {
  const jobs = useApp(s => s.jobs), run = useApp(s => s.run), picked = useApp(s => s.app), [open, setOpen] = React.useState(false)
  const left = jobs.filter(j => j.stage in MOVES), skipped = jobs.filter(j => j.stage === "skipped").reverse(), seen = new Set<string>()
  const groups = GROUPS.map(([id, title, fits]) => ({ id, title, mine: left.filter(j => !seen.has(j.id) && fits(j, run) && seen.add(j.id)) })).filter(g => g.mine.length)
  const order = groups.flatMap(g => g.mine), job = order.find(j => j.id === picked) || order.find(j => j.id === run?.id) || order[0]
  // The one on show stays on show when it moves to another group, above all at the moment the employer confirms it.
  React.useEffect(() => { if (job && job.id !== picked) set({ app: job.id }) }, [job, picked])
  const pick = (j: Job) => { set({ app: j.id }); setOpen(true) }
  const sent = jobs.filter(j => j.appliedAt && j.stage !== "approved"), sure = sent.filter(j => j.apply?.state === "sent").length
  if (!job) return (
    <><Head title="Applications"><Button variant="outline" onClick={() => go("me")}>My details</Button></Head>
      <Nothing face={<Face bot="tailor" full className="h-40 w-36" />} title="Nothing here yet" actions={<Button onClick={() => go("jobs")}>See jobs</Button>}>Approve a job and it moves here. I'll open the employer's form, fill in what I know, and ask you the rest.</Nothing>
      {skipped.length ? <div className="px-7 pb-6"><Skipped jobs={skipped} /></div> : null}</>
  )
  return (
    <>
      <div className={cn(open && "max-[720px]:hidden")}><Head title="Applications" sub={sent.length ? `${sent.length} sent, ${sure} confirmed by the employer's page` : "I fill in the form. Nothing is sent without your yes."}><Button variant="outline" onClick={() => go("me")}>My details</Button></Head></div>
      <div className="grid min-h-0 flex-1 grid-cols-[minmax(230px,280px)_minmax(0,1fr)] border-t border-line max-[860px]:grid-cols-1">
        <nav aria-label="Your applications" className={cn("flex min-h-0 flex-col gap-4 overflow-y-auto border-r border-line p-2 pt-3 max-[860px]:border-r-0", open && "max-[860px]:hidden")}>
          {groups.map(g => (
            <section key={g.id} data-column={g.id}><h2 className="flex justify-between px-3 pb-1 font-sans! text-[13.5px] font-semibold tracking-normal! text-quiet">{g.title}<span className="tabular-nums">{g.mine.length}</span></h2>
              {g.mine.map(j => { const [text, tone] = standing(j, run); return (
                <button key={j.id} type="button" data-job={j.id} aria-current={j.id === job.id} onClick={() => pick(j)} className="row-link cursor-pointer px-3 py-2.5 hover:bg-paper-shade aria-[current=true]:bg-selected">
                  <span className="block truncate leading-snug font-semibold">{j.company}</span><span className="block truncate text-[14px]">{j.title}</span>
                  <span className={cn("mt-0.5 flex items-center gap-2 text-[13.5px]", tone === "good" ? "text-good" : tone === "you" ? "font-semibold" : "text-quiet")}>{tone === "busy" ? <i aria-hidden className="pulse" /> : tone === "good" ? <Icon name="check" size={14} /> : null}{text}</span>
                </button>) })}
            </section>))}
          {skipped.length ? <div className="mt-auto px-3 pb-2"><Skipped jobs={skipped} /></div> : null}
        </nav>
        <One key={job.id} job={job} run={run?.id === job.id ? run : null} back={() => setOpen(false)} className={cn(!open && "max-[860px]:hidden")} />
      </div>
    </>
  )
}

const Skipped = ({ jobs }: { jobs: Job[] }) => (
  <details className="max-w-[760px]"><summary className="w-fit cursor-pointer text-[14px] text-quiet">Skipped, {jobs.length}</summary>
    <ul className="mt-1 flex flex-col">{jobs.map(j => <li key={j.id} data-job={j.id} className="flex items-center gap-2 border-t border-line py-1.5"><span className="min-w-0 flex-1 truncate text-[14px]">{j.company} <span className="text-quiet">{j.title}</span></span><Button size="sm" variant="ghost" onClick={() => void move(j.id, "found")}>Put back</Button></li>)}</ul>
  </details>
)

function One({ job, run, back, className }: { job: Job; run: ApplyRun | null; back: () => void; className?: string }) {
  const [see, setSee] = React.useState(false)
  return (
    <article aria-label={`${job.title} at ${job.company}`} data-application={job.id} className={cn("flex min-h-0 min-w-0 flex-col", className)}>
      <header className="flex items-center gap-3 border-b border-line px-6 py-3 max-[720px]:px-4">
        <Button variant="ghost" size="sm" className="-ml-2 hidden max-[860px]:inline-flex" onClick={back}>All</Button>
        <div className="min-w-0 flex-1"><h2 className="truncate font-sans! text-[16.5px] leading-snug font-semibold tracking-normal!">{job.title}</h2><p className="truncate text-[14px] text-quiet">{job.company}{job.location ? `, ${job.location}` : ""}</p></div>
        <Button size="sm" variant="outline" onClick={() => setSee(true)}>See the job</Button>
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" aria-label={`Move ${job.title} at ${job.company}`}><Icon name="ellipsis" /></Button></DropdownMenuTrigger>
          <DropdownMenuContent align="end"><DropdownMenuGroup>{MOVES[job.stage].map(([to, label]) => <DropdownMenuItem key={to} disabled={!!run} onSelect={() => void move(job.id, to)}>{label}</DropdownMenuItem>)}<DropdownMenuItem onSelect={() => void openJob(job.id)}>Open in my browser</DropdownMenuItem>{job.stage === "approved" ? <DropdownMenuItem onSelect={() => void write(job.id, "refer")}>Ask someone to refer me</DropdownMenuItem> : null}</DropdownMenuGroup></DropdownMenuContent>
        </DropdownMenu>
      </header>
      <Thread job={job} run={run} />
      <Tray job={job} run={run} />
      <Dialog open={see} onOpenChange={setSee}><DialogContent className="max-h-[84vh] max-w-[680px] overflow-y-auto p-0 pt-6"><DialogTitle className="sr-only">{job.title} at {job.company}</DialogTitle><DialogDescription className="sr-only">What the posting says and why it was found</DialogDescription><JobSheet job={job} /></DialogContent></Dialog>
    </article>
  )
}
