/* The notch. A black shape at the top of the screen, around the camera where there is one. Small, it shows who is working
   and how far. Held Command makes it listen; let go, it writes down what was said and does it, there. It opens by itself
   when something needs the person, and closes again. It never takes the keyboard, and it never takes a yes by voice. */
import * as React from "react"
import gsap from "gsap"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Face, fetchFaces } from "@/app/crew"
import { Waves } from "@/app/mic"
import { Dots, useHelping } from "@/app/quick"
import { api, must, shell } from "@/lib/api"
import { rest, useEar } from "@/lib/mic"
import { get, load, loadCore, useApp } from "@/lib/store"
import { cn } from "@/lib/utils"

interface Card { kind: "busy" | "needs" | "news" | "yes" | "question"; id: string; bot: string; title: string; text: string; done?: number; total?: number; stop?: string; press?: string; place?: Record<string, unknown>; seal?: string; choices?: string[] }
interface Talk { state: "listening" | "writing" | "said" | "sorry"; text: string }
interface Housing { real: boolean; width: number; height: number; front?: boolean }

const main = (place: Record<string, unknown> | null) => void shell?.core.invoke("open_main", { conversation: null, place })
const LOOK = 6000, READ = 11000                  // how long it stays open for something new, and for an answer

/** What is worth showing, asked for more often while something is going on. */
function useNow(): [Card | null, () => void, boolean] {
  const [card, set] = React.useState<Card | null>(null), [front, setFront] = React.useState(false), live = React.useRef(false), again = React.useRef(() => {})
  React.useEffect(() => {
    let timer = 0, over = false
    const look = async () => {
      clearTimeout(timer)
      try { const c = (await api("GET", "/v1/now")).body.card as Card | null; if (c) setFront(!!((await shell?.core.invoke("notch_shape")) as Housing | null)?.front); if (over) return; live.current = c?.kind === "busy"; set(o => JSON.stringify(o) === JSON.stringify(c) ? o : c) } catch { /* the service is starting again */ }
      if (!over) timer = window.setTimeout(look, live.current ? 700 : 1800)
    }
    again.current = () => void look(); void look()
    return () => { over = true; clearTimeout(timer) }
  }, [])
  return [card, React.useCallback(() => again.current(), []), front]
}

