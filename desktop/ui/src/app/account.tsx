/* Signing in, and the six free applications. Signing in happens on the website, in the person's own browser: the app only
   shows a code to compare. Propelo works without an account, and this says so. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { accountDo, go, oops, say, useApp, type Account } from "@/lib/store"

const day = (t: number) => new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "long" })

/** One line on what is left, the same words wherever it is shown. */
export function leftWords(a: Account): string {
  const { free, left } = a.applications
  if (left === null) return a.until ? `Your pass runs until ${day(a.until)}` : "Your pass is on"
  if (left === 0) return `Your ${free} free applications are used`
  return `${left} of ${free} free applications left`
}

/** One line on Propelo's AI: how much of it is used, in words. Nothing about tokens or money. */
export function aiWords(a: Account): string {
  if (!a.email) return "Sign in to use Propelo's AI."
  if (!a.ai) return "Propelo's AI comes with your account."
  if (!a.ai.on) return "Propelo's AI isn't open yet."
  const of = a.ai.renews ? "this month's AI" : "the AI that comes free"
  return a.ai.left ? `You've used ${a.ai.used}% of ${of}.` : a.ai.renews ? "You've used this month's AI. It comes back on the 1st." : "You've used the AI that comes free. A pass gives you more every month."
}

/** In the side menu: what is left, and the way in. */
export function AccountCard() {
  const a = useApp(s => s.account)
  if (!a) return null
  return (
    <button type="button" data-account onClick={() => { go("settings"); window.setTimeout(() => document.getElementById("s-account")?.scrollIntoView({ block: "start" }), 60) }}
      className="mr-3 rounded-[12px] bg-paper px-3 py-2.5 text-left text-[13.5px] leading-snug hover:bg-paper-shade">
      <b className="block font-semibold">{leftWords(a)}</b>
      <span className="block truncate text-quiet">{a.email || "Sign in"}</span>
    </button>
  )
}

/** In Settings: sign in, the code to compare while the browser is open, and sign out. */
export function AccountPart() {
  const a = useApp(s => s.account), [busy, setBusy] = React.useState(false)
  if (!a) return null
  const run = async (what: string, after?: string) => { setBusy(true); try { await accountDo(what); if (after) say(after) } catch (e) { oops(e) } finally { setBusy(false) } }
  const { free, left } = a.applications
  return (
    <>
      <p><b className="font-semibold">{leftWords(a)}.</b> {left === null ? "There is no limit on applications while it lasts." : left === 0 && !a.onSale ? "A pass isn't on sale yet, so you can keep applying for now." : `Propelo fills in and sends ${free} applications for free. The ones you do yourself aren't counted.`}</p>
      {a.linking ? (
        <div className="rounded-[14px] bg-paper-shade p-4" role="status">
          <p>Your browser opened Propelo's website. Sign in there, and check that it shows this code:</p>
          <p className="my-2 text-[28px] font-bold tracking-[0.08em] tabular-nums" data-code>{a.linking.code}</p>
          <p className="text-[14px] text-quiet">Connect only if the two codes match. The code works for 10 minutes.</p>
          <div className="mt-3 flex flex-wrap gap-2"><Button size="sm" variant="outline" disabled={busy} onClick={() => void run("signin")}>Open the page again</Button><Button size="sm" variant="ghost" disabled={busy} onClick={() => void run("cancel")}>Cancel</Button></div>
        </div>
      ) : a.email ? (
        <>
          <p>Signed in as <b className="font-semibold">{a.email}</b>. This computer holds one key for it, in the system keychain.</p>
          <p data-ai><b className="font-semibold">Propelo's AI is included.</b> {aiWords(a)} It writes your answers, runs tasks you ask for in your own words, and chats. There is no key to type.</p>
          <div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" disabled={busy} onClick={() => void run("open")}>My account on the website</Button><Button size="sm" variant="ghost" disabled={busy} onClick={() => void run("signout", "Signed out. Nothing on this computer was deleted.")}>Sign out</Button></div>
        </>
      ) : (
        <>
          <p className="text-quiet">Propelo works without an account for finding jobs and filling in forms, and everything stays on this computer. Signing in brings Propelo's AI, which writes answers, runs tasks you ask for in your own words and chats. It also keeps your free applications with you on another computer.</p>
          <div><Button variant="bot" disabled={busy} onClick={() => void run("signin")}>{busy ? "Opening your browser…" : "Sign in"}</Button></div>
          <p className="text-[14px] text-quiet">You sign in on the website, in your own browser. Propelo never sees your password or the code from your email. New here? The same button makes your account.</p>
        </>
      )}
      {a.trouble ? <p role="alert" className="text-[14.5px]">{a.trouble}</p> : null}
    </>
  )
}
