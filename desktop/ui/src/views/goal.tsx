/* Ask: say what you need in your own words. The plan is on the board before anything is done, the person is asked before
   anything that matters, and how it ended comes from the app's own record, never from what the model says about itself. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Textarea } from "@/components/ui/textarea"
import { Head } from "@/app/bits"
import { Face } from "@/app/crew"
import { Mic } from "@/app/mic"
import { join } from "@/lib/mic"
import { Board, Note, Paper, Says, You } from "@/app/talk"
import { askDo, go, load, loadAsk, useApp, type Goal } from "@/lib/store"
import { clock, day } from "@/lib/words"
import { cn } from "@/lib/utils"

const TRY = ["Which of my jobs say they sponsor visas?", "What needs me today, most urgent first?", "Compare my resume with the best job on my list"]
const END: Record<string, string> = { done: "Done", partly: "Partly done", answered: "Answered", failed: "Didn't work", stopped: "Stopped" }
const busy = (r?: Goal | null) => !!r && ["thinking", "doing"].includes(r.state)

export function GoalView() {
  const a = useApp(s => s.asking), r = a?.run, over = r ? r.state in END : true
  React.useEffect(() => { void loadAsk().catch(() => {}) }, [])
  React.useEffect(() => { if (r && r.state in END) void load() }, [r?.state])           // what it changed shows everywhere
  if (!a) return <Head title="Ask" />
  return (
    <>
      <Head title="Ask" sub={r ? `${r.model}${r.tokens ? `, ${r.tokens.toLocaleString()} tokens so far` : ""}` : "Say what you need. I show you the plan, and I ask before anything that matters."}>
        {r && over ? <Button variant="outline" onClick={() => void askDo("clear")}>Ask something else</Button> : null}
      </Head>
      <div className="flex min-h-0 flex-1 flex-col border-t border-line">
        {r ? <Told r={r} /> : <Start past={a.past} why={a.why} />}
        <Tray r={r} why={a.why} />
      </div>
    </>
  )
}

function Start({ past, why }: { past: { goal: string; at: string; state: string; say: string }[]; why: string }) {
  return (
    <div className="board min-h-0 flex-1 overflow-y-auto"><div className="mx-auto flex min-h-full max-w-[780px] flex-col justify-end gap-5 px-6 py-7 max-[720px]:px-3.5">
      {past.length ? <Paper label="Asked before"><h2 className="mb-2 text-[18px] font-bold">Asked before</h2><ul>{past.slice(0, 5).map(p => <li key={p.at} className="flex items-start gap-4 border-t border-line py-2.5"><div className="min-w-0 flex-1"><div className="truncate font-medium">{p.goal}</div><div className="truncate text-[14px] text-quiet">{p.say}</div></div><span className="shrink-0 text-[13.5px] text-quiet">{END[p.state] || "Stopped"}, {day(p.at)}</span></li>)}</ul></Paper> : null}
      <Says bot="guide">
        {why ? <>{why} The rest of Propelo works without one.</> : <>What do you need? I can look through your jobs, compare them with your resume, check dates and offers, and open an application form for you.</>}
        {why ? null : <div className="flex flex-col items-start gap-2">{TRY.map(t => <Button key={t} size="sm" variant="bot" className="h-auto max-w-full px-4 py-1.5 text-left whitespace-normal" onClick={() => void askDo("start", { goal: t })}>{t}</Button>)}</div>}
      </Says>
    </div></div>
  )
}

function Told({ r }: { r: Goal }) {
  const done = r.plan.filter(p => p.state === "done").length, over = r.state in END
  const stamp = over ? ({ done: "Done", partly: r.did.length ? "Partly" : "Not done", failed: "Not done", stopped: "Stopped" } as Record<string, string>)[r.state] : r.state === "yes" ? "Your turn" : "Working"
  return (
    <Board stamp={[r.state, r.plan.map(p => p.state).join(""), r.said.length, r.wants?.seal].join()}>
      <You>{r.goal}</You>
      {!r.plan.length && busy(r) ? <Says bot="guide"><Note title="Reading what you asked" max={undefined} value={undefined}><Wait /></Note></Says> : null}
      {r.said.map(([q, said], i) => <React.Fragment key={i}><Says bot="guide"><>{q}</></Says><You>{said}</You></React.Fragment>)}
      {r.plan.length ? (
        <Says bot="guide">
          <Note title={over ? "What I did" : "My plan"} stamp={stamp} ink={r.state === "done" ? "green" : over || r.state === "yes" ? "red" : "ink"} value={done} max={r.plan.filter(p => p.state !== "out").length}>
            <ol className="flex flex-col gap-2" aria-label="Steps">{r.plan.map((p, i) => (
              <li key={i} data-step={p.state} className="flex gap-3"><span aria-hidden className={cn("mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border-[1.5px] border-current text-[12px] font-semibold", p.state === "done" && "border-0 bg-good text-paper", p.state === "out" && "border-dashed text-quiet")}>{p.state === "done" ? <Icon name="check" size={13} /> : p.state === "no" ? <Icon name="x" size={12} /> : p.state === "out" ? "–" : i + 1}</span>
                <span className="min-w-0"><span className={cn(p.state === "now" && "font-semibold", p.state === "out" && "text-quiet")}>{p.why || p.tool}</span><span className="sr-only">{{ done: ", done", no: ", not done", now: ", working on it", todo: ", not started", out: "" }[p.state]}</span>{p.state === "out" ? <span className="block text-[14px] text-quiet">Left out when the plan changed</span> : null}{p.asks && p.state === "todo" ? <span className="block text-[14px] text-quiet">I'll ask you first</span> : null}</span></li>))}</ol>
          </Note>
        </Says>
      ) : null}
      {r.skills?.length ? <p data-slot="skills" className="-mt-1 pl-14 text-[14px] text-quiet max-[720px]:pl-0">{over ? "Followed" : "Following"} {r.skills.map(s => `“${s.title}”${s.added ? ", which you added" : ""}`).join(" and ")}</p> : null}
      {r.state === "yes" ? <Says bot="guide"><p className="text-[16.5px] leading-snug font-semibold">{r.wants!.text}</p>{r.wants!.skill ? <p className="mt-1 text-[14.5px]">This came up while I was following “{r.wants!.skill}”, a skill you added.</p> : null}</Says> : null}
      {r.state === "question" ? <Says bot="guide"><p className="text-[16.5px] leading-snug font-semibold">{r.wants!.text}</p></Says> : null}
      {r.state === "closed" ? <Says bot="guide"><>Propelo closed before I finished. {r.did.length ? `I had done this: ${r.did.join(", ").toLowerCase()}.` : "I hadn't done anything yet."} Shall I carry on?</></Says> : null}
      {over && (r.say || r.why || r.missed.length || r.state === "stopped") ? (
        <Says bot="guide">
          {r.why ? <><b className="font-semibold">I had to stop.</b> {r.why}</> : null}
          {r.missed.length ? <div><b className="font-semibold">Not done</b><ul className="mt-1 list-disc pl-5">{r.missed.map(m => <li key={m}>{m}</li>)}</ul></div> : null}
          {r.say ? <div className="whitespace-pre-wrap">{r.state === "partly" ? <span className="block text-[13.5px] text-quiet">In the AI's own words</span> : null}{r.say}</div> : null}
          {r.state === "stopped" ? <>You stopped me. {r.did.length ? `Before that: ${r.did.join(", ").toLowerCase()}.` : "Nothing was done."}</> : null}
        </Says>
      ) : null}
    </Board>
  )
}
const Wait = () => <span className="text-quiet">Nothing has been done yet.</span>

function Tray({ r, why }: { r?: Goal | null; why: string }) {
  const [text, setText] = React.useState(""), box = React.useRef<HTMLDivElement>(null), wants = r?.wants?.seal || ""
  const typing = !r || r.state === "question"
  React.useLayoutEffect(() => { setText(""); if (typing && !why) box.current?.querySelector("textarea")?.focus({ preventScroll: true }) }, [r?.state, wants, typing, why])
  const send = async () => { const t = text.trim(); if (t && await askDo(r ? "answer" : "start", r ? { text: t } : { goal: t })) setText("") }
  const stop = <Button variant="ghost" onClick={() => void askDo("stop")}>Stop</Button>
  return (
    <div className="tray relative z-10 px-6 py-4 max-[720px]:px-4" data-slot="tray"><div ref={box} className="mx-auto flex max-w-[732px] flex-wrap items-center gap-3">
      {why && !r ? <Button onClick={() => go("settings")}>Open Settings</Button> : null}
      {typing && !why ? (
        <form className="flex w-full flex-wrap items-end gap-3" onSubmit={e => { e.preventDefault(); void send() }}>
          {r?.wants?.choices?.length ? <div className="flex basis-full flex-wrap gap-2">{r.wants.choices.map(c => <Button key={c} type="button" variant="bot" onClick={() => void askDo("answer", { text: c })}>{c}</Button>)}</div> : null}
          <Textarea aria-label={r ? r.wants!.text : "What do you need?"} placeholder={r ? "Or say it in your own words" : "What do you need?"} rows={r ? 1 : 2} maxLength={2000} value={text} onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send() } }} className="max-h-[180px] min-w-0 flex-1" />
          <Mic onText={t => { setText(x => join(x, t)); box.current?.querySelector("textarea")?.focus() }} />
          <Button type="submit" disabled={!text.trim()} aria-label={r ? "Send this answer" : "Ask"} className="gel-round size-11 shrink-0 p-0"><Icon name="arrow-up" size={20} /></Button>
          <div className="flex basis-full items-center text-[13.5px] text-quiet"><span className="min-w-0 flex-1">{r ? "" : "Your words, and what I find for them, go to the AI provider you chose. Your email address and phone number don't, unless you type them."}</span>{r ? stop : null}</div>
        </form>
      ) : null}
      {r?.state === "yes" ? <><Button size="lg" onClick={() => void askDo("yes", { seal: wants })}>Yes, do it</Button><Button variant="outline" onClick={() => void askDo("no")}>No</Button>{stop}</> : null}
      {busy(r) ? <><Button variant="destructive" onClick={() => void askDo("stop")}>Stop</Button><i aria-hidden className="pulse" /><span className="text-quiet" role="status">{r!.state === "thinking" ? "Thinking" : "Working on it"}</span></> : null}
      {r?.state === "closed" ? <><Button size="lg" onClick={() => void askDo("on")}>Carry on</Button>{stop}</> : null}
      {r && r.state in END ? <><Face bot="guide" round className="size-9" /><span className="min-w-0 flex-1 text-[14.5px] text-quiet">{r.state === "answered" ? "This is only an answer. Nothing was done." : `${r.did.length} step${r.did.length === 1 ? "" : "s"} done, started ${clock(r.startedAt)}.`}</span></> : null}
    </div></div>
  )
}
