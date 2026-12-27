/* The window never holds an API key or the local service's token: inside the app every request goes through the shell
   (`rt`, `rt_stream`), which adds the token. Opened in a browser for development, it uses the token from the address. */
export interface Reply<T = any> { status: number; body: T }
export interface StreamEvent { event: string; data: any }

export const shell: any = (window as any).__TAURI__ || null
export const quick = new URLSearchParams(location.search).has("quick")
export const notch = new URLSearchParams(location.search).has("notch")
const devToken = new URLSearchParams(location.hash.slice(1)).get("token") || ""
const headers = { Authorization: "Bearer " + devToken, "Content-Type": "application/json" }
export const GONE = "Propelo's local service didn't answer. Try again."

export async function api<T = any>(method: string, path: string, body?: unknown): Promise<Reply<T>> {
  if (shell) return shell.core.invoke("rt", { method, path, body: body === undefined ? null : body })
  const r = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  return { status: r.status, body: await r.json().catch(() => ({})) }
}
/** The shell starts the local service again if it stops. Wait for it, briefly, before telling the person. */
export async function awake(ms: number): Promise<boolean> {
  for (const end = Date.now() + ms; Date.now() < end; ) {
    try { if ((await api("GET", "/v1/health")).status === 200) return true } catch { /* not yet */ }
    await new Promise(r => setTimeout(r, 200))
  }
  return false
}
/** For requests that are safe to repeat. */
export async function sure<T = any>(method: string, path: string, body?: unknown): Promise<Reply<T>> {
  try { return await api(method, path, body) } catch (e) { if (!(await awake(12000))) throw e; return api(method, path, body) }
}
/** The answer, or an error whose message is written for the person. */
export async function must<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  let r: Reply
  try { r = await api(method, path, body) } catch { throw new Error(GONE) }
  if (r.status !== 200) throw new Error(r.body?.error || GONE)
  return r.body
}
export async function stream(path: string, body: unknown, onEvent: (e: StreamEvent) => void): Promise<Reply> {
  if (shell) { const ch = new shell.core.Channel(); ch.onmessage = onEvent; return shell.core.invoke("rt_stream", { path, body, onEvent: ch }) }
  const r = await fetch(path, { method: "POST", headers, body: JSON.stringify(body) })
  if (!r.ok || !(r.headers.get("content-type") || "").includes("event-stream")) return { status: r.status, body: await r.json().catch(() => ({})) }
  const reader = r.body!.getReader(), dec = new TextDecoder(); let buf = ""
  for (;;) {
    const { done, value } = await reader.read(); if (done) break
    buf += dec.decode(value, { stream: true })
    for (let i; (i = buf.indexOf("\n\n")) >= 0; ) {
      const block = buf.slice(0, i); buf = buf.slice(i + 2)
      const ev = (block.match(/^event: (.*)$/m) || [])[1], data = (block.match(/^data: (.*)$/m) || [])[1]
      if (ev && data) onEvent({ event: ev, data: JSON.parse(data) })
    }
  }
  return { status: 200, body: {} }
}
/** Save text to the person's Downloads folder. Returns where it went, or "" when the browser handled it. */
export async function download(name: string, text: string, type = "text/plain"): Promise<string> {
  if (shell) return shell.core.invoke("save_text", { name, text })
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000)
  return ""
}
/** A chosen file, as text that fits in a request. */
export const asBase64 = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = () => no(new Error("That file couldn't be opened.")); r.readAsDataURL(f) })
