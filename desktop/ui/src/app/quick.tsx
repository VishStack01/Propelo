/* The helper: tap Command anywhere and one of the team appears beside the pointer. Say what you need, or press what it
   offers; it does it there, and shows what came of it. Esc or another tap puts it away. */
import * as React from "react"
import gsap from "gsap"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Face, fetchFaces } from "@/app/crew"
import { Message } from "@/app/message"
import { Mic } from "@/app/mic"
import { api, GONE, must, shell, sure } from "@/lib/api"
import { put, ready, send, stop, useChat } from "@/lib/chat"
import { match, wishes, type Wish } from "@/lib/helper"
import { load, loadCore, nameOf, useApp, type Run } from "@/lib/store"

type Line = { title?: string; text?: string }
type Shown = { bot: string } & ({ kind: "busy"; text: string } | { kind: "done"; title: string; text?: string; lines?: Line[]; next?: { label: string; place: Record<string, unknown> } } | { kind: "sorry"; text: string } | { kind: "chat" })

const open = (place: Record<string, unknown>) => { if (shell) void shell.core.invoke("open_main", { conversation: null, place }); else parent.postMessage({ place }, location.origin) }
const away = () => shell?.core.invoke("hide_quick")

/** Doing what was asked for: one of the things Propelo knows, or `free` for anything said in the person's own words. */
export function useHelping(gone: () => void, free: (text: string) => void | Promise<void>) {
  const app = useApp(s => s), [shown, setShown] = React.useState<Shown | null>(null), turn = React.useRef(0), busy = shown?.kind === "busy"
  const all = React.useMemo(() => wishes(app), [app]), at = React.useRef(all); at.current = all
  async function grant(w: Wish) {
    if (busy) return
    const mine = ++turn.current, show = (s: Shown) => { if (mine === turn.current) setShown(s) }
    if (w.run === "open") { open(w.place!); return void gone() }
    try {
      if (w.run === "today") {
        await load(); const items = (await sure("GET", "/v1/team/today")).body.items as { name: string; title: string }[]
        return show(items.length ? { bot: w.bot, kind: "done", title: `${items.length} thing${items.length === 1 ? "" : "s"} for you`, lines: items.slice(0, 4).map(i => ({ title: i.title })), next: { label: "Open Today", place: { view: "today" } } } : { bot: w.bot, kind: "done", title: "Nothing is waiting for you", text: "I'll say so here when something is." })
      }
      if (w.run === "find") {
        show({ bot: w.bot, kind: "busy", text: "Looking for jobs…" })
        let run = (await must<{ run: Run }>("POST", "/v1/hunt/find")).run
        while (run.state === "running") { show({ bot: w.bot, kind: "busy", text: run.text }); await new Promise(r => setTimeout(r, 350)); run = (await sure("GET", "/v1/hunt")).body.run }
        await load()
        if (run.state === "failed") return show({ bot: w.bot, kind: "sorry", text: run.text })
        if (run.state === "stopped") return show({ bot: w.bot, kind: "done", title: "Stopped", text: "Nothing was changed." })
        return show({ bot: w.bot, kind: "done", title: run.added ? `${run.added} new job${run.added === 1 ? "" : "s"} fit` : "No new jobs this time", text: run.text, next: { label: run.added ? "Go through them" : "Open Jobs", place: { view: "jobs" } } })
      }
      show({ bot: w.bot, kind: "busy", text: "Working on it…" })
      const a = await must("POST", "/v1/team/do", { bot: w.bot, task: w.task, given: {} }); await load()
      show({ bot: w.bot, kind: "done", title: a.headline, text: a.note, lines: (a.rows || []).slice(0, 3), next: { label: "See all of it", place: { view: "team", bot: w.bot, task: w.task } } })
    } catch (e) { show({ bot: w.bot, kind: "sorry", text: e instanceof Error ? e.message : GONE }) }
  }
  async function submit(t: string) {
    if (busy) return
    const best = match(t, at.current).sure
    if (best) return void grant(best)
    turn.current++; setShown(null); await free(t)
  }
  const clear = React.useCallback(() => { turn.current++; setShown(null) }, [])
  const halt = React.useCallback(() => void api("POST", "/v1/hunt/stop").catch(() => {}), [])
  return React.useMemo(() => ({ shown, setShown, grant, submit, clear, halt, all }), [shown, all]) // eslint-disable-line react-hooks/exhaustive-deps
}

