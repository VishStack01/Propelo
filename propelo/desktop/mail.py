"""Sending an email from the person's own account, from inside Propelo.

They sign in on Google's or Microsoft's own page, in their own browser. Propelo asks only for permission to send, so it
can't read their mail, and never sees their password. The key it gets back is kept in this computer's credential store.

A message goes out once, to one person, when Send is pressed on exactly the words on the screen. That press is the only
thing that makes the engine's grant. When nobody can tell whether it went, the person is asked, and it isn't tried again.
"Sent" means that Google or Microsoft took it. Neither says whether it arrived, so neither do we.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.policy import SMTP
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .. import followups
from .engine import Engine, NeedsYou, NotDone, Proof, Refused, Tool, seal
from .keys import KeyStoreError
from .providers import _open
from .store import Store, now

KINDS = {
    "google": {"name": "Gmail", "auth": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token", "revoke": "https://oauth2.googleapis.com/revoke",
               "send": "https://gmail.googleapis.com/upload/gmail/v1/users/me/messages/send?uploadType=media", "scope": "openid email https://www.googleapis.com/auth/gmail.send", "must": "gmail.send",
               "more": {"access_type": "offline", "prompt": "consent"}, "back": "http://127.0.0.1:{}", "file": 20_000_000},
    "microsoft": {"name": "Outlook", "auth": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize", "token": "https://login.microsoftonline.com/common/oauth2/v2.0/token", "revoke": "",
                  "send": "https://graph.microsoft.com/v1.0/me/sendMail", "scope": "openid email profile offline_access https://graph.microsoft.com/Mail.Send", "must": "mail.send",
                  "more": {"prompt": "select_account"}, "back": "http://localhost:{}", "file": 2_900_000},
}
OURS = Path(__file__).resolve().parent.parent / "data" / "mail_clients.json"
A_DAY, KEPT = 25, 300                       # messages in 24 hours; more looks like spam, to them and to the provider
ADDRESS = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+")
BLANK = re.compile(r"\[(?!https?:)[^\]\n]{2,60}\]")          # [their name]: a gap somebody still has to fill
NOBODY = re.compile(r"^(no-?reply|do-?not-?reply|mailer-daemon|postmaster)\b", re.I)
DONE = "<!doctype html><meta charset=utf-8><title>Propelo</title><body style='font:17px system-ui;padding:12vh 8vw'><h1 style='font-size:26px'>{}</h1><p>{}</p>"


class Expired(ValueError):
    """The permission was withdrawn or ran out. The person signs in again."""


def _claims(token: str) -> dict:
    """Who signed in. It came straight from the provider over a checked connection, so its signature adds nothing here."""
    try:
        part = token.split(".")[1]
        got = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return got if isinstance(got, dict) else {}
    except (IndexError, ValueError):
        return {}


def _line(text) -> str:
    """One line: a subject or an address with a line break in it could add lines to the top of the email."""
    return re.sub(r"\s+", " ", str(text or "")).strip()[:200]


class Mail:
    def __init__(self, store: Store, engine: Engine, hunt, keys, team=None):
        self.store, self.engine, self.hunt, self.keys, self.team = store, engine, hunt, keys, team
        self.kinds = {k: dict(v) for k, v in KINDS.items()}
        self._lock, self._door, self._told, self._live = threading.RLock(), None, "", {}
        self.wait = 300                                       # seconds to finish signing in
        engine.add(Tool("mail.send", "Send one email from your own account, exactly as shown", "message:send", self._send, {"message": str, "to": str, "seal": str}, lambda a: a["to"],
                        check=lambda t, a, r: Proof(True, r["by"], "It took the message for delivery."), settle=lambda t, a: Proof(None, "", "Propelo closed while it was sending."), key=lambda a: "mail:" + a["message"]))
        for t in engine.recover("mail"):
            m, s = self._one(t["about"], quiet=True), next(iter(t["steps"]), None)
            state = {"done": "sent", "unsure": "unsure"}.get((s or {}).get("state"), "draft")
            if m and m["state"] == "sending":
                self._put({**m, "state": state, "say": "Propelo closed while this was being sent." if state == "unsure" else ""})
            engine.mark(t["id"], {"sent": "done", "unsure": "unsure"}.get(state, "stopped"))

    # ---- the account
    def _client(self, kind: str) -> tuple[str, str]:
        mine = self.store.get(f"mail:client:{kind}") or ""
        if mine:
            return mine, self.keys.get(f"mail-client-{kind}")
        try:
            c = json.loads(OURS.read_text(encoding="utf-8"))[kind]
        except (OSError, ValueError, KeyError):
            return "", ""
        return c["id"], c["secret"]

    def save_client(self, kind: str, cid: str, secret: str) -> None:
        """Somebody's own registration, for before Propelo has one, or for a company that wants its own."""
        self._kind(kind)
        cid, secret = str(cid or "").strip(), str(secret or "").strip()
        if cid and not re.fullmatch(r"[\w.-]{10,200}", cid):
            raise ValueError("That doesn't look like a client ID.")
        self.store.put(f"mail:client:{kind}", cid)
        self.keys.set(f"mail-client-{kind}", secret) if cid and secret else self.keys.delete(f"mail-client-{kind}")

    def _kind(self, kind) -> dict:
        if kind not in self.kinds:
            raise ValueError("Choose Gmail or Outlook.")
        return self.kinds[kind]

    def account(self) -> dict | None:
        a = self.store.get("mail:account")
        return {**a, "name": self.kinds[a["kind"]]["name"], "ready": bool(self.keys.get("mail"))} if a else None

    def connect(self, kind: str) -> None:
        """Open the provider's own sign-in page, and wait on this computer only for it to come back."""
        k, (cid, secret) = self._kind(kind), self._client(kind)
        if not cid:
            raise ValueError(f"Propelo isn't registered with {'Google' if kind == 'google' else 'Microsoft'} yet, so it can't connect {k['name']}.")
        self.cancel()
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        me, got = self, {}

        class Back(BaseHTTPRequestHandler):
            timeout = 5                                        # a browser may open a connection early and say nothing

            def log_message(self, *a):
                pass

            def do_GET(self):
                q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
                mine = bool(q) and hmac.compare_digest(q.get("state", "").encode(), state.encode()) and not got
                if mine:
                    got.update(q)
                page = (DONE.format("You can close this page", "Go back to Propelo.") if mine else DONE.format("Nothing to see here", "")).encode()
                self.send_response(200 if mine else 404)
                for h, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(page))), ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store")):
                    self.send_header(h, v)
                self.end_headers()
                self.wfile.write(page)
        srv = HTTPServer(("127.0.0.1", 0), Back)
        srv.timeout = .5
        back = k["back"].format(srv.server_port)
        self._door, self._told = srv, ""
        url = k["auth"] + "?" + urllib.parse.urlencode({"client_id": cid, "redirect_uri": back, "response_type": "code", "scope": k["scope"], "state": state, "code_challenge_method": "S256",
                                                        "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode(), **k["more"]})

        def listen():
            end = time.monotonic() + me.wait
            try:
                while not got and me._door is srv and time.monotonic() < end:
                    srv.handle_request()
                if me._door is not srv:
                    return
                if not got:
                    me._told = "Nobody signed in, so I stopped waiting."
                elif not got.get("code"):
                    me._told = "You didn't give permission, so nothing is connected." if got.get("error") == "access_denied" else f"{k['name']} said no: {got.get('error', 'no reason given')[:80]}."
                else:
                    me._finish(kind, {"grant_type": "authorization_code", "code": got["code"], "redirect_uri": back, "code_verifier": verifier, "client_id": cid, **({"client_secret": secret} if secret else {})})
            except (ValueError, OSError, KeyError, KeyStoreError) as e:
                me._told = str(e)[:200]
            finally:
                if me._door is srv:
                    me._door = None
                srv.server_close()
        threading.Thread(target=listen, daemon=True).start()
        if not self.hunt.opener(url):
            self.cancel()
            raise ValueError("Your browser didn't open.")

    def cancel(self) -> None:
        self._door = None

    def _token(self, kind: str, form: dict) -> dict:
        k = self.kinds[kind]
        req = urllib.request.Request(k["token"], data=urllib.parse.urlencode(form).encode(), headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "propelo-desktop"})
        try:
            with _open(req, timeout=30) as r:
                return json.loads(r.read(200_000))
        except urllib.error.HTTPError as e:
            try:
                why = json.loads(e.read(20_000)).get("error", "")
            except ValueError:
                why = ""
            if why in ("invalid_grant", "interaction_required"):
                raise Expired(f"{k['name']} needs you to sign in again.") from None
            raise ValueError(f"{k['name']} didn't accept the sign-in ({why or e.code}).") from None
        except (OSError, ValueError):
            raise ValueError(f"I couldn't reach {k['name']}. Check your internet connection.") from None

    def _finish(self, kind: str, form: dict) -> None:
        k, t = self.kinds[kind], self._token(kind, form)
        if k["must"] not in str(t.get("scope", "")).lower():
            raise ValueError("The box that lets Propelo send was left out on that page. Connect again and leave it ticked.")
        who = _claims(t.get("id_token", ""))
        address = str(who.get("email") or who.get("preferred_username") or "")
        if not t.get("refresh_token") or not ADDRESS.fullmatch(address):
            raise ValueError(f"{k['name']} didn't say who signed in. Try again.")
        self.keys.set("mail", t["refresh_token"])
        self._live = {"token": t["access_token"], "until": time.monotonic() + int(t.get("expires_in", 0)) - 60}
        self.store.put("mail:account", {"kind": kind, "address": address, "at": now()})
        self.store.log("mail", "done", f"Connected {address}. Propelo can send from it, and can't read it.")

    def _access(self, fresh: bool = False) -> str:
        a, r = self.store.get("mail:account"), self.keys.get("mail")
        if not a or not r:
            raise Expired("Connect your email first.")
        if not fresh and self._live and self._live["until"] > time.monotonic():
            return self._live["token"]
        cid, secret = self._client(a["kind"])
        try:
            t = self._token(a["kind"], {"grant_type": "refresh_token", "refresh_token": r, "client_id": cid, **({"client_secret": secret} if secret else {})})
        except Expired:
            self.keys.delete("mail")
            self._live = {}
            raise
        if t.get("refresh_token"):                             # Microsoft gives a new one each time
            self.keys.set("mail", t["refresh_token"])
        self._live = {"token": t["access_token"], "until": time.monotonic() + int(t.get("expires_in", 0)) - 60}
        return t["access_token"]

    def disconnect(self) -> str:
        a, r = self.store.get("mail:account"), self.keys.get("mail")
        self.cancel()
        self.keys.delete("mail")
        self._live = {}
        self.store.put("mail:account", None)
        if not a:
            return ""
        k, told = self.kinds[a["kind"]], ""
        if r and k["revoke"]:
            try:
                with _open(urllib.request.Request(k["revoke"], data=urllib.parse.urlencode({"token": r}).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"}), timeout=10):
                    told = "Google was told to forget the permission too."
            except OSError:
                pass
        self.store.log("mail", "done", f"Disconnected {a['address']}.")
        return told or f"Propelo has forgotten it. To withdraw the permission at {'Google' if a['kind'] == 'google' else 'Microsoft'} as well, use your account's page there."

    # ---- messages
    def _box(self) -> list[dict]:
        return self.store.get("mail:box", [])

    def _one(self, mid, quiet: bool = False) -> dict | None:
        m = next((m for m in self._box() if m["id"] == mid), None)
        if not m and not quiet:
            raise ValueError("That message isn't here any more.")
        return m

    def _put(self, m: dict) -> dict:
        with self._lock:
            rest = [x for x in self._box() if x["id"] != m["id"]]
            self.store.put("mail:box", [m, *rest][:KEPT])
        return m

    def write(self, job: str = "", kind: str = "", to: str = "", subject: str = "", body: str = "") -> dict:
        """A new draft. Its words come from the person's own details and the job, or from what was given. Nothing is sent."""
        d = self.store.get("hunt:details") or {}
        me = " ".join(x for x in (d.get("first_name"), d.get("last_name")) if x) or "[your name]"
        j = self.store.hunt_job(job) if job else None
        if job and not j:
            raise ValueError("That job isn't on your list.")
        if j and not body:
            r = self.store.get("hunt:resume") or {}
            skills = [s for s in j.get("skills") or [] if r.get("text") and re.search(rf"(?<!\w){re.escape(s)}(?!\w)", r["text"], re.I)][:3]
            fit = f" Your posting asks for {', '.join(skills[:-1]) + ' and ' + skills[-1] if len(skills) > 1 else skills[0]}, and my resume shows where I've used {'them' if len(skills) > 1 else 'it'}." if skills else ""
            day = datetime.fromisoformat(j["appliedAt"].replace("Z", "+00:00")) if j.get("appliedAt") else None
            when = f"{day.day} {day:%B}" if day else ""
            title, at = j["title"], j["company"]
            if kind == "follow":
                subject, body = f"{title}: my application", (f"Hello [their name],\n\nI applied for the {title} role at {at}{f' on {when}' if when else ''} and I'm still very interested.{fit}\n\n"
                                                             f"Is there an update, or anything else you need from me?\n\nThank you,\n{me}")
            elif kind == "refer":
                subject, body = f"{title} at {at}", (f"Hello [their name],\n\nI'm applying for the {title} role at {at}.{fit}\n\nIf my resume looks right for the team, would you be comfortable referring me? "
                                                     f"If not, one line on what the team looks for would help just as much.\n\nThank you,\n{me}")
            else:
                subject, body = f"{title} at {at}", (f"Hello [their name],\n\n{'I applied for' if when else 'I would like to apply for'} the {title} role at {at}{f' on {when}' if when else ''}.{fit}\n\n"
                                                     f"[One sentence on why this team, in your own words]\n\nCould we talk for fifteen minutes this week?\n\nThank you,\n{me}")
        return self._put({"id": uuid.uuid4().hex, "job": job, "kind": kind if kind in ("first", "follow", "refer") else "", "to": _line(to), "subject": _line(subject), "body": str(body)[:10_000],
                          "resume": bool(j) and kind != "follow" and bool(self._resume()), "state": "draft", "say": "", "at": now()})

    def change(self, b: dict) -> dict:
        with self._lock:
            m = self._one(b.get("id"))
            if m["state"] != "draft":
                raise ValueError("This one was sent, so it can't be changed.")
            return self._put({**m, "to": _line(b.get("to")), "subject": _line(b.get("subject")), "body": str(b.get("body") or "").replace("\r\n", "\n")[:10_000],
                              "resume": b.get("resume") is True, "say": ""})

    def _resume(self) -> Path | None:
        f = (self.store.get("hunt:resume") or {}).get("file")
        return Path(f) if f and Path(f).is_file() else None

    def _seal(self, m: dict) -> str:
        """Everything the other person will get, and who it comes from."""
        f = self._resume() if m["resume"] else None
        return seal([(self.store.get("mail:account") or {}).get("address"), m["to"], m["subject"], m["body"], hashlib.sha256(f.read_bytes()).hexdigest() if f else ""])

    def why_not(self, m: dict) -> str:
        """What is still in the way of sending it, in words for the person."""
        a = self.account()
        if not a or not a["ready"]:
            return "Connect your email first."
        if not m["to"]:
            return "Add the address it goes to."
        if not ADDRESS.fullmatch(m["to"]):
            return "Write one address, like name@company.com."
        if NOBODY.match(m["to"]):
            return "Nobody reads that address."
        if not m["subject"].strip() or not m["body"].strip():
            return "Write a subject and a message."
        to_me = m["to"].casefold() == a["address"].casefold()  # trying it out on themselves
        if not to_me and (g := BLANK.search(m["subject"] + "\n" + m["body"])):
            return f"It still says {g[0]}. Fill that in or take it out."
        if m["resume"] and not (f := self._resume()):
            return "Add your resume first, or don't attach it."
        if m["resume"] and f.stat().st_size > self.kinds[a["kind"]]["file"]:
            return f"Your resume is too large for {a['name']} to attach."
        sent = [x for x in self._box() if x["state"] in ("sent", "unsure")]
        if not to_me and any(x["to"].casefold() == m["to"].casefold() and x["body"].strip() == m["body"].strip() for x in sent):
            return "You already sent exactly this to them."
        if sum(datetime.fromisoformat(x["sentAt"]) > datetime.now(timezone.utc) - timedelta(days=1) for x in sent) >= A_DAY:
            return f"{A_DAY} in a day is the most. More looks like spam, and hurts your address."
        return ""

    def send(self, mid: str, shown: str) -> dict:
        """The person pressed Send on this. It is the only place that makes a yes for an email."""
        with self._lock:
            m = self._one(mid)
            if m["state"] != "draft":
                raise ValueError("This one was sent already.")
            if why := self.why_not(m):
                raise ValueError(why)
            if shown != self._seal(m):
                raise ValueError("The message changed since you looked. Read it once more.")
            args = {"message": mid, "to": m["to"], "seal": shown}
            t = self.engine.begin("mail", f"Email {m['to']}", about=mid)
            self.engine.grant(t["id"], "mail.send", args, "you, by pressing Send")
            m = self._put({**m, "state": "sending", "sentAt": now(), "from": self.account()["address"]})
        try:
            self.engine.do(t["id"], "mail.send", args)
            m, state = {**m, "state": "sent", "sentAt": now(), "say": ""}, "done"
        except (NotDone, Refused, NeedsYou) as e:
            m, state = {**m, "state": "draft", "say": f"{e} Nothing was sent."}, "failed"
        except Exception:  # noqa: BLE001 - it broke on the way, so nobody knows
            m, state = {**m, "state": "unsure", "say": "I lost the connection while sending. Look in your Sent folder: is it there?"}, "unsure"
        self._put(m)
        self.engine.mark(t["id"], state)
        if state == "done":
            j = self.store.hunt_job(m["job"]) if m["job"] else None
            self.store.log("mail", "done", f"You sent a message to {m['to']}" + (f" about {j['title']} at {j['company']}." if j else "."), m["job"])
            self._followed(m, j)
        return self.public()

    def _followed(self, m: dict, j: dict | None) -> None:
        """A follow-up that went out is ticked off in Tracker's list."""
        if m["kind"] == "follow" and j and j["stage"] in ("applied", "interview"):
            due = next((f for f in followups.seed(j) if not f["done"]), None)
            if due and self.team:
                try:
                    self.team.do("tracker", "sent", {"job": j["id"], "kind": due["kind"]})
                except ValueError:
                    pass

    def _letter(self, m: dict, me: str) -> bytes:
        msg = EmailMessage(policy=SMTP)
        msg["From"], msg["To"], msg["Subject"] = me, m["to"], m["subject"]
        msg.set_content(m["body"])
        if m["resume"]:
            f = self._resume()
            pdf = f.suffix.lower() == ".pdf"
            msg.add_attachment(f.read_bytes(), maintype="application", subtype="pdf" if pdf else "octet-stream", filename=self._file())
        return msg.as_bytes()

    def _file(self) -> str:
        """The name the other person sees on it."""
        r = self.store.get("hunt:resume") or {}
        return _line(r.get("name")) or "resume"

    def _send(self, task: dict, a: dict) -> dict:
        """The only code that sends. It runs inside the step the gate let through."""
        m, acc = self._one(a["message"]), self.store.get("mail:account")
        try:
            if self._seal(m) != a["seal"] or m["to"] != a["to"]:
                raise NotDone("The message isn't exactly what you agreed to.")
            raw = self._letter(m, acc["address"])
        except (OSError, ValueError, AttributeError, TypeError):
            raise NotDone("I couldn't put the message together.") from None
        k = self.kinds[acc["kind"]]
        kind, data = ("message/rfc822", raw) if acc["kind"] == "google" else ("text/plain", base64.b64encode(raw))
        for again in (False, True):
            try:
                key = self._access(fresh=again)
            except (ValueError, KeyError, KeyStoreError) as e:
                raise NotDone(str(e)) from None
            try:
                with _open(urllib.request.Request(k["send"], data=data, headers={"Authorization": f"Bearer {key}", "Content-Type": kind, "User-Agent": "propelo-desktop"}), timeout=60) as r:
                    if acc["kind"] == "google" and not json.loads(r.read(200_000)).get("id"):
                        raise OSError("no id")
                    return {"by": k["name"]}
            except urllib.error.HTTPError as e:
                if e.code == 401 and not again:
                    continue                                   # an old key: it was turned away at the door
                if 400 <= e.code < 500:
                    raise NotDone(f"{k['name']} turned it down: {self._reason(e)}") from None
                raise
            except urllib.error.URLError as e:
                if isinstance(e.reason, (ConnectionRefusedError, socket.gaierror, ssl.SSLCertVerificationError)):
                    raise NotDone(f"I couldn't reach {k['name']}.") from None      # it never left
                raise
        raise NotDone("The sign-in wasn't accepted.")

    @staticmethod
    def _reason(e) -> str:
        try:
            why = json.loads(e.read(20_000)).get("error")
            return str(why.get("message") if isinstance(why, dict) else why)[:160].rstrip(".") + "."
        except (ValueError, AttributeError):
            return f"it gave no reason ({e.code})."

    def settle(self, mid: str, went: bool) -> None:
        """They looked in their Sent folder."""
        m = self._one(mid)
        if m["state"] != "unsure":
            raise ValueError("That is settled already.")
        if s := self.engine.taken("mail:" + mid):
            self.engine.settle(s["id"], Proof(went, "you"))
            self.engine.mark(s["task"], "done" if went else "failed")
        self._put({**m, "state": "sent", "say": "You said it went."} if went else {**m, "state": "draft", "say": "It didn't go. You can send it again."})

    def remove(self, mid: str) -> None:
        with self._lock:
            if self._one(mid)["state"] in ("sending", "unsure"):
                raise ValueError("First tell me whether it went.")
            self.store.put("mail:box", [m for m in self._box() if m["id"] != mid])

    def known(self, job: str) -> list[str]:
        """Addresses the employer wrote in the posting itself. None is ever guessed or looked up."""
        j = self.store.hunt_job(job) or {}
        text = " ".join(str(j.get(k) or "") for k in ("posting", "description", "about"))
        return list(dict.fromkeys(a.rstrip(".") for a in ADDRESS.findall(text) if not NOBODY.match(a)))[:5]

    def public(self) -> dict:
        jobs = {j["id"]: j for j in self.store.hunt_jobs()}
        rows = [{**m, "about": f"{jobs[m['job']]['title']} at {jobs[m['job']]['company']}" if m["job"] in jobs else "", "seal": self._seal(m) if m["state"] == "draft" else "", "why": self.why_not(m) if m["state"] == "draft" else "",
                 "known": self.known(m["job"]) if m["job"] and m["state"] == "draft" else [], "risk": (jobs.get(m["job"], {}).get("risk") or {}).get("level") == "high"} for m in self._box()]
        return {"account": self.account(), "waiting": self._door is not None, "told": self._told, "messages": rows, "resume": self._file() if self._resume() else "",
                "kinds": [{"id": k, "name": v["name"], "ready": bool(self._client(k)[0]), "mine": self.store.get(f"mail:client:{k}") or ""} for k, v in self.kinds.items()]}

    def delete_everything(self) -> None:
        self.disconnect()
        for k in self.kinds:
            self.keys.delete(f"mail-client-{k}")

    def api(self, method: str, path: str, body) -> dict | None:
        route = (method, path.removeprefix("/v1/mail"))
        b = body() if method != "GET" else {}
        if route == ("GET", ""):
            pass
        elif route == ("POST", "/connect"):
            self.connect(b.get("kind"))
        elif route == ("POST", "/cancel"):
            self.cancel()
        elif route == ("POST", "/disconnect"):
            return {**self.public(), "told": self.disconnect(), "account": None}
        elif route == ("PUT", "/client"):
            self.save_client(b.get("kind"), b.get("id"), b.get("secret"))
        elif route == ("POST", "/write"):
            return {"one": self.write(str(b.get("job") or ""), str(b.get("kind") or ""))["id"], **self.public()}
        elif route == ("PUT", "/message"):
            self.change(b)
        elif route == ("POST", "/send"):
            return self.send(str(b.get("id") or ""), str(b.get("seal") or ""))
        elif route == ("POST", "/settle"):
            self.settle(str(b.get("id") or ""), b.get("went") is True)
        elif route == ("POST", "/remove"):
            self.remove(str(b.get("id") or ""))
        else:
            return None
        return self.public()
