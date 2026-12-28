/* Mail: letters to people about a job, sent from the person's own address. The sheet on the right is the letter itself, and
   what is on it is exactly what goes out, once, when Send is pressed. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Icon } from "@/components/ui/icon"
import { Input } from "@/components/ui/input"
import { Stamp } from "@/components/ui/stamp"
import { Textarea } from "@/components/ui/textarea"
import { ask } from "@/app/ask"
import { Copy, Head, LinkButton, Nothing, Problem } from "@/app/bits"
import { Face } from "@/app/crew"
import { Mic } from "@/app/mic"
import { join } from "@/lib/mic"
import { must } from "@/lib/api"
import { go, load, loadMail, mailDo, oops, set, useApp, type Letter, type MailInfo } from "@/lib/store"
import { clock, day } from "@/lib/words"
import { cn } from "@/lib/utils"

const about: [string, string][] = [["first", "The hiring manager"], ["refer", "Someone who could refer me"], ["follow", "A follow-up on my application"]]

/** Start a letter, about a job or about nothing yet, and open it. */
export async function write(job = "", kind = "") {
  try { const r = await must<MailInfo & { one: string }>("POST", "/v1/mail/write", { job, kind }); set({ mail: r, letter: r.one }); go("mail") } catch (e) { oops(e) }
}
export function WriteMenu({ job, follow }: { job: string; follow?: boolean }) {
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild><Button variant="outline"><Icon name="mail" />Write to someone</Button></DropdownMenuTrigger>
      <DropdownMenuContent align="start"><DropdownMenuGroup>{about.filter(([k]) => follow || k !== "follow").map(([k, label]) => <DropdownMenuItem key={k} onSelect={() => void write(job, k)}>{label}</DropdownMenuItem>)}</DropdownMenuGroup></DropdownMenuContent>
    </DropdownMenu>
  )
}

const GROUPS: [string, string, (m: Letter) => boolean][] = [["unsure", "Did it go?", m => m.state === "unsure"], ["drafts", "Drafts", m => m.state === "draft" || m.state === "sending"], ["sent", "Sent", m => m.state === "sent"]]

export function MailView() {
  const mail = useApp(s => s.mail), picked = useApp(s => s.letter), [open, setOpen] = React.useState(!!picked)
  React.useEffect(() => { void loadMail().catch(oops) }, [])
  React.useEffect(() => { if (picked) setOpen(true) }, [picked])
  if (!mail) return <Head title="Mail" />
  const all = mail.messages, one = all.find(m => m.id === picked) || all[0]
  const start = <Button variant={one ? "bot" : "default"} onClick={() => void write()}>Write an email</Button>
  const sub = mail.account?.ready ? `From ${mail.account.address}` : "Goes out from your own address, only when you press Send."
  if (!one) return (
    <><Head title="Mail" sub={sub}>{mail.account?.ready ? start : null}</Head>
      <div className="min-h-0 flex-1 overflow-y-auto">
        <Nothing face={<Face bot="networker" full className="h-40 w-36" />} title="No letters yet" actions={mail.account?.ready ? undefined : start}>A short note to the right person can say what a form can't. Start one here, or from a job in Applications.</Nothing>
        {mail.account?.ready ? null : <div className="mx-auto max-w-[560px] px-6 pb-10"><Account /></div>}
      </div></>
  )
  return (
    <>
      <div className={cn(open && "max-[860px]:hidden")}><Head title="Mail" sub={sub}>{start}</Head></div>
      <div className="grid min-h-0 flex-1 grid-cols-[minmax(230px,280px)_minmax(0,1fr)] border-t border-line max-[860px]:grid-cols-1">
        <nav aria-label="Your letters" className={cn("flex min-h-0 flex-col gap-4 overflow-y-auto border-r border-line p-2 pt-3 max-[860px]:border-r-0", open && "max-[860px]:hidden")}>
          {GROUPS.map(([id, title, fits]) => { const mine = all.filter(fits); return mine.length ? (
            <section key={id}><h2 className="flex justify-between px-3 pb-1 font-sans! text-[13.5px] font-semibold tracking-normal! text-quiet">{title}<span className="tabular-nums">{mine.length}</span></h2>
              {mine.map(m => (
                <button key={m.id} type="button" data-letter={m.id} aria-current={m.id === one.id} onClick={() => { set({ letter: m.id }); setOpen(true) }} className="row-link cursor-pointer px-3 py-2.5 hover:bg-paper-shade aria-[current=true]:bg-selected">
                  <span className="block truncate leading-snug font-semibold">{m.to || "No address yet"}</span><span className="block truncate text-[14px]">{m.subject || "No subject"}</span>
                  <span className="block truncate text-[13.5px] text-quiet">{m.state === "sent" ? `Sent ${day(m.sentAt)}` : m.about ? (m.about === m.subject ? `Written ${day(m.at)}` : m.about) : "Not about a job"}</span>
                </button>))}
            </section>) : null })}
        </nav>
        <Sheet key={one.id} m={one} mail={mail} back={() => { set({ letter: null }); setOpen(false) }} className={cn(!open && "max-[860px]:hidden")} />
      </div>
    </>
  )
}

