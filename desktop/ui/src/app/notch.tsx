/* The notch. A black shape at the top of the screen: around the camera where there is one, a small island where there isn't.
   At rest it is out of the way. Working, it is a strip as wide as its word. Point at it and it opens into a short list of
   who is doing what. When something needs the person, or is done, a card comes down out of it, and folds back in.
   It takes the keyboard only while the person types in it, and it never takes a yes by voice. */
import * as React from "react"
import gsap from "gsap"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Face, fetchFaces, lightOf } from "@/app/crew"
import { Waves } from "@/app/mic"
import { Dots, useHelping } from "@/app/quick"
import { api, must, shell, sure } from "@/lib/api"
import { finish, forget, listen, loadVoice, rest, useEar } from "@/lib/mic"
import { get, load, loadCore, useApp } from "@/lib/store"
import { cn } from "@/lib/utils"

interface Step { text: string; state: string }
interface Card { kind: "busy" | "needs" | "news" | "yes" | "question"; id: string; bot: string; title: string; text: string; word?: string; goal?: string; steps?: Step[]; done?: number; total?: number; stop?: string; press?: string; place?: Record<string, unknown>; seal?: string; choices?: string[] }
interface Talk { state: "listening" | "writing" | "said" | "sorry"; text: string; held?: boolean }
interface Housing { real: boolean; width: number; height: number; front?: boolean }
interface Todo { id: string; bot: string; name: string; title: string; text: string; acts: { label: string; do: string; arg: any }[] }
type Mode = "rest" | "strip" | "peek" | "card" | "hello"

const ask = (cmd: string, args?: object): Promise<any> | undefined => shell?.core.invoke(cmd, args).catch(() => null)
const main = (place: Record<string, unknown> | null) => void ask("open_main", { conversation: null, place })
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches
const LOOK = 6500, READ = 12000                  // how long it stays open for something new, and for an answer
const var_ = (name: string, value: string) => (e: HTMLElement | null) => { e?.style.setProperty(name, value) }

/** What is worth showing, asked for more often while something is going on. */
function useNow() {
  const [now, set] = React.useState<{ cards: Card[]; hello: boolean; front: boolean }>({ cards: [], hello: false, front: false }), again = React.useRef(() => {})
  React.useEffect(() => {
    let timer = 0, over = false, live = false
    const look = async () => {
      clearTimeout(timer)
      try {
        const b = (await api("GET", "/v1/now")).body, cards = (b.cards || []) as Card[]
        const front = cards.length || b.hello ? !!((await ask("notch_shape")) as Housing | null)?.front : false
        if (over) return
        live = cards.some(c => c.kind === "busy"); const next = { cards, hello: !!b.hello, front }
        set(o => JSON.stringify(o) === JSON.stringify(next) ? o : next)
      } catch { /* the service is starting again */ }
      if (!over) timer = window.setTimeout(look, live ? 700 : 1800)
    }
    again.current = () => void look(); void look()
    return () => { over = true; clearTimeout(timer) }
  }, [])
  return { ...now, look: React.useCallback(() => again.current(), []) }
}

