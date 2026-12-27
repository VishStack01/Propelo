/* The microphone, as the windows see it. The shell opens it and turns the sound into words on this computer; a page only
   learns how loud it is, for the moving bars, and gets the words. One at a time: starting it anywhere stops nothing else. */
import { useSyncExternalStore } from "react"
import { api, must, shell, sure } from "@/lib/api"
import { get, set } from "@/lib/store"

export interface VoiceModel { id: string; name: string; does: string; bytes: number; disk: number; by: string; here: boolean }
export interface Voice { ready: boolean; model: string; why: string; trouble: string; getting: { id: string; done: number; total: number; step: string } | null; words: string[]; short: { say: string; put: string }[]; models: VoiceModel[] }
export interface Heard { text: string; raw: string; seconds: number; say: string }
interface Ear { state: "off" | "opening" | "on" | "writing"; who: string; levels: number[]; seconds: number }

const QUIET: number[] = Array(44).fill(0)
let ear: Ear = { state: "off", who: "", levels: QUIET, seconds: 0 }
const subs = new Set<() => void>()
const put = (p: Partial<Ear>) => { ear = { ...ear, ...p }; subs.forEach(f => f()) }
export const useEar = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => ear)
export const hearing = () => ear.state !== "off"
void shell?.event.listen("mic-level", (e: any) => put({ levels: [...ear.levels.slice(1), Number(e.payload?.level) || 0], seconds: Number(e.payload?.seconds) || 0 }))
export const rest = () => put({ state: "off", who: "", levels: QUIET, seconds: 0 })

/* Something can go wrong with a microphone at every step, and each message is written for the person by whoever noticed. */
const words = (e: unknown) => new Error(typeof e === "string" ? e : e instanceof Error ? e.message : "The microphone didn't work.")
export async function listen(who: string) {
  if (hearing()) return
  put({ state: "opening", who, levels: QUIET, seconds: 0 })
  try { await shell.core.invoke("mic_start"); if (ear.who === who) put({ state: "on" }); else await shell.core.invoke("mic_stop", { keep: false }) } catch (e) { rest(); throw words(e) }
}
export async function finish(): Promise<Heard> {
  put({ state: "writing" })
  try { return await shell.core.invoke("mic_stop", { keep: true }) } catch (e) { throw words(e) } finally { rest() }
}
export async function forget() { rest(); await shell.core.invoke("mic_stop", { keep: false }).catch(() => {}) }

/** What is said joins what was typed. */
export const join = (typed: string, said: string) => (typed.trim() ? typed.replace(/\s+$/, "") + " " + said : said)

/* ---- the speech model */
let beat = 0
export async function loadVoice() {
  const r = await sure<Voice>("GET", "/v1/voice"), v = r.status === 200 ? r.body : null
  set({ voice: v })
  clearTimeout(beat); if (v?.getting) beat = window.setTimeout(() => void loadVoice().catch(() => {}), 450)
  tell()
}
/** The shell listens for the held key only when there is something here to understand it with. */
export function tell() {
  const s = get()
  shell?.core.invoke("set_talk", { on: !!s.voice?.ready && s.settings.talk !== false }).catch(() => {})
  shell?.core.invoke("set_notch", { on: s.settings.notch !== false }).catch(() => {})
}
export async function voiceDo(path: string, body: unknown = {}, method = "POST") { await must(method, "/v1/voice" + path, body); await loadVoice() }
/** The person changed how a name is written before sending. Next time it is written that way. */
export async function learn(heard: string, sent: string): Promise<string[]> { return heard && sent ? ((await api("POST", "/v1/voice/learn", { heard, sent }).catch(() => null))?.body?.learned || []) : [] }
