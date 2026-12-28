/* The first run: a resume, then four short pages it has already filled in, and "Your brief" beside them growing with every
   answer. Everything read off the resume is only a suggestion until the person presses Continue on it. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { LinkButton } from "@/app/bits"
import { Face } from "@/app/crew"
import { Note } from "@/app/talk"
import { asBase64, must } from "@/lib/api"
import { factsOf, type Facts } from "@/lib/resume"
import { find, get, load, say, set, useApp } from "@/lib/store"
import { inside, num } from "@/lib/words"
import { cn } from "@/lib/utils"
import { YesNo } from "@/views/me"

type Right = { authorized: boolean | null; needs: boolean | null }
interface Draft { step: number; me: Record<string, string>; home: string; countries: string[]; remote: boolean; rights: Record<string, Right>; roles: string[]; years: string; visa: boolean | null }
const NEW: Draft = { step: 0, me: {}, home: "", countries: [], remote: true, rights: {}, roles: [], years: "", visa: null }
const FIRST = ["GB", "US", "IE", "NL"]
const PAGES = [
  ["Start with your resume", "I read it on this computer and fill in the next pages from it. You check every one."],
  ["Is this you?", "Every application asks for these. Correct anything I read wrongly."],
  ["Where do you live?", "Forms ask for this, and it decides which remote jobs you can take."],
  ["Where can you work?", "Tick each country you'd take a job in. I use your two answers on forms, and never guess them."],
  ["What job are you looking for?", "Scout checks employers' own career pages for it."],
]
const WHO: [string, string, string, string?][] = [["first_name", "First name", "given-name"], ["last_name", "Last name", "family-name"], ["email", "Email", "email", "email"], ["phone", "Phone, with country code", "tel", "tel"], ["job_title", "Current job title (optional)", "organization-title"], ["company", "Current employer (optional)", "organization"]]
const HOME: [string, string, string][] = [["address", "Street address", "address-line1"], ["postcode", "Postcode or ZIP", "postal-code"]]
const needs = (d: Draft) => d.visa ?? d.countries.some(c => d.rights[c]?.needs === true)

export function Welcome() {
  const h = useApp(s => s.hunt)!, [d, setD] = React.useState<Draft>(() => ({ ...NEW, ...(h.welcome || {}) }))
  const [facts, setFacts] = React.useState<Facts | null>(null), [error, setError] = React.useState(""), [busy, setBusy] = React.useState(""), [saved, setSaved] = React.useState(!!h.welcome)
  const [role, setRole] = React.useState(""), title = React.useRef<HTMLHeadingElement>(null), last = React.useRef(JSON.stringify(d)), timer = React.useRef(0)
  const name = (c: string) => h.countries.find(x => x.code === c)?.name || c
  const change = (x: Partial<Draft>) => { setError(""); setD(o => ({ ...o, ...x })) }
  const keep = React.useCallback(async (x: Draft) => { const s = JSON.stringify(x); if (s === last.current) return; last.current = s; set({ hunt: { ...get().hunt!, welcome: x } }); try { await must("PUT", "/v1/hunt/welcome", { draft: x }); setSaved(true) } catch { last.current = "" } }, [])
  React.useEffect(() => { if (JSON.stringify(d) === last.current) return; setSaved(false); clearTimeout(timer.current); timer.current = window.setTimeout(() => void keep(d), 500); return () => clearTimeout(timer.current) }, [d, keep])
  const latest = React.useRef(d); latest.current = d
  React.useEffect(() => () => { if (!get().hunt?.profile) void keep(latest.current) }, [keep])                       // leaving for another screen keeps the last word typed
  React.useEffect(() => { if (h.resume) must("GET", "/v1/hunt/resume").then(r => setFacts(factsOf(r.text)), () => {}) }, [])
  const first = React.useRef(true)
  React.useEffect(() => { if (first.current) { first.current = false; return } title.current?.focus({ preventScroll: true }); document.querySelector("[data-welcome]")?.scrollTo({ top: 0 }) }, [d.step])

  async function take(f?: File | null) {
    if (!f || busy) return
    setError(""); setBusy("Reading your resume")
    try {
      if (f.size > 5e6) throw new Error("That resume is larger than 5 MB.")
      await must("PUT", "/v1/hunt/resume", { name: f.name, data: await asBase64(f) })
      const x = factsOf((await must("GET", "/v1/hunt/resume")).text)
      await load(); setFacts(x)
      // What the person already typed wins over what a file says.
      setD(o => ({ ...o, step: 1, me: { ...x.me, ...Object.fromEntries(Object.entries(o.me).filter(([, v]) => v)) }, years: o.years || (x.years === null ? "" : String(x.years)) }))
    } catch (e) { setError((e as Error).message) }
    setBusy("")
  }
  function next() {
    if (d.step === 1) {
      const miss = WHO.slice(0, 4).filter(([k]) => !d.me[k]?.trim()).map(([, l]) => l.split(",")[0].toLowerCase())
      if (miss.length) return setError(`Add your ${miss.join(", ")}, or press "Do this later".`)
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(d.me.email.trim())) return setError("That email address doesn't look right.")
    }
    if (d.step === 2 && !d.home) return setError("Choose the country you live in.")
    if (d.step === 3 && !d.countries.length && !d.remote) return setError("Choose at least one country, or turn on remote jobs.")
    change({ step: d.step + 1 })
  }
  const add = (r: string) => { const t = r.replace(/\s+/g, " ").trim().slice(0, 80); if (t && !d.roles.some(x => x.toLowerCase() === t.toLowerCase()) && d.roles.length < 10) change({ roles: [...d.roles, t] }); setRole("") }
  async function finish() {
    const typed = role.replace(/\s+/g, " ").trim(), roles = typed && !d.roles.includes(typed) ? [...d.roles, typed] : d.roles     // a title typed and not yet added still counts
    if (!roles.length) return setError("Add at least one job title.")
    if (!d.home) return change({ step: 2 })
    setBusy("Saving"); clearTimeout(timer.current)
    try {
      const me = WHO.slice(0, 4).every(([k]) => d.me[k]?.trim())
      if (me) await must("PUT", "/v1/apply/details", { ...get().me?.details, ...d.me, eeo: get().me?.eeo || "" })
      for (const c of d.countries) { const r = d.rights[c]; if (r && r.authorized !== null && r.needs !== null) await must("PUT", "/v1/apply/rights", { country: c, authorized: r.authorized, needs_sponsorship: r.needs }) }
      await must("PUT", "/v1/hunt/profile", { roles, home: d.home, years: d.years, countries: d.countries, remote: d.remote, needsVisa: needs(d) })
      last.current = JSON.stringify(d)
      await must("PUT", "/v1/hunt/welcome", { draft: null }).catch(() => {})
      set({ editing: false, view: "jobs" }); await load(); await find()
      if (!me) say("Add your details before your first application. They're under Applications.")
    } catch (e) { setError((e as Error).message); setBusy("") }
  }
  const later = () => change({ step: d.step + 1 })
  const tick = (label: string, on: boolean, set_: (v: boolean) => void) => <label key={label} className="flex min-h-10 cursor-pointer items-center gap-2.5 rounded-[10px] bg-paper-shade px-3.5 has-[[data-state=checked]]:bg-selected"><Checkbox checked={on} onCheckedChange={v => set_(v === true)} />{label}</label>
  const line = ([k, label, auto, type]: [string, string, string, string?]) => <Field key={k}><FieldLabel htmlFor={"w-" + k}>{label}</FieldLabel><Input id={"w-" + k} name={k} type={type || "text"} autoComplete={auto} value={d.me[k] || ""} maxLength={200} onChange={e => change({ me: { ...d.me, [k]: e.target.value } })} /></Field>
  const [h1, sub] = PAGES[d.step]

  return (
    <div data-welcome className="min-h-0 flex-1 overflow-y-auto px-7 pt-6 pb-8 max-[720px]:px-4" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (d.step === 0) void take(e.dataTransfer.files?.[0]) }}>
      <div className="mx-auto grid max-w-[1000px] grid-cols-[minmax(0,1fr)_330px] items-start gap-x-12 gap-y-8 max-[940px]:grid-cols-1">
        <form noValidate aria-label="Setting up" onSubmit={e => { e.preventDefault(); if (d.step === 4) void finish(); else if (d.step) next() }}>
          <div role="progressbar" aria-label="Setting up" aria-valuemin={1} aria-valuemax={5} aria-valuenow={d.step + 1} aria-valuetext={`Page ${d.step + 1} of 5`} className="mb-5 flex gap-1.5">{PAGES.map((_, i) => <i key={i} aria-hidden className={cn("h-1.5 w-9 rounded-full transition-colors", i <= d.step ? "bg-ink" : "bg-line")} />)}</div>
          <h1 ref={title} tabIndex={-1} className="text-[30px] leading-tight text-balance outline-none">{h1}</h1>
          <p className="mt-1.5 mb-6 max-w-[520px] text-pretty text-quiet">{sub}</p>
          <FieldGroup className="gap-5">
            {d.step === 0 ? <Pick busy={busy} take={take} has={h.resume?.name} go={() => change({ step: 1 })} /> : null}
            {d.step === 1 ? <><div className="grid grid-cols-2 gap-x-5 gap-y-4 max-[560px]:grid-cols-1">{WHO.map(line)}</div>{facts ? <Seen f={facts} /> : null}</> : null}
            {d.step === 2 ? <>
              <Field className="max-w-[320px]"><FieldLabel htmlFor="w-home">Country</FieldLabel><NativeSelect id="w-home" value={d.home} onChange={e => change({ home: e.target.value })}><NativeSelectOption value="">Choose a country</NativeSelectOption>{h.countries.map(c => <NativeSelectOption key={c.code} value={c.code}>{c.name}</NativeSelectOption>)}</NativeSelect>{facts?.place && !d.home ? <FieldDescription>Your resume says {facts.place}.</FieldDescription> : null}</Field>
              <div className="grid grid-cols-2 gap-x-5 gap-y-4 max-[560px]:grid-cols-1">{line(["city", "City", "address-level2"])}{line(["region", "State or county (optional)", "address-level1"])}</div>
              <details><summary className="w-fit cursor-pointer font-medium">Some employers want the full address</summary><p className="mt-2 text-[14.5px] text-quiet">You can leave this empty. If a form asks for it, I'll ask you then.</p><div className="mt-3 grid grid-cols-2 gap-x-5 gap-y-4 max-[560px]:grid-cols-1">{HOME.map(line)}</div></details></> : null}
            {d.step === 3 ? <>
              <div className="flex flex-wrap gap-2">{[...FIRST, ...d.countries.filter(c => !FIRST.includes(c))].map(c => tick(name(c), d.countries.includes(c), v => change({ countries: v ? [...d.countries, c] : d.countries.filter(x => x !== c) })))}{tick("Remote jobs I can do from home", d.remote, v => change({ remote: v }))}</div>
              <Field className="max-w-[280px]"><FieldLabel htmlFor="w-add">Add another country</FieldLabel><NativeSelect id="w-add" value="" onChange={e => { const c = e.target.value; if (c && !d.countries.includes(c)) change({ countries: [...d.countries, c] }) }}><NativeSelectOption value="">Choose a country</NativeSelectOption>{h.countries.filter(c => !FIRST.includes(c.code) && !d.countries.includes(c.code)).map(c => <NativeSelectOption key={c.code} value={c.code}>{c.name}</NativeSelectOption>)}</NativeSelect></Field>
              {d.countries.map(c => { const r = d.rights[c] || { authorized: null, needs: null }, put = (x: Partial<Right>) => change({ rights: { ...d.rights, [c]: { ...r, ...x } } }); return (
                <fieldset key={c} data-country={c} className="rounded-[14px] bg-paper-shade p-4"><legend className="float-left mb-1 w-full font-semibold">{name(c)}</legend><div className="clear-both">
                  <YesNo id={`${c}-may`} q={`May you work in ${inside(name(c))} today?`} v={r.authorized} set={v => put({ authorized: v })} /><YesNo id={`${c}-needs`} q="Will you need an employer to sponsor you there, now or later?" v={r.needs} set={v => put({ needs: v })} /></div></fieldset>) })}
              {d.countries.length ? <p className="text-[14.5px] text-quiet">Not sure? Leave it. I'll ask again before your first form there.</p> : null}</> : null}
            {d.step === 4 ? <>
              <Field><FieldLabel htmlFor="w-role">Job titles</FieldLabel>
                {d.roles.length ? <ul className="flex flex-wrap gap-2">{d.roles.map(r => <li key={r}><span className="inline-flex min-h-9 items-center gap-1 rounded-full bg-selected pr-1 pl-3.5">{r}<Button type="button" size="icon-sm" variant="ghost" aria-label={`Remove ${r}`} onClick={() => change({ roles: d.roles.filter(x => x !== r) })}><Icon name="x" size={14} /></Button></span></li>)}</ul> : null}
                <div className="flex gap-2"><Input id="w-role" value={role} maxLength={80} autoComplete="off" placeholder="Data analyst" onChange={e => { setRole(e.target.value); setError("") }} onKeyDown={e => { if (e.key === "Enter" && role.trim()) { e.preventDefault(); add(role) } }} /><Button type="button" variant="outline" disabled={!role.trim()} onClick={() => add(role)}>Add</Button></div>
                {(facts?.titles || []).some(t => !d.roles.includes(t)) ? <div className="flex flex-wrap items-center gap-2"><span className="text-[14.5px] text-quiet">From your resume</span>{facts!.titles.filter(t => !d.roles.includes(t)).map(t => <Button key={t} type="button" size="sm" variant="bot" onClick={() => add(t)}><Icon name="plus" size={14} />{t}</Button>)}</div> : null}</Field>
              <Field className="max-w-[260px]"><FieldLabel htmlFor="w-years">Years of experience</FieldLabel><Input id="w-years" type="number" min={0} max={50} step={0.5} value={d.years} onChange={e => change({ years: e.target.value })} autoComplete="off" />{facts?.years != null ? <FieldDescription>The dates on your resume add up to {num(facts.years)}, with every job counted.</FieldDescription> : null}</Field>
              <Field orientation="horizontal" className="items-start gap-3"><Checkbox id="w-visa" checked={needs(d)} onCheckedChange={v => change({ visa: v === true })} className="mt-0.5" /><div><FieldLabel htmlFor="w-visa">Leave out employers that say they can't sponsor a visa</FieldLabel><FieldDescription>{d.visa === null && needs(d) ? "Ticked because you said you'll need sponsorship. " : ""}In the UK it also leaves out employers missing from the government's sponsor register.</FieldDescription></div></Field></> : null}
            {error ? <FieldError>{error}</FieldError> : null}
            {d.step ? <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button type="submit" size="lg" disabled={!!busy}>{busy || (d.step === 4 ? "Find my jobs" : "Continue")}</Button>
              <Button type="button" size="lg" variant="ghost" onClick={() => change({ step: d.step - 1 })}>Back</Button>
              {d.step === 1 ? <Button type="button" size="lg" variant="ghost" onClick={later}>Do this later</Button> : null}
              <span role="status" className="ml-auto text-[13.5px] text-quiet">{saved ? "Saved on this computer" : ""}</span>
            </div> : <p className="text-[14.5px] text-quiet">About two minutes. No account and no payment. <LinkButton type="button" onClick={() => set({ editing: true })}>Skip this and only search</LinkButton></p>}
          </FieldGroup>
        </form>
        <Brief d={d} facts={facts} name={name} busy={!!busy && d.step === 0} />
      </div>
    </div>
  )
}

function Pick({ busy, take, has, go }: { busy: string; take: (f?: File | null) => void; has?: string; go: () => void }) {
  const box = React.useRef<HTMLInputElement>(null), [over, setOver] = React.useState(false)
  return (
    <>
      <input ref={box} type="file" accept=".pdf,.txt,.md" className="sr-only" tabIndex={-1} aria-label="Your resume" onChange={e => { take(e.target.files?.[0]); e.target.value = "" }} />
      <button type="button" disabled={!!busy} onClick={() => box.current?.click()} onDragEnter={() => setOver(true)} onDragLeave={() => setOver(false)} onDrop={() => setOver(false)}
        className={cn("flex min-h-[150px] w-full cursor-pointer flex-col items-center justify-center gap-1.5 rounded-[18px] border-2 border-dashed border-ink/35 p-6 text-center transition-colors hover:border-ink hover:bg-paper-shade", over && "border-ink bg-selected")}>
        <Icon name="paperclip" size={22} /><b className="text-[17px] font-semibold">{busy ? busy + "…" : has ? "Use another resume" : "Choose your resume, or drop it here"}</b><span className="text-[14.5px] text-quiet">PDF or text, up to 5 MB. From Word or Google Docs, save it as a PDF first.</span>
      </button>
      {has ? <div className="flex flex-wrap items-center gap-3"><span>I have <b className="font-medium">{has}</b>.</span><Button type="button" onClick={go}>Carry on with it</Button></div> : null}
      <details><summary className="w-fit cursor-pointer font-medium">Only have LinkedIn?</summary><p className="mt-2 max-w-[520px] text-[14.5px] text-pretty">Open your own profile on linkedin.com, press <b className="font-semibold">Resources</b> (or <b className="font-semibold">More</b>), then <b className="font-semibold">Save to PDF</b>, and drop that file here. I don't open or copy LinkedIn myself, so your account stays safe.</p></details>
      {has ? null : <Button type="button" variant="outline" className="self-start" disabled={!!busy} onClick={go}>I'll type it instead</Button>}
    </>
  )
}

/** Everything the reader found, so a wrong reading is seen here and not on a form. */
function Seen({ f }: { f: Facts }) {
  if (!f.jobs.length && !f.schools.length && !f.skills.length) return <p className="text-[14.5px] text-quiet">I could read the words in your resume, but not its layout. It is still the file I attach.</p>
  return (
    <details className="rounded-[14px] bg-paper-shade p-4"><summary className="w-fit cursor-pointer font-medium">What I read on your resume</summary>
      <div className="mt-3 flex flex-col gap-3 text-[14.5px]">
        {f.jobs.length ? <div><b className="font-semibold">Work</b><ul>{f.jobs.map((j, i) => <li key={i}>{[j.title, j.company].filter(Boolean).join(", ")}<span className="text-quiet"> {j.start} to {j.end}</span></li>)}</ul></div> : null}
        {f.schools.length ? <div><b className="font-semibold">Education</b><ul>{f.schools.map((s, i) => <li key={i}>{[s.degree, s.school].filter(Boolean).join(", ")}<span className="text-quiet"> {s.end}</span></li>)}</ul></div> : null}
        {f.skills.length ? <div><b className="font-semibold">Skills</b><p>{f.skills.join(", ")}</p></div> : null}
        <p className="text-quiet">Something wrong? Your resume itself is never changed, and employers get the file as it is.</p>
      </div></details>
  )
}

