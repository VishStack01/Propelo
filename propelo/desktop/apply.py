"""One application at a time, from "Fill it in" to the employer's own "thank you".

    opening   Chrome opens the employer's form and Propelo reads its questions. Nothing is typed yet.
    asking    What Propelo knows is listed with where it came from. What it doesn't know, it asks.
    filling   The person said go. Every answer is typed in and read back.
    yours     The person looks it over in Chrome and presses Submit. Propelo has no way to press it.
    sent      The employer's page said so. What was in the form a moment before is kept as the record.
    unsure    The form went away without a clear yes. Propelo asks, and never fills the same one in again by itself.
    stuck     No form, a sign-in page, a closed job, no Chrome. Says which, and what to do.

Answers are resolved by `propelo.apply.answers`, so the rules are the same as everywhere: work and visa questions only
from what the person checked for that country, consent never, private numbers never, a guess never.
"""

from __future__ import annotations

import re
import sys
import threading
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from .. import countries
from ..apply import answers as A
from ..apply.runner import CONFIRM, NEVER_SUBMIT
from ..textutil import norm
from .form import FILE, LOOK, MARK, READ, TYPE
from .store import Store, now

BY_HAND = (*NEVER_SUBMIT, "glassdoor.com", "ziprecruiter.com", "internshala.com", "foundit.in", "shine.com", "instahyre.com", "unstop.com")
CLOSED = re.compile(r"no longer (accepting|available|open|active)|position (has been|is) (filled|closed)|job (is|has been) (closed|filled|removed|expired)|"
                    r"(job|page|posting) (was )?not found|this job (posting )?(is|has) (expired|closed)", re.I)
ONCE = re.compile(r"\b(here|us|our|this (company|role|job|position|team)|previously|before|today|currently)\b", re.I)   # true for one employer, or for one day
PRIVATE = A._NEVER_AUTOFILL
DETAILS = {  # what the person can save, and where the answer rules look for it
    "first_name": "identity.first_name", "last_name": "identity.last_name", "email": "identity.email", "phone": "identity.phone", "city": "identity.city",
    "linkedin": "identity.linkedin", "github": "identity.github", "website": "identity.portfolio", "company": "work.current_company", "job_title": "work.current_title",
    "college": "education.college", "degree": "education.degree", "field": "education.branch", "graduation_year": "education.graduation_year"}
NEEDED = ("first_name", "last_name", "email", "phone")


def apply_url(url: str) -> str:
    """Where the form is, for the systems that keep it one step from the posting."""
    u = urlsplit(url)
    path = u.path.rstrip("/")
    if u.hostname in ("jobs.lever.co", "jobs.eu.lever.co") and re.fullmatch(r"/[^/]+/[0-9a-f-]{36}", path):
        return u._replace(path=path + "/apply").geturl()
    if u.hostname == "jobs.ashbyhq.com" and re.fullmatch(r"/[^/]+/[0-9a-f-]{36}", path):
        return u._replace(path=path + "/application").geturl()
    return url


def host_of(url: str) -> str:
    return (urlsplit(url or "").hostname or "").lower().removeprefix("www.")


