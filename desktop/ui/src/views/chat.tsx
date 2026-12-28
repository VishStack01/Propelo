import * as React from "react"
import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { ask } from "@/app/ask"
import { Head, Nothing, Problem } from "@/app/bits"
import { Face } from "@/app/crew"
import { Message } from "@/app/message"
import { Mic } from "@/app/mic"
import { api, download } from "@/lib/api"
import { asMarkdown, loadChats, newChat, openChat, pick, put, ready, send, stop, useChat } from "@/lib/chat"
import { join, learn } from "@/lib/mic"
import { go, oops, say, useApp } from "@/lib/store"

export function ChatView() {
  const c = useChat(); useApp(s => s.providers); useApp(s => s.settings)
  const box = React.useRef<HTMLTextAreaElement>(null), thread = React.useRef<HTMLDivElement>(null), near = React.useRef(true)
  const own = useApp(s => s.settings?.ownKeys) === true
  const has = ready().length > 0, conv = c.conv, chosen = pick(), any = !!conv?.messages.length
  React.useLayoutEffect(() => { const t = box.current; if (t) { t.style.height = "auto"; t.style.height = Math.min(180, t.scrollHeight) + "px" } }, [c.draft, has])
  React.useLayoutEffect(() => { const t = thread.current; if (t && near.current) t.scrollTop = t.scrollHeight }, [c.v])
  React.useEffect(() => { near.current = true; if (has) box.current?.focus() }, [conv?.id, has])
  const search = React.useRef(0)

  async function rename() { const t = await ask({ title: "Rename chat", text: "", value: conv!.title, ok: "Rename" }); if (t) { await api("PATCH", "/v1/conversations/" + conv!.id, { title: t }).catch(oops); await openChat(conv!.id); await loadChats() } }
  async function remove() { if (await ask({ title: "Delete this chat?", text: "It is removed from this computer and can't be brought back.", ok: "Delete", danger: true }) !== null) { await api("DELETE", "/v1/conversations/" + conv!.id).catch(oops); put({ conv: null, draft: "" }); await loadChats() } }
  async function save() { try { const at = await download((conv!.title || "chat").replace(/[^\w -]+/g, "").trim().slice(0, 50) + ".md", asMarkdown(conv!), "text/markdown"); if (at) say("Saved to " + at) } catch (e) { say("Couldn't save the file: " + e, { bad: true }) } }
  const heard = React.useRef("")                                                     // what was said, to learn from how it was corrected
  const submit = () => {
    if (!c.draft.trim()) return
    near.current = true; void send(c.draft)
    if (heard.current) { void learn(heard.current, c.draft).then(w => { if (w.length) say(`I'll write ${w.join(" and ")} that way from now on.`) }); heard.current = "" }
  }
  return (
    <div className="grid min-h-0 flex-1 grid-cols-[226px_minmax(0,1fr)] max-[860px]:grid-cols-1">
      <aside aria-label="Your chats" className="flex min-h-0 flex-col gap-2 border-r border-line p-3 max-[860px]:hidden">
        <Button id="new-chat" variant="outline" onClick={() => { newChat(); box.current?.focus() }}><Icon name="plus" />New chat</Button>
        <Input id="search" type="search" aria-label="Search chats" placeholder="Search chats…" defaultValue={c.q} onChange={e => { const q = e.target.value.trim(); clearTimeout(search.current); search.current = window.setTimeout(() => { put({ q }); void loadChats() }, 180) }} />
        <div id="chats" className="flex min-h-0 flex-1 flex-col overflow-y-auto">
          {c.convs.length ? c.convs.map(x => <button key={x.id} type="button" data-conv={x.id} aria-current={conv?.id === x.id || undefined} onClick={() => void openChat(x.id).catch(oops)} className="cursor-pointer truncate rounded-[9px] px-3 py-2 text-left hover:bg-paper-shade aria-[current=true]:bg-selected aria-[current=true]:font-semibold">{x.title || "New chat"}</button>)
            : <p className="px-3 py-2 text-[14px] text-quiet">{c.q ? "No chat matches that search." : "Your chats will appear here."}</p>}
        </div>
      </aside>
      <section className="flex min-h-0 min-w-0 flex-col">
        <Head title={conv?.title || "New chat"}>
          <Button size="sm" variant="ghost" className="hidden max-[860px]:inline-flex" onClick={newChat}>New chat</Button>
          {any ? <><Button id="chat-export" size="sm" variant="ghost" onClick={save}>Export</Button><Button id="chat-rename" size="sm" variant="ghost" onClick={rename}>Rename</Button><Button id="chat-delete" size="sm" variant="ghost" onClick={remove}>Delete</Button></> : null}
        </Head>
        <div ref={thread} id="thread" className="min-h-0 flex-1 overflow-y-auto px-7 max-[720px]:px-4" onScroll={e => { const t = e.currentTarget; near.current = t.scrollHeight - t.scrollTop - t.clientHeight < 80 }}>
          {!has ? (own ? <Nothing title="Connect an AI provider to start" face={<Face bot="builder" full className="h-40 w-36" />} actions={<Button id="welcome-setup" onClick={() => go("settings")}>Set up a provider</Button>}>Chat works with your own Anthropic, OpenAI, Google Gemini or OpenRouter account, or with Ollama on this computer. The rest of Propelo doesn't need it.</Nothing>
            : <Nothing title="Sign in to start chatting" face={<Face bot="builder" full className="h-40 w-36" />} actions={<Button id="welcome-setup" onClick={() => go("settings")}>Sign in</Button>}>Propelo's AI comes with your account. There is nothing to set up and no key to type.</Nothing>)
            : !any ? <Nothing title="What can I help with?" face={<Face bot="guide" full className="h-40 w-36" />}>This chats with the model you chose. It can't see your screen, your jobs or your resume yet.</Nothing>
            : <div className="mx-auto flex max-w-[720px] flex-col gap-5 pb-6">{conv!.messages.map((m, i) => <Message key={i} m={m} />)}</div>}
        </div>
        <div className="mx-auto flex w-full max-w-[776px] flex-col gap-2 px-7 pt-2 pb-5 max-[720px]:px-4">
          {c.trouble ? <div id="notice"><Problem action={c.trouble.settings ? <Button size="sm" variant="outline" onClick={() => go("settings")}>Open Settings</Button> : undefined}>{c.trouble.text}</Problem></div> : null}
          <form id="composer-form" onSubmit={e => { e.preventDefault(); submit() }} className="flex items-end gap-2 rounded-[14px] border border-pencil-mark bg-paper p-2 focus-within:border-ink focus-within:outline-2 focus-within:outline-(--ll-focus)">
            <textarea ref={box} id="composer" aria-label="Message" rows={1} value={c.draft} disabled={!has} onChange={e => put({ draft: e.target.value })} placeholder={has ? "Write a message…" : own ? "Set up a provider first" : "Sign in first"}
              onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit() } }} className="min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 outline-none focus-visible:outline-none" />
            <Mic disabled={!has} onText={(t, h) => { heard.current = join(heard.current, h.text); put({ draft: join(c.draft, t) }); box.current?.focus() }} />
            {c.busy ? <Button id="stop" type="button" variant="destructive" onClick={() => void stop()}>Stop</Button> : <Button id="send" type="submit" disabled={!has || !c.draft.trim()}>Send</Button>}
          </form>
          <div className="flex min-h-8 items-center justify-between gap-3 text-[13.5px] text-quiet">
            <span id="status" role="status">{c.status}</span>
            {has && own ? <NativeSelect id="model" aria-label="Model" size="sm" value={chosen?.id} onChange={e => put({ pick: e.target.value })}>{ready().map(p => <NativeSelectOption key={p.id} value={p.id}>{p.name.replace(/ \(.*/, "")}, {p.model}</NativeSelectOption>)}</NativeSelect> : null}
          </div>
        </div>
      </section>
    </div>
  )
}
