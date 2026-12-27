import * as React from "react"
import gsap from "gsap"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Stamp } from "@/components/ui/stamp"
import { Head, Nothing, Problem, Said } from "@/app/bits"
import { Face } from "@/app/crew"
import { Look } from "@/views/look"
import { Welcome } from "@/views/welcome"
import { find, move, nameOf, running, set, stopFind, useApp, type Job } from "@/lib/store"
import { ago, clock, day } from "@/lib/words"
import { cn } from "@/lib/utils"

export function JobsView() {
  const h = useApp(s => s.hunt), all = useApp(s => s.jobs), on = useApp(running), editing = useApp(s => s.editing), scout = useApp(s => nameOf(s, "scout"))
  const jobs = React.useMemo(() => all.filter(j => j.stage === "found"), [all])
  if (!h) return null
  if (!h.profile && !editing) return <Welcome />
  if (!h.profile || editing) return (
    <>
      <Head title={h.profile ? "Change search" : "What job are you looking for?"} sub={h.profile ? undefined : `${scout} checks employers' own career pages for you. No account, no AI key.`} />
      <div className="min-h-0 flex-1 overflow-y-auto px-7 pt-1 pb-8 max-[720px]:px-4"><Look /></div>
    </>
  )
  const p = h.profile, run = h.run, where = p.countries.map(c => h.countries.find(x => x.code === c)?.name || c).concat(p.remote ? ["remote"] : []).join(", ")
  return (
    <>
      <Head title="Jobs" sub={<>{p.roles.join(", ")} in {where}{p.needsVisa ? ", with visa sponsorship" : ""}{run?.jobsAt && !on ? `. Jobs as of ${clock(run.jobsAt)}` : ""}</>}>
        {on ? <Button variant="destructive" onClick={stopFind}>Stop</Button> : <><Button variant="ghost" className="max-[720px]:-ml-5" onClick={() => set({ editing: true })}>Change search</Button><Button variant={jobs.length ? "bot" : "default"} onClick={() => void find()}><Icon name="search" />Find new jobs</Button></>}
      </Head>
      {on ? <div role="status" className="mx-7 mb-3 flex items-center gap-3 rounded-[12px] bg-selected px-4 py-2.5 max-[720px]:mx-4"><Face bot="scout" className="size-9" /><span className="tabular-nums">{run?.text}</span></div> : null}
      {!on && run?.state === "failed" ? <div className="mx-7 mb-3 max-[720px]:mx-4"><Problem action={<Button size="sm" variant="outline" onClick={() => void find()}>Try again</Button>}>{run.text}</Problem></div> : null}
      {jobs.length ? <Desk jobs={jobs} /> : on ? <Nothing face={<Face bot="scout" full className="h-40 w-36" />} title={`${scout} is looking`}>The first search downloads today's jobs, about 60 MB. Press Stop or Esc at any time.</Nothing>
        : run?.state === "failed" ? null
        : <Nothing face={<Face bot="scout" full className="h-40 w-36" />} title={run?.state === "stopped" ? "You stopped the search" : "You've been through them all"} actions={<Button onClick={() => void find()}>Find new jobs</Button>}>{run?.state === "stopped" ? "Nothing was changed." : "New jobs appear through the day. Look again later, or change your search."}</Nothing>}
    </>
  )
}

