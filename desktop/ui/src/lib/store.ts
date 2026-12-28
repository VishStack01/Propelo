/* One small store for the whole window: what the local service last said, which screen is open, and the messages at the
   corner. Screens read it with useApp and change it only through the functions below. */
import type { Voice } from "@/lib/mic"
import { useSyncExternalStore } from "react"
import { api, must, shell, sure, notch } from "@/lib/api"

export interface Account { email: string; plan: string; until: number | null; onSale: boolean; applications: { free: number; used: number; left: number | null }; ai?: { on: boolean; used: number; left: boolean; renews: boolean } | null; linking: { code: string; url: string } | null; trouble: string; site: string }
export interface Check { gate: string; passed: boolean; value: string; quote: string }
export interface Job {
  id: string; stage: string; title: string; company: string; location: string; workMode: string; salary: string; postedAt: string; url: string; region: string
  checks: Check[]; have: string[]; lack: string[]; sponsor: boolean; offers: boolean; visaSays: { says: string; quote: string; readOn: string; records: string[]; eVerify: boolean }; approvedAt?: string; timeline?: { at: string; event: string }[]; followUps?: { due: string; done?: boolean }[]; apply?: Applied; today?: Read; risk: { level: string; reasons: { why: string; quote: string }[] }
  brief?: { about: string }; openedAt?: string; appliedAt?: string; source?: string
}
export interface Run { state: string; text: string; read: number; added: number; jobsAt?: string; finishedAt?: string }
export interface Profile { roles: string[]; years: number | null; home: string; countries: string[]; remote: boolean; needsVisa: boolean }
export interface Hunt { profile: Profile | null; resume: { name: string; words: number; skills: string[] } | null; welcome?: any; run: Run | null; counts: Record<string, number>; countries: { code: string; name: string }[] }
export interface FieldSpec { id: string; label: string; type: string; hint?: string; when?: string; options?: { value: string; label: string; shows?: string[] }[] }
export interface Bot { id: string; name: string; original: string; colour: string; part: string; does: string; last?: { at: string; text: string }; tasks: { id: string; label: string; fields: FieldSpec[] }[]; features: { n: number; name: string; state: string; note: string }[] }
export interface TeamInfo { bots: Bot[]; jobs: { id: string; label: string }[]; visa: Record<string, any>; me: Record<string, string> }
export interface Act { label: string; do: string; arg: any; main: boolean }
export interface TodayItem { id: string; bot: string; name: string; title: string; text: string; acts: Act[] }
export interface Today { items: TodayItem[]; ready: boolean; visa: { days: number; label: string; tone: string; total: number | null } | null }
export interface Read { at: string; state: "fits" | "no" | "gone" | "unread"; no: { what: string; why: string; quote: string }[]; said: string[] }
export interface Applied { state: string; how: string; at: string; host?: string; say?: string; line?: string; record?: { label: string; value: string; by: string }[]; pressed?: string }
export interface Row { id: string; label: string; type: string; required: boolean; options: string[]; max: number; value: any; state: "ok" | "look" | "ask" | "blank" | "hand"; topic: string; country: string; both?: boolean; file?: string; from: string; once: boolean; filled?: boolean; ai?: "" | "pay" | "write"; why?: string }
export interface Draft { key: string; kind: "pay" | "write"; text: string; why: string; need: string; check: string[]; stock: string[] }
export interface ApplyRun { id: string; title: string; company: string; host: string; state: string; say: string; why?: string; rows: Row[]; left: number; done: number; total?: number; captcha: boolean; bad?: string[]; startedAt: string; seal: string; can: boolean; hold: string; button: string; pressed: string; sending?: boolean; no?: string; today?: Read | null }
export interface Me { details: Record<string, string>; saved: boolean; hint: Record<string, string>; rights: Record<string, { authorized: boolean; needs_sponsorship: boolean; checked_on: string }>; answers: { question: string; label: string; answer: string; at: string; for: string }[]; eeo: string; resume: string; why: string }
export interface Goal { goal: string; startedAt: string; state: "thinking" | "doing" | "yes" | "question" | "done" | "partly" | "answered" | "failed" | "stopped" | "closed"; say: string; why: string; missed: string[]; skills: { title: string; added: boolean }[]; wants: { tool?: string; skill?: string; text: string; choices?: string[]; seal: string } | null
  plan: { tool: string; why: string; asks: boolean; state: "todo" | "now" | "done" | "no" | "out"; times: number }[]; said: [string, string][]; did: string[]; provider: string; model: string; tokens: number }