export function Notch() {
  const ear = useEar(), { cards, hello, front, look } = useNow(), settings = useApp(s => s.settings)
  const [talk, setTalk] = React.useState<Talk | null>(null), [cam, setCam] = React.useState<Housing>({ real: false, width: 0, height: 0 }), [key, setKey] = React.useState("Command")
  const [over, setOver] = React.useState(false), [open, setOpen] = React.useState(""), [on, setOn] = React.useState(() => get().settings.notch !== false), [quiet, setQuiet] = React.useState(false)
  const [shut, setShut] = React.useState(false), [typing, setTyping] = React.useState(false), [todo, setTodo] = React.useState<Todo[] | null>(null), [hi, setHi] = React.useState(false)
  const bye = React.useRef(() => {}), said = React.useRef(false), seen = React.useRef<Set<string> | null>(null), now = React.useRef(cards); now.current = cards
  const waiting = cards.find(c => c.kind === "yes" || c.kind === "question"), busy = cards.find(c => c.kind === "busy")

  const free = React.useCallback(async (text: string) => {
    try { await must("POST", "/v1/agent/start", { goal: text }); setTalk(null); look() } catch (e) { setTalk({ state: "sorry", text: e instanceof Error ? e.message : String(e) }) }
  }, [look])
  const help = useHelping(() => setTalk(null), free), helped = React.useRef(help); helped.current = help
  const act = React.useRef<(t: string, spoken: boolean) => void>(() => {})
  act.current = (text, spoken) => {
    const c = now.current.find(x => x.kind === "yes" || x.kind === "question")
    if (c?.kind === "question") { setTalk(null); return void must("POST", "/v1/agent/answer", { text }).then(look, e => setTalk({ state: "sorry", text: String(e.message || e) })) }
    if (c?.kind === "yes") return setTalk({ state: "sorry", text: spoken ? "I heard you, but I take a yes only from the button, in case I mishear." : "Press Yes or No for that one first." })
    void help.submit(text)
  }
  const heard = React.useCallback((h: { text?: string; say?: string }) => { rest(); if (!h.text) return setTalk({ state: "sorry", text: h.say || "I didn't hear anything." }); setTalk({ state: "said", text: h.text }); act.current(h.text, true) }, [])
  const sorry = React.useCallback((e: unknown) => { rest(); setTalk({ state: "sorry", text: e instanceof Error ? e.message : String(e || "") }) }, [])

  const keys = React.useCallback((x: boolean) => { setTyping(x); void ask("notch_keys", { on: x }) }, [])
  const close = React.useCallback(() => { setTalk(null); helped.current.clear(); setOpen(""); setOver(false); keys(false) }, [keys])

  React.useEffect(() => {
    fetchFaces()
    const shape = () => ask("notch_shape")?.then((h: Housing | null) => { if (h) setCam(h); return h })
    void ask("app_info")?.then((i: any) => { if (i?.wake) setKey(i.wake) })
    void shape()?.then((h: Housing | null) => ask("ui_ready", { quick: false, report: null, readyMs: null, notch: h || {} }))
    const on_ = (name: string, f: (p: any) => void) => void shell?.event.listen(name, (e: any) => f(e.payload))
    on_("notch-on", p => { setOn(!!p); void loadCore() })
    on_("notch-quiet", p => setQuiet(!!p))
    on_("notch-moved", () => void shape())
    on_("notch-escape", () => { setShut(true); bye.current(); close(); void forget() })
    on_("talk", p => {
      if (p?.state === "listening") { rest(); helped.current.clear(); setHi(false); setTalk({ state: "listening", text: "", held: true }); void loadCore().then(load).catch(() => {}) }
      else if (p?.state === "writing") setTalk({ state: "writing", text: "" })
      else if (p?.state === "never") { rest(); setTalk(null) }
      else if (p?.state === "sorry") sorry(p.text)
      else if (p?.state === "heard") heard(p.heard || {})
    })
  }, [close, heard, sorry])

  /* Something new opens it for a moment. What was already there when Propelo started does not. */
  React.useEffect(() => {
    const first = !seen.current; seen.current ??= new Set()
    for (const c of cards) { if (seen.current.has(c.id)) continue; seen.current.add(c.id); if (!first && c.kind !== "busy" && !front && !quiet) setOpen(c.id) }
  }, [cards, front, quiet])
  /* Once a day, if there is something to say: who has what for the person. */
  React.useEffect(() => {
    if (!hello) { said.current = false; return }
    if (said.current || front || quiet || cards.length || talk || hi) return
    void sure("GET", "/v1/team/today").then(r => { const items = r.body.items as Todo[]; if (items.length && !said.current) { setTodo(items); setHi(true) } }).catch(() => {})
  }, [hello, front, quiet, cards.length, talk, hi])
  const greeted = (how: "seen" | "nah") => { said.current = true; setHi(false); void api("POST", "/v1/now/hello", { said: how }).then(look) }

  bye.current = () => { if (hi) greeted("nah") }          // Escape on a good morning is a "not now"

  const answered = !!help.shown && help.shown.kind !== "busy"
  React.useEffect(() => {                                   // it closes by itself, never while the pointer is on it, a yes is waiting or someone types
    if (over || typing || waiting || !open && !answered && talk?.state !== "sorry") return
    const t = window.setTimeout(() => { setOpen(""); if (answered) helped.current.clear(); setTalk(x => x?.state === "listening" || x?.state === "writing" ? x : null) }, answered || talk ? READ : LOOK)
    return () => clearTimeout(t)
  }, [open, answered, talk, over, typing, waiting])

  /* Pointing at it opens it after a moment, and leaving it closes it after a moment, so passing by does neither. */
  const wait = React.useRef(0)
  const onIt = React.useRef(false)
  const point = React.useCallback((x: boolean) => { if (x === onIt.current) return; onIt.current = x; clearTimeout(wait.current); if (!x) setShut(false); wait.current = window.setTimeout(() => setOver(x), x ? 110 : 320) }, [])
  /* What the shell sees of the pointer, for when the system tells this window nothing. The thing under it lights up here too. */
  React.useEffect(() => void shell?.event.listen("notch-at", (e: any) => {
    const p = e.payload || {}, box = document.querySelector("[data-notch]")?.getBoundingClientRect(), x = innerWidth / 2 + p.x
    const on = !!p.on && !!box && x >= box.left - 3 && x <= box.right + 3 && p.y <= Math.max(box.bottom + 3, 10)
    document.querySelectorAll("[data-under]").forEach(el => el.removeAttribute("data-under"))
    if (on) document.elementFromPoint(x, Math.max(0, p.y))?.closest("button")?.setAttribute("data-under", "")
    point(on)
  }), [point])
  React.useEffect(() => { if (over) { void sure("GET", "/v1/team/today").then(r => setTodo(r.body.items || [])).catch(() => {}); void loadVoice().catch(() => {}) } }, [over])

  const talking = talk?.state === "listening" || talk?.state === "writing", shown = cards.find(c => c.id === open)
  const mode: Mode = talking ? "strip" : talk || answered ? "card" : typing || over && !shut && !waiting && !shown ? "peek" : waiting && !front && !quiet ? "card" : shown && !front ? "card" : hi ? "hello" : busy || help.shown || cards.some(c => c.kind === "needs" || c.kind === "yes" || c.kind === "question") ? "strip" : "rest"
  const hide = !talking && !talk && !help.shown && (!on || quiet && mode !== "peek")
  const wide = mode === "peek" || mode === "card" || mode === "hello"
  React.useEffect(() => { void ask("notch_open", { on: wide || talking }) }, [wide, talking])

  const speak = () => { helped.current.clear(); setTalk({ state: "listening", text: "" }); void listen("notch").catch(sorry) }
  const spoken = () => { setTalk({ state: "writing", text: "" }); void finish().then(heard, sorry) }
  const inside = mode === "rest" ? <Rest cam={cam} dot={cards.some(c => c.kind === "news") && !front} />
    : mode === "strip" ? <Strip cam={cam} talk={talk} card={busy || cards[0]} help={help.shown?.kind === "busy" ? help.shown : null} levels={ear.levels} seconds={ear.seconds} done={talk?.held ? undefined : spoken} drop={() => { setTalk(null); void forget() }} />
    : mode === "hello" ? <Hello items={todo || []} cam={cam} show={() => { greeted("seen"); main({ view: "today" }) }} nah={() => greeted("nah")} />
    : mode === "peek" ? <Peek cam={cam} cards={cards} todo={todo} name={key} typing={typing} keys={keys} say={t => { keys(false); setTalk({ state: "said", text: t }); act.current(t, false) }} speak={speak} close={close} look={look} find={() => { const w = help.all.find(x => x.id === "find"); if (w) void help.grant(w) }} />
    : <Told cam={cam} talk={talk} cards={waiting && !talk && !answered ? [waiting] : cards.filter(c => c.kind !== "busy")} at={open} turn={setOpen} help={help} look={look} close={close} />

  return <div className="flex h-full items-start justify-center overflow-hidden"><Shape mode={hide ? "hidden" : mode} cam={cam} wide={wide} onPoint={point}>{inside}</Shape></div>
}

