import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { ask } from "@/app/ask"
import { Head } from "@/app/bits"
import { VoiceModels } from "@/app/mic"
import { api, download, shell } from "@/lib/api"
import { loadChats, put } from "@/lib/chat"
import { tell, voiceDo } from "@/lib/mic"
import { load, loadCore, oops, say, useApp } from "@/lib/store"
import { num } from "@/lib/words"
import { cn } from "@/lib/utils"
import { Account } from "@/views/mail"
import { Skills } from "@/views/skills"

const Part = ({ title, children, id }: { title: string; children: React.ReactNode; id: string }) => (
  <section aria-labelledby={id} className="grid grid-cols-[190px_minmax(0,1fr)] gap-x-8 gap-y-3 border-t border-line py-7 first:border-t-0 first:pt-1 max-[860px]:grid-cols-1">
    <h2 id={id} className="text-[19px] leading-snug font-bold">{title}</h2><div className="flex max-w-[600px] flex-col gap-4">{children}</div>
  </section>
)

/** Speech, the held key, the notch, and the words Propelo should know how to spell. */
function Talking({ change, name, settings }: { change: (b: unknown) => Promise<void>; name: string; settings: any }) {
  const v = useApp(s => s.voice), [words, setWords] = React.useState<string | null>(null), [say1, setSay] = React.useState(""), [put1, setPut] = React.useState("")
  if (!v || v.why) return null
  const mine = words ?? v.words.join("\n"), save = (b: unknown, done: string) => void voiceDo("", b, "PUT").then(() => { setWords(null); say(done) }, oops)
  return (
    <Part id="s-talk" title="Talking to Propelo">
      <p className="text-pretty">Press the microphone beside a box and talk instead of typing. Your speech is turned into words on this computer, so it works without the internet and nobody else hears it.</p>
      <VoiceModels />
      <Field orientation="horizontal" className="items-start gap-3"><Checkbox id="talk" checked={settings.talk !== false} onCheckedChange={x => void change({ talk: x === true })} className="mt-0.5" />
        <div><FieldLabel htmlFor="talk">Hold {name} to talk, in any app</FieldLabel><FieldDescription>Hold it by itself for half a second, say what you need, and let go. Press any other key and Propelo forgets what it heard.{v.ready ? "" : " It starts working once a speech model is here."}</FieldDescription></div></Field>
      <Field orientation="horizontal" className="items-start gap-3"><Checkbox id="notch" checked={settings.notch !== false} onCheckedChange={x => void change({ notch: x === true })} className="mt-0.5" />
        <div><FieldLabel htmlFor="notch">Show what I'm doing at the top of the screen</FieldLabel><FieldDescription>Around the camera on a Mac that has one there, or as a small tab. It opens when something needs you.</FieldDescription></div></Field>
      <form className="flex flex-col items-start gap-3" onSubmit={e => { e.preventDefault(); save({ words: mine.split("\n") }, "Saved. I'll spell them that way.") }}>
        <Field><FieldLabel htmlFor="voice-words">Names I should spell your way, one on each line</FieldLabel><Textarea id="voice-words" rows={4} value={mine} onChange={e => setWords(e.target.value)} placeholder={"Power BI\nNanonets"} /><FieldDescription>The employers on your list are known already. Correct a name in a chat before you send it, and it is added here.</FieldDescription></Field>
        <Button type="submit" size="sm" variant="outline" disabled={words === null}>Save names</Button>
      </form>
      <form className="flex flex-col gap-3" onSubmit={e => { e.preventDefault(); save({ short: [...v.short.filter(s => s.say !== say1.trim().toLowerCase()), { say: say1, put: put1 }] }, "Saved."); setSay(""); setPut("") }}>
        <h3 className="font-sans! text-[15px] font-semibold tracking-normal!">Shortcuts</h3>
        {v.short.length ? <ul>{v.short.map(s => <li key={s.say} className="flex items-center gap-3 border-t border-line py-2"><span className="min-w-0 flex-1"><b className="font-medium">{s.say}</b><span className="block truncate text-[14px] text-quiet">{s.put}</span></span><Button type="button" size="sm" variant="ghost" aria-label={`Remove ${s.say}`} onClick={() => save({ short: v.short.filter(x => x !== s) }, "Removed.")}>Remove</Button></li>)}</ul> : null}
        <div className="flex flex-wrap items-end gap-3"><Field className="min-w-0 flex-1 basis-[180px]"><FieldLabel htmlFor="short-say">When I say</FieldLabel><Input id="short-say" value={say1} maxLength={80} autoComplete="off" placeholder="my portfolio link" onChange={e => setSay(e.target.value)} /></Field><Field className="min-w-0 flex-1 basis-[220px]"><FieldLabel htmlFor="short-put">Write</FieldLabel><Input id="short-put" value={put1} maxLength={2000} autoComplete="off" onChange={e => setPut(e.target.value)} /></Field><Button type="submit" size="sm" variant="outline" disabled={!say1.trim() || !put1.trim()}>Add</Button></div>
      </form>
    </Part>
  )
}

