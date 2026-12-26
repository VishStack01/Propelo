import * as React from "react"
import { Button } from "@/components/ui/button"
import { Copy } from "@/app/bits"
import { retry, type Msg } from "@/lib/chat"
import { num } from "@/lib/words"

/* Text from a model is shown as text. Only code fences, inline code, bold and simple lists get markup. */
const inline = (s: string) => s.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/).map((p, i) => (i % 2 ? (p[0] === "`" ? <code key={i}>{p.slice(1, -1)}</code> : <b key={i}>{p.slice(2, -2)}</b>) : p))
export function Rich({ text }: { text: string }) {
  const out: React.ReactNode[] = []
  text.split(/```/).forEach((part, i) => {
    if (i % 2) { const nl = part.indexOf("\n"), code = (nl >= 0 ? part.slice(nl + 1) : part).replace(/\n$/, ""); out.push(<div key={"c" + i} className="relative"><pre><code>{code}</code></pre><div className="absolute top-2 right-2"><Copy text={code} /></div></div>); return }
    let list: { t: "ul" | "ol"; items: string[] } | null = null
    const flush = () => { if (list) { const L = list.t; out.push(<L key={out.length}>{list.items.map((x, k) => <li key={k}>{inline(x)}</li>)}</L>); list = null } }
    for (const para of part.split(/\n{2,}/)) {
      const lines = para.split("\n").filter(l => l.trim() !== ""); if (!lines.length) continue
      const ul = lines.every(l => /^\s*[-*•]\s+/.test(l)), ol = lines.every(l => /^\s*\d+[.)]\s+/.test(l))
      if (ul || ol) { const t = ul ? "ul" : "ol"; if (!list || (list as any).t !== t) { flush(); list = { t, items: [] } } lines.forEach(l => list!.items.push(l.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, ""))); continue }
      flush(); out.push(<p key={out.length}>{lines.map((l, k) => <React.Fragment key={k}>{k ? <br /> : null}{inline(l.replace(/^#{1,6}\s+/, ""))}</React.Fragment>)}</p>)
    }
    flush()
  })
  return <div className="prose-chat select-text">{out}</div>
}

export function Message({ m }: { m: Msg }) {
  if (m.role === "user") return <div data-msg="user" className="max-w-[85%] self-end rounded-[14px] bg-paper-shade px-4 py-2.5 whitespace-pre-wrap select-text">{m.content}</div>
  const state = m.status === "streaming" ? (m.content ? "Writing…" : "Thinking…") : m.status === "stopped" ? "Stopped" : m.status === "error" ? "Failed" : ""
  return (
    <div data-msg="assistant" data-status={m.status} className="flex flex-col gap-1.5">
      {m.content ? <Rich text={m.content} /> : null}
      {m.error ? <p className="text-bad">{m.error}</p> : null}
      <div data-slot="meta" className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13.5px] text-quiet">
        {state ? <b className="font-semibold">{state}</b> : null}<span>{m.model}</span>
        {m.status === "done" && (m.input_tokens || m.output_tokens) ? <span>{num(m.input_tokens)} tokens in, {num(m.output_tokens)} out</span> : null}
        {m.status === "error" ? <Button size="sm" variant="outline" data-retry onClick={retry}>Try again</Button> : null}
      </div>
    </div>
  )
}