function Desk({ jobs }: { jobs: Job[] }) {
  const picked = useApp(s => s.picked)
  const at = Math.max(0, jobs.findIndex(j => j.id === picked)), job = jobs[at]
  const [open, setOpen] = React.useState(false)          // on a narrow window the details cover the list
  const [stamped, setStamped] = React.useState(""), [leaving, setLeaving] = React.useState(false)
  const sheet = React.useRef<HTMLDivElement>(null), list = React.useRef<HTMLUListElement>(null), busy = React.useRef(false)
  const pick = React.useCallback((i: number) => { const j = jobs[Math.max(0, Math.min(jobs.length - 1, i))]; if (j) set({ picked: j.id }) }, [jobs])

  const decide = React.useCallback(async (to: "approved" | "skipped") => {
    if (busy.current || !job) return                       // a double press must not decide the next job, which nobody has seen yet
    busy.current = true; setLeaving(true)
    const next = jobs[at + 1] || jobs[at - 1], calm = matchMedia("(prefers-reduced-motion: reduce)").matches, el = sheet.current
    if (el && !calm) {                                    // the stamp lands, then the sheet leaves towards where it went
      if (to === "approved") setStamped(job.id)
      await new Promise<void>(done => { gsap.timeline({ onComplete: done }).to(el, { x: to === "approved" ? -46 : 46, opacity: 0, duration: 0.2, ease: "power2.in", delay: to === "approved" ? 0.3 : 0 }) })
    }
    const ok = await move(job.id, to)
    if (ok && next) set({ picked: next.id })
    setStamped(""); if (el) { gsap.set(el, { clearProps: "all" }); if (!calm && ok) gsap.from(el, { y: 10, opacity: 0, duration: 0.22, ease: "power3.out" }) }
    busy.current = false; setLeaving(false)
    if (ok) requestAnimationFrame(() => (document.querySelector<HTMLElement>("[data-decide=approved]") || document.querySelector<HTMLElement>("main h1"))?.focus({ preventScroll: true }))
  }, [job, jobs, at])

  React.useEffect(() => { list.current?.querySelector("[aria-current=true]")?.scrollIntoView({ block: "nearest" }); sheet.current?.scrollTo({ top: 0 }) }, [job?.id])
  React.useEffect(() => {
    const on = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || document.querySelector("[role=dialog]") || (e.target as HTMLElement).closest("input,select,textarea")) return
      const k = e.key.toLowerCase()
      if (k === "j" || k === "arrowdown") { e.preventDefault(); pick(at + 1) } else if (k === "k" || k === "arrowup") { e.preventDefault(); pick(at - 1) }
      else if (k === "a") { e.preventDefault(); void decide("approved") } else if (k === "s") { e.preventDefault(); void decide("skipped") }
    }
    document.addEventListener("keydown", on); return () => document.removeEventListener("keydown", on)
  }, [at, pick, decide])
  if (!job) return null
  return (
    <div className="grid min-h-0 flex-1 grid-cols-[minmax(250px,34%)_minmax(0,1fr)] border-t border-line max-[860px]:grid-cols-1">
      <ul ref={list} aria-label="Jobs to decide on" className={cn("min-h-0 overflow-y-auto border-r border-line p-2 max-[860px]:border-r-0", open && "max-[860px]:hidden")}>
        {jobs.map((j, i) => (
          <li key={j.id}>
            <button type="button" data-job={j.id} aria-current={i === at} onClick={() => { pick(i); setOpen(true) }} className="row-link cursor-pointer px-3.5 py-3 hover:bg-paper-shade aria-[current=true]:bg-selected">
              <span className="block leading-snug font-semibold">{j.title}</span>
              <span className="block truncate text-[14px] text-quiet">{j.company}, {j.location || "place not stated"}</span>
              {j.offers && j.risk.level !== "high" ? <span className="mt-0.5 flex items-center gap-1.5 text-[13.5px] font-semibold text-good"><Icon name="check" size={14} />Says it sponsors visas</span> : null}
              {j.risk.level === "high" ? <span className="text-[13.5px] font-semibold text-bad">Looks like a scam</span> : j.have.length ? <span className="text-[13.5px] text-quiet">{j.have.length} of {j.have.length + j.lack.length} skills in your resume</span> : null}
            </button>
          </li>
        ))}
      </ul>
      <article ref={sheet} aria-label={`${job.title} at ${job.company}`} className={cn("relative min-h-0 overflow-y-auto", !open && "max-[860px]:hidden")}>
        <div className="sticky top-0 z-10 flex items-center gap-2 bg-paper px-6 pt-4 pb-3 max-[720px]:px-4">
          <Button variant="ghost" size="sm" className="-ml-3.5 hidden max-[860px]:inline-flex" onClick={() => setOpen(false)}>All jobs</Button>
          <Button data-decide="approved" disabled={leaving} onClick={() => void decide("approved")}>Approve <kbd aria-hidden className="rounded-[6px] bg-white/45 px-1.5 py-0.5 font-sans text-[12px] font-semibold">A</kbd></Button>
          <Button data-decide="skipped" variant="outline" disabled={leaving} onClick={() => void decide("skipped")}>Skip <kbd aria-hidden className="rounded-[6px] bg-[rgb(120_105_80/.18)] px-1.5 py-0.5 font-sans text-[12px] font-semibold">S</kbd></Button>
          <span className="ml-auto text-[13.5px] text-quiet tabular-nums">{at + 1} of {jobs.length}</span>
        </div>
        <JobSheet job={job} />
        {stamped === job.id ? <div aria-hidden className="pointer-events-none absolute top-24 right-10 animate-in duration-200 zoom-in-150 fade-in"><Stamp text="Approved" ink="green" w={210} tilt={-9} /></div> : null}
      </article>
    </div>
  )
}

