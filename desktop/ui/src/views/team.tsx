/* Ten bots, what each can do now, and what it will learn next. A task's form, its answer and its buttons are all described
   by the local service, so a new task needs no new screen. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { ask } from "@/app/ask"
import { Copy, Head, Problem } from "@/app/bits"
import { Face } from "@/app/crew"
import { api, GONE } from "@/lib/api"
import { go, load, nameOf, say, set, useApp, type Bot, type FieldSpec, type TeamInfo, type View } from "@/lib/store"
import { cn } from "@/lib/utils"

const STATE: Record<string, string> = { now: "Works now", part: "Partly works", next: "Coming next", change: "Done differently", later: "Later" }

export function TeamView() {
  const team = useApp(s => s.team), id = useApp(s => s.bot)
  if (!team) return null
  const bot = team.bots.find(b => b.id === id)
  if (bot) return <BotPage key={bot.id} bot={bot} team={team} />
  return (
    <>
      <Head title="Team" sub="They share what you tell them. Nothing is sent or submitted without you." />
      <ul aria-label="Your team" className="grid min-h-0 flex-1 auto-rows-min grid-cols-[repeat(auto-fill,minmax(290px,1fr))] gap-x-5 gap-y-1 overflow-y-auto px-5 pb-8 max-[720px]:grid-cols-1 max-[720px]:px-2">
        {team.bots.map(b => (
          <li key={b.id}>
            <button type="button" data-bot={b.id} onClick={() => { set({ bot: b.id, task: null, note: null }); requestAnimationFrame(() => document.querySelector<HTMLElement>("main h1")?.focus({ preventScroll: true })) }} className="flex h-full w-full cursor-pointer gap-4 rounded-[14px] p-2.5 text-left hover:bg-paper-shade">
              <Face bot={b.id} full className="h-[104px] w-[92px]" />
              <span className="flex min-w-0 flex-1 flex-col py-0.5">
                <span className="title text-[20px] leading-tight font-bold">{b.name}</span>
                <span className="text-[14px] text-quiet">{b.part}</span>
                <span className="mt-1 text-[14.5px] leading-snug">{b.does}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}

type Answer = { headline: string; note?: string; tone?: string; rows?: { title?: string; text?: string; mark?: string; act?: { task: string; given: any; label: string } }[]; questions?: { n: number; text: string }[]; copy?: { title: string; text: string }[]; links?: { n: number; label: string }[]; foot?: string }
type Result = { ok: Answer } | { bad: string } | null

async function run(bot: string, task: string, given: any): Promise<Result> {
  let r
  try { r = await api("POST", "/v1/team/do", { bot, task, given }) } catch { return { bad: GONE } }
  return r.status === 200 ? { ok: r.body } : { bad: r.body?.error || "That didn't work." }
}

function BotPage({ bot, team }: { bot: Bot; team: TeamInfo }) {
  const wanted = useApp(s => s.task)
  const [task, setTask] = React.useState<Bot["tasks"][number] | null>(null)
  const [result, setResult] = React.useState<Result>(null)
  const [busy, setBusy] = React.useState(false)
  const answer = React.useRef<HTMLDivElement>(null)
  const groups = ["now", "part", "next", "change", "later"].map(s => [s, bot.features.filter(f => f.state === s)] as const).filter(g => g[1].length)

  const start = React.useCallback(async (id: string, given: any) => {
    setBusy(true); setResult(null)
    const got = await run(bot.id, id, given)
    setBusy(false); setResult(got)
    if (got && "ok" in got) await load()
    requestAnimationFrame(() => answer.current?.scrollIntoView({ block: "nearest" }))
  }, [bot.id])
  const choose = React.useCallback((id: string) => {
    if (id.startsWith("go:")) return go(id.slice(3) as View)
    const t = bot.tasks.find(k => k.id === id); if (!t) return
    set({ note: null }); setTask(t); setResult(null)
    if (!t.fields.length) void start(id, {})
  }, [bot.tasks, start])
  React.useEffect(() => { if (wanted) { set({ task: null }); choose(wanted) } }, [wanted, choose])

  async function rename() {
    const name = await ask({ title: `Rename ${bot.name}`, text: `The original name is ${bot.original}. Leave it empty to put that back.`, value: bot.name, ok: "Rename" })
    if (name === null) return
    const r = await api("PUT", "/v1/team/name", { bot: bot.id, name }).catch(() => null)
    if (r?.status === 200) { set({ team: r.body }); await load() } else say(r?.body?.error || GONE, { bad: true })
  }
  const needsJob = task?.fields.some(f => f.type === "job") && !team.jobs.length
  return (
    <>
      <div className="px-5 pt-3 max-[720px]:px-2"><Button variant="ghost" size="sm" data-back onClick={() => { go("team"); requestAnimationFrame(() => requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-bot=${bot.id}]`)?.focus())) }}>All bots</Button></div>
      <div className="min-h-0 flex-1 overflow-y-auto pb-10">
        <Head title={bot.name} sub={bot.does} face={<Face bot={bot.id} full className="h-[112px] w-[100px]" />}><Button variant="ghost" size="sm" data-rename onClick={rename}>Rename</Button></Head>
        <div className="flex max-w-[760px] flex-col gap-6 px-7 max-[720px]:px-4">
          <div className="flex flex-wrap gap-2">{bot.tasks.map((k, i) => <Button key={k.id} data-task={k.id} aria-pressed={task?.id === k.id || undefined} variant={!task && !i ? "default" : "outline"} className={task?.id === k.id && bot.tasks.length > 1 ? "underline decoration-2 underline-offset-4" : undefined} disabled={busy} onClick={() => choose(k.id)}>{k.label}</Button>)}</div>
          {needsJob ? <Problem action={<Button size="sm" variant="outline" data-see-jobs onClick={() => go("jobs")}>See jobs</Button>}>Approve a job first, then {bot.name} can work on it.</Problem>
            : task?.fields.length ? <TaskForm key={task.id} fields={task.fields} team={team} busy={busy} onStart={g => void start(task.id, g)} /> : null}
          <div ref={answer} aria-live="polite" data-slot="answer" className="empty:hidden">
            {busy ? <p className="text-quiet">{bot.name} is working…</p> : result ? "ok" in result ? <AnswerView bot={bot.id} a={result.ok} onAct={(t, g) => void start(t, g)} /> : <Problem>{result.bad}</Problem> : null}
          </div>
          <section aria-labelledby="can" className="flex flex-col gap-5 border-t border-line pt-5">
            <h2 id="can" className="text-[20px] font-bold">What {bot.name} can do</h2>
            {groups.map(([s, fs]) => (
              <div key={s} className="grid grid-cols-[132px_1fr] gap-x-4 gap-y-1 max-[560px]:grid-cols-1">
                <h3 className={cn("font-sans text-[14.5px] font-semibold", s === "now" ? "text-good" : "text-quiet")}>{STATE[s]}</h3>
                <ul className="flex flex-col gap-1.5">{fs.map(f => <li key={f.n}>{f.name}{f.note ? <span className="block text-[14px] text-quiet">{f.note}</span> : null}</li>)}</ul>
              </div>
            ))}
          </section>
        </div>
      </div>
    </>
  )
}

function TaskForm({ fields, team, busy, onStart }: { fields: FieldSpec[]; team: TeamInfo; busy: boolean; onStart: (given: any) => void }) {
  const known: Record<string, any> = { ...team.visa, me: team.me.name, school: team.me.school }
  const [v, setV] = React.useState<Record<string, any>>(() => Object.fromEntries(fields.map(f => [f.id, f.type === "check" ? !!known[f.id] : f.type === "job" ? team.jobs[0]?.id : known[f.id] ?? ""])))
  const form = React.useRef<HTMLFormElement>(null)
  React.useEffect(() => { form.current?.querySelector<HTMLElement>("select,input")?.focus() }, [])
  /* A field that belongs to another one (a visa's dates) shows only for the choice that needs it. */
  const shown = fields.filter(f => !f.when || fields.find(p => p.id === f.when)?.options?.find(o => o.value === v[f.when!])?.shows?.includes(f.id))
  const put = (id: string, x: any) => setV(o => ({ ...o, [id]: x }))
  return (
    <form ref={form} data-slot="task-form" className="max-w-[480px]" onSubmit={e => { e.preventDefault(); onStart(Object.fromEntries(shown.map(f => [f.id, f.type === "number" && v[f.id] !== "" ? Number(v[f.id]) : v[f.id]]))) }}>
      <FieldGroup className="gap-5">
        {shown.map(f => {
          const id = "g-" + f.id
          if (f.type === "check") return <Field key={f.id} orientation="horizontal"><Checkbox id={id} checked={!!v[f.id]} onCheckedChange={x => put(f.id, x === true)} /><FieldLabel htmlFor={id}>{f.label}</FieldLabel></Field>
          return (
            <Field key={f.id}>
              <FieldLabel htmlFor={id}>{f.label}</FieldLabel>
              {f.type === "job" ? <NativeSelect id={id} value={v[f.id]} onChange={e => put(f.id, e.target.value)}>{team.jobs.map(j => <NativeSelectOption key={j.id} value={j.id}>{j.label}</NativeSelectOption>)}</NativeSelect>
                : f.type === "select" ? <NativeSelect id={id} value={v[f.id]} onChange={e => put(f.id, e.target.value)}><NativeSelectOption value="">Choose one</NativeSelectOption>{f.options!.map(o => <NativeSelectOption key={o.value} value={o.value}>{o.label}</NativeSelectOption>)}</NativeSelect>
                : <Input id={id} type={f.type} value={v[f.id]} onChange={e => put(f.id, e.target.value)} autoComplete="off" {...(f.type === "number" ? { min: 0, step: "any", inputMode: "decimal" as const } : {})} />}
              {f.hint ? <FieldDescription>{f.hint}</FieldDescription> : null}
            </Field>
          )
        })}
        <Button type="submit" className="self-start" disabled={busy}>Start</Button>
      </FieldGroup>
    </form>
  )
}

