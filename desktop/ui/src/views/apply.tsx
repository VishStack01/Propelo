/* One application, told as it happens. Nothing here pretends: a line appears only when the local service says it is so. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Stamp } from "@/components/ui/stamp"
import { Textarea } from "@/components/ui/textarea"
import { LinkButton, Said } from "@/app/bits"
import { Mic } from "@/app/mic"
import { join } from "@/lib/mic"
import { Board, Note, Paper, Says, You } from "@/app/talk"
import { DetailsForm, ResumePicker } from "@/views/me"
import { applyDo, applyDraft, go, move, openJob, useApp, type ApplyRun, type Draft, type Job, type Read, type Row } from "@/lib/store"
import { clock, day, inside } from "@/lib/words"

const n = (k: number, one: string, many = one + "s") => `${k} ${k === 1 ? one : many}`
const shown = (r: Row) => r.type === "file" ? r.file || "" : r.type === "checkbox" ? (r.value ? "Ticked" : "Not ticked") : Array.isArray(r.value) ? r.value.join(", ") : String(r.value ?? "")
const open = (run: ApplyRun | null) => run?.state === "asking" ? run.rows.find(r => r.state === "ask" || r.state === "look") : undefined
const country = (code: string, all: { code: string; name: string }[] | undefined) => inside(all?.find(c => c.code === code)?.name || code)
const HAND: Record<string, string> = { private: "A private number. I never fill these in.", consent: "Agreeing to something is yours to do.", refused: "The form didn't keep my answer. Type it in yourself." }
const Ask = ({ children }: { children: React.ReactNode }) => <p className="text-[16.5px] leading-snug font-semibold text-pretty">{children}</p>

export function Thread({ job, run }: { job: Job; run: ApplyRun | null }) {
  const me = useApp(s => s.me)!, places = useApp(s => s.hunt?.countries), a = job.apply, q = open(run), rows = run?.rows || []
  const visa = job.visaSays, did = job.stage !== "approved", waiting = !did && !run && a?.state !== "unsure"
  const mine = rows.filter(r => r.from === "You, just now"), hand = rows.filter(r => r.state === "hand" && !r.filled), known = rows.filter(r => r.state === "ok" && r.from !== "You, just now")
  const stamp = [job.stage, a?.state, run?.state, q?.id, mine.length, me.saved, me.resume, run?.bad?.length, job.openedAt].join()
  return (
    <Board stamp={stamp}>
      <Says bot="scout">
        <>I found this on {job.source ? job.source.replace(/ \(.*/, "") : `${job.company}'s career page`}.</>
        {visa.says ? <>{visa.says}{visa.quote ? <>: <Said>{visa.quote}</Said>{visa.readOn ? <span className="text-[14px] text-quiet"> Read on {day(visa.readOn)}.</span> : null}</> : "."}</> : visa.records.length ? <>The posting doesn't mention sponsorship. {visa.records.join(". ")}.</> : null}
      </Says>
      {job.approvedAt ? <You>I want this one</You> : null}

      {waiting && !me.why && !job.openedAt ? <Says bot="tailor">
        {a?.state === "notsent" ? <>We stopped here before, and nothing was sent. We can start again whenever you like.</>
          : <>I'll open {job.company}'s form in a separate Chrome window and read its questions. You see every answer first, and nothing is sent until you say so.</>}
        {!me.saved ? <Paper label="Your details"><h3 className="mb-1 text-[21px] font-bold">First, a few details</h3><p className="mb-4 text-quiet">Every form asks for these. You do this once.</p><DetailsForm short /></Paper> : !me.resume ? <>Forms ask for your resume as a file. Add it and I'll attach it for you.</> : null}
      </Says> : null}
      {waiting && me.why && !job.openedAt ? <Says bot="tailor"><>{me.why}</><>You can still open the application and fill it in yourself. I'll keep track of it.</></Says> : null}
      {waiting && job.openedAt ? <Says bot="tailor" when={clock(job.openedAt)}><>I opened it in your browser. Did you send it?</></Says> : null}

      {!did && job.today && (run || a) ? <Today r={job.today} readOn={visa.readOn} /> : null}
      {run?.state === "opening" ? <Says bot="tailor"><Note title={run.today ? `Reading ${job.company}'s form` : "Reading the whole posting first"} stamp="Reading" ink="ink">{run.today ? "Nothing is being typed." : "To see who may apply, in their own words."}</Note></Says> : null}
      {rows.length ? <Says bot="tailor"><>I've read the form on {run!.host}. {n(rows.length, "question")}{known.length ? `, and I know ${known.length} of them` : ""}.</>{q || mine.length ? <>{q ? "The rest is quick. I'll ask one at a time." : "You answered the rest."}</> : null}</Says> : null}
      {mine.map(r => <React.Fragment key={r.id}><Says bot="tailor"><>{r.label}</></Says><You>{r.type === "checkbox" ? (r.value ? "I agree" : "No, leave it empty") : shown(r)}</You></React.Fragment>)}
      {q ? <Question key={q.id} q={q} job={job} place={country(q.country, places)} left={run!.left} /> : null}

      {run?.state === "asking" && !q ? <Says bot="tailor"><>{run.can ? "That's everything. This is exactly what I'll send, so check it." : "That's everything I can put in. Check it before I type it in."}</><Answers rows={rows} can /></Says> : null}
      {run?.state === "filling" ? <Says bot="tailor"><Note title={`Typing your answers into ${job.company}'s form`} stamp="Typing" ink="ink" value={run.done} max={run.total}><span className="tabular-nums">{run.done} of {run.total}</span></Note></Says> : null}
      {run?.state === "yours" ? <Says bot="tailor">
        {run.no ? <><b className="font-semibold">I haven't sent it.</b> {run.no}</> : null}
        {run.sending ? <Note title={`Sending it to ${job.company}`} stamp="Sending" ink="ink">I read the form once more, press {run.button ? <Said>{run.button}</Said> : "its button"} once, and wait for their answer.</Note>
        : run.pressed ? <Note title="I pressed Submit" stamp="Not sure" ink="red">{run.pressed}</Note>
        : <Note title={run.hold ? "It's filled in" : "It's filled in. Shall I send it?"} stamp={run.hold ? "Your turn" : "Ready"} ink={run.hold ? "red" : "green"} value={run.done} max={run.done + hand.length}>
          <p>{run.hold || (run.button ? <>One yes sends exactly what's below, once. You can still change anything in the Chrome window first.</> : "Checking the form once more.")}</p>
          {hand.length ? <ul className="mt-3 flex flex-col gap-2.5" aria-label="Yours to do in the form">{hand.map(r => <li key={r.id} className="flex gap-2.5"><i aria-hidden className="mt-1.5 size-3.5 shrink-0 rounded-[4px] border-[1.5px] border-current" /><span><b className="font-semibold">{r.label}</b><br /><span className="text-[14.5px]">{HAND[r.topic] || (r.type === "file" ? "Attach this one yourself." : "Pick the answer in the form.")}{r.topic === "refused" && r.value ? <> It was: <Said>{shown(r)}</Said></> : null}</span></span></li>)}</ul> : null}
        </Note>}
        {run.bad?.length ? <><b className="font-semibold">The form won't send yet.</b> It marks: {run.bad.map(b => b.replace(/\s*[*✱]\s*$/, "")).join(", ")}.</> : run.hold || run.sending ? <span className="flex items-center gap-3"><i aria-hidden className="pulse" />I'm watching for {job.company}'s confirmation.</span> : null}
        <Paper><details open={!run.hold && !run.sending}><summary className="w-fit cursor-pointer font-medium">What's in the form now</summary><div className="mt-3"><Answers rows={rows} bare /></div></details></Paper>
      </Says> : null}
      {run?.state === "stuck" ? <Says bot="tailor"><><b className="font-semibold">{run.why === "closed" ? "I think this one is gone." : run.why === "doubt" ? "Have a look at this first." : "I need a hand."}</b> {run.say}</></Says> : null}
      {!did && (run?.state === "unsure" || !run && a?.state === "unsure") ? <Says bot="tracker"><Note title="I couldn't confirm it" stamp="Not sure" ink="red">{run?.say || a?.say} Look for a confirmation email too. I won't fill this one in again until I know, so it can't go twice.</Note></Says> : null}

      {did ? <Sent job={job} /> : null}
    </Board>
  )
}

/** What the posting said about who can apply when it was read again, before the form was opened. */
function Today({ r, readOn }: { r: Read; readOn: string }) {
  if (r.state === "no" || r.state === "gone") return null                    // said where the decision is
  return (
    <Says bot="gatekeeper" when={clock(r.at)}>
      {r.state === "unread" ? <>I couldn't read the posting again just now, so this goes by what it said{readOn ? ` on ${day(readOn)}` : " when I found it"}.</> : <>I read the whole posting again. Nothing in it rules you out.</>}
      {r.said.length ? <><p>What it says about who can apply:</p><ul className="mt-1.5 flex flex-col gap-1.5">{r.said.map(s => <li key={s}><Said>{s}</Said></li>)}</ul></> : null}
    </Says>
  )
}

function Question({ q, job, place, left }: { q: Row; job: Job; place: string; left: number }) {
  if (q.topic === "rights" && q.both) return <Says bot="gatekeeper"><>{job.company} asks about work and visas. That depends on the country, so I ask you instead of guessing. Two short questions about {place}, and I'll remember what you say.</></Says>
  if (q.type === "checkbox") return <Says bot="tailor"><><p>They ask you to agree to this. These are their words, and the answer is yours:</p><p className="mt-1.5 text-[16.5px] leading-snug font-semibold text-pretty">{q.label}</p></></Says>
  if (q.topic === "resume") return <Says bot="tailor"><Ask>This form wants your resume as a file. Which one should I attach?</Ask></Says>
  return (
    <Says bot={q.topic === "rights" ? "gatekeeper" : "tailor"}>
      <><Ask>{q.label}</Ask>{q.topic === "rights" ? <p className="mt-1 text-[14.5px] text-quiet">The wording is their own, so read it closely.</p> : q.state === "look" ? <p className="mt-1.5">I'd put <Said>{shown(q)}</Said>. Is that right?</p> : null}{left > 1 ? <p className="mt-1 text-[14px] text-quiet">{n(left - 1, "more question")} after this</p> : null}</>
    </Says>
  )
}

/** Everything that goes into the form, with where it came from. */
function Answers({ rows, can, bare, className }: { rows: Row[]; can?: boolean; bare?: boolean; className?: string }) {
  const part = (title: string, list: Row[], line: (r: Row) => React.ReactNode) => list.length ? (
    <section className="[&+section]:mt-5"><h3 className="mb-1 font-sans! text-[14px] font-semibold tracking-normal! text-quiet">{title}</h3><ul>{list.map(r => (
      <li key={r.id} data-answer={r.label} className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 border-t border-line py-2.5"><div className="min-w-0"><div className="text-[14px] text-quiet">{r.label}</div>{line(r)}</div>
        {can && (r.type === "checkbox" || !["private", "consent"].includes(r.topic)) && !["file", "many"].includes(r.type) ? <LinkButton className="mt-0.5 text-[14px]" aria-label={`Change the answer to ${r.label}`} onClick={() => void applyDo("change", { key: r.id })}>{r.state === "blank" ? "Answer" : "Change"}</LinkButton> : null}</li>))}</ul></section>
  ) : null
  const body = <>
    {part(can ? "I'll type in" : "Filled in", rows.filter(r => r.state === "ok"), r => <div className="font-medium break-words whitespace-pre-wrap">{shown(r)}<span className="block text-[13.5px] font-normal text-quiet">{r.from}{r.why ? `. ${r.why}` : ""}</span></div>)}
    {part("Yours to do in the form", rows.filter(r => r.state === "hand"), r => <div>{r.filled ? "Done. I can see something is there, not what it is." : HAND[r.topic] || "Pick the answer in the form."}</div>)}
    {part("Already chosen by the form", rows.filter(r => r.state === "blank" && r.value), r => <div className="font-medium">{shown(r)}</div>)}
    {part("Left blank, because the form lets you", rows.filter(r => r.state === "blank" && !r.value), () => null)}
  </>
  return bare ? body : <Paper label="What goes into the form" className={className}>{body}</Paper>
}
Answers.sheet = true

function Sent({ job }: { job: Job }) {
  const a = job.apply, sure = a?.state === "sent", next = job.followUps?.find(f => !f.done)?.due
  return (
    <>
      <Says bot="tracker" when={clock(a?.at || job.appliedAt)}>
        {sure ? <Paper className="flex! flex-wrap items-center justify-between gap-4"><div className="min-w-0 flex-1 basis-[240px]"><b className="text-[17px] font-semibold">{job.company} has your application.</b><p className="mt-1">Their page said <Said>{a!.line}</Said></p></div><Stamp text="Sent" sub={day(a!.at)} ink="green" w={132} h={62} tilt={-7} className="shrink-0 animate-in duration-200 zoom-in-150 fade-in" /></Paper>
          : <>Noted: you applied on {day(job.appliedAt)}. That's your word for it. I haven't seen a confirmation.</>}
        {sure && a!.pressed ? <>You said yes, and I pressed Submit once at {clock(a!.pressed)}.</> : null}
        {a?.record?.length ? <Paper><details><summary className="w-fit cursor-pointer font-medium">Exactly what was in the form</summary><dl className="mt-3">{a.record.filter(r => r.value).map(r => <div key={r.label} className="border-t border-line py-2.5"><dt className="text-[14px] text-quiet">{r.label}</dt><dd className="font-medium break-words whitespace-pre-wrap">{r.value}</dd></div>)}</dl></details></Paper> : null}
        {job.stage === "applied" ? <>{next ? `If you hear nothing, I'll remind you to follow up on ${day(next)}.` : "I'll remind you when it's time to follow up."}</> : null}
      </Says>
      {(job.timeline || []).filter(t => ["interview", "offer", "rejected"].includes(t.event)).map((t, i) => <You key={i}>{t.event === "interview" ? "I have an interview" : t.event === "offer" ? "I have an offer" : "They turned me down"}</You>)}
      {job.stage === "interview" ? <Says bot="coach"><>Well done. Let's practise with the questions your own resume raises.</></Says> : job.stage === "offer" ? <Says bot="analyst"><>Congratulations. I can check the pay against what the visa rules need.</></Says> : job.stage === "rejected" ? <Says bot="tracker"><>Sorry. It's kept here in case they come back.</></Says> : null}
    </>
  )
}

/* ---- the tray: the one place to act */
const Bottom = ({ children, note }: { children: React.ReactNode; note?: React.ReactNode }) => <div className="tray relative z-10 px-6 py-4 max-[720px]:px-4" data-slot="tray"><div className="mx-auto flex max-w-[732px] flex-wrap items-center gap-x-3 gap-y-3">{children}{note ? <div className="basis-full text-[13.5px] text-quiet">{note}</div> : null}</div></div>

export function Tray({ job, run }: { job: Job; run: ApplyRun | null }) {
  const me = useApp(s => s.me)!, other = useApp(s => s.run), q = open(run)
  const stop = <Button variant="ghost" onClick={() => void applyDo("stop")}>Stop</Button>
  if (!run && job.stage === "approved" && job.apply?.state === "unsure" || run?.state === "unsure") return <Bottom><Button onClick={() => void applyDo("said", { id: job.id, sent: true })}>Yes, it went through</Button><Button variant="outline" onClick={() => void applyDo("said", { id: job.id, sent: false })}>No, I didn't send it</Button></Bottom>
  if (run?.state === "opening" || run?.state === "filling") return <Bottom><Button variant="destructive" onClick={() => void applyDo("stop")}>Stop</Button><span className="text-quiet">{run.state === "filling" ? "Nothing is sent while I'm typing." : "This can take a few seconds."}</span></Bottom>
  if (run?.state === "stuck") return run.why === "doubt" || run.why === "closed" ? <Bottom><Button onClick={async () => { await applyDo("stop"); await move(job.id, "skipped") }}>Skip this job</Button>{["no", "gone"].includes(run.today?.state || "") ? <Button variant="outline" onClick={() => void applyDo("start", { id: job.id, anyway: true })}>{run.why === "doubt" ? "Apply anyway" : "Open it anyway"}</Button> : <Button variant="outline" onClick={() => void applyDo("again")}>Look again</Button>}{run.why === "doubt" ? stop : null}</Bottom>
    : run.why === "refused" ? <Bottom><Button onClick={async () => { await applyDo("stop"); await openJob(job.id) }}>I'll do it myself</Button>{stop}</Bottom>
    : <Bottom><Button onClick={() => void applyDo("again")}>Look again</Button>{run.why !== "chrome" ? <Button variant="outline" onClick={() => void applyDo("show")}>Show me the window</Button> : null}{stop}</Bottom>
  if (run?.state === "yours") return !run.hold && run.button && !run.sending ? <Bottom note={`I press "${run.button}" once, for exactly what's listed above.`}><Button size="lg" onClick={() => void applyDo("send", { seal: run.seal })}>Send it to {job.company}</Button><Button variant="outline" onClick={() => void applyDo("show")}>Show me the form</Button>{stop}</Bottom>
    : <Bottom><Button onClick={() => void applyDo("show")}>Show me the form</Button>{stop}</Bottom>
  if (run && q) return <Bottom><Reply key={q.id + q.state} q={q} stop={stop} /></Bottom>
  if (run) return run.can ? <Bottom note="Your yes covers exactly this, once. If the form turns out any different, I stop and ask."><Button size="lg" onClick={() => void applyDo("fill", { seal: run.seal, send: true })}>Fill it in and send</Button><Button variant="outline" onClick={() => void applyDo("fill", { seal: run.seal })}>Only fill it in</Button>{stop}</Bottom>
    : <Bottom note="Typing it in doesn't send it."><Button size="lg" onClick={() => void applyDo("fill", { seal: run.seal })}>Fill in the form</Button>{stop}</Bottom>
  if (job.stage === "approved") {
    const byHand = <Button variant={me.why ? "default" : "outline"} onClick={() => void openJob(job.id)}>{job.openedAt ? "Open it again" : "I'll do it myself"}</Button>
    if (job.openedAt && !job.apply) return <Bottom><Button onClick={() => void move(job.id, "applied")}>I applied</Button>{byHand}</Bottom>
    if (me.why) return <Bottom>{byHand}</Bottom>
    if (!me.saved) return <Bottom note="Save your details above and we can start."><Button disabled>Start the application</Button>{byHand}</Bottom>
    if (!me.resume) return <Bottom><ResumePicker variant="default" />{byHand}</Bottom>
    const busy = other && !["stuck", "unsure"].includes(other.state)
    return <Bottom note={busy ? `Finish your application to ${other!.company} first.` : undefined}><Button size="lg" disabled={!!busy} onClick={() => void applyDo("start", { id: job.id })}>Start the application</Button>{byHand}</Bottom>
  }
  if (job.stage === "applied") return <Bottom><span className="mr-1 font-medium">Any news?</span><Button variant="bot" onClick={() => void move(job.id, "interview")}>I have an interview</Button><Button variant="outline" onClick={() => void move(job.id, "rejected")}>They turned me down</Button><Button variant="outline" onClick={() => void move(job.id, "offer")}>I have an offer</Button></Bottom>
  if (job.stage === "interview") return <Bottom><Button onClick={() => go("team", { bot: "coach", task: "drill" })}>Practise</Button><Button variant="outline" onClick={() => void move(job.id, "offer")}>I have an offer</Button><Button variant="outline" onClick={() => void move(job.id, "rejected")}>They turned me down</Button></Bottom>
  if (job.stage === "offer") return <Bottom><Button onClick={() => go("team", { bot: "analyst", task: "offer" })}>Check the offer</Button></Bottom>
  return <Bottom><Button variant="outline" onClick={() => void move(job.id, "applied")}>They're back in touch</Button></Bottom>
}

function Reply({ q, stop }: { q: Row; stop: React.ReactNode }) {
  const places = useApp(s => s.hunt?.countries)
  const [v, setV] = React.useState(""), [other, setOther] = React.useState(false), [keep, setKeep] = React.useState(!q.once), [first, setFirst] = React.useState<boolean | null>(null)
  const [busy, setBusy] = React.useState(false), [tip, setTip] = React.useState<Draft | null>(null)
  const write = async () => { setBusy(true); const d = await applyDraft(q.id, v); setBusy(false); if (!d) return; setTip(d); if (d.text) setV(d.text); if (d.kind === "pay") setKeep(false); box.current?.querySelector<HTMLElement>("textarea,input")?.focus() }
  const box = React.useRef<HTMLDivElement>(null)
  React.useLayoutEffect(() => { box.current?.querySelector<HTMLElement>("textarea,input:not([type=checkbox]),select,button")?.focus({ preventScroll: true }) }, [other, first])
  const send = (value: string) => void applyDo("answer", { key: q.id, value, keep: keep && !q.once })
  const later = <Button variant="ghost" onClick={() => void applyDo("answer", { key: q.id, hand: true })}>I'll do it in the form</Button>
  const again = q.once ? null : <label className="flex cursor-pointer items-center gap-2.5 text-[14.5px]"><Checkbox checked={keep} onCheckedChange={x => setKeep(x === true)} />Use this answer on other forms</label>
  const row = "flex w-full flex-wrap items-center gap-x-3 gap-y-3"
  if (q.topic === "rights" && q.both) {
    const place = country(q.country, places), yes = (value: boolean) => first === null ? setFirst(value) : void applyDo("rights", { country: q.country, authorized: first, needs_sponsorship: value }, "PUT")
    return <div ref={box} className={row}><span className="basis-full text-[16.5px] font-semibold" aria-live="polite">{first === null ? `May you work in ${place} today?` : `Will you need an employer to sponsor you there, now or later?`}</span>
      <Button key={"y" + first} variant="bot" onClick={() => yes(true)}>Yes</Button><Button variant="bot" onClick={() => yes(false)}>No</Button>{first !== null ? <Button variant="ghost" onClick={() => setFirst(null)}>Back</Button> : later}<span className="ml-auto text-[13.5px] text-quiet">Question {first === null ? 1 : 2} of 2</span></div>
  }
  if (q.type === "checkbox") return <div ref={box} className={row}><Button variant="bot" onClick={() => void applyDo("answer", { key: q.id, value: true })}>I agree, tick it</Button>{q.required ? null : <Button variant="bot" onClick={() => void applyDo("answer", { key: q.id, value: false })}>No, leave it empty</Button>}{later}{stop}</div>
  if (q.topic === "resume") return <div ref={box} className={row}><ResumePicker variant="default">Choose the file</ResumePicker>{later}{stop}</div>
  if (q.state === "look" && !other) return <div ref={box} className={row}><Button onClick={() => send(String(q.value))}>Yes, that's right</Button><Button variant="outline" onClick={() => setOther(true)}>No, change it</Button>{again}</div>
  if (q.options.length && q.options.length <= 6 && q.options.every(o => o.length < 60)) return <div ref={box} className={row}>{q.options.map(o => <Button key={o} variant="bot" onClick={() => send(o)}>{o}</Button>)}{later}{again ? <div className="basis-full">{again}</div> : null}</div>
  const long = q.type === "textarea"
  return (
    <form className={row} onSubmit={e => { e.preventDefault(); if (v.trim()) send(v) }}>
      <div ref={box} className="flex min-w-0 flex-1 basis-[280px] items-end gap-3">
        {q.options.length ? <NativeSelect aria-label={q.label} value={v} onChange={e => setV(e.target.value)} className="w-full"><NativeSelectOption value="">Choose an answer</NativeSelectOption>{q.options.map(o => <NativeSelectOption key={o} value={o}>{o}</NativeSelectOption>)}</NativeSelect>
          : long ? <Textarea aria-label={q.label} value={v} onChange={e => setV(e.target.value)} maxLength={q.max || undefined} rows={3} className="max-h-[220px] w-full" /> : <Input aria-label={q.label} type={q.type === "date" || q.type === "number" ? q.type : "text"} value={v} onChange={e => setV(e.target.value)} maxLength={q.max || undefined} />}
        {long ? <Mic onText={t => { setV(x => join(x, t).slice(0, q.max || undefined)); box.current?.querySelector("textarea")?.focus() }} /> : null}
        <Button type="submit" disabled={!v.trim()} aria-label="Send this answer" className="gel-round size-11 shrink-0 p-0"><Icon name="arrow-up" size={20} /></Button>
      </div>
      {tip ? <p data-tip aria-live="polite" className="basis-full text-[14px] leading-[1.5] text-quiet">{tip.need ? tip.need : tip.kind === "pay" ? `${tip.why} It's a suggestion. Change it if you know better.`
        : `A draft from your resume and what you typed. Read it and make it yours before you send it.${tip.check.length ? ` I couldn't find ${tip.check.join(", ")} in what you gave me, so keep ${tip.check.length > 1 ? "them" : "it"} only if true.` : ""}${tip.stock.length ? ` It still says "${tip.stock.join('", "')}", which reads as written by a machine.` : ""}`}</p> : null}
      <div className="flex basis-full flex-wrap items-center gap-x-4 gap-y-2">
        {q.ai ? <Button type="button" variant="outline" data-draft disabled={busy} onClick={() => void write()}>{busy ? "Writing…" : q.ai === "pay" ? "Suggest a figure" : v.trim() && !tip?.text ? "Write it up from my notes" : tip?.text ? "Try again" : "Write a draft"}</Button> : null}
        {long ? <span className="text-[13.5px] text-quiet">{q.ai ? "Type a few notes first if you like. Nothing goes in the form until you send it." : "In your own words."}{q.max ? ` ${v.length} of ${q.max} characters.` : ""}</span> : again}<span className="ml-auto flex items-center">{later}{stop}</span></div>
    </form>
  )
}
