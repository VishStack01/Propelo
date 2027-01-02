"""The job hunt on this computer: what the person is looking for, the jobs found, and what they decided.

Finding jobs needs no AI, no key and no account. The app downloads the public job file Propelo's hourly scan
publishes (employers' own career pages) and checks each role here, with the same rules and quotes as the rest of
Propelo. What the person is looking for and their resume never leave the computer.

Three ideas follow freefall (github.com/walidboulanouar/freefall, MIT): it can always be stopped, everything it
does is written to a list the person can read, and it shows real work before asking for any permission or key.
No code was copied.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import io
import json
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from .. import countries, feed, followups, gates, keywords, tags
from ..scamcheck import check as scam_check
from .store import Store, now

FEED_BASE = "https://github.com/VishStack01/Propelo/releases/download/feed-latest"
FEED_FILE = "india.jsonl.gz"           # every country in one file, cut to 120,000 jobs: used when the scan has no file for each country
MAX_FEED = 200 * 1024 * 1024           # for one file
MAX_RESUME = 5_000_000                 # bytes
MAX_FOUND = 200                        # jobs waiting for a decision at one time
# Where each decision may lead. "applied" can only follow "approved": nobody applies to a job they never chose.
MOVES = {"found": {"approved", "skipped"}, "approved": {"applied", "skipped", "found"}, "skipped": {"found"},
         "applied": {"approved", "interview", "offer", "rejected"}, "interview": {"applied", "offer", "rejected"},
         "offer": {"interview", "rejected"}, "rejected": {"applied"}}
SAID = {"approved": "You approved {}", "skipped": "You skipped {}", "found": "You put {} back in the list", "applied": "You said you applied to {}",
        "interview": "You said you have an interview for {}", "offer": "You said you have an offer for {}", "rejected": "You said {} turned you down"}


class Stopped(Exception):
    pass


class FeedProblem(Exception):
    pass


def open_in_browser(url: str) -> bool:
    if sys.platform == "darwin":
        return subprocess.run(["open", url], check=False).returncode == 0
    return webbrowser.open(url)


def can_sponsor(doc: dict) -> bool:
    """There is a record that this employer can sponsor, or the posting says so."""
    v = doc.get("visa") or {}
    return bool(offers(doc) or (v.get("ukRegister") or {}).get("listed") or (v.get("nlRegister") or {}).get("listed") or v.get("usLca") or v.get("iePermits"))


def offers(doc: dict) -> bool:
    """This posting says it sponsors. A record of sponsoring others is something else, and E-Verify isn't sponsorship at all."""
    return (doc.get("visa") or {}).get("status") == "offers"


def sponsoring(doc: dict) -> dict:
    """What the posting says and what public records say, kept apart. A register says an employer may sponsor, never
    that it will for this job, so the window shows the two as different things."""
    v, out = doc.get("visa") or {}, []
    uk, nl = v.get("ukRegister"), v.get("nlRegister")
    if uk is not None:
        out.append("On the UK register of licensed sponsors" + (f", as {uk['name']}" if uk.get("listed") and uk.get("name") else "") if uk.get("listed") else "Not on the UK register of licensed sponsors")
    if nl is not None:
        out.append("A recognised sponsor in the Netherlands" if nl.get("listed") else "Not on the Dutch register of recognised sponsors")
    if v.get("usLca"):
        out.append(f"{v['usLca'].get('n', 0):,} certified H-1B applications in the latest US Department of Labor data")
    if v.get("iePermits"):
        out.append(f"{v['iePermits'].get('n', 0):,} Irish employment permits this year")
    says = {"offers": "Says it sponsors visas", "no": "Says it can't sponsor"}.get(v.get("status"), "")
    return {"says": says, "quote": v.get("quote", "") if says else "", "readOn": doc.get("readOn", "") if says else "", "records": out, "eVerify": bool(v.get("eVerify"))}


def read_resume(name: str, data: bytes) -> tuple[str, int]:
    """The text of a resume and how many pages it has."""
    kind, pages = Path(name).suffix.lower(), 1
    if kind in (".txt", ".md"):
        text = data.decode("utf-8", "replace")
    elif kind == ".pdf":
        from pypdf import PdfReader
        try:
            found = PdfReader(io.BytesIO(data)).pages
            text, pages = "\n".join(p.extract_text() or "" for p in found), len(found)
        except Exception as e:  # noqa: BLE001 - a damaged or locked file, whatever the library calls it
            raise ValueError("Propelo couldn't read that PDF. Save it again as a PDF, or use a text file.") from e
    else:
        raise ValueError("Choose a PDF or a text file.")
    text = re.sub(r"[ \t\x00]+", " ", text).strip()
    if len(text.split()) < 5:
        raise ValueError("There is no readable text in that file. If it is a scan, use the original document.")
    return text[:200_000], pages