/* The window is as big as the shape and its shadow, so nothing beside it is covered. It grows before the shape does and
   shrinks after. What was inside fades while the shape folds over it, so it is never an empty black box. */
function Shape({ mode, cam, wide, onPoint, children }: { mode: Mode | "hidden"; cam: Housing; wide: boolean; onPoint: (x: boolean) => void; children: React.ReactNode }) {
  const shape = React.useRef<HTMLDivElement>(null), inner = React.useRef<HTMLDivElement>(null), size = React.useRef([0, 0, 0]), was = React.useRef<{ mode: string; node: React.ReactNode; wide: boolean }>({ mode: "", node: null, wide: false })
  const [leaving, setLeaving] = React.useState<{ node: React.ReactNode; n: number; wide: boolean } | null>(null), hidden = mode === "hidden", gap = cam.real ? 0 : hidden ? 0 : mode === "rest" ? 3 : 7
  React.useLayoutEffect(() => {
    const el = inner.current, box = shape.current; if (!el || !box) return
    const side = wide ? 22 : cam.real ? 10 : 0, foot = wide ? 26 : 0
    const fit = () => {
      const w = hidden ? 0 : Math.ceil(el.offsetWidth), h = hidden ? 0 : Math.ceil(el.offsetHeight), round = wide ? 28 : cam.real ? Math.min(12, h / 2) : h / 2, old = size.current
      if (w === old[0] && h === old[1] && side === old[2]) return
      const grows = w * h >= old[0] * old[1], fast = calm(), tell = (a: number, b: number) => void ask("fit_notch", { width: a ? a + side * 2 : 0, height: b ? b + gap + foot : 0 })
      const mine = size.current = [w, h, side]
      if (!hidden) void ask("fit_notch", { width: Math.max(w, box.offsetWidth) + 44, height: Math.max(h, box.offsetHeight) + gap + 26 })
      gsap.killTweensOf(box)
      gsap.to(box, { width: w, height: h, borderRadius: cam.real ? `0 0 ${round}px ${round}px` : `${round}px`, marginTop: gap, duration: fast ? 0 : grows ? 0.46 : 0.3, ease: grows ? "elastic.out(0.9, 0.92)" : "power3.inOut", onComplete: () => { if (size.current === mine) tell(w, h) } })
      if (!fast && grows) gsap.fromTo(el, { opacity: 0.55, scale: 0.95 }, { opacity: 1, scale: 1, duration: 0.22, ease: "power2.out", transformOrigin: "50% 0", clearProps: "transform,opacity" })
    }
    const o = new ResizeObserver(fit); o.observe(el); fit(); return () => o.disconnect()
  }, [hidden, mode, cam, wide, gap])
  React.useLayoutEffect(() => {
    const old = was.current; was.current = { mode, node: children, wide }
    if (old.mode === mode || !old.mode || calm()) return
    const n = Date.now(); setLeaving({ node: old.node, n, wide: old.wide }); const t = window.setTimeout(() => setLeaving(l => l?.n === n ? null : l), old.wide && !wide ? 290 : 180); return () => clearTimeout(t)
  }, [mode]) // eslint-disable-line react-hooks/exhaustive-deps
  React.useLayoutEffect(() => { if (was.current.mode === mode) was.current.node = children })
  return (
    <div ref={shape} data-notch={mode} data-open={wide || leaving?.wide || undefined} data-real={cam.real && !hidden || undefined} onMouseEnter={() => onPoint(true)} onMouseLeave={() => onPoint(false)} className="island">
      <div className="island-in" ref={var_("--cam", (cam.real ? cam.height : 6) + "px")}>
        <div key={mode} className="absolute top-0 left-1/2 flex w-0 justify-center"><div ref={inner} data-inside className="w-max shrink-0">{hidden ? null : children}</div></div>
        {leaving ? <div key={leaving.n} aria-hidden inert ref={e => { if (e && !gsap.isTweening(e)) gsap.to(e, leaving.wide && !wide ? { opacity: 0, scale: 0.72, transformOrigin: "50% 0", duration: 0.29, ease: "power2.in" } : { opacity: 0, duration: 0.17, ease: "power1.out" }) }} className="pointer-events-none absolute top-0 left-1/2 flex w-0 justify-center"><div className="w-max shrink-0">{leaving.node}</div></div> : null}
      </div>
    </div>
  )
}