export interface Asking { run: Goal | null; why: string; past: { goal: string; at: string; state: string; say: string }[] }
export type View = "ask" | "me" | "today" | "jobs" | "apps" | "team" | "activity" | "chat" | "settings"
export interface Note { id: number; text: string; bad?: boolean; undo?: () => void }

export interface State {
  view: View; bot: string | null; task: string | null; editing: boolean; hunt: Hunt | null; jobs: Job[]; team: TeamInfo | null; today: Today | null
  settings: any; providers: any[]; note: Note | null; picked: string | null; command: boolean; run: ApplyRun | null; me: Me | null; app: string | null; asking: Asking | null; voice: Voice | null; account: Account | null
}
let state: State = { view: "today", bot: null, task: null, editing: false, hunt: null, jobs: [], team: null, today: null, settings: {}, providers: [], note: null, picked: null, command: false, run: null, me: null, app: null, asking: null, voice: null, account: null }
const subs = new Set<() => void>()
export const get = () => state
export function set(patch: Partial<State>) { state = { ...state, ...patch }; subs.forEach(f => f()) }
export function useApp<T>(pick: (s: State) => T): T {
  return useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => pick(state))
}

export const running = (s: State = state) => s.hunt?.run?.state === "running"
export const nameOf = (s: State, bot: string) => s.team?.bots.find(b => b.id === bot)?.name || bot

/* News can arrive out of order. `turn` goes up with every answer the person gives, and what was asked for before it is dropped. */
let turn = 0, loads = 0
export async function load() {
  const t = turn, mine = ++loads
  const [apply, hunt, jobs, team, today, account] = await Promise.all([sure("GET", "/v1/apply"), sure<Hunt>("GET", "/v1/hunt"), sure("GET", "/v1/hunt/jobs"), sure<TeamInfo>("GET", "/v1/team"), sure<Today>("GET", "/v1/team/today"), sure<Account>("GET", "/v1/account")])
  const found = (await sure("GET", "/v1/hunt/jobs?stage=found")).body.jobs as Job[]   // in the order worth reading; the other stages in the order decided
  if (mine !== loads) return                                 // a newer look is on its way
  set({ ...(t === turn ? { run: live(apply.body.run), me: apply.body.me } : {}), hunt: hunt.body, account: account.body, jobs: [...found, ...(jobs.body.jobs as Job[]).filter(j => j.stage !== "found")], team: team.body, today: today.body })
}
/* The account: who is signed in, and how many of the free applications are left. While the person is confirming the code
   on the website, ask every second and a half whether they have. */
let linkBeat = 0
export async function loadAccount() {
  const a = (await sure<Account>("GET", "/v1/account")).body
  set({ account: a }); clearTimeout(linkBeat)
  if (a.linking) linkBeat = window.setTimeout(() => void loadAccount().catch(() => {}), 1500)
  return a
}
export async function accountDo(what: string) { await must("POST", "/v1/account/" + what, {}); return loadAccount() }
export async function loadCore() {
  const [p, s] = await Promise.all([sure("GET", "/v1/providers"), sure("GET", "/v1/settings")])
  set({ providers: p.body.providers || [], settings: s.body || {} })
  const dark = notch || s.body.theme === "dark" || (s.body.theme !== "light" && matchMedia("(prefers-color-scheme: dark)").matches)
  document.documentElement.classList.toggle("dark", dark)
  shell?.core.invoke("set_wake", { on: s.body.wake !== false }).catch(() => {})
}

let noteTimer = 0
export function say(text: string, more: Partial<Note> = {}) {
  if (state.view === "apps" && !more.bad && !more.undo) return          // the board already says it, where the person is looking
  clearTimeout(noteTimer); const id = Date.now() + Math.random()
  set({ note: { id, text, ...more } }); noteTimer = window.setTimeout(() => { if (state.note?.id === id) set({ note: null }) }, more.undo ? 9000 : 6000)
}
export const oops = (e: unknown) => say(e instanceof Error ? e.message : String(e), { bad: true })

/** Open a screen. The heading takes the focus, so a screen reader and the keyboard both land in the right place. */
export function go(view: View, more: Partial<State> = {}) {
  set({ view, bot: null, task: null, note: null, command: false, ...(view === "jobs" ? {} : { editing: false }), ...more })
  requestAnimationFrame(() => {
    // Not when something on the new screen already has it: the message box takes it by itself, and someone may be typing.
    const at = document.activeElement
    if (!state.command && !(at && at !== document.body && at.closest("main"))) document.querySelector<HTMLElement>("main h1")?.focus({ preventScroll: true })
  })
}

