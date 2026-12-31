/* The microphone button beside a box you can type in. Press it, talk, press it again: the words land in the box, and
   nothing is sent until the person sends it. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Icon } from "@/components/ui/icon"
import { quick, shell } from "@/lib/api"
import { finish, forget, listen, loadVoice, useEar, voiceDo, type Heard } from "@/lib/mic"
import { oops, say, set, useApp } from "@/lib/store"
import { cn } from "@/lib/utils"

const mb = (n: number) => `${Math.round(n / 1e6)} MB`
/* Under 10 MB a slow line would sit at "0 MB" and look stuck, so the first megabytes show a decimal. */
const soFar = (n: number) => n < 1e7 ? `${(n / 1e6).toFixed(1)} MB` : mb(n)
const time = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`

/** How loud it is, as it happens. Only a picture: the words beside it say the same. */
export function Waves({ levels, className, tall = 22 }: { levels: number[]; className?: string; tall?: number }) {
  return <span aria-hidden className={cn("flex items-center gap-[3px]", className)}>{levels.map((l, i) => <i key={i} className="w-[3px] rounded-full bg-current" ref={e => { if (e) e.style.height = Math.max(3, Math.round(l * tall)) + "px" }} />)}</span>
}

export function Mic({ onText, onTrouble = oops, className, disabled }: { onText: (text: string, heard: Heard) => void; onTrouble?: (e: unknown) => void; className?: string; disabled?: boolean }) {
  const id = React.useId(), ear = useEar(), voice = useApp(s => s.voice), mine = ear.who === id, [setup, setSetup] = React.useState(false)
  const here = React.useRef(true)
  React.useEffect(() => { here.current = true; return () => { here.current = false } }, [])
  const done = React.useCallback(async () => { try { const h = await finish(); if (h.text) onText(h.text, h); else say(h.say, { bad: true }) } catch (e) { onTrouble(e) } }, [onText, onTrouble])
  React.useEffect(() => {
    if (!mine || ear.state !== "on") return
    const key = (e: KeyboardEvent) => { if (e.key !== "Escape" && e.key !== "Enter") return; e.preventDefault(); e.stopPropagation(); if (e.key === "Escape") void forget(); else void done() }
    window.addEventListener("keydown", key, true); return () => window.removeEventListener("keydown", key, true)
  }, [mine, ear.state, done])
  React.useEffect(() => () => { if (mine && ear.state === "on" && !here.current) void forget() }, [mine, ear.state])          // the box went away: stop listening
  if (!shell || !voice || voice.why) return null
  if (mine && ear.state === "on") return (
    <span role="group" aria-label="Listening" className={cn("flex h-10 shrink-0 items-center gap-2 rounded-full bg-ink pr-1 pl-3.5 text-paper", className)}>
      <Waves levels={ear.levels.slice(-14)} /><span className="min-w-9 text-[13.5px] tabular-nums">{time(ear.seconds)}</span>
      <button type="button" aria-label="Forget what I said" onClick={() => void forget()} className="grid size-8 cursor-pointer place-items-center rounded-full hover:bg-paper/15"><Icon name="x" size={14} /></button>
      <button type="button" aria-label="Done talking" autoFocus onClick={() => void done()} className="grid size-8 cursor-pointer place-items-center rounded-full bg-paper text-ink"><Icon name="check" size={16} /></button>
    </span>
  )
  const start = () => { if (!voice.ready) { if (quick) void shell.core.invoke("open_main", { conversation: null, place: { view: "settings" } }); else setSetup(true); return } void listen(id).catch(onTrouble) }
  return (
    <>
      <Button type="button" variant="ghost" aria-label={mine && ear.state === "writing" ? "Writing down what you said" : "Talk instead of typing"} title="Talk instead of typing" disabled={disabled || ear.state !== "off"} onClick={start} className={cn("size-10 shrink-0 p-0", className)}>
        {mine ? <i aria-hidden className="pulse" /> : <Icon name="mic" size={19} />}
      </Button>
      {setup ? <Dialog open onOpenChange={setSetup}><DialogContent className="sm:max-w-[520px]"><DialogHeader><DialogTitle>Talk instead of typing</DialogTitle><DialogDescription>Propelo turns speech into words on this computer. It needs a speech model once. After that it works without the internet, and what you say never leaves this computer.</DialogDescription></DialogHeader><VoiceModels onReady={() => setSetup(false)} /></DialogContent></Dialog> : null}
    </>
  )
}

/** The two models, with what each costs in space, and the download as it goes. */
export function VoiceModels({ onReady }: { onReady?: () => void }) {
  const v = useApp(s => s.voice), was = React.useRef(v?.ready)
  React.useEffect(() => { if (v?.ready && !was.current) { say("Ready. Press the microphone and talk."); onReady?.() } was.current = v?.ready }, [v?.ready, onReady])
  if (!v) return null
  const run = (path: string, id: string) => void voiceDo(path, { id }).catch(oops), g = v.getting
  return (
    <div className="flex flex-col gap-3">
      {v.models.map(m => { const on = v.model === m.id && m.here, busy = g?.id === m.id; return (
        <div key={m.id} data-voice={m.id} className="rounded-[14px] border border-line p-4">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <div className="min-w-0 flex-1 basis-[230px]"><b className="font-semibold">{m.name}</b>{on ? <span className="ml-2 text-[13.5px] text-good">In use</span> : null}<p className="text-[14.5px]">{m.does}</p><p className="text-[13px] text-quiet">{m.here ? `${mb(m.disk)} on this computer.` : `${mb(m.bytes)} to download, once.`} {m.by}.</p></div>
            {busy ? <Button size="sm" variant="outline" onClick={() => void voiceDo("/stop").catch(oops)}>Stop</Button>
              : m.here ? <>{on ? null : <Button size="sm" variant="outline" onClick={() => void voiceDo("", { model: m.id }, "PUT").catch(oops)}>Use this one</Button>}<Button size="sm" variant="ghost" aria-label={`Remove ${m.name}`} onClick={() => run("/remove", m.id)}>Remove</Button></>
              : <Button size="sm" variant={m.id === "quick" && !v.ready ? "default" : "outline"} disabled={!!g} aria-label={`Download ${m.name}, ${mb(m.bytes)}`} onClick={() => run("/get", m.id)}>Download</Button>}
          </div>
          {busy ? <div className="mt-3"><div className={cn("groove", g!.step !== "Downloading" && "wait")} role="progressbar" aria-label="Download" aria-valuemin={0} aria-valuemax={g!.total} aria-valuenow={g!.done}><i ref={e => { if (e) e.style.width = g!.step === "Downloading" ? `calc(${Math.max(3, (g!.done / g!.total) * 100)}% - 2px)` : "" }} /></div><p className="mt-1.5 text-[13.5px] text-quiet tabular-nums" role="status">{g!.step !== "Downloading" ? "Unpacking. This takes a moment." : g!.done ? `${soFar(g!.done)} of ${mb(g!.total)}` : "Connecting. Nothing has arrived yet. If it stays like this for half a minute, I'll say so."}</p></div> : null}
        </div>) })}
      {v.trouble ? <p role="alert" className="text-bad">{v.trouble}</p> : null}
    </div>
  )
}
export const refreshVoice = () => loadVoice().catch(() => set({ voice: null }))