/** At rest: only the camera, or a sliver at the top edge. A dot when there is news. */
function Rest({ cam, dot }: { cam: Housing; dot: boolean }) {
  return <div role="img" aria-label={dot ? "Propelo has news" : "Propelo"} className="flex items-center justify-end" ref={e => { if (e) { e.style.width = (cam.real ? cam.width + (dot ? 44 : 0) : dot ? 84 : 72) + "px"; e.style.height = (cam.real ? cam.height : 9) + "px"; e.style.paddingRight = (cam.real ? 9 : 6) + "px" } }}>{dot ? <i aria-hidden className={cn("rounded-full bg-[#ff7fb6]", cam.real ? "size-2" : "size-[5px]")} /> : null}</div>
}

/** One word on one side, one moving thing on the other, and the camera between them. As wide as it needs to be. */
function Strip({ cam, talk, card, help, levels, seconds, done, drop }: { cam: Housing; talk: Talk | null; card?: Card; help: { bot: string; text?: string } | null; levels: number[]; seconds: number; done?: () => void; drop: () => void }) {
  const hears = talk?.state === "listening", bot = talk ? "guide" : help?.bot || card?.bot || "guide", needs = !talk && !help && card && card.kind !== "busy"
  const word = hears ? "Listening" : talk ? "Writing" : help ? "Working" : needs ? (card.kind === "needs" ? card.title : "Your turn") : card?.word || "Working"
  const thing = hears ? <><Waves levels={levels.slice(cam.real ? -9 : -13)} tall={18} className="text-[#ff9cc8]" />{done ? <><button type="button" aria-label="Forget what I said" onClick={drop} className="grid size-6 cursor-pointer place-items-center rounded-full hover:bg-white/15"><Icon name="x" size={12} /></button><button type="button" aria-label="Done talking" onClick={done} className="grid size-6 cursor-pointer place-items-center rounded-full bg-white text-black"><Icon name="check" size={13} /></button></> : null}</>
    : needs ? <i aria-hidden className="pulse" /> : card?.kind === "busy" && card.total && !talk && !help ? <span className="text-[13px] font-semibold tabular-nums">{card.done}/{card.total}</span> : <Dots />
  return (
    <div role="status" aria-label={hears ? `Listening, ${Math.floor(seconds)} seconds` : card && !talk && !help ? card.title : word} className={cn("relative grid items-center", cam.real ? "grid-cols-[1fr_auto_1fr]" : "grid-cols-[auto_auto]")} ref={e => { if (e) e.style.height = (cam.real ? cam.height : 36) + "px" }}>
      <i aria-hidden className="strip-light" ref={var_("--who", lightOf(bot))} />
      <span className={cn("relative flex items-center gap-2 pl-2 text-[13.5px] font-semibold", cam.real ? "pr-2" : "pr-7 pl-1.5")}><Face bot={bot} round className={cam.real ? "size-[22px]" : "size-6"} /><span className="max-w-[190px] truncate">{word}</span></span>
      {cam.real ? <span aria-hidden ref={e => { if (e) e.style.width = cam.width - 6 + "px" }} /> : null}
      <span className="relative flex items-center justify-end gap-1.5 pr-3">{thing}</span>
    </div>
  )
}