export function SettingsView() {
  const providers = useApp(s => s.providers), settings = useApp(s => s.settings)
  const [usage, setUsage] = React.useState<any>(null), [limit, setLimit] = React.useState(String(settings.monthlyTokenLimit || 0))
  const [info, setInfo] = React.useState<any>(null), [update, setUpdate] = React.useState("")
  React.useEffect(() => { api("GET", "/v1/usage").then(r => setUsage(r.body), oops); if (shell) shell.core.invoke("app_info").then(setInfo, () => {}) }, [settings])
  const change = async (body: unknown, done?: string) => { try { const r = await api("PUT", "/v1/settings", body); await loadCore(); tell(); say(r.status === 200 ? done || "Saved." : r.body?.error || "That didn't work.", { bad: r.status !== 200 }) } catch (e) { oops(e) } }
  async function save() { try { const at = await download("propelo-data.json", JSON.stringify((await api("GET", "/v1/export")).body, null, 2), "application/json"); if (at) say("Saved to " + at) } catch (e) { say("Couldn't save the file: " + e, { bad: true }) } }
  async function wipe() {
    if (await ask({ title: "Delete everything?", text: "Every job, application, chat, setting and saved API key is removed from this computer. This can't be undone.", ok: "Delete everything", danger: true }) === null) return
    try { await api("DELETE", "/v1/data"); put({ conv: null, draft: "" }); await Promise.all([loadCore(), load(), loadChats()]); say("Everything was deleted.") } catch (e) { oops(e) }
  }
  return (
    <>
      <Head title="Settings" />
      <div className="min-h-0 flex-1 overflow-y-auto px-7 pb-10 max-[720px]:px-4">
        <Part id="s-look" title="Appearance">
          <Field className="max-w-[260px]"><FieldLabel htmlFor="theme">Theme</FieldLabel><NativeSelect id="theme" value={settings.theme || "system"} onChange={e => void change({ theme: e.target.value })}><NativeSelectOption value="system">Match this computer</NativeSelectOption><NativeSelectOption value="light">Light</NativeSelectOption><NativeSelectOption value="dark">Dark</NativeSelectOption></NativeSelect></Field>
        </Part>
        {info?.wake || !shell ? <Part id="s-wake" title="Waking Propelo">
          <Field orientation="horizontal" className="items-start gap-3"><Checkbox id="wake" checked={settings.wake !== false} onCheckedChange={v => void change({ wake: v === true })} className="mt-0.5" />
            <div><FieldLabel htmlFor="wake">Tap {info?.wake || "Command"} by itself to wake Propelo</FieldLabel><FieldDescription>It appears beside your pointer, in any app. Shortcuts like {info?.wake || "Command"} with C work as before. Propelo checks only whether that one key was pressed alone; it never sees what you type, so it needs no permission for this. While this is on, closing the window keeps Propelo ready by the clock; choose Quit there to stop it.</FieldDescription></div></Field>
        </Part> : null}
        <Talking change={change} name={info?.wake || "Command"} settings={settings} />
        <Part id="s-prov" title="AI for chat">
          <p className="text-pretty">Finding jobs, checking visas and every helper's tasks work without this. Chat uses your own account with the provider you choose, and the provider bills you directly. Keys are saved in this computer's credential store{settings.keysPersist === false ? " (this computer has none Propelo can use, so keys last only until you close the app)" : ""}.</p>
          <div id="providers" className="flex flex-col">{providers.map(p => <Provider key={p.id} p={p} main={settings.defaultProvider === p.id} />)}</div>
        </Part>
        <Part id="s-how" title="How I work for you"><Skills /></Part>
        <Part id="s-mail" title="Your email"><Account /></Part>
        <Part id="s-use" title="Usage and limit">
          {usage ? <p id="usage">This month: {num(usage.inputTokens)} tokens sent and {num(usage.outputTokens)} received across {num(usage.replies)} replies{usage.byModel?.length ? ` (${usage.byModel.map((b: any) => `${b.model}: ${num(b.inputTokens + b.outputTokens)}`).join(", ")})` : ""}. Replies you stopped are estimated. Your provider's price list turns tokens into cost.</p> : null}
          <form id="limit-form" className="flex items-end gap-3 max-[560px]:flex-wrap" onSubmit={e => { e.preventDefault(); void change({ monthlyTokenLimit: Number(limit || 0) }, "Limit saved.") }}>
            <Field className="max-w-[260px]"><FieldLabel htmlFor="limit">Monthly token limit (0 for none)</FieldLabel><Input id="limit" type="number" min={0} step={1} inputMode="numeric" autoComplete="off" value={limit} onChange={e => setLimit(e.target.value)} /></Field>
            <Button type="submit" variant="outline">Save limit</Button>
          </form>
          <p className="text-[14.5px] text-quiet">When the limit is reached Propelo stops sending, and tells you. It never switches to another model by itself.</p>
        </Part>
        <Part id="s-priv" title="Privacy and your data">
          <p className="text-pretty">Your jobs, answers, resume text and chats are kept in a file on this computer. Finding jobs downloads a public list; it sends nothing about you. A chat message goes only to the provider you chose for that chat. The microphone is open only while you hold the key or have it turned on, and what you say is turned into words on this computer. This version cannot see your screen, or read any file except a resume or a skill you choose. It opens a job's page only when you press the button. If you connect your email, a letter goes from this computer straight to Google or Microsoft when you press Send, and nowhere else.</p>
          <div className="flex flex-wrap gap-2"><Button id="export-all" variant="outline" onClick={save}>Export my data</Button><Button id="delete-all" variant="destructive" onClick={wipe}>Delete everything</Button></div>
        </Part>
        <Part id="s-about" title="About">
          <p id="about">Propelo Desktop {settings.version}.{info ? info.shortcutOk ? ` Press ${info.shortcut} anywhere to ask a quick question.` : ` The shortcut ${info.shortcut || ""} is taken by another app, so the quick window opens from the tray icon instead.` : shell ? "" : " Running in a browser for development."}</p>
          <div className="flex flex-wrap items-center gap-3"><Button id="check-update" variant="outline" onClick={async () => { setUpdate("Checking…"); const u = (await api("GET", "/v1/update").catch(() => ({ body: { note: "Couldn't check. Try again." } }))).body as any; setUpdate(u.note || (u.available ? `Version ${u.latest} is available. Download it from ${u.url}` : "You have the latest version.")) }}>Check for updates</Button><span id="update-note" role="status" className="select-text">{update}</span></div>
          <p className="text-pretty"><b className="font-semibold">Not built yet.</b> Reading the replies you get is planned. On Windows, so is filling in application forms. Nothing here pretends to do them.</p>
        </Part>
      </div>
    </>
  )
}

function Provider({ p, main }: { p: any; main: boolean }) {
  const [key, setKey] = React.useState(""), [model, setModel] = React.useState(p.model || ""), [base, setBase] = React.useState(p.baseUrl || "")
  const [msg, setMsg] = React.useState<{ t: string; tone?: string }>({ t: p.checkedAt ? "Checked " + new Date(p.checkedAt).toLocaleString() : "Checking a key lists its models and uses no tokens." })
  const [busy, setBusy] = React.useState(false)
  React.useEffect(() => { setModel(p.model || ""); setBase(p.baseUrl || "") }, [p.model, p.baseUrl])
  const models: string[] = [...new Set([p.model, ...(p.models || [])].filter(Boolean))] as string[]
  async function save(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setMsg({ t: "Checking…" })
    const body: any = { model: model.trim() }
    if (base.trim().replace(/\/$/, "") !== p.baseUrl) body.baseUrl = base.trim()
    if (key.trim()) body.apiKey = key.trim()
    try {
      let r = await api("PUT", "/v1/providers/" + p.id, body)
      if (r.status === 200) r = await api("POST", `/v1/providers/${p.id}/check`)
      if (r.status === 200) { setKey(""); await loadCore(); setMsg({ t: r.body.model ? `Connected. ${(r.body.models || []).length} models available.` : "Connected. Now choose a model and save.", tone: "ok" }) }
      else setMsg({ t: r.body?.error || "That didn't work.", tone: "err" })
    } catch (x) { setMsg({ t: String(x), tone: "err" }) }
    setBusy(false)
  }
  async function forget() { if (await ask({ title: "Remove this key?", text: "It is deleted from this computer's credential store.", ok: "Remove", danger: true }) !== null) { await api("DELETE", `/v1/providers/${p.id}/key`).catch(oops); await loadCore() } }
  return (
    <details data-prov={p.id} open={p.ready || undefined} className="group border-t border-line first:border-t-0">
      <summary className="flex cursor-pointer items-center gap-3 rounded-lg py-3"><b className="flex-1 font-semibold">{p.name}</b><span className={cn("text-[14px]", p.ready ? "font-semibold text-good" : "text-quiet")}>{p.ready ? "Ready" : "Not set up"}{main ? ", used by default" : ""}</span></summary>
      <form onSubmit={save} className="pb-5">
        <FieldGroup className="gap-4">
          {p.needsKey ? <Field><FieldLabel htmlFor={"k-" + p.id}>API key{p.keySaved ? ` (saved, ends ${p.keyHint})` : ` from ${p.keyHelp}`}</FieldLabel><Input id={"k-" + p.id} type="password" value={key} onChange={e => setKey(e.target.value)} placeholder={p.keySaved ? "Paste a new key to replace it…" : "Paste your key…"} autoComplete="off" spellCheck={false} /></Field>
            : <FieldDescription>{p.keyHelp}. No key needed; nothing leaves this computer.</FieldDescription>}
          <div className="grid grid-cols-2 gap-4 max-[560px]:grid-cols-1">
            <Field><FieldLabel htmlFor={"m-" + p.id}>Model</FieldLabel>{p.models?.length ? <NativeSelect id={"m-" + p.id} value={model} onChange={e => setModel(e.target.value)}>{model ? null : <NativeSelectOption value="">Choose a model</NativeSelectOption>}{models.map(m => <NativeSelectOption key={m} value={m}>{m}</NativeSelectOption>)}</NativeSelect> : <Input id={"m-" + p.id} value={model} onChange={e => setModel(e.target.value)} placeholder="Check the connection to list models…" autoComplete="off" spellCheck={false} />}</Field>
            <Field><FieldLabel htmlFor={"b-" + p.id}>Address</FieldLabel><Input id={"b-" + p.id} type="url" value={base} onChange={e => setBase(e.target.value)} autoComplete="off" spellCheck={false} /></Field>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" type="submit" data-save={p.id} disabled={busy}>Save and check</Button>
            {p.ready && !main ? <Button size="sm" type="button" variant="outline" onClick={async () => { await api("PUT", "/v1/settings", { defaultProvider: p.id }).catch(oops); await loadCore() }}>Use by default</Button> : null}
            {p.keySaved ? <Button size="sm" type="button" variant="ghost" onClick={forget}>Remove key</Button> : null}
          </div>
          <p role="status" data-msg={p.id} data-tone={msg.tone} className={cn("text-[14.5px]", msg.tone === "ok" ? "text-good" : msg.tone === "err" ? "text-bad" : "text-quiet")}>{msg.t}</p>
        </FieldGroup>
      </form>
    </details>
  )
}
