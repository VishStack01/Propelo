"""The team: ten bots, one for each part of the job hunt, on one shared engine.

A bot is a name, a job description and a short list of tasks. All ten read the same profile, resume, visa dates and
jobs, write to the same activity list and obey the same rules, so nothing has to be told twice and one Stop is
enough. The work itself is Propelo's existing tested code; this file only gives each piece an owner and plain words.

FEATURES is the owner's full list of 56 features. Every one is here with an honest state:
  now    works in this version
  part   part of it works; the note says what is missing
  next   planned, with the step it belongs to (docs/desktop/job-hunt-plan.md)
  later  wanted, not scheduled
  change built differently from the request; the note says how and why
"""

from __future__ import annotations

import gzip
import json
import re
from collections import Counter
from datetime import UTC, date, datetime

from .. import ats, countries, drill, followups, gates, jd, keywords, matchscore, referrals, sponsorbrief, sponsors, visaclock
from .hunt import FEED_FILE, Hunt, can_sponsor
from .store import Store, now

BOTS = [   # id, name, colour, part of the hunt, what it does in one line
    ("gatekeeper", "Gatekeeper", "yellow", "Are you allowed to work there?", "Keeps track of your visa: what it lets you do and how long you have."),
    ("builder", "Brain builder", "pink", "Your resume and profile", "Reads your resume the way hiring software does and says what to fix."),
    ("scout", "Scout", "lav", "Finding jobs", "Reads employers' own career pages and keeps only the jobs that fit you."),
    ("researcher", "Researcher", "orange", "Other ways in", "Finds employers with a record of sponsoring people in your line of work."),
    ("tailor", "Tailor", "pink", "Applications", "Fills in the employer's form with your answers and asks about the rest. Sends it only after your yes."),
    ("networker", "Networker", "lav", "People and messages", "Finds who to ask at a company and drafts what to say. You send it."),
    ("tracker", "Tracker", "yellow", "Keeping track", "Knows where every application stands and when to follow up."),
    ("coach", "Coach", "orange", "Interviews", "Asks about the lines on your resume, the way an interviewer would."),
    ("analyst", "Analyst", "lav", "Offers and pay", "Checks an offer against the pay a work visa needs."),
    ("guide", "Guide", "yellow", "After the offer", "Keeps your visa dates and what each one asks of you."),
]
IDS = [b[0] for b in BOTS]
WHO = {"resume": "builder", "find": "scout", "decision": "tracker", "open": "tailor", "fill": "tailor", "confirmed": "tracker", "rights": "gatekeeper"}    # activity written by the engine itself