function Sheet({ m, mail, back, className }: { m: Letter; mail: MailInfo; back: () => void; className?: string }) {
  const [d, setD] = React.useState({ to: m.to, subject: m.subject, body: m.body, resume: m.resume }), [busy, setBusy] = React.useState(false), [saved, setSaved] = React.useState(true)
  const now = React.useRef(d), last = React.useRef<Promise<unknown>>(Promise.resolve()), timer = React.useRef(0), body = React.useRef<HTMLTextAreaElement>(null), account = React.useRef<HTMLDivElement>(null)
  const draft = m.state === "draft"
  /* One save after the other, so an older one can never land on a newer one. */
  const keep = React.useCallback(() => { clearTimeout(timer.current); const it = now.current; return (last.current = last.current.catch(() => {}).then(() => must<MailInfo>("PUT", "/v1/mail/message", { id: m.id, ...it })).then(r => { set({ mail: r }); setSaved(now.current === it); return r })) as Promise<MailInfo> }, [m.id])
  const type = (x: Partial<typeof d>) => { now.current = { ...now.current, ...x }; setD(now.current); setSaved(false); clearTimeout(timer.current); timer.current = window.setTimeout(() => void keep().catch(oops), 500) }
  const dirty = React.useRef(false); dirty.current = !saved
  React.useEffect(() => () => { if (dirty.current) void keep().catch(() => {}) }, [keep])
  async function send() {
    setBusy(true)
    try {
      const mine = (await keep()).messages.find(x => x.id === m.id)!
      if (!mine.why) { set({ mail: await must<MailInfo>("POST", "/v1/mail/send", { id: m.id, seal: mine.seal }) }); await load() }
    } catch (e) { oops(e); await loadMail().catch(() => {}) }
    setBusy(false)
  }
  async function drop() { if (await ask({ title: draft ? "Delete this draft?" : "Remove it from this list?", text: draft ? "It hasn't been sent to anyone." : "This doesn't take back the email. Your mail account keeps its own copy.", ok: draft ? "Delete" : "Remove", danger: true }) !== null) { set({ letter: null }); await mailDo("remove", { id: m.id }); back() } }
  const line = "grid grid-cols-[64px_minmax(0,1fr)] items-center gap-x-3 border-b border-line py-2"
  return (
    <article aria-label={m.subject || "A letter"} className={cn("flex min-h-0 min-w-0 flex-col", className)}>
      <header className="flex items-center gap-3 border-b border-line px-6 py-3 max-[720px]:px-4">
        <Button variant="ghost" size="sm" className="-ml-2 hidden max-[860px]:inline-flex" onClick={back}>All</Button>
        <p className="min-w-0 flex-1 truncate text-[14.5px] text-quiet">{m.about ? <>About <LinkButton onClick={() => go("apps", { app: m.job })}>{m.about}</LinkButton></> : "Not about a job"}</p>
        {m.state === "sending" ? null : m.state === "unsure" ? null : <Button size="sm" variant="ghost" className="-mr-3.5" onClick={() => void drop()}>{draft ? "Delete draft" : "Remove"}</Button>}
      </header>
      <div className="board min-h-0 flex-1 overflow-y-auto" tabIndex={0} role="region" aria-label="The letter"><div className="mx-auto flex max-w-[720px] flex-col gap-4 px-6 py-6 max-[720px]:px-3.5">
        {m.risk && draft ? <Problem>This job has signs of a scam. A real employer never asks for money, a bank login or a photo of your ID by email.</Problem> : null}
        {draft && m.say ? <Problem>{m.say}</Problem> : null}
        {draft ? (
          <section aria-label="Letter" className="bubble w-full! p-5! max-[560px]:p-4!">
            <div className={line}><label htmlFor="l-to" className="text-[14px] text-quiet">To</label><Input id="l-to" type="email" value={d.to} autoComplete="off" spellCheck={false} maxLength={200} placeholder="name@company.com" onChange={e => type({ to: e.target.value })} /></div>
            {m.known.filter(a => a !== d.to).length ? <p className="border-b border-line py-2 text-[14px]">The posting itself gives {m.known.map((a, i) => <React.Fragment key={a}>{i ? ", " : ""}<LinkButton onClick={() => type({ to: a })}>{a}</LinkButton></React.Fragment>)}</p> : null}
            <div className={line}><label htmlFor="l-subject" className="text-[14px] text-quiet">Subject</label><Input id="l-subject" value={d.subject} autoComplete="off" maxLength={200} onChange={e => type({ subject: e.target.value })} /></div>
            <div className="relative pt-4"><Textarea ref={body} aria-label="Message" value={d.body} maxLength={10000} rows={14} className="min-h-[300px] w-full resize-y pb-12 leading-relaxed" onChange={e => type({ body: e.target.value })} /><div className="absolute right-2 bottom-2"><Mic onText={t => { type({ body: join(now.current.body, t) }); body.current?.focus() }} /></div></div>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">{mail.resume ? <label className="flex cursor-pointer items-center gap-2.5 text-[14.5px]"><Checkbox checked={d.resume} onCheckedChange={x => type({ resume: x === true })} />Attach {mail.resume}</label> : <span className="text-[14.5px] text-quiet">Add your resume in <LinkButton onClick={() => go("me")}>My details</LinkButton> to attach it.</span>}<span role="status" className="text-[13.5px] text-quiet">{saved ? "Saved on this computer" : "Saving…"}</span></div>
          </section>
        ) : (
          <section aria-label="Letter" className="bubble w-full! p-5! max-[560px]:p-4!">
            <div className="flex items-start justify-between gap-4 max-[560px]:flex-col-reverse border-b border-line pb-3"><dl className="grid min-w-0 grid-cols-[64px_minmax(0,1fr)] gap-x-3 gap-y-1 [&_dd]:min-w-0 [&_dd]:break-words [&_dt]:text-[14px] [&_dt]:text-quiet"><dt>To</dt><dd className="font-medium">{m.to}</dd><dt>From</dt><dd>{m.from}</dd><dt>Subject</dt><dd className="font-medium">{m.subject}</dd></dl>
              <Stamp text={m.state === "sent" ? "Sent" : m.state === "unsure" ? "Not sure" : "Sending"} sub={m.state === "sent" ? day(m.sentAt) : undefined} ink={m.state === "sent" ? "green" : m.state === "unsure" ? "red" : "ink"} w={118} h={m.state === "sent" ? 56 : 40} tilt={-5} className="shrink-0" /></div>
            <div className="pt-4 leading-relaxed break-words whitespace-pre-wrap select-text">{m.body}</div>
            {m.resume ? <p className="mt-4 text-[14px] text-quiet">Your resume was attached.</p> : null}
          </section>
        )}
        {m.state === "sent" ? <p className="text-[14.5px] text-quiet">{m.say || `${mail.account?.name || "Your mail service"} took it on ${clock(m.sentAt)}.`} I can't see whether it was read, or read the reply. That arrives in your own inbox.</p> : null}
        {draft && !mail.account?.ready ? <><div ref={account}><Account /></div><div className="flex items-center gap-3 border-t border-line pt-4"><Copy text={d.body} /><span className="text-[14.5px] text-quiet">Or send it yourself from your own mail.</span></div></> : null}
      </div></div>
      {m.state === "sent" ? null : <div className="tray relative z-10 px-6 py-4 max-[720px]:px-4"><div className="mx-auto flex max-w-[672px] flex-wrap items-center gap-3">
        {m.state === "unsure" ? <><span className="basis-full" role="status">{m.say}</span><Button onClick={() => void mailDo("settle", { id: m.id, went: true })}>Yes, it's there</Button><Button variant="outline" onClick={() => void mailDo("settle", { id: m.id, went: false })}>No, it isn't</Button></>
          : !mail.account?.ready ? <><Button size="lg" onClick={() => { account.current?.scrollIntoView({ block: "center" }); account.current?.querySelector<HTMLElement>("button:not([disabled]),summary")?.focus({ preventScroll: true }) }}>Connect your email</Button><span role="status" className="min-w-0 flex-1 basis-[200px] text-[14px] text-quiet">Then you can send this from here.</span></>
          : <><Button size="lg" disabled={busy || !saved || !!m.why || m.state === "sending"} onClick={() => void send()} className="max-w-full"><span className="truncate">{busy || m.state === "sending" ? "Sending…" : m.why || !m.to ? "Send" : `Send to ${m.to}`}</span></Button><span role="status" className="min-w-0 flex-1 basis-[200px] text-[14px] text-quiet">{busy ? "" : !saved ? "" : m.why || "Goes out once, exactly as written above."}</span></>}
      </div></div>}
    </article>
  )
}

/** Connect Gmail or Outlook. In Settings, and wherever a letter is waiting for it. */
export function Account() {
  const mail = useApp(s => s.mail), [own, setOwn] = React.useState("google"), [id, setId] = React.useState(""), [secret, setSecret] = React.useState("")
  React.useEffect(() => { if (!mail) void loadMail().catch(oops) }, [mail])
  if (!mail) return null
  const a = mail.account, none = mail.kinds.filter(k => !k.ready), kind = mail.kinds.find(k => k.id === own)!
  return (
    <section aria-label="Your email account" className="flex flex-col gap-3">
      {a ? <div className="flex flex-wrap items-center gap-3"><p className="min-w-0 flex-1 basis-[220px]"><b className="font-semibold break-all">{a.address}</b><span className={cn("block text-[14px]", a.ready ? "text-good" : "text-bad")}>{a.ready ? `Connected with ${a.name}. Can send, can't read.` : `${a.name} needs you to sign in again.`}</span></p>
          {a.ready ? null : <Button size="sm" onClick={() => void mailDo("connect", { kind: a.kind })}>Sign in again</Button>}<Button size="sm" variant="outline" onClick={() => void mailDo("disconnect")}>Disconnect</Button></div>
        : <><p className="text-pretty">Connect the address you want to write from. You sign in on Google's or Microsoft's own page. Propelo gets permission to send and nothing else: it can't open your inbox, and it never sees your password.</p>
          <div className="flex flex-wrap gap-2">{mail.kinds.map(k => <Button key={k.id} variant="outline" disabled={!k.ready || mail.waiting} onClick={() => void mailDo("connect", { kind: k.id })}>Connect {k.name}</Button>)}</div></>}
      {mail.waiting ? <p role="status" className="flex flex-wrap items-center gap-3"><i aria-hidden className="pulse" /><span className="min-w-0 flex-1">Finish signing in, in your browser.</span><Button size="sm" variant="ghost" onClick={() => void mailDo("cancel")}>Cancel</Button></p> : mail.told ? <p role="status" className="text-[14.5px]">{mail.told}</p> : null}
      {none.length && !a ? <p className="text-[14.5px] text-quiet">{none.map(k => k.name).join(" and ")} can't be connected yet: Propelo hasn't been registered with {none.map(k => k.id === "google" ? "Google" : "Microsoft").join(" or ")}.</p> : null}
      {a ? null : <details><summary className="w-fit cursor-pointer text-[14.5px] text-quiet">Use your own registration</summary>
        <form className="mt-3 flex flex-col gap-3" onSubmit={e => { e.preventDefault(); void mailDo("client", { kind: own, id, secret }, "PUT").then(ok => { if (ok) { setId(""); setSecret("") } }) }}>
          <p className="text-[14.5px] text-quiet">For developers, and companies with their own. Register a desktop app with Google or Microsoft that may only send, and put its ID here.</p>
          <div role="radiogroup" aria-label="Registered with" className="flex gap-4">{mail.kinds.map(k => <label key={k.id} className="flex cursor-pointer items-center gap-2 text-[14.5px]"><input type="radio" name="own" className="size-4 accent-current" checked={own === k.id} onChange={() => setOwn(k.id)} />{k.id === "google" ? "Google" : "Microsoft"}</label>)}</div>
          <Field><FieldLabel htmlFor="own-id">Client ID</FieldLabel><Input id="own-id" value={id} autoComplete="off" spellCheck={false} maxLength={200} placeholder={kind.mine || ""} onChange={e => setId(e.target.value)} /></Field>
          {own === "google" ? <Field><FieldLabel htmlFor="own-secret">Client secret</FieldLabel><Input id="own-secret" type="password" value={secret} autoComplete="off" onChange={e => setSecret(e.target.value)} /><FieldDescription>Kept in this computer's credential store.</FieldDescription></Field> : null}
          <div className="flex gap-2"><Button type="submit" size="sm" variant="outline" disabled={!id.trim()}>Save</Button>{kind.mine ? <Button type="button" size="sm" variant="ghost" onClick={() => void mailDo("client", { kind: own, id: "", secret: "" }, "PUT")}>Remove</Button> : null}</div>
        </form></details>}
    </section>
  )
}