/** The line beside the camera, at the top of everything that opens. */
function Top({ cam, children }: { cam: Housing; children?: React.ReactNode }) {
  return <div className="flex items-center justify-between pr-2.5 pl-4" ref={e => { if (e) e.style.height = Math.max(cam.real ? cam.height : 0, 34) + "px" }}><span className="text-[13px] font-semibold text-white/70">propelo<span className="text-[#ff85ba]">.</span></span><span className="flex items-center gap-0.5">{children}</span></div>
}
const Tool = ({ icon, label, onClick }: { icon: string; label: string; onClick: () => void }) => <button type="button" aria-label={label} title={label} onClick={onClick} className="grid size-7 cursor-pointer place-items-center rounded-full text-white/75 hover:bg-white/12 hover:text-white"><Icon name={icon} size={15} /></button>
const Groove = ({ card }: { card: Card }) => <span className={cn("groove block h-[7px]! bg-white/15!", !card.total && "wait")} role="progressbar" aria-label={card.title} aria-valuemin={0} {...(card.total ? { "aria-valuenow": card.done, "aria-valuemax": card.total } : {})}><i ref={e => { if (e) e.style.width = card.total ? `calc(${Math.max(5, ((card.done || 0) / card.total) * 100)}% - 2px)` : "" }} /></span>
const placeOf = (t: Todo): Record<string, unknown> => { const a = t.acts[0]; return a?.do === "view" ? { view: a.arg } : a?.do === "app" ? { view: "apps", app: a.arg.id } : a?.do === "task" ? { view: "team", bot: a.arg.bot, task: a.arg.task } : a?.do === "edit" ? { view: "jobs", editing: true } : { view: "today" } }