FEATURES = [
    (1, "Degree recognition check", "gatekeeper", "later", "Needs each country's official list, checked and dated."),
    (2, "Shortage occupation match", "gatekeeper", "later", "Needs each country's official list, checked and dated."),
    (3, "Visas that need no employer", "gatekeeper", "later", "A checklist from the official pages, not a verdict: that is legal advice."),
    (4, "English test waivers", "gatekeeper", "later", ""),
    (5, "Resume store and reader", "builder", "part", "One resume for now, kept on this computer and attached for you."),
    (6, "Resume layout for each country", "builder", "next", "Step 2"),
    (7, "Work permission line for your resume", "builder", "next", "Step 2"),
    (8, "Explain local results to foreign employers", "builder", "next", "Step 2, with your figures only"),
    (9, "LinkedIn and GitHub profile help", "builder", "later", "Drafts only. LinkedIn doesn't allow software to edit profiles."),
    (10, "One-page portfolio link", "builder", "later", ""),
    (11, "Jobs straight from career pages", "scout", "now", ""),
    (12, "Government sponsor records", "scout", "part", "UK, US, Ireland and Netherlands. Not the EU Blue Card."),
    (13, "Fine print that rules you out", "scout", "now", ""),
    (14, "Sponsor numbers and visa pay levels", "scout", "part", "US filing counts and UK, Irish and Dutch pay minimums. No approval rates."),
    (15, "Companies that just raised money", "scout", "later", ""),
    (16, "Match and missing skills", "scout", "now", "Shows the skills found and missing instead of a made-up percentage."),
    (17, "Filters for pay, remote and visa", "scout", "part", "Country, remote, visa and experience. A pay filter comes in step 2."),
    (18, "US employers outside the H-1B lottery", "researcher", "later", "Needs a checked list of exempt employers."),
    (19, "Company transfer routes", "researcher", "later", ""),
    (20, "Remote first, move later", "researcher", "later", ""),
    (21, "E-Verify check for STEM OPT", "researcher", "part", "When the posting says so. The official list comes later."),
    (22, "Resume for each job", "tailor", "part", "Puts your lines that answer the posting first and shows what is missing. It adds nothing you didn't say. One plain layout, and it needs Chrome or Edge to make the PDF."),
    (23, "Fill in application forms", "tailor", "part", "On a Mac, in a separate Chrome window. Sent once, after you say yes to that one. Not LinkedIn: it bans this and can close your account."),
    (24, "Answer the sponsorship question", "tailor", "now", "Always your own answer, asked country by country. It never guesses and never hides that you need a visa."),
    (25, "Cover letters and written answers", "tailor", "part", "Asks you and keeps your answers. Drafting them for you needs an AI key and comes next."),
    (26, "Find the hiring manager", "networker", "part", "Opens the right search for you to pick the person."),
    (27, "Work email addresses", "networker", "change", "Step 3. Only addresses published by the company. No guessing, no copying from LinkedIn."),
    (28, "People who made the same move", "networker", "part", "By shared school or employer. Never by nationality."),
    (29, "Personal cold emails", "networker", "part", "Written in Mail, sent from your own Gmail or Outlook when you press Send. Works once Propelo is registered with Google and Microsoft."),
    (30, "Answer worries about visas", "networker", "part", "In the cost sheet."),
    (31, "Sponsor cost sheet for employers", "networker", "now", ""),
    (32, "Referral requests", "networker", "now", "Drafts. You send them."),
    (33, "Recruiters who place people from abroad", "networker", "later", ""),
    (34, "Send in their morning", "networker", "next", "Step 3"),
    (35, "Follow-ups that stop on a reply", "networker", "next", "Step 4"),
    (36, "Board of applications", "tracker", "part", "Marks an application sent when the employer's page confirms it. Reading replies from your inbox is step 4."),
    (37, "Know when an email is opened", "tracker", "change", "Not hidden tracking: it breaks trust and many mail apps block it. Visits to your portfolio link could come later."),
    (38, "One inbox and reminders", "tracker", "part", "Follow-up reminders now; replies in step 4."),
    (39, "Company and interviewer brief", "coach", "next", "Step 5"),
    (40, "Practice interviews", "coach", "part", "Questions on your resume. Role practice comes in step 5."),
    (41, "Past interview questions", "coach", "later", "Only with a source for each question."),
    (42, "Thank-you notes", "coach", "next", "Step 5"),
    (43, "Compare the pay", "analyst", "part", "Against the posting and visa minimums. No market data yet."),
    (44, "Tax and cost of living", "analyst", "later", "Needs each country's official tax tables."),
    (45, "Visa time and moving costs", "analyst", "part", "The employer's costs and waiting times, in Networker's cost sheet."),
    (46, "Negotiation scripts", "analyst", "next", "Step 5"),
    (47, "Notice period plan", "analyst", "later", ""),
    (48, "Document checklist", "guide", "later", ""),
    (49, "Visa appointment slots", "guide", "change", "Reminders and the right page to open. The booking sites ban software that watches for slots."),
    (50, "Can my partner work?", "guide", "later", "From the official pages only."),
    (51, "Route to permanent residence", "guide", "later", "From the official pages only."),
    (52, "If you lose your job", "guide", "part", "The 60-day count for H-1B. Other visas later."),
    (53, "Visa questions", "guide", "change", "Answers that quote the official page, never a verdict on your case: that needs a licensed adviser."),
    (54, "Bank, tax number and credit", "guide", "later", ""),
    (55, "First place to live", "guide", "later", ""),
    (56, "Renewals and registration dates", "guide", "part", "Your visa dates now. Registration and tax dates later."),
]

STAGES_WITH_WORK = ("approved", "applied", "interview", "offer")
JOB = {"id": "job", "label": "Which job?", "type": "job"}


def _visa_fields() -> list[dict]:
    f = visaclock.RULES["fields"]
    kind = {"date": "date", "bool": "check", "number": "number"}
    return [{"id": "status", "label": "Your visa or status", "type": "select",
             "options": [{"value": s["id"], "label": (countries.name_of(s["country"]) + ": " if s["country"] else "") + s["label"], "shows": s["fields"]} for s in visaclock.RULES["statuses"]]}] + \
           [{"id": k, "label": v["label"], "type": kind[v["type"]], "hint": v.get("hint", ""), "when": "status"} for k, v in f.items()]


