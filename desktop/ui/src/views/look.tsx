/* What the person is looking for: the first thing Propelo ever asks, and the same form again under "Change search". */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { LinkButton } from "@/app/bits"
import { must } from "@/lib/api"
import { find, get, load, set, useApp } from "@/lib/store"
import { num } from "@/lib/words"

const FIRST = ["GB", "US", "IE", "NL"]
const asBase64 = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = () => no(new Error("That file couldn't be opened.")); r.readAsDataURL(f) })

export function Look({ first }: { first?: boolean }) {
  const h = useApp(s => s.hunt)!, p = h.profile
  const [roles, setRoles] = React.useState(p?.roles.join(", ") || "")
  const [home, setHome] = React.useState(p?.home || "")
  const [years, setYears] = React.useState(p?.years == null ? "" : String(p.years))
  const [countries, setCountries] = React.useState<string[]>(p?.countries || [])
  const [remote, setRemote] = React.useState(p ? p.remote : true)
  const [needsVisa, setVisa] = React.useState(p?.needsVisa || false)
  const [file, setFile] = React.useState<File | null>(null)
  const [error, setError] = React.useState("")
  const [busy, setBusy] = React.useState("")
  const picker = React.useRef<HTMLInputElement>(null)
  const nameOf = (c: string) => h.countries.find(x => x.code === c)?.name || c

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(""); setBusy("Saving…")
    try {
      if (file) {
        if (file.size > 5e6) throw new Error("That resume is larger than 5 MB.")
        setBusy("Reading your resume…"); await must("PUT", "/v1/hunt/resume", { name: file.name, data: await asBase64(file) })
      }
      await must("PUT", "/v1/hunt/profile", { roles: roles.split(","), home, years, countries, remote, needsVisa })
      set({ editing: false, view: "jobs" }); await find()
    } catch (x) { setError((x as Error).message); setBusy("") }
  }
  const tick = (label: string, on: boolean, change: (v: boolean) => void) => (
    <label key={label} className="flex min-h-10 cursor-pointer items-center gap-2.5 rounded-[10px] bg-paper-shade px-3.5 has-checked:bg-selected has-[[data-state=checked]]:bg-selected">
      <Checkbox checked={on} onCheckedChange={v => change(v === true)} />{label}
    </label>
  )
  return (
    <form onSubmit={submit} className="w-full max-w-[600px]" aria-label="What you are looking for">
      <FieldGroup className="gap-6">
        <Field><FieldLabel htmlFor="roles">Job titles, separated by commas</FieldLabel><Input id="roles" value={roles} onChange={e => setRoles(e.target.value)} placeholder="Data analyst, data engineer" autoComplete="off" required autoFocus={first} /></Field>
        <div className="grid grid-cols-2 gap-5 max-[560px]:grid-cols-1">
          <Field><FieldLabel htmlFor="home">Where you live now</FieldLabel>
            <NativeSelect id="home" value={home} onChange={e => setHome(e.target.value)} required><NativeSelectOption value="">Choose a country</NativeSelectOption>{h.countries.map(c => <NativeSelectOption key={c.code} value={c.code}>{c.name}</NativeSelectOption>)}</NativeSelect></Field>
          <Field><FieldLabel htmlFor="years">Years of experience</FieldLabel><Input id="years" type="number" min={0} max={50} step={0.5} value={years} onChange={e => setYears(e.target.value)} autoComplete="off" /></Field>
        </div>
        <FieldSet>
          <FieldLegend variant="label">Where you want to work</FieldLegend>
          <div className="flex flex-wrap gap-2">
            {[...FIRST, ...countries.filter(c => !FIRST.includes(c))].map(c => tick(nameOf(c), countries.includes(c), v => setCountries(l => (v ? [...l, c] : l.filter(x => x !== c)))))}
            {tick("Remote jobs I can do from home", remote, setRemote)}
          </div>
        </FieldSet>
        <Field orientation="horizontal" className="items-start gap-3">
          <Checkbox id="visa" checked={needsVisa} onCheckedChange={v => setVisa(v === true)} className="mt-0.5" />
          <div><FieldLabel htmlFor="visa">I need the employer to sponsor my visa</FieldLabel><FieldDescription>Leaves out employers that say they can't, and UK employers missing from the government's sponsor register.</FieldDescription></div>
        </Field>
        <Field>
          <FieldLabel htmlFor="resume">Your resume (optional)</FieldLabel>
          <div className="flex flex-wrap items-center gap-3">
            <input ref={picker} id="resume" type="file" accept=".pdf,.txt,.md" className="sr-only" onChange={e => setFile(e.target.files?.[0] || null)} tabIndex={-1} />
            <Button type="button" variant="outline" onClick={() => picker.current?.click()}><Icon name="paperclip" />{file || h.resume ? "Choose another" : "Choose a PDF or text file"}</Button>
            <span className="text-[14.5px]">{file ? file.name : h.resume ? <>{h.resume.name}, {num(h.resume.words)} words. <LinkButton onClick={async () => { await must("DELETE", "/v1/hunt/resume"); await load() }}>Remove it</LinkButton></> : null}</span>
          </div>
          <FieldDescription>Shows which skills in a job you already have, and it's the file I attach to applications. Kept on this computer.</FieldDescription>
        </Field>
        {error ? <FieldError>{error}</FieldError> : null}
        <div className="flex gap-2">
          <Button type="submit" size="lg" disabled={!!busy}>{busy || "Find my jobs"}</Button>
          {get().hunt?.profile ? <Button type="button" size="lg" variant="ghost" onClick={() => set({ editing: false })}>Cancel</Button> : null}
        </div>
      </FieldGroup>
    </form>
  )
}