export function Quick() {
  const app = useApp(s => s), c = useChat(), [text, setText] = React.useState("")
  const box = React.useRef<HTMLInputElement>(null), card = React.useRef<HTMLDivElement>(null)
  const help = useHelping(() => void away(), async t => {
    if (!ready().length) return setShown({ bot: "guide", kind: "sorry", text: "I can't answer that yet. Questions in your own words need Propelo's AI, which comes when you sign in. It's in Settings, under Account. These I can do now:" })
    setText(""); setShown({ bot: "guide", kind: "chat" }); await send(t)
  })
  const { shown, setShown, all } = help, { list, sure: best } = match(text, all)
  const bot = shown?.bot || "guide", busy = shown?.kind === "busy" || !!c.busy, first = !!app.hunt && !app.hunt.profile

  const enter = React.useCallback(() => {
    box.current?.focus()
    if (card.current && !matchMedia("(prefers-reduced-motion: reduce)").matches) gsap.fromTo(card.current, { scale: 0.9, opacity: 0, y: 8 }, { scale: 1, opacity: 1, y: 0, duration: 0.26, ease: "back.out(1.7)", transformOrigin: "24px 24px", clearProps: "all" })
  }, [])
  /* The window is exactly as tall as what it shows. */
  React.useLayoutEffect(() => {
    const el = card.current; if (!el || !shell) return
    const fit = () => void shell.core.invoke("fit_quick", { height: Math.ceil(el.offsetHeight + 28) })
    const o = new ResizeObserver(fit); o.observe(el); fit(); return () => o.disconnect()
  }, [])
  React.useEffect(fetchFaces, [])
  React.useEffect(() => { enter(); shell?.event.listen("quick-shown", () => { if (!stateRef.current) { help.clear(); setText(""); put({ conv: null, trouble: null, status: "", draft: "" }); void loadCore().then(load) } enter() }) }, [enter])
  const stateRef = React.useRef(busy); stateRef.current = busy                       // still working: tapping again shows it as it is

  const halt = React.useCallback(() => { if (c.busy) void stop(); else help.halt() }, [c.busy, help])
  React.useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key !== "Escape") return; if (busy) halt(); else if (shown || text) { setShown(null); setText(""); box.current?.focus() } else void away() }
    const blur = () => { if (!stateRef.current && !document.querySelector("[data-result]")) void away() }   // looked elsewhere with nothing going on
    document.addEventListener("keydown", key); window.addEventListener("blur", blur)
    return () => { document.removeEventListener("keydown", key); window.removeEventListener("blur", blur) }
  }, [busy, shown, text, halt])

  async function submit(e: React.FormEvent) { e.preventDefault(); const t = text.trim(); if (!t || busy) return; await help.submit(t) }
  const last = c.conv?.messages[c.conv.messages.length - 1]
  return (
    <div className="h-full p-3.5">
      <div ref={card} data-slot="helper" data-drag className="flex max-h-full flex-col gap-3 rounded-[24px] border-[1.5px] border-[#4a3cc0]/45 bg-paper p-3.5 shadow-[0_10px_26px_-10px_rgb(46_36_92/.55)]">
        <div className="flex items-center gap-3">
          <Face bot={bot} round className="size-12" />
          <form onSubmit={submit} className="min-w-0 flex-1">
            <div className="text-[13px] text-quiet">{nameOf(app, bot)}</div>
            <input ref={box} id="quick-input" aria-label="What do you need?" placeholder={first ? "First, tell me what job you want" : "What do you need?"} autoComplete="off" spellCheck={false} disabled={first} value={text} onChange={e => { setText(e.target.value); if (shown?.kind === "sorry") setShown(null) }} className="w-full bg-transparent text-[18px] leading-snug outline-none focus-visible:outline-none" />
          </form>
          {busy || first ? null : <Mic className="-mr-1.5 size-9" onTrouble={e => setShown({ bot: "guide", kind: "sorry", text: e instanceof Error ? e.message : String(e) })} onText={t => { setText(t); box.current?.focus() }} />}
          {busy ? <Button id="quick-stop" size="sm" variant="destructive" onClick={halt}>Stop</Button> : <Button size="icon-sm" variant="ghost" aria-label="Put away" onClick={() => void away()}><Icon name="x" /></Button>}
        </div>
        <div id="quick-answer" aria-live="polite" className="min-h-0 overflow-y-auto empty:hidden">
          {shown?.kind === "busy" ? <p data-result className="flex items-center gap-2.5 rounded-[14px] bg-selected px-3.5 py-2.5 tabular-nums"><Dots />{shown.text}</p> : null}
          {shown?.kind === "sorry" ? <p className="px-1 text-pretty">{shown.text}</p> : null}
          {shown?.kind === "done" ? (
            <div data-result className="flex flex-col gap-2 px-1">
              <h2 className="text-[20px] leading-tight font-bold">{shown.title}</h2>
              {shown.text ? <p className="text-pretty text-quiet">{shown.text}</p> : null}
              {shown.lines?.length ? <ul className="flex flex-col">{shown.lines.map((l, i) => <li key={i} className="border-t border-line py-1.5">{l.title ? <span className="font-semibold">{l.title}</span> : null}{l.text ? <span className="line-clamp-2 block text-[14px]">{l.text}</span> : null}</li>)}</ul> : null}
              {shown.next ? <Button className="mt-1 self-start" onClick={() => { open(shown.next!.place); void away() }}>{shown.next.label}</Button> : null}
            </div>
          ) : null}
          {shown?.kind === "chat" ? <div data-result className="px-1">{c.trouble ? <p className="text-bad">{c.trouble.text}</p> : last?.role === "assistant" ? <Message m={last} /> : null}{!c.busy && c.conv ? <Button size="sm" variant="outline" className="mt-2" id="quick-open" onClick={() => shell?.core.invoke("open_main", { conversation: c.conv!.id, place: null })}>Open this chat</Button> : null}</div> : null}
        </div>
        {first ? <Button className="self-start" onClick={() => { open({ view: "jobs" }); void away() }}>Get started</Button>
          : !busy && (!shown || shown.kind === "sorry") ? <ul aria-label="I can" className="flex flex-wrap gap-2">{(best || !text ? list : [...list.slice(0, 1), ...match("", all).list].filter((w, i, l) => l.findIndex(x => x.id === w.id) === i).slice(0, 5)).map((w, i) => <li key={w.id}><Button size="sm" variant={text && w === best && !i ? "default" : "bot"} data-wish={w.id} onClick={() => { setText(""); void help.grant(w) }}><Icon name={w.run === "open" ? "folder" : "sparkles"} /><span className="max-w-[320px] truncate">{w.label}</span></Button></li>)}</ul> : null}
      </div>
    </div>
  )
}

export const Dots = () => <span aria-hidden className="flex gap-1">{[0, 1, 2].map(i => <i key={i} className="size-1.5 animate-bounce rounded-full bg-ink" ref={el => { if (el) el.style.animationDelay = i * 0.13 + "s" }} />)}</span>