TASKS = {   # bot -> [(task, button, fields)]. A task named "go:..." opens a screen instead.
    "gatekeeper": [("visa", "Check my visa", _visa_fields())],
    "builder": [("resume", "Check my resume", [])],
    "scout": [("go:jobs", "Open Jobs", [])],
    "researcher": [("employers", "Find employers that sponsor", [])],
    "tailor": [("go:apps", "Open Applications", []), ("compare", "Compare my resume with a job", [JOB])],
    "networker": [("people", "Find who to ask", [JOB, {"id": "me", "label": "Your name", "type": "text"}, {"id": "school", "label": "Your university", "type": "text"}]),
                  ("cost", "Write the sponsor cost sheet", [JOB])],
    "tracker": [("due", "What needs a follow-up?", []), ("go:apps", "Open Applications", [])],
    "coach": [("drill", "Practise my resume", [])],
    "analyst": [("progress", "How is it going?", []), ("offer", "Check an offer", [{"id": "country", "label": "Where is the job?", "type": "select", "options": [
        {"value": "GB", "label": "United Kingdom, pounds a year"}, {"value": "IE", "label": "Ireland, euros a year"}, {"value": "NL", "label": "Netherlands, euros a month"}]},
        {"id": "pay", "label": "Pay before tax", "type": "number"}])],
    "guide": [("dates", "Show my dates", [])],
}
# Tasks reached from a result, not from a button on the bot's page.
INNER = {"coach": {"answer"}, "tracker": {"sent"}}


