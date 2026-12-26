/* What the person tells Propelo about themselves, once. Forms are filled in from here and from nothing else. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Head, LinkButton } from "@/app/bits"
import { must } from "@/lib/api"
import { applyDo, go, load, oops, say, useApp } from "@/lib/store"
import { day, inside } from "@/lib/words"

const asBase64 = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = () => no(new Error("That file couldn't be opened.")); r.readAsDataURL(f) })
const FIRST: [string, string, string, string?][] = [["first_name", "First name", "given-name"], ["last_name", "Last name", "family-name"], ["email", "Email", "email", "email"], ["phone", "Phone, with country code", "tel", "tel"], ["city", "City you live in", "address-level2"], ["linkedin", "LinkedIn address", "url"]]
const MORE: [string, string, string, string?][] = [["github", "GitHub address", "url"], ["website", "Website or portfolio", "url"], ["company", "Current employer", "organization"], ["job_title", "Current job title", "organization-title"], ["degree", "Highest degree", "off"], ["field", "Field of study", "off"], ["college", "University", "off"], ["graduation_year", "Graduation year", "off"]]
const NEED = new Set(["first_name", "last_name", "email", "phone"])

export function ResumePicker({ children = "Add your resume", variant = "outline" as const }: { children?: React.ReactNode; variant?: "outline" | "default" }) {
  const box = React.useRef<HTMLInputElement>(null), [busy, setBusy] = React.useState(false)
  return (
    <>
      <input ref={box} type="file" accept=".pdf,.txt,.md" className="sr-only" tabIndex={-1} aria-label="Your resume" onChange={async e => {
        const f = e.target.files?.[0]; if (!f) return
        setBusy(true)
        try { if (f.size > 5e6) throw new Error("That resume is larger than 5 MB."); await must("PUT", "/v1/hunt/resume", { name: f.name, data: await asBase64(f) }); await load() } catch (x) { oops(x) }
        setBusy(false)
      }} />
      <Button type="button" variant={variant} disabled={busy} onClick={() => box.current?.click()}><Icon name="paperclip" />{busy ? "Reading it…" : children}</Button>
    </>
  )
}

export function DetailsForm({ onSaved, short }: { onSaved?: () => void; short?: boolean }) {
  const me = useApp(s => s.me)!
  const [v, setV] = React.useState<Record<string, string>>(() => ({ ...me.details, ...Object.fromEntries(Object.entries(me.hint).filter(([k]) => !me.details[k])) }))
  const [eeo, setEeo] = React.useState(me.saved ? me.eeo : ""), [error, setError] = React.useState(""), [busy, setBusy] = React.useState(false)
  const box = ([k, label, auto, type]: [string, string, string, string?]) => <Field key={k}><FieldLabel htmlFor={"me-" + k}>{label}</FieldLabel><Input id={"me-" + k} name={k} type={type || "text"} autoComplete={auto} value={v[k] || ""} required={NEED.has(k)} onChange={e => setV({ ...v, [k]: e.target.value })} /></Field>
  return (
    <form noValidate aria-label="Your details" onSubmit={async e => {
      e.preventDefault(); setError(""); setBusy(true)
      try { await must("PUT", "/v1/apply/details", { ...v, eeo }); await load(); onSaved ? onSaved() : say("Saved. New forms use this.") } catch (x) { setError((x as Error).message) }
      setBusy(false)
    }}>
      <FieldGroup className="gap-5">
        {Object.keys(me.hint).length ? <p className="text-[14.5px] text-quiet">I read some of this off your resume. Check it before you save.</p> : null}
        <div className="grid grid-cols-2 gap-x-5 gap-y-4 max-[560px]:grid-cols-1">{FIRST.map(box)}</div>
        <details open={!short}><summary className="w-fit cursor-pointer font-medium">More that some forms ask for</summary>
          <div className="mt-4 grid grid-cols-2 gap-x-5 gap-y-4 max-[560px]:grid-cols-1">{MORE.map(box)}</div></details>
        <Field orientation="horizontal" className="items-start gap-3"><Checkbox id="eeo" checked={eeo === "decline"} onCheckedChange={x => setEeo(x === true ? "decline" : "")} className="mt-0.5" />
          <div><FieldLabel htmlFor="eeo">Choose "Prefer not to say" on questions about gender, race, disability and veteran status</FieldLabel><FieldDescription>Otherwise optional ones are left blank, and I ask you about the rest.</FieldDescription></div></Field>
        {error ? <FieldError>{error}</FieldError> : null}
        <Button type="submit" className="self-start" disabled={busy}>{busy ? "Saving…" : "Save my details"}</Button>
      </FieldGroup>
    </form>
  )
}

/** Two plain questions about one country. Nothing is picked for the person, and neither is saved without the other. */
export function RightsForm({ code, name }: { code: string; name: string }) {
  const [a, setA] = React.useState<boolean | null>(null), [n, setN] = React.useState<boolean | null>(null)
  const pick = (id: string, q: string, v: boolean | null, set: (b: boolean) => void) => (
    <div role="radiogroup" aria-label={q} className="flex flex-wrap items-center justify-between gap-3 border-t border-line py-3 first:border-t-0"><span className="min-w-0 flex-1 basis-[240px]">{q}</span>
      <span className="flex gap-2">{[true, false].map(x => <Button key={String(x)} type="button" size="sm" role="radio" aria-checked={v === x} variant={v === x ? "bot" : "outline"} data-right={`${id}-${x ? "yes" : "no"}`} onClick={() => set(x)}>{x ? "Yes" : "No"}</Button>)}</span></div>
  )
  return (
    <div>{pick("authorized", `May you work in ${inside(name)} today?`, a, setA)}{pick("needs", `Will you need an employer to sponsor you there, now or later?`, n, setN)}
      <Button type="button" className="mt-1" disabled={a === null || n === null} onClick={() => void applyDo("rights", { country: code, authorized: a, needs_sponsorship: n }, "PUT")}>Save for {inside(name)}</Button></div>
  )
}