const MARK: Record<string, [string, string]> = { ok: ["Good", "text-good"], fix: ["Fix", "text-bad"], gap: ["Gap", "text-bad"], due: ["Due", "text-bad"] }
function AnswerView({ bot, a, onAct, small }: { bot: string; a: Answer; onAct: (task: string, given: any) => void; small?: boolean }) {
  async function open(n: number) {
    const r = await api("POST", "/v1/team/open", { n }).catch(() => null)
    say(r?.status === 200 ? "Opened in your browser." : r?.body?.error || GONE, { bad: r?.status !== 200 })
  }
  return (
    <div className="flex flex-col gap-4" data-tone={a.tone}>
      <div><h2 className={cn("leading-tight font-bold", small ? "text-[17px]" : "text-[22px]", a.tone === "bad" && "text-bad")}>{a.headline}</h2>{a.note ? <p className="mt-1 text-pretty">{a.note}</p> : null}</div>
      {a.rows?.length ? (
        <ul className="flex flex-col">
          {a.rows.map((r, i) => (
            <li key={i} className="flex items-start gap-3 border-t border-line py-2.5">
              {r.mark && MARK[r.mark] ? <span className={cn("w-10 shrink-0 text-[14px] font-semibold", MARK[r.mark][1])}>{MARK[r.mark][0]}</span> : null}
              <div className="min-w-0 flex-1">{r.title ? <b className="font-semibold">{r.title}</b> : null}{r.text ? <p className="text-pretty">{r.text}</p> : null}</div>
              {r.act ? <Button size="sm" variant="outline" onClick={() => onAct(r.act!.task, r.act!.given)}>{r.act.label}</Button> : null}
            </li>
          ))}
        </ul>
      ) : null}
      {a.questions?.map(q => <Question key={q.n} bot={bot} q={q} />)}
      {a.copy?.map(c => (
        <div key={c.title} data-slot="draft" className="rounded-[12px] bg-paper-shade p-4">
          <div className="mb-2 flex items-center justify-between gap-3"><b className="font-semibold">{c.title}</b><Copy text={c.text} /></div>
          <p className="whitespace-pre-wrap select-text">{c.text}</p>
        </div>
      ))}
      {a.links?.length ? <div data-slot="links" className="flex flex-wrap gap-2">{a.links.map(l => <Button key={l.n} size="sm" variant="outline" data-link={l.n} onClick={() => void open(l.n)}><Icon name="globe" />{l.label}</Button>)}</div> : null}
      {a.foot ? <p className="text-[14px] text-quiet">{a.foot}</p> : null}
    </div>
  )
}

function Question({ bot, q }: { bot: string; q: { n: number; text: string } }) {
  const [text, setText] = React.useState(""), [got, setGot] = React.useState<Result>(null), [busy, setBusy] = React.useState(false)
  const name = useApp(s => nameOf(s, bot))
  return (
    <form data-slot="question" className="flex flex-col gap-2 border-t border-line pt-3" onSubmit={async e => { e.preventDefault(); setBusy(true); setGot(await run(bot, "answer", { n: q.n, answer: text })); setBusy(false) }}>
      <label htmlFor={"q-" + q.n} className="font-semibold">{q.text}</label>
      <Textarea id={"q-" + q.n} rows={3} value={text} onChange={e => setText(e.target.value)} />
      <Button type="submit" size="sm" variant="outline" className="self-start" disabled={busy}>Check my answer</Button>
      <div aria-live="polite" data-slot="verdict">{busy ? <p className="text-quiet">{name} is reading it…</p> : got ? "ok" in got ? <AnswerView bot={bot} a={got.ok} small onAct={() => {}} /> : <Problem>{got.bad}</Problem> : null}</div>
    </form>
  )
}
