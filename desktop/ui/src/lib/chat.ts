/* The chat: one reply at a time, streamed. What was typed but not sent belongs to the chat it was typed in, and a message
   is never lost when something fails: it goes back in the box. */
import { useSyncExternalStore } from "react"
import { api, awake, stream, sure } from "@/lib/api"
import { get, go } from "@/lib/store"

export interface Msg { id: string; role: "user" | "assistant"; content: string; status: string; model?: string; error?: string; input_tokens?: number; output_tokens?: number; wantStop?: boolean }
export interface Conv { id: string; title: string; messages: Msg[] }
export interface Trouble { text: string; settings?: boolean }
interface C { convs: { id: string; title: string }[]; conv: Conv | null; q: string; pick: string; busy: { msg: Msg; conv: Conv } | null; draft: string; status: string; trouble: Trouble | null; v: number }

let c: C = { convs: [], conv: null, q: "", pick: "", busy: null, draft: "", status: "", trouble: null, v: 0 }
const drafts: Record<string, string> = {}, subs = new Set<() => void>()
export const chat = () => c
export function put(p: Partial<C>) { c = { ...c, ...p, v: c.v + 1 }; subs.forEach(f => f()) }
export const useChat = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => c)

export const ready = () => get().providers.filter(p => p.ready)
export function pick() { const r = ready(); return r.find(p => p.id === c.pick) || r.find(p => p.id === get().settings.defaultProvider) || r[0] || null }

export async function loadChats() { const r = await sure("GET", "/v1/conversations" + (c.q ? "?q=" + encodeURIComponent(c.q) : "")); put({ convs: r.body.conversations || [] }) }

/* The draft, the title and the messages change together, once the chat is here: swapping the draft any earlier would let a
   quick Enter send it to the chat being left. If another chat is chosen meanwhile, this one is dropped. */
let opening = 0
function swap(next: string) { drafts[c.conv?.id || ""] = c.draft; return drafts[next] || "" }
export function newChat() { opening++; put({ draft: c.conv ? swap("") : c.draft, conv: null, trouble: null }) }
export async function openChat(id: string) {
  const mine = ++opening, r = await sure("GET", "/v1/conversations/" + id)
  if (mine !== opening) return
  if (r.status !== 200) { put({ conv: null }); return loadChats() }
  put({ draft: c.conv?.id === id ? c.draft : swap(id), conv: c.busy?.conv.id === id ? c.busy.conv : r.body, trouble: null })   // the one being written is live
}

const DOWN = "Propelo's local service stopped answering, so this wasn't sent. Your message is still in the box. Try again; if it keeps happening, close and reopen the app."
export async function send(text: string) {
  if (!text.trim()) return
  if (c.busy) return put({ draft: text, trouble: { text: `Propelo is still writing in “${c.busy.conv.title || "another chat"}”. Press Stop or wait for it to finish, then send this.` } })
  const p = pick(); if (!p) return go("settings")
  if (!c.conv) {
    let made; try { made = await sure("POST", "/v1/conversations") } catch { made = { status: 0, body: null as any } }
    if (made.status !== 200) return put({ draft: text, trouble: { text: DOWN } })
    put({ conv: { ...made.body, messages: [] } })
  }
  const conv = c.conv!, ms = conv.messages, last = ms[ms.length - 1], prev = ms[ms.length - 2]
  if (last?.status === "error" && prev?.content === text) ms.splice(-2, 2)          // "Try again" replaces the failed attempt
  const reply: Msg = { id: "", role: "assistant", content: "", status: "streaming", model: p.model, error: "" }
  ms.push({ id: "", role: "user", content: text, status: "done" }, reply)
  if (!conv.title) conv.title = text.replace(/\s+/g, " ").slice(0, 60)
  put({ busy: { msg: reply, conv }, draft: "", status: "Thinking…", trouble: null })
  let raf = 0; const paint = () => { raf ||= requestAnimationFrame(() => { raf = 0; put({}) }) }
  const ended = (d: any) => { reply.status = d.status; reply.error = d.error || ""; reply.input_tokens = d.inputTokens; reply.output_tokens = d.outputTokens }
  let r
  try {
    r = await stream("/v1/conversations/" + conv.id + "/messages", { content: text, provider: p.id, model: p.model }, ev => {
      const d = ev.data || {}
      if (ev.event === "start") { reply.id = d.messageId; reply.model = d.model; if (reply.wantStop) void stop() }
      else if (ev.event === "delta") { reply.content += d.text; if (!reply.wantStop) c.status = "Writing…"; paint() }
      else if (ev.event === "retry") put({ status: "The provider didn't answer. Trying once more with the same model…" })
      else if (ev.event === "done") ended(d)
    })
  } catch { r = { status: 0, body: { error: DOWN } }; void awake(12000) }
  let trouble: Trouble | null = null
  if (r.status !== 200) {
    ms.splice(-2, 2)
    trouble = { text: r.body?.error || "That didn't work.", settings: ["no_provider", "no_model", "limit"].includes(r.body?.code) }
    if (c.conv === conv) c.draft = text; else drafts[conv.id] = text
  } else if (reply.status === "streaming") {
    if (r.body?.done) ended(r.body.done)                                            // this call finished before its last event arrived
    else { reply.status = "error"; reply.error = "The reply ended early." }
  }
  put({ busy: null, trouble, status: reply.status === "stopped" ? "Stopped." : reply.status === "error" ? "That reply failed." : "" })
  await loadChats().catch(() => {})
}
export async function stop() {
  const m = c.busy?.msg; if (!m) return
  m.wantStop = true; put({ status: "Stopping…" })
  if (m.id) await api("POST", "/v1/messages/" + m.id + "/cancel").catch(() => {})
}
export function retry() { const ms = c.conv?.messages || [], u = ms[ms.length - 2]; if (u?.role === "user") void send(u.content) }
export const asMarkdown = (x: Conv) => `# ${x.title || "Chat"}\n\n` + x.messages.filter(m => m.content).map(m => `**${m.role === "user" ? "You" : "Propelo" + (m.model ? ` (${m.model})` : "")}:**\n\n${m.content}`).join("\n\n---\n\n") + "\n"
