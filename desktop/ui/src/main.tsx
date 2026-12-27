import * as React from "react"
import { createRoot } from "react-dom/client"
import "@/styles/app.css"
import { AskHost } from "@/app/ask"
import { CommandMenu } from "@/app/command"
import { Notch } from "@/app/notch"
import { Quick } from "@/app/quick"
import { Note, Shell } from "@/app/shell"
import { InkProvider } from "@/lib/ink/react"
import { api, notch, quick, shell, stream } from "@/lib/api"
import { loadVoice } from "@/lib/mic"
import { chat, loadChats, newChat, openChat, stop } from "@/lib/chat"
import { get, go, load, loadCore, resumeWatch, running, say, set, stopFind, useApp } from "@/lib/store"
import { ActivityView } from "@/views/activity"
import { AppsView } from "@/views/apps"
import { ChatView } from "@/views/chat"
import { JobsView } from "@/views/jobs"
import { GoalView } from "@/views/goal"
import { MailView } from "@/views/mail"
import { MeView } from "@/views/me"
import { SettingsView } from "@/views/settings"
import { TeamView } from "@/views/team"
import { TodayView } from "@/views/today"

const VIEWS = { mail: MailView, ask: GoalView, me: MeView, today: TodayView, jobs: JobsView, apps: AppsView, team: TeamView, activity: ActivityView, chat: ChatView, settings: SettingsView }

function App() {
  const view = useApp(s => s.view), View = VIEWS[view]
  React.useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey, k = e.key.toLowerCase(), dialog = document.querySelector("[role=dialog],[role=menu]")
      if (mod && k === "k") { e.preventDefault(); set({ command: !get().command }) }
      else if (mod && k === "n") { e.preventDefault(); newChat(); go("chat") }
      else if (mod && k === ",") { e.preventDefault(); go("settings") }
      else if (e.key === "Escape" && !dialog && !e.defaultPrevented) { if (chat().busy) void stop(); else if (running()) void stopFind() }
    }
    document.addEventListener("keydown", key); return () => document.removeEventListener("keydown", key)
  }, [])
  return <><Shell><View /></Shell><Note /><CommandMenu /><AskHost /></>
}

const Starting = ({ text }: { text: string }) => <div id="starting" role="status" className="grid h-full place-items-center p-8 text-center"><p className="max-w-[420px] text-[16px]">{text}</p></div>

class Guard extends React.Component<{ children: React.ReactNode }, { bad: boolean }> {
  state = { bad: false }
  static getDerivedStateFromError() { return { bad: true } }
  render() { return this.state.bad ? <div className="grid h-full place-items-center p-8 text-center"><div className="flex flex-col items-center gap-3"><p>Something in this window broke. Your data is safe on this computer.</p><button type="button" className="cursor-pointer rounded-lg bg-ink px-4 py-2 font-semibold text-paper" onClick={() => location.reload()}>Reload the window</button></div></div> : this.props.children }
}

/* A file dropped beside the box would replace the app with that file. */
for (const e of ["dragover", "drop"]) addEventListener(e, x => x.preventDefault())
const root = createRoot(document.getElementById("root")!)
const show = (node: React.ReactNode) => root.render(<Guard><InkProvider>{node}</InkProvider></Guard>)

async function boot() {
  /* The runtime starts a moment after the window. The first start on a computer can take much longer (the system checks a
     new program before letting it run), so wait while it is still starting and stop only if it has failed. */
  const began = Date.now()
  for (let tries = 1; ; tries++) {
    try { if ((await api("GET", "/v1/health")).status === 200) break } catch { /* not up yet */ }
    const waited = Date.now() - began
    let state = "starting", why = ""
    if (shell && tries % 7 === 0) try { const i = await shell.core.invoke("app_info"); state = i.runtime; why = i.runtimeError || "" } catch { /* keep waiting */ }
    if (waited > 120000 || ["exited", "missing", "failed"].includes(state)) return show(<Starting text={why || "Propelo's local service didn't start. Close the app and open it again. If it keeps happening, see Troubleshooting in the help."} />)
    if (waited > 1200) show(<Starting text={waited > 8000 ? "Starting Propelo… the first start on a computer can take a little longer." : "Starting Propelo…"} />)
    await new Promise(r => setTimeout(r, 150))
  }
  // Reading the saved keys can make the computer ask for its password. Until that is answered nothing can load, so say so.
  const locked = setTimeout(() => show(<Starting text="Waiting for this computer's password store, where your API keys are kept. If it is asking for your password, enter it to continue." />), 2500)
  await loadCore()
  await Promise.all([load(), ...(quick || notch ? [] : [loadChats()]), loadVoice().catch(() => {})])
  clearTimeout(locked)
  if (notch) { document.documentElement.classList.add("quick"); return show(<Notch />) }
  if (quick) { document.documentElement.classList.add("quick"); show(<Quick />) }
  else {
    if (!get().hunt?.profile) set({ view: "jobs" })                                 // the first thing Propelo asks
    show(<App />); resumeWatch()
    shell?.event.listen("open-conversation", (e: any) => { go("chat"); if (e.payload) void openChat(e.payload); else newChat() })
    shell?.event.listen("open-place", (e: any) => { const p = e.payload || {}; if (p.view in VIEWS) void load().then(() => { go(p.view, { bot: p.bot ?? null, task: p.task ?? null, editing: !!p.editing, ...(p.job ? { picked: p.job } : {}), ...(p.app ? { app: p.app } : {}) }); resumeWatch() }) })
    if (get().settings.damagedCopy) say("Your saved data couldn't be read, so Propelo started with an empty list. The old file was kept: " + get().settings.damagedCopy, { bad: true })
  }
  requestAnimationFrame(() => document.querySelectorAll("[data-drag]").forEach(el => el.setAttribute("data-tauri-drag-region", "")))
  if (shell) {
    let report: any = null, readyMs = null
    if (!quick) try {
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))   // the window has drawn by then
      const info = await shell.core.invoke("app_info"); readyMs = info.elapsedMs
      if (info.smokeUpstream) report = await selfCheck(info.smokeUpstream)
    } catch (e) { report = { error: String(e) } }
    shell.core.invoke("ui_ready", { quick, report, readyMs }).catch(() => {})
  }
}
/* The build check only (the shell passes an address when PROPELO_SMOKE_UPSTREAM is set): one real streamed chat through
   the shell against a stand-in provider, then everything it made is removed again. */
async function selfCheck(upstream: string) {
  const out: any = { text: "", events: 0, hunt: (await api("GET", "/v1/hunt")).status, drawn: !!document.querySelector("main h1") }
  await api("PUT", "/v1/providers/ollama", { baseUrl: upstream })
  const chk = await api("POST", "/v1/providers/ollama/check"); out.check = chk.status
  await api("PUT", "/v1/providers/ollama", { model: (chk.body.models || [])[0] || "" })
  const conv = (await api("POST", "/v1/conversations")).body
  const r = await stream(`/v1/conversations/${conv.id}/messages`, { content: "ping", provider: "ollama" }, ev => { out.events++; if (ev.event === "delta") out.text += ev.data.text; if (ev.event === "done") out.status = ev.data.status })
  out.http = r.status
  await api("DELETE", "/v1/conversations/" + conv.id)
  await api("PUT", "/v1/providers/ollama", { baseUrl: "", model: "" })
  return out
}
void boot()
