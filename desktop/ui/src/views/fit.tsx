/* A resume for one job, from the person's own lines. Every line says what happened to it, and nothing is used until they press. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Stamp } from "@/components/ui/stamp"
import { LinkButton, Said } from "@/app/bits"
import { Paper } from "@/app/talk"
import { must } from "@/lib/api"
import { oops, say, useApp, type Job } from "@/lib/store"
import { cn } from "@/lib/utils"

interface Line { id: string; part: string; head: string; text: string; was: string; up: number; off: boolean; hits: string[]; yours: boolean; sorted: boolean; flat: boolean; idea: { text: string; new: string[] } | null }
interface Fit { state: "none" | "draft" | "used"; top: string[]; rows: Line[]; have: string[]; lack: string[]; moved: number; tried: { was: string; text: string; why: string }[]; ai: string; file: string; asked?: { ok: number; no: number } }

/** The new words in a suggestion, marked, so the person sees at once what they would be saying. */
const Marked = ({ text, words }: { text: string; words: string[] }) => <>{text.split(/(\s+)/).map((w, i) => words.includes(w.toLowerCase().replace(/[^a-z'+#-]/g, "")) ? <mark key={i} className="said">{w}</mark> : w)}</>

export function FitCard({ job, className }: { job: Job; className?: string }) {
  const name = useApp(s => s.hunt?.resume?.name), [f, setF] = React.useState<Fit | null>(null), [busy, setBusy] = React.useState(""), [open, setOpen] = React.useState(false), [adding, setAdding] = React.useState("")
  React.useEffect(() => { let on = true; must<{ fit: Fit }>("GET", `/v1/fit?job=${encodeURIComponent(job.id)}`).then(r => { if (on) setF(r.fit) }).catch(() => {}); return () => { on = false } }, [job.id, name])
  if (!f || !name) return null
  const act = async (what: string, more: object = {}, word = what) => {
    setBusy(word)
    try { const r = await must<{ fit: Fit }>("POST", "/v1/fit/" + what, { job: job.id, ...more }); setF(r.fit); return r.fit } catch (e) { oops(e); return null } finally { setBusy("") }
  }
  if (f.state === "none") return (
    <Paper label="Your resume for this job" className={className}><h3 className="mb-1 text-[21px] font-bold">Fit your resume to this job?</h3>
      <p className="mb-4 text-quiet">I put your lines that answer this posting first, and show you what it asks for that you don't mention. I add nothing. Your own file stays as it is.</p>
      <Button variant="bot" disabled={!!busy} onClick={() => void act("make").then(x => x && setOpen(true))}>{busy ? "Reading the posting…" : "Fit my resume"}</Button></Paper>
  )
  const used = f.state === "used", ideas = f.rows.filter(r => r.idea).length, all = f.have.length + f.lack.length
  const heads = f.rows.filter((r, i) => !r.flat && r.head && f.rows.findIndex(x => x.head === r.head) === i)
  return (
    <Paper label="Your resume for this job" className={className}>
      <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0 flex-1 basis-[260px]"><h3 className="mb-1 text-[21px] font-bold">{used ? "This job gets its own resume" : "Your resume for this job"}</h3>
        <p className="text-quiet">{f.moved ? `${f.moved} ${f.moved === 1 ? "line" : "lines"} moved up. ` : ""}{all ? `It shows ${f.have.length} of the ${all} things this job asks for.` : "This posting names no skills to compare."}</p></div>
        {used ? <Stamp text="Ready" ink="green" className="shrink-0" /> : null}</div>
      {f.lack.length && !used ? <div className="mt-4"><h4 className="text-[14px] font-semibold text-quiet">Asked for, and not in your resume</h4>
        <ul className="mt-2 flex flex-wrap gap-2">{f.lack.map(t => <li key={t}><button type="button" className={cn("rounded-[8px] border border-line px-2.5 py-1 text-[14.5px] hover:bg-paper-shade", adding === t && "bg-selected")} aria-pressed={adding === t} onClick={() => setAdding(adding === t ? "" : t)}>{t}</button></li>)}</ul>
        {adding && heads.length ? <AddLine key={adding} what={adding} heads={heads} busy={!!busy} onAdd={async (line, text) => { if (await act("add", { line, text }, "adding")) { setAdding(""); say("Added. I'll offer that line for other jobs too.") } }} /> : <p className="mt-2 text-[14px] text-quiet">If you have one of these, press it and say how. If you don't, leave it.</p>}</div> : null}
      <details className="mt-4" open={open} onToggle={e => setOpen(e.currentTarget.open)}><summary className="w-fit cursor-pointer font-medium">{ideas ? `See every line, with ${ideas} ${ideas === 1 ? "suggestion" : "suggestions"}` : "See every line"}</summary>
        <div className="mt-1">{f.rows.map((r, i) => <React.Fragment key={r.id}>
          {r.part !== f.rows[i - 1]?.part ? <h4 className="mt-5 mb-1 text-[14px] font-semibold text-quiet">{r.part}</h4> : null}
          {r.head && r.head !== f.rows[i - 1]?.head ? <p className="mt-3 mb-1.5 font-semibold text-pretty">{r.head}</p> : null}
          <div data-line={r.id} className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 border-t border-line py-2.5">
            <div className="min-w-0"><p className={cn("text-pretty", r.off && "text-quiet line-through")}>{r.text}</p>
              <p className="flex flex-wrap gap-x-3 text-[13.5px] text-quiet">{r.off ? <span>Left out for this job</span> : <>{r.up && !r.yours ? <span>Moved up {r.up}</span> : null}{r.yours ? <span>You added this</span> : null}{r.sorted ? <span>The skills it asks for come first</span> : null}{r.was && !r.sorted ? <span>Your words were: <Said>{r.was}</Said></span> : null}{r.hits.length && !r.sorted ? <span>Answers: {r.hits.join(", ")}</span> : null}</>}</p></div>
            {used ? null : r.yours ? <LinkButton className="text-[14px]" onClick={() => void act("forget", { line: r.id })}>Remove</LinkButton> : r.was && !r.sorted ? <LinkButton className="text-[14px]" onClick={() => void act("line", { line: r.id, do: "back" })}>Use my words</LinkButton>
              : <LinkButton className="text-[14px]" aria-label={`${r.off ? "Put back" : "Leave out"}: ${r.text.slice(0, 60)}`} onClick={() => void act("line", { line: r.id, do: r.off ? "in" : "out" })}>{r.off ? "Put back" : "Leave out"}</LinkButton>}
            {r.idea && !r.off && !used ? <div className="col-span-full mt-2 rounded-[14px] bg-selected px-4 py-3 text-ink" data-idea><p className="text-pretty"><Marked text={r.idea.text} words={r.idea.new} /></p>
                {r.idea.new.length ? <p className="mt-1 text-[14px]">New here: {r.idea.new.join(", ")}. Take it only if that's true.</p> : null}
                <div className="mt-2.5 flex flex-wrap gap-2"><Button size="sm" variant="bot" disabled={!!busy} onClick={() => void act("line", { line: r.id, do: "take" })}>Use these words</Button><Button size="sm" variant="outline" disabled={!!busy} onClick={() => void act("line", { line: r.id, do: "no" })}>Keep mine</Button></div></div> : null}
          </div></React.Fragment>)}</div></details>
      {f.tried.length && !used ? <details className="mt-3"><summary className="w-fit cursor-pointer font-medium">{f.tried.length} {f.tried.length === 1 ? "suggestion" : "suggestions"} thrown away</summary><ul className="mt-2">{f.tried.map((t, i) => <li key={i} className="border-t border-line py-2.5"><span className="line-through">{t.text}</span><span className="block text-[14px] text-quiet">Because {t.why}.</span></li>)}</ul></details> : null}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        {used ? <><Button variant="outline" onClick={() => void must("POST", "/v1/fit/open", { job: job.id }).catch(oops)}><Icon name="paperclip" />See the PDF</Button><Button variant="ghost" disabled={!!busy} onClick={() => void act("make").then(x => x && setOpen(true))}>Start again</Button></>
          : <><Button variant="bot" disabled={!!busy} onClick={() => void act("use").then(x => x && (setOpen(false), say(`I'll attach it to your application to ${job.company}.`)))}>{busy === "use" ? "Making the PDF…" : "Use this for this job"}</Button>
            {f.ai ? <Button variant="outline" disabled={!!busy} onClick={() => void act("reword").then(x => { if (x?.asked) { setOpen(true); say(x.asked.ok ? `${x.asked.ok} to look at. Nothing changes until you choose.` : "Nothing better came back. Your words stay.") } })}>{busy === "reword" ? "Asking…" : "Suggest other words"}</Button> : null}</>}
        <Button variant="ghost" disabled={!!busy} onClick={() => void act("drop")}>Use my own file</Button></div>
      {f.ai && !used ? <p className="mt-3 text-[13.5px] text-quiet">Suggesting sends this posting and up to 12 of your lines to your AI provider, without your email or phone number. I throw away anything that says more than you did.</p> : null}
    </Paper>
  )
}

/* It is a sheet of paper itself, so the helper doesn't put it in a second bubble. */
FitCard.sheet = true

function AddLine({ what, heads, busy, onAdd }: { what: string; heads: Line[]; busy: boolean; onAdd: (line: string, text: string) => void }) {
  const [text, setText] = React.useState(""), [at, setAt] = React.useState(heads[0].id)
  return (
    <form className="mt-3 grid gap-3 rounded-[14px] bg-paper-shade p-4" onSubmit={e => { e.preventDefault(); onAdd(at, text) }}>
      <label className="grid gap-1.5"><span className="font-medium">How did you use {what}? One line, the way it happened.</span><Input autoFocus value={text} maxLength={300} onChange={e => setText(e.target.value)} /></label>
      <label className="grid gap-1.5"><span className="font-medium">Where was that?</span><NativeSelect className="w-full min-w-0 [&_select]:truncate" value={at} onChange={e => setAt(e.target.value)}>{heads.map(h => <NativeSelectOption key={h.id} value={h.id}>{h.head}</NativeSelectOption>)}</NativeSelect></label>
      <Button type="submit" size="sm" variant="bot" className="justify-self-start" disabled={busy || text.trim().length < 8}>Add this line</Button>
    </form>
  )
}