class Hunt:
    def __init__(self, store: Store, data_dir: str | Path, feed_base: str = FEED_BASE, opener=open_in_browser):
        self.store, self.dir, self.feed_base, self.opener = store, Path(data_dir) / "jobs", feed_base.rstrip("/"), opener
        self.max_age = 6 * 3600.0      # the job files are tens of megabytes: use them again until they are this old
        self._stop, self._thread, self._lock = threading.Event(), None, threading.Lock()
        self._run: dict | None = None

    # ---- what the person is looking for
    def save_profile(self, p: dict) -> dict:
        roles = [re.sub(r"\s+", " ", str(r)).strip()[:80] for r in p.get("roles") or []]
        roles = list(dict.fromkeys(r for r in roles if r))[:10]
        if not roles:
            raise ValueError("Add at least one job title.")
        home, want = str(p.get("home") or "").upper(), [str(c).upper() for c in p.get("countries") or []]
        if home not in countries.NAMES:
            raise ValueError("Choose the country you live in.")
        if any(c not in countries.NAMES for c in want):
            raise ValueError("Propelo doesn't know one of those countries.")
        years = p.get("years")
        years = None if years in (None, "") else float(years)
        if years is not None and not 0 <= years <= 50:
            raise ValueError("Years of experience must be between 0 and 50.")
        remote = bool(p.get("remote"))
        if not want and not remote:
            raise ValueError("Choose at least one country, or turn on remote jobs.")
        prof = {"roles": roles, "years": years, "home": home, "countries": list(dict.fromkeys(want)), "remote": remote, "needsVisa": bool(p.get("needsVisa"))}
        if prof != self.store.get("hunt:profile"):
            self.store.put("hunt:profile", prof)
            self.store.put("hunt:recheck", True)      # jobs found for the old answers are judged again next time
        return prof

    def _settings(self, p: dict):
        doc = {"targetRoles": p["roles"], "yearsExperience": p["years"], "homeCountry": p["home"], "remoteOk": p["remote"], "needsSponsorship": p["needsVisa"],
               "places": [countries.name_of(c) for c in p["countries"]], "workAbroad": bool(p["countries"])}
        if not p["countries"]:
            doc["locations"] = ["Remote (worldwide)", "Remote (India)"]
        return feed.settings_from_dashboard(doc)

    # ---- resume: only its text is kept
    def save_resume(self, name: str, data_b64: str) -> dict:
        try:
            data = base64.b64decode(data_b64 or "", validate=True)
        except (binascii.Error, ValueError) as e:
            raise ValueError("That file didn't arrive whole. Try again.") from e
        if len(data) > MAX_RESUME:
            raise ValueError("That file is larger than 5 MB.")
        name = Path(str(name).replace("\\", "/")).name[:120]
        text, pages = read_resume(name, data)
        self._drop_file()
        folder = self.dir.parent / "resume"            # forms ask for the file itself, so it is kept too, readable by this account only
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        kept = folder / (re.sub(r"[^\w. ()-]+", "_", name).strip(" .") or "resume.pdf")
        kept.write_bytes(data)
        kept.chmod(0o600)
        self.store.put("hunt:resume", {"name": name, "text": text, "pages": pages, "file": str(kept), "at": now()})
        self.store.log("resume", "done", f"Read your resume, {name}. It stays on this computer until you apply with it.")
        return self._resume_public()

    def _drop_file(self) -> None:
        for f in (self.dir.parent / "resume").glob("*"):
            f.unlink(missing_ok=True)

    def delete_resume(self) -> None:
        self._drop_file()
        self.store.put("hunt:resume", None)
        self.store._wipe_log()

    def _resume_public(self) -> dict | None:
        r = self.store.get("hunt:resume")
        return {"name": r["name"], "at": r["at"], "words": len(r["text"].split()), "skills": tags.skills("", r["text"], limit=12)} if r else None

    def save_welcome(self, draft) -> dict:
        """The first run, half done: what was typed so far, so that closing the app loses nothing. Gone when it is finished."""
        if draft is not None and (not isinstance(draft, dict) or len(json.dumps(draft)) > 20_000):
            raise ValueError("That couldn't be saved.")
        self.store.put("hunt:welcome", draft)
        if draft is None:
            self.store._wipe_log()
        return {"ok": True}

    # ---- finding
    def state(self) -> dict:
        counts = {r["stage"]: r["n"] for r in self.store._q("SELECT stage, COUNT(*) n FROM hunt_jobs GROUP BY stage")}
        return {"profile": self.store.get("hunt:profile"), "welcome": self.store.get("hunt:welcome"), "resume": self._resume_public(), "run": self._run or self.store.get("hunt:run"), "counts": counts,
                "countries": sorted(({"code": c, "name": countries.name_of(c)} for c in countries.NAMES), key=lambda c: c["name"])}

    def find(self) -> dict:
        p = self.store.get("hunt:profile")
        if not p:
            raise ValueError("Tell Propelo which job title to look for first.")
        with self._lock:
            if self._run and self._run["state"] == "running":
                raise ValueError("Propelo is already looking.")
            self._stop.clear()
            self._run = {"state": "running", "text": "Starting…", "startedAt": now(), "read": 0, "added": 0, "removed": 0}
            self._thread = threading.Thread(target=self._work, args=(p,), daemon=True)
            self._thread.start()
        return dict(self._run)

    def stop(self) -> bool:
        running = bool(self._run and self._run["state"] == "running")
        self._stop.set()
        return running

    def wait(self, seconds: float) -> None:
        if self._thread:
            self._thread.join(seconds)

    def _check(self) -> None:
        if self._stop.is_set():
            raise Stopped

    def _say(self, text: str, **more) -> None:
        self._run = {**self._run, "text": text, **more}

    def _work(self, p: dict) -> None:
        try:
            state, text = "completed", self._find(p)
        except Stopped:
            state, text = "stopped", "You stopped the search. Nothing was changed."
        except FeedProblem as e:
            state, text = "failed", f"{e} Nothing was changed."
        except Exception as e:  # noqa: BLE001 - the person must always see how it ended
            state, text = "failed", f"The search failed: {str(e)[:200]}. Nothing was changed."
        try:
            self.store.log("find", state, text)
            self.store.put("hunt:run", {**self._run, "state": state, "text": text, "finishedAt": now()})
        except Exception:  # noqa: BLE001 - the app is closing
            pass
        self._run = {**self._run, "state": state, "text": text, "finishedAt": now()}

    def _get(self, name: str):
        req = urllib.request.Request(f"{self.feed_base}/{name}", headers={"User-Agent": "propelo-desktop"})
        try:
            return urllib.request.urlopen(req, timeout=30)
        except urllib.error.HTTPError as e:
            raise FeedProblem(f"The list of jobs isn't available right now (error {e.code}). Try again later.") from e
        except (urllib.error.URLError, OSError) as e:
            raise FeedProblem("Propelo couldn't reach the list of jobs. Check your internet connection.") from e

    @staticmethod
    def _wanted(p: dict, summary: dict) -> list[str]:
        """The job files for this person: one for each country they chose, and for remote jobs the "remote" file and their own
        country's. A scan without country files has one file with everything."""
        there = summary.get("files") or {}
        if not there:
            return [FEED_FILE]
        want = list(p["countries"]) + ([p["home"]] if p["remote"] else [])
        names = [n if (n := f"jobs-{c.lower()}.jsonl.gz") in there else "jobs-other.jsonl.gz" for c in want] + (["jobs-remote.jsonl.gz"] if p["remote"] else [])
        return [n for n in dict.fromkeys(names) if n in there]

    def _jobs_files(self, p: dict) -> tuple[list[Path], dict]:
        """The job files this person needs and what the scan says about them, downloaded only when there are newer ones."""
        about = self.dir / "about.json"
        try:
            old = json.loads(about.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = None
        if old and time.time() - old["checked"] < self.max_age:
            summary, checked = old["summary"], old["checked"]
        else:
            self._say("Checking for new jobs…")
            with self._get("summary.json") as r:
                try:
                    summary, checked = json.loads(r.read(20_000_000)), time.time()
                except ValueError as e:
                    raise FeedProblem("The list of jobs couldn't be read.") from e
        names = self._wanted(p, summary)
        same = old and old["summary"].get("generatedAt") == summary.get("generatedAt")
        need = [n for n in names if not (same and (self.dir / n).exists())]
        self.dir.mkdir(parents=True, exist_ok=True)
        size = {n: (summary.get("files") or {}).get(n, {}).get("bytes", 0) for n in need}
        done = 0
        for n in need:
            done += self._download(n, done, sum(size.values()))
        for f in self.dir.glob("*.jsonl.gz"):
            if f.name not in names:
                f.unlink(missing_ok=True)      # yesterday's, or a country they no longer want
        about.write_text(json.dumps({"checked": checked, "summary": summary}), encoding="utf-8")
        return [self.dir / n for n in names], summary

    def downloaded(self) -> list[Path]:
        return sorted(self.dir.glob("*.jsonl.gz"))

    def records(self, files: list[Path] | None = None):
        """Every job in the downloaded files, once each: a job in two countries is in two files."""
        once: set[str] = set()
        for path in files if files is not None else self.downloaded():
            try:
                with gzip.open(path, "rt", encoding="utf-8") as f:
                    for line in f:
                        r = json.loads(line)
                        if r["id"] not in once:
                            once.add(r["id"])
                            yield r
            except (OSError, EOFError, ValueError, KeyError) as e:   # never read a damaged file twice
                path.unlink(missing_ok=True)
                raise FeedProblem("The list of jobs couldn't be read, so Propelo will download it again next time.") from e

    def _download(self, name: str, before: int, whole: int) -> int:
        f = self.dir / name
        part = f.with_suffix(".part")
        with self._get(name) as r, part.open("wb") as out:
            total, size = int(r.headers.get("Content-Length") or 0), 0
            whole = whole or total
            try:
                while chunk := r.read1(256 * 1024):
                    self._check()
                    size += len(chunk)
                    if size > MAX_FEED:
                        raise FeedProblem("The list of jobs is larger than it should be, so it wasn't used.")
                    out.write(chunk)
                    at = min(before + size, whole)
                    self._say(f"Downloading today's jobs… {at // 1048576} of {whole // 1048576} MB" if whole > 1048576 else "Downloading today's jobs…")
            except OSError as e:
                raise FeedProblem("The download was cut off. Check your internet connection.") from e
        if total and size != total:
            raise FeedProblem("The download was cut off. Check your internet connection.")
        part.replace(f)
        return size

    def _find(self, p: dict) -> str:
        paths, summary = self._jobs_files(p)
        settings = self._settings(p)
        known = [(j["id"], {**j, "stage": "found" if j["stage"] == "found" else "approved"}) for j in self.jobs()]
        known_ids, about, read = {i for i, _ in known}, {}, 0

        def records():
            nonlocal read
            for r in self.records(paths):
                if read % 500 == 0:
                    self._check()
                    self._say(f"Checking jobs… {read:,} read", read=read)
                read += 1
                if r["id"] in known_ids or gates.title_fits(r["title"], settings):
                    about[r["id"]] = r.get("summary", "")
                    yield r
        undecided = {i for i, j in known if j["stage"] == "found"}
        res = feed.match(records(), settings, known, summary, max_kept=max(0, MAX_FOUND - len(undecided)), max_skips=0,
                         recheck=undecided if self.store.get("hunt:recheck") else None)
        self._check()
        added = []
        for did, doc in res["kept"]:
            if did in known_ids:
                continue
            doc = {**doc, "id": did, "description": about.get(did, ""), "readOn": summary.get("generatedAt", "")}
            doc["risk"] = scam_check(doc)
            added.append(doc)
        gone = (set(res["gone"]) | set(res["expired"]) | set(res["unfit"])) & undecided
        self.store.hunt_apply(added, gone)
        self.store.put("hunt:recheck", False)
        self._say("Done", read=read, added=len(added), removed=len(gone), jobsAt=summary.get("generatedAt", ""), more=bool(res["more"]))
        n = len(added)
        text = f"Checked {read:,} jobs. " + (f"{n} new {'one fits' if n == 1 else 'ones fit'} what you're looking for." if n else "No new ones fit what you're looking for.")
        if gone:
            text += f" {len(gone)} you hadn't decided on {'is' if len(gone) == 1 else 'are'} no longer listed or no longer {'fits' if len(gone) == 1 else 'fit'}, so Propelo removed {'it' if len(gone) == 1 else 'them'}."
        if res["more"]:
            text += " More are waiting: decide on some of these, then look again."
        return text

    # ---- jobs and decisions
    def jobs(self, stage: str | None = None) -> list[dict]:
        rows = self.store.hunt_jobs(stage)
        r, p = self.store.get("hunt:resume"), self.store.get("hunt:profile") or {}
        for j in rows:
            named = j.get("skills") or []
            hit = {s for s in named if r and re.search(keywords._rx(s), r["text"], re.I)}
            j["have"], j["lack"] = [s for s in named if s in hit], [s for s in named if s not in hit] if r else []
            if j["stage"] == "applied":
                j["followUps"] = followups.seed(j)
            j["sponsor"], j["offers"], j["visaSays"] = can_sponsor(j), offers(j), sponsoring(j)
        if stage == "found":   # likely scams last, then roles that may not take this person, then by sponsor and by fit
            rows.sort(key=lambda j: (j["risk"]["level"] == "high", j.get("region") == "remote-unclear", bool(p.get("needsVisa")) and (0 if j["offers"] else 1 if j["sponsor"] else 2), -len(j["have"])))
        return rows

    def _one(self, jid: str) -> dict:
        j = self.store.hunt_job(str(jid or ""))
        if not j:
            raise ValueError("That job is no longer in your list.")
        return j

    def move(self, jid: str, to: str) -> dict:
        j = self._one(jid)
        if to not in MOVES.get(j["stage"], ()):
            raise ValueError("That job can't be moved there.")
        stamp = {"approved": "approvedAt", "applied": "appliedAt"}.get(to)
        j["timeline"] = (j.get("timeline") or []) + [{"at": now(), "event": to}]
        if stamp and not (to == "approved" and j["stage"] == "applied"):
            j[stamp] = now()
        elif to == "approved":
            j.pop("appliedAt", None)                  # "I applied" was pressed by mistake
        self.store.hunt_save(j, to)
        self.store.log("decision", "done", SAID[to].format(f"{j['title']} at {j['company']}") + ".", j["id"])
        return j

    def open(self, jid: str) -> bool:
        """Show the job's own page in the person's browser. The address comes from the saved job, never from the window."""
        j = self._one(jid)
        if not re.match(r"https?://[^\s/]+", j.get("url") or ""):
            raise ValueError("This job has no web address Propelo can open.")
        if not self.opener(j["url"]):
            raise ValueError("Propelo couldn't open your browser.")
        j["openedAt"] = now()
        self.store.hunt_save(j, j["stage"])
        self.store.log("open", "done", f"Opened the page for {j['title']} at {j['company']} in your browser.", j["id"])
        return True

    def delete_everything(self) -> None:
        """The downloaded job file and any search in progress. The store empties its own tables."""
        self.stop()
        self.wait(10)
        self._run = None
        self.store.hunt_clear()
        if self.dir.is_dir():
            for f in self.dir.iterdir():
                f.unlink(missing_ok=True)

    # ---- the window's requests
    def api(self, method: str, path: str, q: dict, body) -> dict | None:
        """Answers a /v1/hunt request, or None when there is no such address. `body` reads the request when called."""
        route = (method, path)
        if route == ("GET", "/v1/hunt"):
            return self.state()
        if route == ("PUT", "/v1/hunt/profile"):
            return {"profile": self.save_profile(body())}
        if route == ("PUT", "/v1/hunt/resume"):
            b = body()
            return {"resume": self.save_resume(b.get("name") or "", b.get("data") or "")}
        if route == ("GET", "/v1/hunt/resume"):          # its words, for the window to read into the first run's pages
            return {"text": (self.store.get("hunt:resume") or {}).get("text", "")}
        if route == ("PUT", "/v1/hunt/welcome"):
            return self.save_welcome(body().get("draft"))
        if route == ("DELETE", "/v1/hunt/resume"):
            self.delete_resume()
            return {"ok": True}
        if route == ("POST", "/v1/hunt/find"):
            return {"run": self.find()}
        if route == ("POST", "/v1/hunt/stop"):
            return {"ok": self.stop()}
        if route == ("GET", "/v1/hunt/jobs"):
            return {"jobs": self.jobs((q.get("stage") or [None])[0])}
        if route == ("POST", "/v1/hunt/move"):
            b = body()
            return {"job": self.move(b.get("id"), b.get("to"))}
        if route == ("POST", "/v1/hunt/open"):
            return {"ok": self.open(body().get("id"))}
        return None