class Apply:
    def __init__(self, store: Store, the_hunt, chrome=None):
        self.store, self.hunt, self._chrome = store, the_hunt, chrome
        self._lock, self._thread, self._stop = threading.Lock(), None, threading.Event()
        self.run: dict | None = None
        self.patience = 10.0         # seconds without a confirmation before asking
        for j in store.hunt_jobs("approved"):      # the app closed in the middle: Chrome closed with it
            if (a := j.get("apply") or {}).get("state") == "yours":
                j["apply"] = {**a, "state": "unsure", "say": "Propelo closed while this form was open."}
                store.hunt_save(j, "approved")

    # ---- what the person told us about themselves
    def details(self) -> dict:
        d = self.store.get("hunt:details") or {}
        return {"details": {k: d.get(k, "") for k in DETAILS}, "saved": bool(d), "rights": self.store.get("hunt:rights") or {},
                "answers": self.store.get("hunt:answers") or [], "eeo": self.store.get("hunt:eeo") or "", "hint": {} if d else self._from_resume(),
                "resume": self._resume_name(), "why": self.unavailable()}

    def _resume_name(self) -> str:
        r = self.store.get("hunt:resume") or {}
        return r.get("name", "") if r.get("file") and Path(r["file"]).is_file() else ""

    def _from_resume(self) -> dict:
        """Read off the top of the resume, for the person to correct. Never used until they save it."""
        t = (self.store.get("hunt:resume") or {}).get("text", "")
        out = {}
        for k, rx in (("email", r"[\w.+-]+@[\w-]+\.[\w.-]+\w"), ("phone", r"\+?\d[\d ()-]{8,16}\d"), ("linkedin", r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w%-]+"),
                      ("github", r"(?:https?://)?(?:www\.)?github\.com/[\w-]+")):
            if m := re.search(rx, t[:3000]):
                out[k] = ("https://" if k in ("linkedin", "github") and not m[0].startswith("http") else "") + m[0].strip()
        first = next((x.strip() for x in t.splitlines() if x.strip()), "")
        if re.fullmatch(r"[^\W\d_][\w.'-]*(?: [^\W\d_][\w.'-]*){1,3}", first) and "resume" not in first.lower():
            words = first.title().split() if first.isupper() else first.split()
            out["first_name"], out["last_name"] = " ".join(words[:-1]), words[-1]
        return out

    def save_details(self, b: dict) -> dict:
        d = {k: re.sub(r"\s+", " ", str(b.get(k) or "")).strip()[:200] for k in DETAILS}
        if missing := [k for k in NEEDED if not d[k]]:
            raise ValueError("Add your " + ", ".join(k.replace("_", " ") for k in missing) + ". Every application asks for them.")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", d["email"]):
            raise ValueError("That email address doesn't look right.")
        for k in ("linkedin", "github", "website"):
            if d[k] and not re.match(r"https?://", d[k]):
                d[k] = "https://" + d[k]
        self.store.put("hunt:details", d)
        if b.get("eeo") in ("decline", ""):
            self.store.put("hunt:eeo", b["eeo"])
        self._again()
        return self.details()

    def save_rights(self, b: dict) -> dict:
        """Two plain answers for one country, with the day they were given. Neither is ever filled in for them."""
        c = str(b.get("country") or "").upper()
        if c not in countries.NAMES:
            raise ValueError("Choose the country.")
        if not isinstance(b.get("authorized"), bool) or not isinstance(b.get("needs_sponsorship"), bool):
            raise ValueError("Answer both questions, yes or no.")
        mine = self.store.get("hunt:rights") or {}
        self.store.put("hunt:rights", {**mine, c: {"authorized": b["authorized"], "needs_sponsorship": b["needs_sponsorship"], "checked_on": date.today().isoformat()}})
        self.store.log("rights", "done", f"You checked your answers about work and visas for {countries.name_of(c)}.")
        self._again()
        return self.details()

    def forget(self, b: dict) -> dict:
        if c := b.get("country"):
            self.store.put("hunt:rights", {k: v for k, v in (self.store.get("hunt:rights") or {}).items() if k != c})
        if q := b.get("question"):
            self.store.put("hunt:answers", [a for a in self.store.get("hunt:answers") or [] if a["question"] != q])
        self._again()
        return self.details()

    def _context(self, job: dict) -> A.Context:
        d, prof = self.store.get("hunt:details") or {}, {}
        for k, where in DETAILS.items():
            if d.get(k):
                a, b = where.split(".")
                prof.setdefault(a, {})[b] = d[k]
        if d:
            prof["identity"]["full_name"] = f"{d['first_name']} {d['last_name']}"
            home = (self.store.get("hunt:profile") or {}).get("home")
            if d.get("city") and home:
                prof["identity"]["country"] = countries.name_of(home)
        prof["work_rights"] = self.store.get("hunt:rights") or {}
        if self.store.get("hunt:eeo") == "decline":
            prof["eeo"] = {k: "decline" for k in ("gender", "race", "veteran", "disability", "other")}
        r = self.store.get("hunt:resume") or {}
        checked = [{"question": a["label"], "answer": a["answer"], "checked_on": a["at"], "country": a.get("country", "")} for a in self.store.get("hunt:answers") or []]
        return A.Context(prof, {}, {"resume": r.get("file") if self._resume_name() else "", "checked": checked}, {"location": job.get("location", "")})

    # ---- the run
    def unavailable(self) -> str:
        if self._chrome:
            return ""
        if sys.platform == "win32":
            return "Filling in forms works on a Mac for now. On Windows, open the application and fill it in yourself."
        from .browser import find_chrome
        return "" if find_chrome() else "Propelo needs Google Chrome to fill in forms, and couldn't find it on this computer."

    def chrome(self):
        if not self._chrome:
            from .browser import Chrome
            self._chrome = Chrome(self.hunt.dir.parent / "chrome")
        return self._chrome

    def _say(self, state: str, say: str = "", **more) -> None:
        self.run = {**self.run, "state": state, "say": say, **more}
        j = self.store.hunt_job(self.run["id"])
        if j and state in ("yours", "unsure", "stuck", "asking"):
            j["apply"] = {"state": state, "say": say, "host": self.run["host"], "how": "filled", "at": now()}
            self.store.hunt_save(j, j["stage"])

    def _from(self, r: dict) -> str:
        """Where an answer came from, in words for the person."""
        s, day = r["source"], lambda t: date.fromisoformat(t[-10:]).strftime("%-d %B")
        if s == "you":
            return "You, just now"
        if s.startswith("what you checked for "):
            return f"Your answer for {countries.name_of(s[21:-14])}, {day(s)}"
        if s.startswith("you checked this on "):
            return f"Your answer from {day(s)}"
        return "Your resume" if "resume" in s else "You chose not to say" if "eeo" in s else "Your details"

    def public(self) -> dict | None:
        r = self.run
        return r and {k: v for k, v in r.items() if k not in ("place", "mine", "before")} | {
            "rows": [{k: v for k, v in x.items() if k not in ("k", "raw")} | {"id": x["k"], "from": self._from(x) if x.get("value") is not None else "", "once": x["type"] == "textarea" or bool(ONCE.search(x["raw"]))}
                     for x in r["rows"]], "left": sum(x["state"] in ("ask", "look") for x in r["rows"])}

    def busy(self) -> bool:
        return bool(self.run and self.run["state"] in ("opening", "asking", "filling", "yours"))

    def start(self, jid: str) -> dict:
        from .browser import BrowserGone
        j = self.hunt._one(jid)
        with self._lock:
            if self.busy() and self.run["id"] != jid:
                raise ValueError(f"Finish or stop your application to {self.run['company']} first. One at a time.")
            if self.busy():
                return self.public()
            if j["stage"] != "approved":
                raise ValueError("Approve this job first." if j["stage"] in ("found", "skipped") else "You've already applied to this one.")
            if (j.get("apply") or {}).get("state") == "unsure":
                raise ValueError("Say first whether your last try was sent, so the same application never goes twice.")
            if j["risk"]["level"] == "high":
                raise ValueError("This looks like a scam, so Propelo won't fill it in.")
            if not self.store.get("hunt:details"):
                raise ValueError("Add your details first.")
            url = apply_url(j.get("url") or "")
            host = host_of(url)
            if not re.match(r"https?://[^\s/]+", url):
                raise ValueError("This job has no web address Propelo can open.")
            if any(host == n or host.endswith("." + n) for n in BY_HAND):
                raise ValueError(f"{host} doesn't allow software to fill in applications. Open it and apply yourself.")
            if why := self.unavailable():
                raise ValueError(why)
            self._stop.clear()
            self.run = {"id": jid, "title": j["title"], "company": j["company"], "location": j.get("location", ""), "host": host, "url": url, "state": "opening", "say": "",
                        "rows": [], "done": 0, "place": None, "mine": [], "captcha": False, "startedAt": now()}

            def work():
                try:
                    self.chrome().go(url)
                    self._read(j)
                except BrowserGone as e:
                    self._say("stuck", str(e), why="chrome")
                except Exception as e:  # noqa: BLE001 - the person must always see how it ended
                    self._say("stuck", f"Propelo couldn't read that page: {str(e)[:160]}", why="chrome")
            self._go(work)
        self.store.log("fill", "done", f"Opened the application for {j['title']} at {j['company']} to read its questions. Nothing was typed.", jid)
        return self.public()

    def _go(self, work) -> None:
        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()

    def wait(self, seconds: float) -> None:
        if self._thread:
            self._thread.join(seconds)

    def _best(self) -> tuple | None:
        """The part of the page that holds the application: the one with the most questions."""
        c, best = self.chrome(), None
        for p in c.places():
            try:
                got = c.run(p, READ, seconds=60)
            except LookupError:
                continue
            if got and (best is None or len(got["fields"]) > len(best[1]["fields"])):
                best = (p, got)
        return best

    def _read(self, j: dict) -> None:
        best, last, end = None, -1, time.monotonic() + 15
        while time.monotonic() < end and not self._stop.is_set():      # forms arrive in pieces: wait until two looks agree
            time.sleep(.7)
            best = self._best() or best
            n = len(best[1]["fields"]) if best else 0
            if n >= 3 and n == last or best and best[1]["password"]:
                break
            last = n
        if self._stop.is_set():
            return
        place, got = best or (None, {"fields": [], "text": "", "captcha": False, "password": False, "url": ""})
        where = host_of(got["url"]) or self.run["host"]              # where the form really is, which the job's link doesn't always say
        if any(where == h or where.endswith("." + h) for h in BY_HAND):
            return self._say("stuck", f"This led to {where}, which doesn't allow software to fill in its forms. Apply there yourself.", why="refused")
        self.run = {**self.run, "host": where}
        signup = got["password"] and not any(f["type"] in ("file", "textarea") for f in got["fields"])      # name, email and password: an account, not an application
        if len(got["fields"]) < 3 or signup:
            if got["password"] or re.search(r"/(login|signin|sign-in|register)", got["url"], re.I):
                return self._say("stuck", f"{j['company']} wants an account before it shows the form. Sign in or make one yourself in the Chrome window. When you can see the form, press Look again.", why="account")
            if CLOSED.search(got["text"][:4000]):
                return self._say("stuck", "This job looks closed. The page says so.", why="closed")
            if got["captcha"]:
                return self._say("stuck", "The page wants to check that you're a person. Do that in the Chrome window, then press Look again.", why="check")
            return self._say("stuck", "I can't see a form on this page yet. Open it in the Chrome window, then press Look again.", why="noform")
        rows = [{"k": f["k"], "label": re.sub(r"\s*(\*|✱|\(required\))\s*$", "", f["label"], flags=re.I).strip(), "raw": f["label"], "type": f["type"], "required": f["required"],
                 "options": f["options"], "max": f.get("max") or 0, "hand": False} for f in got["fields"]]
        self.run = {**self.run, "place": place, "rows": rows, "captcha": got["captcha"], "before": got["text"]}
        self._resolve(j)
        n = len(rows)
        self._say("asking", f"I've read the form. {n} questions, and nothing is typed yet.")

    def _resolve(self, j: dict) -> None:
        ctx, rows, mine = self._context(j), [], {a["question"]: a["answer"] for a in self.run["mine"]}
        for r in self.run["rows"]:
            r = {**r, "value": None, "state": "blank", "source": "", "topic": "", "country": ""}
            kind = "select" if r["type"] == "combobox" and r["options"] else "radio" if r["type"] == "buttons" else r["type"]
            f = A.Field(r["k"], r["raw"], "text" if kind == "date" else kind, r["required"], r["options"])
            if r["type"] == "password" or PRIVATE.search(r["raw"]):      # first of all, whatever kind of box it is
                r["state"], r["topic"] = "hand", "private"
            elif r["hand"] or r["type"] in ("many", "checkbox") or kind == "combobox" or (r["type"] == "file" and not re.search(r"resume|\bcv\b|curriculum", r["raw"], re.I)):
                r["state"] = "hand" if r["required"] or r["hand"] else "blank"
                r["topic"] = "consent" if r["type"] == "checkbox" else ""
            elif A._SIGN.search(r["raw"]):
                r["state"], r["topic"] = "hand", "consent"
            elif norm(r["raw"]) in mine:              # said a moment ago, for this very form
                r["value"], r["state"], r["source"] = mine[norm(r["raw"])], "ok", "you"
            else:
                got = A.resolve(f, ctx)
                r["value"], r["source"] = got.value, got.source
                if got.confidence in (A.HIGH, A.MEDIUM):
                    r["state"] = "ok" if got.confidence == A.HIGH else "look"
                elif got.confidence == A.ESCALATE:
                    r["state"] = "ask"
                    if A._RIGHTS.search(r["raw"]):
                        r["topic"], r["country"] = "rights", A._country(r["raw"], ctx)
                        r["both"] = bool(r["country"]) and not (ctx.p("work_rights") or {}).get(r["country"])   # nothing checked for it yet
            if r["type"] == "date" and r["value"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r["value"])):
                r["value"], r["state"] = None, "ask" if r["required"] else "blank"
            if r["type"] == "file":
                r["file"] = Path(str(r["value"])).name if r["value"] else ""
                if r["state"] == "ask":
                    r["topic"] = "resume"
            rows.append(r)
        self.run = {**self.run, "rows": rows}

    def _again(self) -> None:
        if self.run and self.run["state"] == "asking" and (j := self.store.hunt_job(self.run["id"])):
            self._resolve(j)

    def _row(self, key: str) -> dict:
        r = next((x for x in (self.run or {}).get("rows", []) if x["k"] == key), None)
        if not r or self.run["state"] != "asking":
            raise ValueError("That question is no longer open.")
        return r

    def answer(self, b: dict) -> dict:
        r = self._row(str(b.get("key") or ""))
        if b.get("hand"):
            self.run["rows"] = [{**x, "hand": True} if x["k"] == r["k"] else x for x in self.run["rows"]]
        else:
            v = b.get("value")
            if isinstance(v, str):
                v = v.strip()
            if r["topic"] in ("private", "consent") or r["type"] in ("file", "many"):
                raise ValueError("That one is yours to do in the form.")
            if v in (None, ""):
                raise ValueError("Write or choose an answer first.")
            if r["options"] and v not in r["options"]:
                raise ValueError("Choose one of the form's own answers.")
            if r["max"] and len(str(v)) > r["max"]:
                raise ValueError(f"The form takes up to {r['max']} characters here. This is {len(str(v))}.")
            c = A._country(r["raw"], self._context(self.hunt._one(self.run["id"])))
            a = {"question": norm(r["raw"]), "label": r["raw"], "answer": v, "country": c if A._RIGHTS.search(r["raw"]) else "", "at": date.today().isoformat(), "for": self.run["company"]}
            self.run["mine"] = [x for x in self.run["mine"] if x["question"] != a["question"]] + [a]
            if b.get("keep") and not ONCE.search(r["raw"]):
                old = [x for x in self.store.get("hunt:answers") or [] if (x["question"], x.get("country", "")) != (a["question"], a["country"])]
                self.store.put("hunt:answers", (old + [a])[-300:])
        self._again()
        return self.public()

    def change(self, key: str) -> dict:
        """Open an answer again. What was there stays visible until a new one replaces it."""
        r = self._row(key)
        self.run["mine"] = [x for x in self.run["mine"] if x["question"] != norm(r["raw"])]
        self.run["rows"] = [{**x, "hand": False} if x["k"] == key else x for x in self.run["rows"]]
        self._again()
        self.run["rows"] = [{**x, "state": "ask"} if x["k"] == key and x["state"] in ("ok", "blank", "look") else x for x in self.run["rows"]]
        return self.public()

    # ---- typing it in
    def fill(self) -> dict:
        from .browser import BrowserGone
        with self._lock:
            if not self.run or self.run["state"] != "asking":
                raise ValueError("There is no form waiting to be filled in.")
            if left := [r["label"] for r in self.run["rows"] if r["state"] in ("ask", "look")]:
                raise ValueError(f"{len(left)} question{'' if len(left) == 1 else 's'} still {'needs' if len(left) == 1 else 'need'} you.")
            self._say("filling", "", done=0, total=sum(r["state"] == "ok" for r in self.run["rows"]))

            def work():
                try:
                    self._fill()
                except (BrowserGone, LookupError) as e:
                    self._say("stuck", (str(e) if isinstance(e, BrowserGone) else "The page changed while Propelo was typing.") + " Nothing was sent.", why="chrome")
                except Exception as e:  # noqa: BLE001
                    self._say("stuck", f"Filling it in failed: {str(e)[:160]}. Nothing was sent.", why="chrome")
            self._go(work)
        return self.public()

    def _fill(self) -> None:
        c, place, rows = self.chrome(), self.run["place"], []
        c.show()
        for r in self.run["rows"]:
            if self._stop.is_set():
                return
            if r["state"] == "ok":
                if host_of(c.run(place, "() => location.href")) != self.run["host"]:
                    return self._say("stuck", "The page moved to another address after I read it, so I stopped typing. Press Look again and check the answers once more.", why="moved")
                if r["type"] == "file":
                    c.attach_file(place, FILE, r["k"], str(r["value"]))
                    fine = True
                else:
                    v = r["options"].index(r["value"]) if r["type"] in ("radio", "buttons") else r["value"]
                    fine = c.run(place, TYPE, {"k": r["k"], "type": r["type"], "value": v})
                if not fine:           # typed, read back, and not the same: say so instead of hoping
                    r = {**r, "state": "hand", "topic": "refused"}
                self.run = {**self.run, "done": self.run["done"] + 1}
            rows.append(r)
        self.run = {**self.run, "rows": rows}
        look = c.run(place, LOOK, [{"k": r["k"], "type": r["type"]} for r in rows])
        # A form can clear a field after it was filled in. Look once more at every plain one.
        gone = {r["k"] for r in rows if r["state"] == "ok" and r["type"] in ("text", "email", "tel", "url", "number", "textarea", "date", "select") and not look["now"].get(r["k"])}
        rows = [{**r, "state": "hand", "topic": "refused"} if r["k"] in gone else r for r in rows]
        self.run = {**self.run, "rows": rows, "before": look["text"]}
        c.run(place, MARK, {"done": [r["k"] for r in rows if r["state"] == "ok"], "left": [r["k"] for r in rows if r["state"] == "hand"]})
        j = self.store.hunt_job(self.run["id"])
        left = sum(r["state"] == "hand" for r in rows)
        self.store.log("fill", "done", f"Filled in {self.run['done']} answers for {j['title']} at {j['company']}. {f'{left} left for you. ' if left else ''}It isn't sent.", j["id"])
        self._say("yours", "")
        self._watch()

    # ---- the person presses Submit; Propelo only looks
    def _watch(self) -> None:
        from .browser import BrowserGone
        c, place = self.chrome(), self.run["place"]
        rows = [{"k": r["k"], "type": "secret" if r["topic"] == "private" else r["type"]} for r in self.run["rows"]]      # what is in a private box is never even read
        known = {x.strip() for x in self.run["before"].splitlines()}
        kept, since = None, None
        while not self._stop.wait(.6):
            try:
                look = c.run(place, LOOK, rows)
            except LookupError:                     # the page, or the part of it with the form, was replaced
                look = {"here": 0, "text": "", "now": {}, "bad": []}
            except BrowserGone:
                return self._say("unsure", "The Chrome window was closed. Did you press Submit first?")
            if look["here"] >= max(1, len(rows) // 2):
                kept, since = look["now"], None
                bad = [r["label"] for r in self.run["rows"] if r["k"] in look["bad"]]
                if bad != self.run.get("bad", []):
                    self.run = {**self.run, "bad": bad}
                continue
            try:
                texts = [look["text"]] + [c.run(p, "() => document.body ? document.body.innerText.slice(0, 200000) : ''") or "" for p in c.places()]
            except LookupError:
                texts = [look["text"]]
            except BrowserGone:
                return self._say("unsure", "The Chrome window was closed. Did you press Submit first?")
            line = next((x.strip() for t in texts for x in t.splitlines() if CONFIRM.search(x) and x.strip() not in known), "")
            if line:
                return self._sent(line[:300], kept)
            since = since or time.monotonic()
            if time.monotonic() - since > self.patience:
                return self._say("unsure", "The form is gone, but the page didn't say your application arrived.", kept=self._record(kept))

    def _record(self, kept: dict | None) -> list[dict]:
        """What was in the form at the last look before it went. Private numbers are named, never written down."""
        out = []
        for r in self.run["rows"]:
            v = (kept or {}).get(r["k"])
            if r["type"] in ("radio", "many", "buttons"):
                v = ", ".join(r["options"][i] for i in v or [])
            elif r["type"] == "checkbox":
                v = "Ticked" if v else "Not ticked"
            if r["type"] == "file" and not v:
                v = r.get("file", "")
            private = r["topic"] == "private"
            out.append({"label": r["label"], "value": "Not kept" if private else str(v or "")[:4000], "by": "you" if r["state"] == "hand" or not r["value"] else r["source"]})
        return out

    def _sent(self, line: str, kept: dict | None) -> None:
        try:
            picture = self.chrome().picture()
        except Exception:  # noqa: BLE001 - the page's own words are the record; the picture is extra
            picture = b""
        self._keep("sent", line, self._record(kept), picture)

    def _keep(self, state: str, line: str, record: list[dict], picture: bytes = b"") -> None:
        j = self.store.hunt_job(self.run["id"])
        folder = self.hunt.dir.parent / "records"
        name = ""
        if picture:
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            name = re.sub(r"[^\w-]+", "-", j["id"])[:80] + ".jpg"
            (folder / name).write_bytes(picture)
            (folder / name).chmod(0o600)
        j["apply"] = {"state": state, "how": "filled", "at": now(), "host": self.run["host"], "line": line, "record": record, "picture": name}
        self.store.hunt_save(j, j["stage"])
        self.hunt.move(j["id"], "applied")
        if state == "sent":
            self.store.log("confirmed", "done", f"{j['company']}'s page said: \"{line}\"", j["id"])
        self.run = {**self.run, "state": state, "say": line}

    def said(self, jid: str, sent: bool) -> dict:
        """The person settles one that Propelo couldn't confirm."""
        j = self.hunt._one(jid)
        a = j.get("apply") or {}
        if a.get("state") != "unsure" or j["stage"] != "approved":
            raise ValueError("There is nothing to settle for this job.")
        mine = self.run and self.run["id"] == jid
        if sent:
            j["apply"] = {**a, "state": "told", "at": now(), "line": "", "record": (self.run or {}).get("kept") or [] if mine else []}
            self.store.hunt_save(j, "approved")
            self.hunt.move(jid, "applied")
        else:
            j["apply"] = {**a, "state": "notsent", "at": now()}
            self.store.hunt_save(j, "approved")
        if mine:
            self.run = None
        return {"ok": True}

    def show(self) -> dict:
        if not self.busy() and not (self.run and self.run["state"] == "stuck"):
            raise ValueError("There is no form open.")
        try:
            self.chrome().show()
        except Exception as e:  # noqa: BLE001
            raise ValueError("The Chrome window was closed.") from e
        return {"ok": True}

    def again(self) -> dict:
        """Look at the page as it is now, after the person signed in or opened the form."""
        from .browser import BrowserGone
        if not self.run or self.run["state"] != "stuck":
            raise ValueError("There is nothing to look at again.")
        j = self.hunt._one(self.run["id"])
        if not self.chrome().open:
            self.run = None
            return self.start(j["id"])
        self._stop.clear()
        self.run = {**self.run, "state": "opening", "say": ""}

        def work():
            try:
                self._read(j)
            except BrowserGone as e:
                self._say("stuck", str(e), why="chrome")
        self._go(work)
        return self.public()

    def stop(self) -> dict:
        """Give up on this one. If the form is still there, it wasn't sent. If it isn't, ask."""
        r = self.run
        if not r:
            return {"ok": True}
        self._stop.set()
        self.wait(8)
        if self.run and self.run["state"] in ("opening", "asking", "filling", "yours", "stuck"):
            was = self.run["state"]
            here = 1
            if was == "yours":
                try:
                    here = self.chrome().run(r["place"], LOOK, [{"k": x["k"], "type": x["type"]} for x in self.run["rows"]])["here"]
                except Exception:  # noqa: BLE001
                    here = 0
            if not here:
                self._say("unsure", "The form is gone. Did you press Submit first?")
                return {"ok": True}
            if self._chrome:
                self._chrome.close()
            j = self.store.hunt_job(r["id"])
            if j:
                j["apply"] = {"state": "notsent", "how": "filled", "host": r["host"], "at": now()}
                self.store.hunt_save(j, j["stage"])
                self.store.log("fill", "stopped", f"You stopped the application to {j['company']}. Nothing was sent.", j["id"])
        self.run = None
        return {"ok": True}

    def close(self) -> None:
        self._stop.set()
        if self._chrome:
            self._chrome.close()
        self.wait(5)

    def delete_everything(self) -> None:
        import shutil
        self.close()
        self.run = None
        for name in ("chrome", "records", "resume"):
            shutil.rmtree(self.hunt.dir.parent / name, ignore_errors=True)

    # ---- the window's requests
    def api(self, method: str, path: str, body) -> dict | None:
        route = (method, path.removeprefix("/v1/apply"))
        if route == ("GET", ""):
            return {"run": self.public(), "me": self.details()}
        if route == ("PUT", "/details"):
            return {"me": self.save_details(body())}
        if route == ("PUT", "/rights"):
            return {"me": self.save_rights(body()), "run": self.public()}
        if route == ("POST", "/forget"):
            return {"me": self.forget(body())}
        if route == ("POST", "/start"):
            return {"run": self.start(str(body().get("id") or ""))}
        if route == ("POST", "/answer"):
            return {"run": self.answer(body())}
        if route == ("POST", "/change"):
            return {"run": self.change(str(body().get("key") or ""))}
        if route == ("POST", "/fill"):
            return {"run": self.fill()}
        if route == ("POST", "/show"):
            return self.show()
        if route == ("POST", "/again"):
            return {"run": self.again()}
        if route == ("POST", "/stop"):
            return self.stop()
        if route == ("POST", "/said"):
            b = body()
            if not isinstance(b.get("sent"), bool):
                raise ValueError("Say yes or no.")
            return self.said(str(b.get("id") or ""), b["sent"])
        return None
