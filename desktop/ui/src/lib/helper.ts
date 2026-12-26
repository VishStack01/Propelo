/* What the helper beside the pointer can be asked for. Understanding a request needs no AI: it is matched against the things
   Propelo really does. Anything else goes to the AI provider the person set up, or gets an honest "I can't do that yet". */
import type { State } from "@/lib/store"

export interface Wish { id: string; bot: string; label: string; words: string; run: "find" | "today" | "task" | "open"; task?: string; place?: Record<string, unknown> }

const EXTRA: Record<string, string> = {
  visa: "visa permit status sponsor days left work allowed", resume: "resume cv check ats read", employers: "employers companies sponsor sponsoring who list",
  compare: "compare tailor match resume job fit skills", people: "people referral refer message hiring manager recruiter linkedin ask write", cost: "cost sheet sponsor price fee certificate",
  due: "follow up followup due chase remind reply", drill: "practise practice interview prepare questions mock", offer: "offer salary pay check negotiate", dates: "dates visa expire deadline calendar when",
}
export function wishes(s: State): Wish[] {
  const out: Wish[] = [
    { id: "find", bot: "scout", label: "Find new jobs", words: "find new jobs job search look hunt openings roles start scan", run: "find" },
    { id: "today", bot: "guide", label: "What needs me today?", words: "today waiting need needs next do todo plan now what", run: "today" },
  ]
  const n = s.jobs.filter(j => j.stage === "found").length, ready = s.jobs.filter(j => j.stage === "approved").length
  if (n) out.push({ id: "decide", bot: "scout", label: `Decide on ${n} job${n === 1 ? "" : "s"}`, words: "decide approve skip jobs show open list review", run: "open", place: { view: "jobs" } })
  if (ready) out.push({ id: "apply", bot: "tailor", label: `Apply to ${ready} job${ready === 1 ? "" : "s"}`, words: "apply application applications send submit approved", run: "open", place: { view: "apps" } })
  for (const b of s.team?.bots || []) for (const t of b.tasks) if (!t.id.startsWith("go:")) out.push({ id: b.id + ":" + t.id, bot: b.id, label: t.label, words: `${t.label} ${b.name} ${EXTRA[t.id] || ""}`, task: t.id, ...(t.fields.length ? { run: "open" as const, place: { view: "team", bot: b.id, task: t.id } } : { run: "task" as const }) })
  for (const j of s.jobs) if (j.stage !== "skipped") out.push({ id: "job:" + j.id, bot: "tracker", label: `${j.title} at ${j.company}`, words: `open show ${j.title} ${j.company} ${j.location}`, run: "open", place: j.stage === "found" ? { view: "jobs", job: j.id } : { view: "apps" } })
  return out
}

const SMALL = new Set("a an the my me i is are it to of for in on at and or can you please could would do does with some any this that be by hey hi propelo want".split(" "))
const parts = (t: string) => t.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ").split(/\s+/).filter(w => w && !SMALL.has(w))
const alike = (typed: string, word: string) => word === typed || (typed.length > 2 && word.startsWith(typed)) || (word.length > 3 && typed.startsWith(word))
/** Best first. A wish counts as understood when it covers at least half of the words that carry meaning. */
export function match(text: string, all: Wish[]): { list: Wish[]; sure: Wish | null } {
  const typed = parts(text)
  if (!typed.length) return { list: all.filter(w => !w.id.startsWith("job:")).slice(0, 5), sure: null }
  const scored = all.map((w, i) => { const words = parts(w.words), label = parts(w.label); return { w, i, hit: typed.filter(t => words.some(x => alike(t, x))).length / typed.length, near: typed.filter(t => label.some(x => alike(t, x))).length } })
    .filter(x => x.hit > 0).sort((a, b) => b.hit - a.hit || b.near - a.near || a.i - b.i)
  return { list: scored.slice(0, 5).map(x => x.w), sure: scored[0]?.hit >= 0.5 ? scored[0].w : null }
}
