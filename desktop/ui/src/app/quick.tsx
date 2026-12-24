import * as React from "react"
import { Button } from "@/components/ui/button"
import { Message } from "@/app/message"
import { shell } from "@/lib/api"
import { put, ready, send, stop, useChat } from "@/lib/chat"
import { loadCore } from "@/lib/store"

/** The small window the shortcut opens: one question, one answer. */
export function Quick() {
  const c = useChat(), [text, setText] = React.useState(""), [setup, setSetup] = React.useState(false)
  const box = React.useRef<HTMLInputElement>(null), last = c.conv?.messages[c.conv.messages.length - 1]
  React.useEffect(() => { if (c.draft) { setText(c.draft); put({ draft: "" }) } }, [c.draft])
  React.useEffect(() => {
    box.current?.focus()
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { if (c.busy) void stop(); else shell?.core.invoke("hide_quick") } }
    document.addEventListener("keydown", key); return () => document.removeEventListener("keydown", key)
  }, [c.busy])
  React.useEffect(() => { shell?.event.listen("quick-shown", () => { put({ conv: null, trouble: null, status: "" }); setText(""); setSetup(false); box.current?.focus() }) }, [])
  return (
    <div className="sheet flex h-full flex-col overflow-hidden rounded-none">
      <form id="quick-form" data-drag className="flex items-center gap-2 p-3" onSubmit={async e => { e.preventDefault(); if (!text.trim() || c.busy) return; await loadCore(); if (!ready().length) return setSetup(true); const t = text; setText(""); await send(t) }}>
        <img src="./icon.png" width={28} height={28} alt="" className="rounded-[8px]" />
        <input ref={box} id="quick-input" aria-label="Ask Propelo" placeholder="Ask Propelo…" autoComplete="off" value={text} onChange={e => setText(e.target.value)} className="min-w-0 flex-1 bg-transparent px-2 py-1.5 text-[17px] outline-none focus-visible:outline-none" />
        {c.busy ? <Button id="quick-stop" type="button" size="sm" variant="destructive" onClick={() => void stop()}>Stop</Button> : null}
        <Button id="quick-open" type="button" size="sm" variant="ghost" onClick={() => shell?.core.invoke("open_main", { conversation: c.conv?.id ?? null })}>Open app</Button>
      </form>
      <div id="quick-answer" aria-live="polite" className="min-h-0 flex-1 overflow-y-auto px-5 pb-4">
        {setup ? <p>Set up an AI provider first: press <b>Open app</b>, then Settings.</p> : c.trouble ? <p className="text-bad">{c.trouble.text}</p> : last?.role === "assistant" ? <Message m={last} /> : null}
      </div>
    </div>
  )
}