const HIDE = new Set(["Company", "Open", "Language", "Posted"])
export function JobSheet({ job }: { job: Job }) {
  const checks = job.checks.filter(c => !HIDE.has(c.gate) && c.value && c.value !== "None found" && c.value !== "Not stated" && c.value !== "Not stated in title" && c.value !== "No restriction stated")
  const v = job.visaSays, rest = checks.filter(c => c.gate !== "Visa sponsorship")
  const facts = [job.location, job.workMode ? { remote: "Remote", hybrid: "Hybrid", onsite: "On site" }[job.workMode] || "" : "", job.salary, ago(job.postedAt)].filter(Boolean)
  return (
    <div className="flex max-w-[680px] flex-col gap-5 px-6 pt-1 pb-10 max-[720px]:px-4">
      <div><h2 className="text-[24px] leading-tight font-bold">{job.title}</h2><p className="mt-1 text-[16.5px]">{job.company}</p><p className="mt-1 flex flex-wrap gap-x-4 text-[14.5px] text-quiet">{facts.map(f => <span key={f}>{f}</span>)}</p></div>
      {job.risk.level !== "ok" ? <Problem><b className="font-semibold">{job.risk.level === "high" ? "This looks like a scam." : "Check this one."}</b> {job.risk.reasons.map(r => r.why).join(" ")} <Said>{job.risk.reasons[0]?.quote}</Said></Problem> : null}
      {job.have.length || job.lack.length ? (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
          {job.have.length ? <><dt className="flex items-center gap-1.5 font-semibold text-good"><Icon name="check" size={16} />In your resume</dt><dd>{job.have.join(", ")}</dd></> : null}
          {job.lack.length ? <><dt className="font-semibold">Not in your resume</dt><dd>{job.lack.join(", ")}</dd></> : null}
        </dl>
      ) : null}
      {v.says || v.records.length ? (
        <section aria-label="Visa sponsorship" className={cn("rounded-[16px] px-5 py-4", job.offers ? "bg-(--app-board)" : "bg-paper-shade")}>
          <h3 className="mb-2 text-[18px] font-bold">Visa sponsorship</h3>
          <dl className="grid grid-cols-[132px_1fr] gap-x-3 gap-y-2.5 max-[560px]:grid-cols-1 max-[560px]:gap-y-1">
            <dt className="text-[14.5px] text-quiet">This posting</dt>
            <dd>{v.says || "Doesn't mention sponsorship. Ask before you count on it."}{v.quote ? <span className="mt-0.5 block text-[14.5px]"><Said>{v.quote}</Said>{v.readOn ? <span className="text-quiet"> Read on {day(v.readOn)}.</span> : null}</span> : null}</dd>
            {v.records.length ? <><dt className="text-[14.5px] text-quiet">Public records</dt><dd>{v.records.map(r => <span key={r} className="block">{r}</span>)}<span className="mt-0.5 block text-[13.5px] text-quiet">A record shows what the employer may do, not what it will do for this job.</span></dd></> : null}
          </dl>
        </section>
      ) : null}
      <section>
        <h3 className="mb-2 text-[18px] font-bold">Why it's here</h3>
        <ul className="flex flex-col gap-3">
          {rest.map(c => (
            <li key={c.gate} className="grid grid-cols-[132px_1fr] gap-3 max-[560px]:grid-cols-1 max-[560px]:gap-0">
              <span className="text-[14.5px] text-quiet">{c.gate === "Role" ? "Job title" : c.gate}</span>
              <span className="min-w-0">{c.gate === "Role" ? "Matches what you asked for" : c.value}{c.quote && c.quote !== c.value && c.quote !== job.location && c.quote !== job.title ? <span className="mt-0.5 block text-[14.5px]"><Said>{c.quote}</Said></span> : null}</span>
            </li>
          ))}
        </ul>
      </section>
      {job.brief?.about ? <section><h3 className="mb-1 text-[18px] font-bold">About them</h3><p className="text-pretty">{job.brief.about}</p></section> : null}
      <p className="text-[13.5px] text-quiet">Found on {job.source || "the employer's career page"}. The marked words are quoted from the posting or the official sponsor register.</p>
    </div>
  )
}