/** Pointed at: who is doing what, what waits for the person, and a line to ask in. */
function Peek({ cam, cards, todo, name, typing, keys, say, speak, close, look, find }: { cam: Housing; cards: Card[]; todo: Todo[] | null; name: string; typing: boolean; keys: (x: boolean) => void; say: (t: string) => void; speak: () => void; close: () => void; look: () => void; find: () => void }) {
  const voice = useApp(s => s.voice), talks = useApp(s => s.settings.talk) !== false && !!voice?.ready, [text, setText] = React.useState(""), box = React.useRef<HTMLInputElement>(null)
  const to = (p: Record<string, unknown> | null) => { main(p); close() }, rows = (todo || []).filter(t => !(t.id.includes(":run:") && cards.some(c => c.id.startsWith("apply:")))).slice(0, Math.max(1, 4 - cards.length))
  const sign = name === "Command" ? "⌘" : name
  return (
    <div className="w-[412px]">
      <Top cam={cam}><Tool icon="settings" label="Settings" onClick={() => to({ view: "settings" })} /><Tool icon="house" label="Open Propelo" onClick={() => to(null)} /></Top>
      <div className="flex flex-col gap-0.5 px-2 pt-1.5 pb-2" role="list" aria-label="Now">
        {cards.map(c => <div role="listitem" key={c.id}><button type="button" className="notch-row" onClick={() => to(c.place || null)}><Face bot={c.bot} round className="size-9" /><span className="min-w-0 flex-1"><b className="block truncate text-[14.5px] font-semibold">{c.title}</b>{c.kind === "busy" ? <span className="mt-1.5 block"><Groove card={c} /></span> : <span className="block truncate text-[13px] text-white/65">{c.text}</span>}</span>{c.kind === "busy" ? <span className="text-[13px] text-white/65 tabular-nums">{c.total ? `${c.done}/${c.total}` : ""}</span> : c.kind !== "news" ? <i aria-hidden className="pulse" /> : null}</button></div>)}
        {rows.map(t => <div role="listitem" key={t.id}><button type="button" className="notch-row" onClick={() => { if (t.acts[0]?.do === "find") find(); else to(placeOf(t)) }}><Face bot={t.bot} round className="size-9" /><span className="min-w-0 flex-1"><b className="block truncate text-[14.5px] font-semibold">{t.title}</b><span className="block truncate text-[13px] text-white/65">{t.text}</span></span><Icon name="chevron-right" size={14} className="shrink-0 text-white/45" /></button></div>)}
        {!cards.length && todo && !rows.length ? <div className="notch-row"><Face bot="guide" round className="size-9" /><span className="text-[14.5px]">Nothing needs you right now.</span></div> : null}
      </div>
      <form className="mx-3 mb-3 flex h-11 items-center gap-1.5 rounded-full bg-white/9 pr-1.5 pl-4 shadow-[inset_0_0_0_1px_rgb(255_255_255/.12)] focus-within:shadow-[inset_0_0_0_1.5px_#9c90ff]" onSubmit={e => { e.preventDefault(); if (text.trim()) { say(text.trim()); setText(""); look() } }}>
        <input ref={box} aria-label="What do you need?" value={text} maxLength={2000} autoComplete="off" spellCheck={false} onChange={e => setText(e.target.value)} onPointerDown={() => { if (!typing) { keys(true); requestAnimationFrame(() => box.current?.focus()) } }} onFocus={() => { if (!typing) keys(true) }} onBlur={() => { if (!text.trim()) keys(false) }} onKeyDown={e => { if (e.key === "Escape") { e.preventDefault(); setText(""); keys(false); close() } }} placeholder="What do you need?" className="min-w-0 flex-1 bg-transparent text-[14.5px] outline-none placeholder:text-white/55 focus-visible:outline-none" />
        {text.trim() ? null : talks ? <span className="flex items-center gap-1.5 pr-1 text-[12.5px] text-white/65">or hold <kbd className="key">{sign}</kbd></span> : null}
        {text.trim() ? <Button type="submit" size="icon-sm" aria-label="Ask"><Icon name="arrow-up" size={16} /></Button> : voice && !voice.why ? <Button type="button" size="icon-sm" variant="bot" aria-label="Talk" onClick={() => { if (voice.ready) speak(); else to({ view: "settings" }) }}><Icon name="mic" size={15} /></Button> : null}
      </form>
    </div>
  )
}