export function Notch() {
  const ear = useEar(), [card, look, front] = useNow(), [talk, setTalk] = React.useState<Talk | null>(null), [cam, setCam] = React.useState<Housing>({ real: false, width: 0, height: 0 })
  const [over, setOver] = React.useState(false), [open, setOpen] = React.useState(""), [on, setOn] = React.useState(() => get().settings.notch !== false), [key, setKey] = React.useState("Command")
  const seen = React.useRef<Set<string> | null>(null), now = React.useRef(card); now.current = card
  const asked = useApp(s => s.asking)
  const free = React.useCallback(async (text: string) => {
    try { await must("POST", "/v1/agent/start", { goal: text }); setTalk(null); look() } catch (e) { setTalk({ state: "sorry", text: e instanceof Error ? e.message : String(e) }) }
  }, [look])
  const help = useHelping(() => setTalk(null), free)
  const act = React.useRef<(t: string) => void>(() => {})
  act.current = text => {
    const c = now.current
    if (c?.kind === "question") { setTalk(null); return void must("POST", "/v1/agent/answer", { text }).then(look, e => setTalk({ state: "sorry", text: String(e.message || e) })) }
    if (c?.kind === "yes") return setTalk({ state: "sorry", text: "I heard you, but I take a yes only from the button, in case I mishear." })
    void help.submit(text)
  }

  React.useEffect(() => {
    fetchFaces()
    void shell?.core.invoke("app_info").then((i: any) => { if (i.wake) setKey(i.wake) })
    void shell?.core.invoke("notch_shape").then((h: Housing) => { setCam(h); void shell.core.invoke("ui_ready", { quick: false, report: null, readyMs: null, notch: h }).catch(() => {}) })
    shell?.event.listen("notch-on", (e: any) => setOn(!!e.payload))
    shell?.event.listen("talk", (e: any) => {
      const p = e.payload || {}
      if (p.state === "listening") { rest(); help.clear(); setTalk({ state: "listening", text: "" }); void loadCore().then(load).catch(() => {}) }
      else if (p.state === "writing") setTalk({ state: "writing", text: "" })
      else if (p.state === "never") { rest(); setTalk(null) }
      else if (p.state === "sorry") { rest(); setTalk({ state: "sorry", text: String(p.text || "") }) }
      else if (p.state === "heard") { rest(); const h = p.heard || {}; if (!h.text) return setTalk({ state: "sorry", text: h.say || "I didn't hear anything." }); setTalk({ state: "said", text: h.text }); act.current(h.text) }
    })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  /* Something new opens it for a moment. What was already there when Propelo started does not. */
  React.useEffect(() => {
    if (!card) { seen.current ??= new Set(); return }
    if (!seen.current) { seen.current = new Set([card.id]); return }
    if (seen.current.has(card.id)) return
    seen.current.add(card.id)
    if (card.kind !== "busy" && !front) setOpen(card.id)
  }, [card, front])
  const answered = help.shown && help.shown.kind !== "busy"
  React.useEffect(() => {                                   // it closes by itself, never while the pointer is on it or a yes is waiting
    if (over || card?.kind === "yes" || card?.kind === "question") return
    if (!open && !answered && talk?.state !== "sorry") return
    const t = window.setTimeout(() => { setOpen(""); if (answered) help.clear(); setTalk(x => x?.state === "listening" || x?.state === "writing" ? x : null) }, answered || talk ? READ : LOOK)
    return () => clearTimeout(t)
  }, [open, answered, talk, over, card, help])

  const waits = !front && (card?.kind === "yes" || card?.kind === "question"), full = !!talk || !!help.shown || over || waits || (!!open && card?.id === open)
  const quiet = !talk && !help.shown && (!card || card.kind === "news" && !full)
  const mode = full ? "open" : quiet ? "rest" : "small"
  const hide = !on && !talk && !help.shown || mode === "rest" && !cam.real

  /* The window is exactly as big as the shape, so nothing beside it is covered. It grows first and the shape follows; it shrinks after. */
  const shape = React.useRef<HTMLDivElement>(null), inner = React.useRef<HTMLDivElement>(null), size = React.useRef([0, 0])
  React.useLayoutEffect(() => {
    const el = inner.current, box = shape.current; if (!el || !box) return
    const fit = () => {
      const want = hide ? [0, 0] : [Math.ceil(el.offsetWidth), Math.ceil(el.offsetHeight)], was = size.current
      if (want[0] === was[0] && want[1] === was[1]) return
      size.current = want
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, say = (w: number, h: number) => void shell?.core.invoke("fit_notch", { width: w, height: h })
      if (!hide) say(Math.max(want[0], box.offsetWidth), Math.max(want[1], box.offsetHeight))
      gsap.killTweensOf(box)
      gsap.to(box, { width: want[0], height: want[1], duration: calm ? 0 : want[1] > was[1] ? 0.42 : 0.26, ease: want[1] > was[1] ? "back.out(1.15)" : "power3.out", onComplete: () => { if (size.current === want) say(want[0], want[1]) } })
    }
    const o = new ResizeObserver(fit); o.observe(el); fit(); return () => o.disconnect()
  }, [hide, mode])

  const top = cam.real ? cam.height : 0
  return (
    <div className="flex h-full items-start justify-center overflow-hidden text-white">
      <div ref={shape} data-notch={hide ? "hidden" : mode} onMouseEnter={() => setOver(true)} onMouseLeave={() => setOver(false)} className={cn("relative overflow-hidden bg-black", mode === "open" ? "rounded-b-[26px]" : "rounded-b-[12px]")}>
        <div ref={inner} className="absolute top-0 left-1/2 w-max -translate-x-1/2">
          {mode === "open" ? <div key="open" className="w-[404px] px-4 pb-4" ref={e => { if (e) e.style.paddingTop = Math.max(14, top + 8) + "px" }}><Open talk={talk} card={card} help={help} levels={ear.levels} seconds={ear.seconds} name={key} look={look} close={() => { setTalk(null); help.clear(); setOpen(""); setOver(false) }} goal={asked?.run?.goal} /></div>
            : mode === "small" && card ? <Small key="small" card={card} cam={cam} />
            : <div key="rest" ref={e => { if (e) { e.style.width = cam.width + "px"; e.style.height = cam.height + "px" } }} />}
        </div>
      </div>
    </div>
  )
}

/** Beside the camera there is room for a face on one side and a number on the other. Without a camera there is room for words. */
function Small({ card, cam }: { card: Card; cam: Housing }) {
  const how = card.kind === "busy" ? card.total ? <span className="text-[12.5px] font-semibold tabular-nums">{card.done}/{card.total}</span> : <Dots /> : <i aria-hidden className="pulse" />
  return (
    <div role="status" className="flex items-center px-2.5" ref={e => { if (e) e.style.height = (cam.real ? cam.height : 34) + "px" }}>
      <span className="flex w-9 items-center"><Face bot={card.bot} round className="size-6" /></span>
      {cam.real ? <><span aria-hidden ref={e => { if (e) e.style.width = cam.width - 8 + "px" }} /><span className="sr-only">{card.title}</span></> : <span className="max-w-[230px] truncate pr-3 text-[13.5px]">{card.title}</span>}
      <span className="flex min-w-9 justify-end">{how}</span>
    </div>
  )
}

function Open({ talk, card, help, levels, seconds, name, look, close, goal }: { name: string; talk: Talk | null; card: Card | null; help: ReturnType<typeof useHelping>; levels: number[]; seconds: number; look: () => void; close: () => void; goal?: string }) {
  const app = useApp(s => s), s = help.shown
  const press = (path: string, body: unknown = {}) => void must("POST", path, body).then(look, look)
  const x = <Button size="icon-sm" variant="ghost" aria-label="Close" onClick={close} className="ml-auto"><Icon name="x" size={14} /></Button>
  const said = talk?.state === "said" ? <p className="mb-2.5 line-clamp-3 text-[14px] text-white/65">“{talk.text}”</p> : null
  if (talk?.state === "listening") return (
    <div role="status" className="flex items-center gap-3.5"><Face bot="guide" round className="size-11" />
      <div className="min-w-0 flex-1"><Waves levels={levels} tall={30} className="h-8 text-[#ff85ba]" /><p className="mt-1 text-[13.5px] text-white/65">{seconds > 0.4 ? "I'm listening. Let go when you're done." : "Listening…"}</p></div></div>
  )
  if (talk?.state === "writing") return <div role="status" className="flex items-center gap-3.5"><Face bot="guide" round className="size-11" /><Dots /><span>Writing that down</span></div>
  if (talk?.state === "sorry") return <div role="alert" className="flex items-start gap-3"><Face bot="guide" round className="size-9" /><p className="min-w-0 flex-1 pt-1 text-pretty">{talk.text}</p>{x}</div>
  if (s) return (
    <div>{said}
      <div className="flex items-start gap-3"><Face bot={s.bot} round className="size-9" />
        <div className="min-w-0 flex-1 pt-1" role="status">
          {s.kind === "busy" ? <span className="flex items-center gap-2.5"><Dots />{s.text}</span> : s.kind === "sorry" ? <p className="text-pretty">{s.text}</p> : s.kind === "done" ? <><b className="font-semibold">{s.title}</b>{s.text ? <p className="mt-0.5 line-clamp-3 text-[14px] text-white/70">{s.text}</p> : null}{s.lines?.length ? <ul className="mt-1.5">{s.lines.map((l, i) => <li key={i} className="truncate border-t border-white/12 py-1.5 text-[14px]">{l.title || l.text}</li>)}</ul> : null}</> : null}
        </div>{s.kind === "busy" ? <Button size="sm" variant="destructive" onClick={help.halt}>Stop</Button> : x}</div>
      {s.kind === "done" && s.next ? <Button size="sm" className="mt-3 ml-12" onClick={() => { main(s.next!.place); close() }}>{s.next.label}</Button> : null}
    </div>
  )
  if (!card) return (
    <div className="flex items-center gap-3"><Face bot="guide" round className="size-9" /><p className="min-w-0 flex-1 text-[14.5px]">{app.voice?.ready && app.settings.talk !== false ? `Hold ${name} and tell me what you need.` : "Nothing needs you right now."}</p><Button size="sm" variant="outline" onClick={() => main(null)}>Open</Button></div>
  )
  return (
    <div>{said || (goal && card.id.startsWith("ask:") && card.text === goal ? <p className="mb-2.5 line-clamp-2 text-[14px] text-white/65">“{goal}”</p> : null)}
      <div className="flex items-start gap-3"><Face bot={card.bot} round className="size-9" />
        <div className="min-w-0 flex-1 pt-0.5" role="status"><b className="font-semibold text-balance">{card.title}</b>{card.text && card.text !== goal ? <p className="line-clamp-4 text-[14px] text-pretty text-white/70">{card.text}</p> : null}</div>
        {card.kind === "busy" ? <Button size="sm" variant="ghost" onClick={() => press(card.stop === "apply" ? "/v1/apply/stop" : card.stop === "hunt" ? "/v1/hunt/stop" : "/v1/agent/stop")}>Stop</Button> : card.kind === "news" || card.kind === "needs" ? x : null}</div>
      {card.kind === "busy" ? <div className={cn("groove mt-3 bg-white/15!", !card.total && "wait")} role="progressbar" aria-label="Progress" aria-valuemin={0} {...(card.total ? { "aria-valuenow": card.done, "aria-valuemax": card.total } : {})}><i ref={e => { if (e) e.style.width = card.total ? `calc(${Math.max(4, ((card.done || 0) / card.total) * 100)}% - 2px)` : "" }} /></div> : null}
      {card.kind === "yes" ? <div className="mt-3 flex gap-2 pl-12"><Button size="sm" onClick={() => press("/v1/agent/yes", { seal: card.seal })}>Yes, do it</Button><Button size="sm" variant="outline" onClick={() => press("/v1/agent/no")}>No</Button></div> : null}
      {card.kind === "question" ? <div className="mt-3 flex flex-wrap gap-2 pl-12">{(card.choices || []).slice(0, 4).map(c => <Button key={c} size="sm" variant="bot" onClick={() => press("/v1/agent/answer", { text: c })}>{c}</Button>)}<Button size="sm" variant="outline" onClick={() => main(card.place || null)}>Type an answer</Button></div> : null}
      {(card.kind === "needs" || card.kind === "news") && card.place ? <Button size="sm" className="mt-3 ml-12" onClick={() => { main(card.place!); close() }}>{card.press || "See it"}</Button> : null}
    </div>
  )
}