const Part = ({ title, sub, children, id }: { title: string; sub?: string; children: React.ReactNode; id: string }) => (
  <section aria-labelledby={id} className="grid grid-cols-[210px_minmax(0,1fr)] gap-x-8 gap-y-4 border-t border-line py-7 first:border-t-0 first:pt-1 max-[900px]:grid-cols-1">
    <div><h2 id={id} className="text-[19px] leading-snug font-bold">{title}</h2>{sub ? <p className="mt-1.5 text-[14px] text-quiet">{sub}</p> : null}</div><div className="max-w-[600px]">{children}</div>
  </section>
)

export function MeView() {
  const me = useApp(s => s.me), h = useApp(s => s.hunt), [add, setAdd] = React.useState("")
  if (!me || !h) return null
  const name = (c: string) => h.countries.find(x => x.code === c)?.name || c
  const wanted = (h.profile?.countries || []).filter(c => !me.rights[c])
  return (
    <>
      <Head title="My details" sub="Forms are filled in from here and from nothing else. It stays on this computer until it goes into an employer's form."><Button variant="outline" onClick={() => go("apps")}>Back to applications</Button></Head>
      <div className="min-h-0 flex-1 overflow-y-auto px-7 pb-10 max-[720px]:px-4">
        <Part id="me-you" title="You"><DetailsForm key={String(me.saved)} /></Part>
        <Part id="me-resume" title="Resume" sub="The file I attach.">
          <div className="flex flex-wrap items-center gap-3">{me.resume ? <span className="font-medium">{me.resume}</span> : null}<ResumePicker>{me.resume ? "Use another" : "Choose a PDF or text file"}</ResumePicker></div>
        </Part>
        <Part id="me-rights" title="Work and visas" sub="Asked country by country. I never assume an answer.">
          <ul className="flex flex-col">{Object.entries(me.rights).map(([c, r]) => (
            <li key={c} data-rights={c} className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line py-3 first:border-t-0 first:pt-0"><div className="min-w-0 flex-1 basis-[260px]"><b className="font-semibold">{name(c)}</b><div className="text-[14.5px]">{r.authorized ? "May work there today" : "May not work there yet"}. {r.needs_sponsorship ? "Will need sponsorship" : "Won't need sponsorship"}.</div><div className="text-[13.5px] text-quiet">You checked this on {day(r.checked_on)}</div></div>
              <Button size="sm" variant="ghost" onClick={() => void applyDo("forget", { country: c })}>Answer again</Button></li>))}</ul>
          {[...wanted, ...(add && !me.rights[add] && !wanted.includes(add) ? [add] : [])].map(c => <div key={c} className="mt-3 rounded-[14px] bg-paper-shade p-4" data-ask-rights={c}><RightsForm code={c} name={name(c)} /></div>)}
          <Field className="mt-5 max-w-[280px]"><FieldLabel htmlFor="me-add">Add another country</FieldLabel><NativeSelect id="me-add" value={add} onChange={e => setAdd(e.target.value)}><NativeSelectOption value="">Choose a country</NativeSelectOption>{h.countries.filter(c => !me.rights[c.code]).map(c => <NativeSelectOption key={c.code} value={c.code}>{c.name}</NativeSelectOption>)}</NativeSelect></Field>
        </Part>
        <Part id="me-answers" title="Answers I reuse" sub="Your own answers from earlier forms.">
          {me.answers.length ? <ul className="flex flex-col">{me.answers.map(a => (
            <li key={a.question} className="flex items-start gap-4 border-t border-line py-3 first:border-t-0 first:pt-0"><div className="min-w-0 flex-1"><div className="text-[14px] text-quiet">{a.label.replace(/\s*[*✱]\s*$/, "")}</div><div className="font-medium">{String(a.answer)}</div><div className="text-[13.5px] text-quiet">For {a.for}, {day(a.at)}</div></div><LinkButton onClick={() => void applyDo("forget", { question: a.question })}>Forget</LinkButton></li>))}</ul>
            : <p className="text-quiet">None yet. When you answer a question on a form, you can keep the answer for the next one.</p>}
        </Part>
      </div>
    </>
  )
}