class Team:
    def __init__(self, store: Store, hunt: Hunt, read_posting=jd.fetch):
        self.store, self.hunt, self.read_posting = store, hunt, read_posting
        self.applying = lambda: None       # the application open in Chrome, if there is one
        self.links: list[str] = []         # addresses the last result offered; the window opens them by number only

    # ---- who is on the team
    def names(self) -> dict[str, str]:
        mine = self.store.get("team:names", {}) or {}
        return {b[0]: mine.get(b[0]) or b[1] for b in BOTS}

    def rename(self, bot: str, name: str) -> dict:
        if bot not in IDS:
            raise ValueError("There is no such bot.")
        name = re.sub(r"\s+", " ", str(name or "")).strip()[:24]
        mine = self.store.get("team:names", {}) or {}
        others = {n.casefold() for b, n in self.names().items() if b != bot}
        if name.casefold() in others:
            raise ValueError("Another bot already has that name.")
        self.store.put("team:names", {**mine, bot: name})      # an empty name puts the original back
        return self.team()

    def team(self) -> dict:
        names = self.names()
        last: dict[str, dict] = {}
        for a in self.store.activity():
            last.setdefault(WHO.get(a["kind"], a["kind"]), a)
        return {"bots": [{"id": i, "name": names[i], "original": n, "colour": c, "part": p, "does": d, "last": last.get(i),
                          "tasks": [{"id": t, "label": label, "fields": f} for t, label, f in TASKS[i]],
                          "features": [{"n": n2, "name": f, "state": s, "note": note} for n2, f, b, s, note in FEATURES if b == i]} for i, n, c, p, d in BOTS],
                "jobs": [{"id": j["id"], "label": f"{j['title']} at {j['company']}"} for j in self.hunt.jobs() if j["stage"] in STAGES_WITH_WORK],
                "visa": self.store.get("hunt:visa") or {}, "me": self.store.get("hunt:me") or {}}

    def today(self) -> dict:
        """What needs the person now, most urgent first: one line each, from the bot whose job it is. Nothing here is
        a nudge to be busy; when nothing is waiting, the list is empty and the window says so."""
        n, out, state = self.names(), [], self.hunt.state()
        if not state["profile"]:
            return {"items": [], "visa": None, "ready": False}
        jobs = self.hunt.jobs()

        def add(bot, key, title, text, *acts):
            out.append({"id": f"{bot}:{key}", "bot": bot, "name": n[bot], "title": title, "text": text, "acts": [dict(zip(("label", "do", "arg", "main"), a, strict=False)) for a in acts]})
        c = visaclock.clock(self.store.get("hunt:visa"))
        b = c and c["badge"]
        if b and b["tone"] in ("urgent", "over"):
            add("gatekeeper", "visa", f"{b['days']} {b['label']}", c["next"], ("See my dates", "task", {"bot": "guide", "task": "dates"}, True))
        run = self.applying() or {}
        run = {} if run.get("state") == "sent" else run
        if run:
            who, left, on = f"your application to {run['company']}", run["left"], {"id": run["id"]}
            title, text, press = {
                "asking": (f"{left} question{'' if left == 1 else 's'} about {who}" if left else f"Check {who}", "The form asks this and I don't know." if left else "Your answers are ready to type in.", "Answer" if left else "Check it"),
                "yours": (f"Finish {who}" if run["hold"] else f"Shall I send {who}?", run["hold"] or "It's filled in. Have a last look.", "Show it"),
                "unsure": (f"Did {who} go through?", "I didn't see a confirmation.", "Tell me"),
                "stuck": (f"I need a hand with {who}", run["say"], "Have a look"),
            }.get(run["state"], (f"I'm working on {who}", run["say"], "Watch"))
            add("tailor", "run:" + run["id"], title, text, (press, "app", on, True))
        for j in jobs:
            if j["id"] == run.get("id"):
                continue
            if (j.get("apply") or {}).get("state") == "unsure" and j["stage"] == "approved":
                add("tracker", "unsure:" + j["id"], f"Did your application to {j['company']} go through?", "I didn't see a confirmation. Look in your email too.", ("Tell me", "app", {"id": j["id"]}, True))
            elif j["stage"] == "approved" and j.get("openedAt") and not j.get("apply"):
                add("tailor", "sent:" + j["id"], f"Did you apply to {j['company']}?", f"You opened {j['title']}.", ("Yes, I applied", "move", {"id": j["id"], "to": "applied"}, True), ("Open it again", "open", {"id": j["id"]}, False))
        for r in self._due({})["rows"]:
            if r["act"]:
                add("tracker", "due:" + r["act"]["given"]["job"] + r["act"]["given"]["kind"], "Follow up: " + r["title"], r["text"], ("I sent it", "do", {"bot": "tracker", **{k: r["act"][k] for k in ("task", "given")}}, True))
        for j in jobs:
            if j["stage"] == "interview":
                add("coach", "practise:" + j["id"], f"Get ready for {j['company']}", f"You have an interview for {j['title']}.", ("Practise my resume", "task", {"bot": "coach", "task": "drill"}, True))
        found = sum(1 for j in jobs if j["stage"] == "found")
        if found:
            add("scout", "found", f"{found} job{'' if found == 1 else 's'} to decide on", "Approve the ones you want. Skip the rest.", ("Go through them", "view", "jobs", True))
        waiting = [j for j in jobs if j["stage"] == "approved" and not j.get("openedAt") and j["id"] != run.get("id") and (j.get("apply") or {}).get("state") != "unsure"]
        if waiting:
            one = len(waiting) == 1
            add("tailor", "apply", f"{len(waiting)} approved job{'' if one else 's'} to apply to", waiting[0]["title"] + " at " + waiting[0]["company"] + ("" if one else f" and {len(waiting) - 1} more"), ("Start", "app", {"id": waiting[0]["id"]}, True))
        last = (state["run"] or {}).get("finishedAt")
        if (state["run"] or {}).get("state") != "running" and (not last or (datetime.now(UTC) - datetime.fromisoformat(last)).total_seconds() > 12 * 3600):
            add("scout", "look", "Look for new jobs", "The last search was more than 12 hours ago." if last else "I haven't looked yet.", ("Find new jobs", "find", None, True))
        if state["profile"]["needsVisa"] and not c:
            add("gatekeeper", "tell", "Tell me about your visa", "I'll count the days and tell you what it lets you do.", ("Add my visa", "task", {"bot": "gatekeeper", "task": "visa"}, True))
        if not state["resume"]:
            add("builder", "resume", "Add your resume", "Then I can show which skills in a job you already have.", ("Add it", "edit", None, True))
        return {"items": out, "ready": True, "visa": {"days": b["days"], "label": b["label"], "tone": b["tone"], "total": b["total"]} if b else None}

    def activity(self) -> list[dict]:
        names = self.names()
        return [{**a, "who": names.get(WHO.get(a["kind"], a["kind"]), "")} for a in self.store.activity()]

    # ---- doing a task
    def do(self, bot: str, task: str, given: dict) -> dict:
        if bot not in IDS or task not in {t for t, _, _ in TASKS[bot]} | INNER.get(bot, set()) or task.startswith("go:"):
            raise ValueError("That bot can't do that.")
        got = getattr(self, "_" + task)(given if isinstance(given, dict) else {})
        links = got.pop("links", [])
        self.links = [u for _, u in links]
        got["links"] = [{"n": i, "label": t} for i, (t, _) in enumerate(links)]
        if log := got.pop("log", ""):
            self.store.log(bot, "done", log)
        return got

    def open_link(self, n) -> bool:
        if not isinstance(n, int) or not 0 <= n < len(self.links) or not re.match(r"https?://[^\s/]+", self.links[n]):
            raise ValueError("That link is no longer there. Ask the bot again.")
        if not self.hunt.opener(self.links[n]):
            raise ValueError("Propelo couldn't open your browser.")
        return True

    def _job(self, given: dict) -> dict:
        if not given.get("job"):
            raise ValueError("Approve a job first, then choose it here.")
        return self.hunt._one(given["job"])

    def _resume_text(self) -> dict:
        r = self.store.get("hunt:resume")
        if not r:
            raise ValueError("Add your resume first, in Jobs under Change search.")
        return r

    # Gatekeeper and Guide
    def _clock(self) -> dict:
        c = visaclock.clock(self.store.get("hunt:visa"))
        if not c:
            raise ValueError(f"Tell {self.names()['gatekeeper']} your visa first.")
        return c

    @staticmethod
    def _official(c: dict) -> list[tuple[str, str]]:
        return [(s["title"], s["url"]) for s in c["sources"]]

    def _checked(self) -> str:
        return f"Visa rules checked on the official pages on {visaclock.fmt(date.fromisoformat(visaclock.RULES['checked']))}. This is information, not legal advice."

    def _visa(self, given: dict) -> dict:
        st = visaclock.BY_ID.get(str(given.get("status") or ""))
        if not st:
            raise ValueError("Choose your visa or status.")
        v = {"status": st["id"], **{k: given[k] for k in st["fields"] if given.get(k) not in (None, "")}}
        for k, x in v.items():
            if k != "status" and visaclock.RULES["fields"][k]["type"] == "date" and not visaclock._date(x):
                raise ValueError(f"{visaclock.RULES['fields'][k]['label']} isn't a date Propelo can read.")
        if v.get("daysUsed") not in (None, ""):
            v["asOf"] = date.today().isoformat()       # counted on from today
        c = visaclock.clock(v)
        self.store.put("hunt:visa", v)
        b = c["badge"]
        rows = [{"title": "Can you work?", "text": c["work"]}] if c["work"] else []
        rows += [{"title": "Needs a date", "text": c["missingNote"]}] if c["missing"] else []
        rows += [{"title": "Next", "text": c["next"]}] if c["next"] else []
        head = f"{b['days']} {b['label']}" if b else c["label"]
        return {"headline": head, "note": b["note"] if b else "", "tone": b["tone"] if b else "", "rows": rows, "foot": self._checked(), "links": self._official(c),
                "log": f"Checked your visa: {head}."}

    def _dates(self, given: dict) -> dict:
        c = self._clock()
        rows = [{"title": d["text"], "text": d["label"] + (f", in {d['days']} days" if d["days"] > 1 else ", tomorrow" if d["days"] == 1 else ", today" if d["days"] == 0 else f", {-d['days']} days ago")}
                for d in sorted(c["dates"], key=lambda d: d["date"])]
        if c["badge"] and c["badge"]["note"]:
            rows.append({"title": f"{c['badge']['days']} {c['badge']['label']}", "text": c["badge"]["note"]})
        if c["next"]:
            rows.append({"title": "What to do next", "text": c["next"]})
        return {"headline": c["label"], "rows": rows or [{"title": "No dates yet", "text": f"Give {self.names()['gatekeeper']} your visa dates and they appear here."}],
                "foot": self._checked(), "links": self._official(c), "log": "Showed your visa dates."}

    # Brain builder
    def _resume(self, given: dict) -> dict:
        r, p = self._resume_text(), self.store.get("hunt:profile") or {}
        asked = Counter(s for j in self.hunt.jobs() for s in j.get("skills") or [])
        got = ats.check(r["text"], int(r.get("pages") or 1), r["name"], {"experienceYears": p.get("years") or 0}, [s for s, n in asked.most_common(12) if n > 1] or None)
        good, fix = [c for c in got["checks"] if c["ok"]], [c for c in got["checks"] if not c["ok"]]
        fix.sort(key=lambda c: -c["weight"])
        return {"headline": f"{len(fix)} thing{'' if len(fix) == 1 else 's'} to fix" if fix else "Nothing to fix",
                "rows": [{"title": c["title"], "text": c["fix"], "mark": "fix"} for c in fix] + [{"title": c["title"], "text": "", "mark": "ok"} for c in good],
                "foot": "These are the steps hiring software takes when it reads a resume. No employer's software was tested.", "log": f"Checked your resume: {len(fix)} to fix, {len(good)} fine."}

    # Researcher
    def _employers(self, given: dict) -> dict:
        p, f = self.store.get("hunt:profile"), self.hunt.dir / FEED_FILE
        if not p or not f.exists():
            raise ValueError(f"Ask {self.names()['scout']} to find jobs first. This uses the same list.")
        if not p["countries"]:
            raise ValueError("Choose at least one country in Jobs, under Change search.")
        s, want, by = self.hunt._settings(p), set(p["countries"]), {}
        with gzip.open(f, "rt", encoding="utf-8") as lines:
            for line in lines:
                r = json.loads(line)
                v = (r.get("facts") or {}).get("visa") or {}
                if v.get("status") == "no" or not want & set(r.get("countries") or []) or not gates.title_fits(r["title"], s) or not can_sponsor({"visa": v}):
                    continue
                e = by.setdefault(r["company"], {"n": 0, "why": sponsors.label(v), "ev": False, "titles": []})
                e["n"] += 1
                e["ev"] = e["ev"] or bool(v.get("eVerify"))
                e["titles"].append(r["title"])
        top = sorted(by.items(), key=lambda x: (-x[1]["n"], x[0].casefold()))[:40]
        rows = [{"title": f"{c}, {e['n']} open", "text": f"{e['why']}.{' The posting says it uses E-Verify.' if e['ev'] else ''} For example: {e['titles'][0]}."} for c, e in top]
        return {"headline": (f"{len(by):,} employers are hiring for this and have a record of sponsoring" if len(by) > 1 else "One employer is hiring for this and has a record of sponsoring") if by else "No employer found", "rows": rows,
                "note": "The biggest 40 are shown." if len(by) > 40 else "", "log": f"Found {len(by):,} employer{'' if len(by) == 1 else 's'} with a sponsoring record hiring for {', '.join(p['roles'])}.",
                "foot": "A record means the employer can sponsor or has before. It doesn't mean it will for every job. Some of these ask for more experience than you have."}

    # Tailor
    def _compare(self, given: dict) -> dict:
        j, r, p = self._job(given), self._resume_text(), self.store.get("hunt:profile") or {}
        text = j.get("posting") or ""
        if not text:
            try:
                text = self.read_posting(j["url"])["text"]
            except Exception:  # noqa: BLE001 - whatever the site did, the scan's own notes on the posting may still help
                text = ""
            if len(text.split()) >= 60:
                j["posting"] = text[:60_000]                    # kept: postings vanish between applying and the interview
                self.store.hunt_save(j, j["stage"])
        what = f"{j['title']} at {j['company']}"
        if len(text.split()) < 60:
            # Never judge from the opening lines: they describe the company, not the job.
            named = j.get("skills") or []
            if not named:
                raise ValueError("Propelo couldn't read that posting. Open the job's page instead.")
            have = [x for x in named if re.search(keywords._rx(x), r["text"], re.I)]
            lack = [x for x in named if x not in have]
            return {"headline": f"Your resume shows {len(have)} of the {len(named)} main skills in this job",
                    "rows": [{"title": "In your resume", "text": ", ".join(have) or "None of them.", "mark": "ok" if have else "gap"}] + ([{"title": "Not in your resume", "text": ", ".join(lack), "mark": "gap"}] if lack else []),
                    "note": "The job's page couldn't be read just now, so this uses the main skills noted when Propelo found it.", "foot": "Add a missing skill only if it is true.",
                    "log": f"Compared your resume with {what}: {len(have)} of {len(named)} main skills found."}
        m = matchscore.score(j["title"], text, r["text"], p.get("years"), p.get("roles"))
        have, need = m["skills"]["present"], m["skills"]["requiredMissing"]
        nice = [x for x in m["skills"]["missing"] if x not in need]
        rows = [{"title": "In your resume", "text": ", ".join(have) or "None of the skills it names.", "mark": "ok" if have else "gap"}]
        rows += [{"title": "Asked for, not in your resume", "text": ", ".join(need), "mark": "gap"}] if need else []
        rows += [{"title": "Nice to have, not in your resume", "text": ", ".join(nice)}] if nice else []
        rows.append({"title": "Experience", "text": m["experience"]["note"] + (f". “{m['experience']['quote']}”" if m["experience"]["quote"] else "")})
        n = len(have) + len(need) + len(nice)
        return {"headline": f"Your resume shows {len(have)} of the {n} skills this job names" if n else "This job names no skills to compare", "rows": rows,
                "foot": "Add a missing skill only if it is true. This compares words. It can't tell you whether you will be chosen.",
                "log": f"Compared your resume with {what}: {len(have)} of {n} skills found."}

    # Networker
    def _people(self, given: dict) -> dict:
        j, r = self._job(given), self.store.get("hunt:resume")
        me = {"name": str(given.get("me") or "").strip()[:80], "school": str(given.get("school") or "").strip()[:120]}
        self.store.put("hunt:me", me)
        who = {"fullName": me["name"], "college": me["school"]}
        links = [(x["label"], x["url"]) for x in referrals.bridge_links(j["company"], j["title"], j.get("location", ""), who, {})]
        skills = [s for s in j.get("skills") or [] if r and re.search(keywords._rx(s), r["text"], re.I)]
        d = referrals.drafts(j["company"], j["title"], who, None, j["url"], {}, skills)
        return {"headline": f"Who to ask at {j['company']}", "note": "Each link opens a search in your own browser. You choose the person and you send the message.", "links": links,
                "copy": [{"title": "To connect", "text": d["connectionNote"]}, {"title": "After they accept", "text": d["message"]}], "rows": [],
                "log": f"Drafted messages for {j['title']} at {j['company']}. Nothing was sent."}

    def _cost(self, given: dict) -> dict:
        j, v = self._job(given), self.store.get("hunt:visa")
        self._clock()
        b = sponsorbrief.brief(v, j.get("location", ""), j.get("visa"))
        if not b:
            raise ValueError("Propelo has no cost sheet for this job's country and your status.")
        return {"headline": b["headline"], "rows": [], "copy": [{"title": "Note for the employer", "text": sponsorbrief.note(b, me=(self.store.get("hunt:me") or {}).get("name", ""), stage=j["stage"])}],
                "links": [(s["title"], s["url"]) for s in b["sources"]], "foot": f"Every figure comes from the official pages listed, checked on {visaclock.fmt(date.fromisoformat(b['checked']))}. Fees change: open the pages before you send it.",
                "log": f"Wrote a sponsor cost sheet for {j['company']}. Nothing was sent."}

    # Tracker
    def _due(self, given: dict) -> dict:
        rows, today = [], now()[:10]
        for j in self.hunt.jobs():
            if j["stage"] not in ("applied", "interview"):
                continue
            for f in followups.seed(j):
                if not f["done"]:
                    late = f["due"][:10] <= today
                    rows.append({"title": f"{j['title']} at {j['company']}", "text": f"{f['label']} {'is due now' if late else 'on ' + visaclock.fmt(date.fromisoformat(f['due'][:10]))}. {f['note']}", "mark": "due" if late else "",
                                 "sort": f["due"], "act": {"task": "sent", "label": "I sent it", "given": {"job": j["id"], "kind": f["kind"]}} if late else None})
        rows.sort(key=lambda r: r.pop("sort"))
        n = sum(1 for r in rows if r["act"])
        return {"headline": f"{n} to follow up now" if n else "Nothing to follow up today", "rows": rows,
                "note": "" if rows else "Press I applied on a job and its follow-up dates appear here: after 7 days, once more 7 days later, then stop.", "log": f"Checked your follow-ups: {n} due."}

    def _sent(self, given: dict) -> dict:
        j = self._job(given)
        j["followUps"] = followups.seed(j)
        f = next((x for x in j["followUps"] if x["kind"] == given.get("kind") and not x["done"]), None)
        if not f:
            raise ValueError("That follow-up is already done.")
        f.update(done=True, doneAt=now())
        self.store.hunt_save(j, j["stage"])
        self.store.log("tracker", "done", f"You said you followed up on {j['title']} at {j['company']}.", j["id"])
        return {k: v for k, v in self._due({}).items() if k != "log"}

    # Coach
    def _claims(self) -> list[dict]:
        r = self._resume_text()
        lines = [re.sub(r"^[\s•●▪*·–-]+", "", x).strip() for x in r["text"].splitlines()]
        lines = [x for x in lines if len(x.split()) >= 5 and not re.search(r"@|https?://|linkedin\.com|\+\d", x)]
        return drill.claims({"experience": [{"bullets": lines}]}, [s for s in keywords.extract(r["text"], limit=25)])

    def _drill(self, given: dict) -> dict:
        got = self._claims()
        if not got:
            raise ValueError("Your resume has no line with a number or a named tool to ask about.")
        return {"headline": f"{len(got)} question{'' if len(got) == 1 else 's'} an interviewer could ask", "rows": [], "questions": [{"n": i, "text": drill.question(c)} for i, c in enumerate(got)],
                "note": "Answer the way you would say it aloud.", "foot": "Checked with plain rules on this computer: the number, how you know, and your own part.", "log": f"Asked you {len(got)} question{'' if len(got) == 1 else 's'} about your resume."}

    def _answer(self, given: dict) -> dict:
        got, n = self._claims(), given.get("n")
        if not isinstance(n, int) or not 0 <= n < len(got):
            raise ValueError("Your resume changed. Start the practice again.")
        answer = str(given.get("answer") or "").strip()[:8000]
        if not answer:
            raise ValueError("Write an answer first.")
        s = drill.score(got[n], answer)
        return {"headline": {"defended": "Strong answer", "partly": "Nearly there", "not": "An interviewer would push on this"}[s["verdict"]], "rows": [{"title": "", "text": t} for t in s["notes"]],
                "note": "They might ask next: " + drill.follow_up(got[n], answer)}

    # Analyst
    def _progress(self, given: dict) -> dict:
        """What happened to every application, with the ones Propelo filled in kept apart from the ones done by hand.
        Counts only: this few applications can't prove that one way works better."""
        jobs, rows = [j for j in self.hunt.jobs() if j["stage"] not in ("found", "skipped")], []

        def quick(j):
            start = datetime.fromisoformat(j["appliedAt"])
            return any(t["event"] == "interview" and (datetime.fromisoformat(t["at"]) - start).days <= 30 for t in j.get("timeline") or [])
        for title, mine in (("Filled in by Propelo", [j for j in jobs if (j.get("apply") or {}).get("how") == "filled"]), ("Done by hand", [j for j in jobs if j.get("appliedAt") and (j.get("apply") or {}).get("how") != "filled"])):
            if not mine:
                continue
            sent = [j for j in mine if j.get("appliedAt") and j["stage"] != "approved"]
            sure, open_, left = sum((j.get("apply") or {}).get("state") == "sent" for j in sent), sum((j.get("apply") or {}).get("state") == "unsure" for j in mine if j not in sent), sum((j.get("apply") or {}).get("state") == "notsent" for j in mine if j not in sent)
            words = [f"{len(sent)} sent", f"{sure} confirmed by the employer's page, {len(sent) - sure} on your word", f"{sum(map(quick, sent))} led to an interview within 30 days"]
            words += [f"{open_} not confirmed either way"] if open_ else []
            words += [f"{left} started and not sent"] if left else []
            rows.append({"title": title, "text": ". ".join(words) + "."})
        n = sum(1 for j in jobs if j.get("appliedAt") and j["stage"] != "approved")
        return {"headline": f"{n} application{'' if n == 1 else 's'} sent" if n else "Nothing sent yet", "rows": rows, "note": "" if rows else "Your numbers appear here after the first application.",
                "foot": "These are counts, not proof that one way works better. That takes many more applications." if rows else "", "log": f"Counted your applications: {n} sent."}

    def _offer(self, given: dict) -> dict:
        c = given.get("country")
        try:
            pay = round(float(given.get("pay") or 0))
        except (TypeError, ValueError):
            pay = 0
        if c not in ("GB", "IE", "NL") or not 100 <= pay <= 5_000_000:
            raise ValueError("Choose the country and type the pay as a number.")
        if c == "GB":
            s = sponsors.uk_salary_line(f"£{pay:,} a year")
            head = {"general": "This meets the general Skilled Worker salary", "new-entrant": "This meets only the new entrant rate", "below": "This is below the Skilled Worker salary floors"}[s["status"]]
            text = (f"The general minimum is £{sponsors.UK_GENERAL_FLOOR:,} a year. For new entrants, such as recent graduates, it is £{sponsors.UK_NEW_ENTRANT_FLOOR:,}. "
                    "Your job also has its own going rate, which Propelo doesn't check. The higher of the two counts.")
            link = ("GOV.UK: when you can be paid less", "https://www.gov.uk/skilled-worker-visa/when-you-can-be-paid-less")
            shown = f"£{pay:,} a year"
        else:
            shown = f"€{pay:,} a {'year' if c == 'IE' else 'month'}"
            s = (sponsors.ie_salary_line if c == "IE" else sponsors.nl_salary_line)(shown)
            place = "Irish employment permit" if c == "IE" else "Dutch highly skilled migrant"
            head = f"This is below the {place} minimums" if not s or s["status"] == "below" else f"This meets at least one {place} minimum"
            text = sponsors.label({("ieSalary" if c == "IE" else "nlSalary"): s}).removeprefix("Sponsorship not stated; ") if s else ""
            text = (text + ". " if text else "") + "The minimum depends on the permit, your age and your degree, so check the official page."
            link = ("Ireland: Critical Skills Employment Permit", "https://enterprise.gov.ie/en/what-we-do/workplace-and-skills/employment-permits/permit-types/critical-skills-employment-permit") if c == "IE" else ("IND: fees and required amounts for 2026", "https://ind.nl/en/news/fees-and-required-amounts-for-2026-known")
        return {"headline": head, "tone": "urgent" if s.get("status") == "below" or not s else "", "rows": [{"title": shown, "text": text}], "links": [link],
                "foot": "Minimums change, often in January and April. Check the official page before you decide. This is information, not legal advice.", "log": f"Checked an offer of {shown}: {head[0].lower() + head[1:]}."}

    # ---- the window's requests
    def api(self, method: str, path: str, body) -> dict | None:
        route = (method, path)
        if route == ("GET", "/v1/team"):
            return self.team()
        if route == ("PUT", "/v1/team/name"):
            b = body()
            return self.rename(b.get("bot"), b.get("name"))
        if route == ("POST", "/v1/team/do"):
            b = body()
            return self.do(b.get("bot"), b.get("task"), b.get("given") or {})
        if route == ("POST", "/v1/team/open"):
            return {"ok": self.open_link(body().get("n"))}
        if route == ("GET", "/v1/team/today"):
            return self.today()
        if route == ("GET", "/v1/team/activity"):
            return {"activity": self.activity()}
        return None