function Brief({ d, facts, name, busy }: { d: Draft; facts: Facts | null; name: (c: string) => string; busy: boolean }) {
  const me = [[d.me.first_name, d.me.last_name].filter(Boolean).join(" "), [d.me.job_title, d.me.company].filter(Boolean).join(" at "), facts?.skills.slice(0, 5).join(", ") || ""].filter(Boolean)
  const right = (c: string) => { const r = d.rights[c]; return r?.needs == null || r.authorized == null ? name(c) : `${name(c)}, ${r.needs ? "needs sponsorship" : "no sponsorship needed"}` }
  const rows: [string, string[], number][] = [["About you", me, 1], ["Where you live", [[d.me.city, d.me.region, d.home && name(d.home)].filter(Boolean).join(", ")].filter(Boolean), 2],
    ["Where you can work", [...d.countries.map(right), ...(d.remote && d.step >= 3 ? ["Remote, from home"] : [])], 3], ["What you're looking for", [d.roles.join(", "), d.years && d.step >= 4 ? `${d.years} years of experience` : ""].filter(Boolean), 4]]
  const done = rows.filter(([, v, at]) => v.length && d.step > at).length, ready = d.step === 4 && !!d.roles.length
  return (
    <aside aria-label="Your brief" className="sticky top-0 flex flex-col gap-3 max-[940px]:static">
      <div className="flex items-end gap-2.5"><Face bot={d.step === 4 ? "scout" : "builder"} round className="size-12" /><p className="pb-1 text-[14.5px] text-quiet">{busy ? "Reading it now." : d.step === 4 ? "This is what I'll look for." : "I write this down as we go."}</p></div>
      <Note quiet title="Your brief" stamp={ready ? "Ready" : undefined} ink="green" value={done + (ready ? 1 : 0)} max={4}>
        <ol className="flex flex-col gap-3">{rows.map(([label, v, at]) => { const ok = v.length > 0 && (d.step > at || (at === 4 && ready)); return (
          <li key={label} aria-current={d.step === at ? "step" : undefined} className="flex gap-3"><span aria-hidden className={cn("mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border-[1.5px] border-current", ok && "border-0 bg-good text-paper", d.step === at && !ok && "border-dashed")}>{ok ? <Icon name="check" size={13} /> : null}</span>
            <div className="min-w-0"><b className="font-semibold">{label}</b>{v.length ? v.map(x => <div key={x} className="text-[14.5px] break-words">{x}</div>) : <div className="text-[14.5px] opacity-75">{busy && at === 1 ? "Reading your resume" : d.step === at ? "We're on this now" : d.step > at ? "Left for later" : "Not yet"}</div>}</div></li>) })}</ol>
      </Note>
    </aside>
  )
}