/** Good morning, once a day: the helpers who have something, and one way in. */
function Hello({ items, cam, show, nah }: { items: Todo[]; cam: Housing; show: () => void; nah: () => void }) {
  const who = [...new Set(items.map(i => i.bot))].slice(0, 3), n = items.length, order = who.length === 3 ? [who[1], who[0], who[2]] : who
  return (
    <div className="w-[372px] pb-5 text-center" role="status">
      <Top cam={cam}><Tool icon="x" label="Not now" onClick={nah} /></Top>
      <div aria-hidden className="mt-1 flex h-[86px] items-end justify-center">{order.map(b => <Face key={b} bot={b} round className={cn("-mx-2.5 shadow-[0_0_0_4px_#0d0b14]", b === who[0] ? "z-10 size-[84px]" : "size-[62px]")} />)}</div>
      <h2 className="mt-3.5 text-[21px] leading-tight font-bold">{n === 1 ? "One thing for you today" : `${n} things for you today`}</h2>
      <p className="mx-7 mt-1 truncate text-[14px] text-white/65">{items[0]?.title}{n > 1 ? `, and ${n - 1} more` : ""}</p>
      <div className="mt-4 flex justify-center gap-2"><Button onClick={show}>Show me</Button><Button variant="ghost" onClick={nah}>Not now</Button></div>
    </div>
  )
}

const Plan = ({ steps }: { steps: Step[] }) => <ol className="mt-2.5 flex flex-col gap-1" aria-label="Steps">{steps.slice(0, 6).map((s, i) => <li key={i} className={cn("flex items-start gap-2 text-[13.5px]", s.state === "todo" ? "text-white/55" : "text-white/85")}><span aria-hidden className={cn("mt-[3px] grid size-[15px] shrink-0 place-items-center rounded-full border border-white/40", s.state === "done" && "border-0 bg-[#b9cf83] text-black", s.state === "no" && "border-0 bg-[#ff9a86] text-black")}>{s.state === "done" ? <Icon name="check" size={10} /> : s.state === "no" ? <Icon name="x" size={9} /> : null}</span><span className="min-w-0">{s.text}<span className="sr-only">{s.state === "done" ? ", done" : s.state === "no" ? ", not done" : ""}</span></span></li>)}</ol>