let timer = 0
function watch() {
  clearTimeout(timer)
  timer = window.setTimeout(async () => {
    try { const r = await sure<Hunt>("GET", "/v1/hunt"); if (r.body.run?.state === "running") { set({ hunt: r.body }); watch() } else await load() }
    catch { say("Propelo's local service stopped answering. Close and reopen the app.", { bad: true }) }
  }, 400)
}
export async function find() {
  try { const r = await must("POST", "/v1/hunt/find"); set({ hunt: { ...state.hunt!, run: r.run }, editing: false }); await load(); if (running()) watch() } catch (e) { oops(e); await load() }
}
export async function stopFind() { await api("POST", "/v1/hunt/stop").catch(() => {}) }
export const resumeWatch = () => { if (running()) watch(); follow() }

/** Once the employer has confirmed it, the application itself holds the story and nothing is running. */
const live = (r: ApplyRun | null) => (r?.state === "sent" ? null : r)
/* What was asked for in the person's own words. Answers to older questions are dropped, as below. */
let asked = 0, beat = 0
export async function loadAsk() { const mine = ++asked, r = (await sure("GET", "/v1/agent")).body as Asking; if (mine === asked) { set({ asking: r }); clearTimeout(beat); if (["thinking", "doing"].includes(r.run?.state || "")) beat = window.setTimeout(() => void loadAsk().catch(() => {}), 400) } }
export async function askDo(path: string, body: unknown = {}): Promise<boolean> {
  asked++; clearTimeout(beat)
  try { await must("POST", "/v1/agent/" + path, body); await loadAsk(); return true } catch (e) { oops(e); await loadAsk().catch(() => {}); return false }
}
/* The application being worked on. While Propelo or the person is busy in Chrome, ask how it is going twice a second. */
const LIVE = new Set(["opening", "filling", "yours"])
let pace = 0
export function follow() {
  clearTimeout(pace)
  if (!LIVE.has(state.run?.state || "")) return
  pace = window.setTimeout(async () => {
    try {
      const t = turn, was = state.run?.state, r = (await sure("GET", "/v1/apply")).body
      if (t !== turn) { /* the person has just done something newer */ } else if (r.run?.state !== was) await load(); else set({ run: live(r.run) })
    } catch { /* the next look will tell */ }
    follow()
  }, 450)
}
/** One request about the application. Whatever comes back is what the window shows. */
export async function applyDo(path: string, body: unknown = {}, method = "POST"): Promise<boolean> {
  turn++
  try { const r = await must(method, "/v1/apply/" + path, body); turn++; set({ ...("run" in r ? { run: live(r.run) } : {}), ...("me" in r ? { me: r.me } : {}) }); await load(); follow(); return true }
  catch (e) { oops(e); return false }
}

/** A draft for one question, from what the person gave. It comes back to be read; nothing is put in the form. */
export async function applyDraft(key: string, notes: string): Promise<Draft | null> {
  try { return (await must("POST", "/v1/apply/draft", { key, notes })).draft as Draft }
  catch (e) { oops(e); return null }
}

const DONE: Record<string, (j: Job) => string> = { approved: j => `Approved ${j.title} at ${j.company}. It's in Applications, ready to start.`, skipped: j => `Skipped ${j.title} at ${j.company}.`, applied: j => `Noted: you applied to ${j.company}.`, found: j => `${j.company} is back in Jobs.` }
export async function move(id: string, to: string, quiet = false): Promise<boolean> {
  const before = state.jobs.find(j => j.id === id)?.stage
  try {
    const { job } = await must("POST", "/v1/hunt/move", { id, to })
    await load()
    if (!quiet) say((DONE[to] || (() => "Saved."))(job), before === "found" ? { undo: () => void move(id, "found", true) } : {})
    return true
  } catch (e) { oops(e); await load(); return false }
}
export async function openJob(id: string) {
  try { await must("POST", "/v1/hunt/open", { id }); await load(); say("Opened in your browser. Come back here when you've sent it.") } catch (e) { oops(e) }
}
/** Do what a line on Today, or a command, asks for. */
export async function act(a: Act) {
  if (a.do === "view") return go(a.arg)
  if (a.do === "app") return go("apps", { app: a.arg.id })
  if (a.do === "task") return go("team", { bot: a.arg.bot, task: a.arg.task })
  if (a.do === "edit") return go("jobs", { editing: true })
  if (a.do === "find") { go("jobs"); return find() }
  if (a.do === "open") return openJob(a.arg.id)
  if (a.do === "move") { await move(a.arg.id, a.arg.to); return }
  if (a.do === "do") try { await must("POST", "/v1/team/do", a.arg); await load(); say("Noted.") } catch (e) { oops(e) }
}
