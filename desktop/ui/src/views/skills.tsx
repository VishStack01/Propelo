/* What the person always wants, and skills. An added skill shows all of its words and everything it may use before it can be turned on. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Icon } from "@/components/ui/icon"
import { Textarea } from "@/components/ui/textarea"
import { ask } from "@/app/ask"
import { asBase64, must } from "@/lib/api"
import { oops, say } from "@/lib/store"
import { cn } from "@/lib/utils"

interface Skill { name: string; title: string; does: string; added: boolean; on: boolean; why: string; author: string; for: string; license: string; uses: string[]; ignored: string[]; seal: string
  odd: { why: string; quote: string; file: string }[]; tools: { name: string; text: string; asks: boolean }[]; files: Record<string, string> }
interface Shelf { skills: Skill[]; wishes: string; one: string }

export function Skills() {
  const [d, set] = React.useState<Shelf | null>(null), [mine, setMine] = React.useState<string | null>(null), [busy, setBusy] = React.useState(false)
  const box = React.useRef<HTMLInputElement>(null)
  React.useEffect(() => { must<Shelf>("GET", "/v1/skills").then(set, oops) }, [])
  const send = async (path: string, body: unknown, done: string, method = "POST") => { try { set(await must<Shelf>(method, "/v1/skills" + path, body)); say(done); return true } catch (e) { oops(e); return false } }
  if (!d) return null
  return (
    <>
      <form className="flex flex-col items-start gap-3" onSubmit={e => { e.preventDefault(); void send("/wishes", { wishes: mine ?? d.wishes }, "Saved. I'll keep to it.", "PUT").then(ok => ok && setMine(null)) }}>
        <Field><FieldLabel htmlFor="wishes">What you always want</FieldLabel>
          <Textarea id="wishes" rows={3} maxLength={1000} value={mine ?? d.wishes} onChange={e => setMine(e.target.value)} placeholder={"Keep answers to two sentences.\nOnly tell me about jobs in London."} />
          <FieldDescription>I follow this every time you ask for something, unless you say otherwise right then. It can't switch off the questions I ask before doing something that matters. It goes to your AI provider with what you ask.</FieldDescription></Field>
        <Button type="submit" size="sm" variant="outline" disabled={mine === null || mine === d.wishes}>Save</Button>
      </form>
      <div>
        <h3 className="mb-1 font-sans! text-[15px] font-semibold tracking-normal!">Skills</h3>
        <p className="text-pretty">A skill is a written way of doing one kind of job. I pick one when it fits what you ask, and I say which one I used.</p>
        <ul className="mt-3">{d.skills.map(s => s.added ? <Added key={s.name} s={s} open={d.one === s.name} send={send} /> : (
          <li key={s.name} data-skill={s.name} className="border-t border-line py-3"><Field orientation="horizontal" className="items-start gap-3"><Checkbox id={"skill-" + s.name} checked={s.on} onCheckedChange={v => void send("/turn", { name: s.name, on: v === true }, v === true ? "Turned on." : "Turned off.")} className="mt-0.5" />
            <div><FieldLabel htmlFor={"skill-" + s.name}>{s.title}</FieldLabel><FieldDescription>{s.does.split(/ (?=Use when)/)[0]}</FieldDescription></div></Field></li>))}</ul>
        <input ref={box} type="file" accept=".md,.zip,.skill" className="sr-only" tabIndex={-1} aria-label="A skill" onChange={async e => {
          const f = e.target.files?.[0]; e.target.value = ""; if (!f) return
          setBusy(true)
          try { if (f.size > 1.6e6) throw new Error("That file is too large to be a skill."); await send("/add", { name: f.name, data: await asBase64(f) }, "Added, and off. Read it before you turn it on.") } catch (x) { oops(x) }
          setBusy(false)
        }} />
        <div className="mt-3 flex flex-wrap items-center gap-3"><Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => box.current?.click()}><Icon name="paperclip" />{busy ? "Reading it…" : "Add a skill"}</Button><span className="text-[14px] text-quiet">A SKILL.md, or a .skill or .zip file that holds one</span></div>
      </div>
    </>
  )
}

function Added({ s, open, send }: { s: Skill; open: boolean; send: (path: string, body: unknown, done: string) => Promise<boolean> }) {
  const remove = async () => { if (await ask({ title: `Remove “${s.title}”?`, text: "It is deleted from Propelo. The file you added it from stays where it is.", ok: "Remove", danger: true }) !== null) await send("/remove", { name: s.name }, "Removed.") }
  return (
    <li data-skill={s.name} className="border-t border-line">
      <details open={open || undefined}>
        <summary className="flex cursor-pointer items-center gap-3 rounded-lg py-3"><b className="min-w-0 flex-1 font-semibold">{s.title}</b><span className={cn("text-[14px]", s.on ? "font-semibold text-good" : "text-quiet")}>{s.on ? "On" : s.why ? "Can't be used" : "Off"}, added by you</span></summary>
        <div className="flex flex-col gap-4 pb-5">
          {s.why ? <p className="text-bad">{s.why}</p> : <p className="text-pretty">{s.does}</p>}
          {s.author || s.for || s.license ? <p className="text-[14.5px] text-quiet">{[s.author && `It says it is by ${s.author}`, s.for && `Made for: ${s.for}`, s.license && `Licence: ${s.license}`].filter(Boolean).join(". ")}</p> : null}
          {s.tools.length ? <div><b className="font-semibold">What it may use</b><ul className="mt-1 list-disc pl-5">{s.tools.map(t => <li key={t.name}>{t.text}{t.asks ? <span className="text-quiet">. I still ask you each time</span> : null}</li>)}</ul></div> : null}
          {s.odd.length ? <div className="text-bad" role="note"><b className="font-semibold">Look at this before you turn it on</b><ul className="mt-1 list-disc pl-5">{s.odd.map((o, i) => <li key={i}>{o.why} <q className="break-words">{o.quote}</q></li>)}</ul></div> : null}
          {s.ignored.length ? <p className="text-[14.5px] text-quiet">It also sets {s.ignored.join(", ")}. That is for another app, and Propelo ignores it.</p> : null}
          {Object.entries(s.files).map(([name, text]) => <div key={name}><b className="text-[14.5px] font-semibold">{name}</b><pre tabIndex={0} aria-label={name} className="mt-1 max-h-[260px] overflow-auto rounded-[14px] border border-line p-3 text-[13px] leading-relaxed whitespace-pre-wrap select-text">{text}</pre></div>)}
          <div className="flex flex-wrap items-center gap-2">
            {s.on ? <Button type="button" size="sm" variant="outline" onClick={() => void send("/turn", { name: s.name, on: false }, "Turned off.")}>Turn off</Button> : s.why ? null : <Button type="button" size="sm" onClick={() => void send("/turn", { name: s.name, on: true, seal: s.seal }, "Turned on.")}>I've read it, turn it on</Button>}
            <Button type="button" size="sm" variant="ghost" onClick={() => void remove()}>Remove</Button>
          </div>
        </div>
      </details>
    </li>
  )
}