/** A card that came down: an answer, a question, or how something ended. */
function Told({ cam, talk, cards, at, turn, help, look, close }: { cam: Housing; talk: Talk | null; cards: Card[]; at: string; turn: (id: string) => void; help: ReturnType<typeof useHelping>; look: () => void; close: () => void }) {
  const s = help.shown, i = Math.max(0, cards.findIndex(c => c.id === at)), card = talk?.state === "sorry" || s ? undefined : cards[i]
  const press = (path: string, body: unknown = {}) => void must("POST", path, body).then(look, look)
  const to = (p: Record<string, unknown>) => { main(p); close() }
  const next = s?.kind === "done" || s?.kind === "sorry" ? help.all.filter(w => ["today", "decide", "apply", "find"].includes(w.id) && !(s.kind === "done" && w.label === s.next?.label) && !(s.kind === "done" && w.id === "today" && s.next?.label === "Open Today") && !(w.id === "find" && s.bot === "scout") && !(s.kind === "done" && w.place?.view && w.place.view === s.next?.place.view)).slice(0, 2) : []
  const said = talk?.state === "said" ? talk.text : card?.goal || (card?.id.startsWith("ask:") ? card.text : "")
  const bot = card?.bot || s?.bot || "guide", title = card?.title || (s?.kind === "done" ? s.title : ""), text = talk?.state === "sorry" ? talk.text : card ? (card.text === said ? "" : card.text) : s?.kind === "done" ? s.text : s?.kind === "sorry" ? s.text : ""
  return (
    <div className="w-[412px] pb-4">
      <Top cam={cam}>{cards.length > 1 && card ? <span className="mr-1 flex items-center gap-1 text-[12.5px] text-white/65 tabular-nums"><Tool icon="chevron-left" label="The one before" onClick={() => turn(cards[(i + cards.length - 1) % cards.length].id)} />{i + 1}/{cards.length}<Tool icon="chevron-right" label="The next one" onClick={() => turn(cards[(i + 1) % cards.length].id)} /></span> : null}<Tool icon="x" label="Close" onClick={close} /></Top>
      <div className="px-4 pt-1.5">
        {said ? <p className="mb-3 ml-auto line-clamp-2 w-fit max-w-[88%] rounded-[16px] rounded-br-[5px] bg-[#c3bcfd] px-3.5 py-1.5 text-[14px] text-[#151515]">{said}</p> : null}
        <div className="flex items-start gap-3"><Face bot={bot} round className="size-10" />
          <div className="min-w-0 flex-1 pt-0.5" role={talk?.state === "sorry" || s?.kind === "sorry" ? "alert" : "status"}>
            {title ? <b className="block text-[16px] leading-snug font-semibold text-balance">{title}</b> : null}
            {text ? <p className={cn("line-clamp-5 text-pretty", title ? "mt-0.5 text-[14px] text-white/70" : "pt-1 text-[14.5px]")}>{text}</p> : null}
            {s?.kind === "done" && s.lines?.length ? <ul className="mt-2">{s.lines.map((l, k) => <li key={k} className="truncate border-t border-white/12 py-1.5 text-[14px]">{l.title || l.text}</li>)}</ul> : null}
            {card?.steps?.length ? <Plan steps={card.steps} /> : null}
            <div className="mt-3 flex flex-wrap gap-2 empty:hidden">
              {card?.kind === "yes" ? <><Button size="sm" onClick={() => press("/v1/agent/yes", { seal: card.seal })}>Yes, do it</Button><Button size="sm" variant="outline" onClick={() => press("/v1/agent/no")}>No</Button></> : null}
              {card?.kind === "question" ? <>{(card.choices || []).slice(0, 4).map(c => <Button key={c} size="sm" variant="bot" onClick={() => press("/v1/agent/answer", { text: c })}>{c}</Button>)}<Button size="sm" variant="outline" onClick={() => to(card.place!)}>Type an answer</Button></> : null}
              {(card?.kind === "needs" || card?.kind === "news") && card.place ? <Button size="sm" onClick={() => to(card.place!)}>{card.press || "See all of it"}</Button> : null}
              {s?.kind === "done" && s.next ? <Button size="sm" onClick={() => to(s.next!.place)}>{s.next.label}</Button> : null}
            </div>
          </div>
        </div>
        {next.length ? <div className="mt-3.5 flex gap-2 border-t border-white/12 pt-3 pl-[52px]" aria-label="What you could do next" role="group">{next.map(w => <button key={w.id} type="button" className="notch-pill" onClick={() => void help.grant(w)}>{w.label}</button>)}</div> : null}
      </div>
    </div>
  )
}
