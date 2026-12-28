"""The local service the desktop shell talks to. 127.0.0.1 only, one token per launch, no browser access.

    python -m propelo.desktop --data-dir <folder>        (the token comes from PROPELO_DESKTOP_TOKEN)

On start it prints one line, `PROPELO_RUNTIME {"port": N, ...}`, so the shell knows where it is. It stops when the
shell asks it to, and also when the shell's end of its standard input closes, so it can never outlive the app.
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import queue
import re
import secrets
import sqlite3
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..llm import LLMError
from . import VERSION, hunt, net, providers
from . import keys as keystore
from .agent import Agent
from .apply import Apply
from .store import NewerData, Store
from .team import Team
from .account import KEY as ACCOUNT_KEY, SITE as ACCOUNT_SITE, Account
from .voice import MAX_SOUND, Voice

MAX_BODY = 2_000_000          # bytes in one request
MAX_FILE_BODY = 7_200_000     # a 5 MB resume, as text inside a request
MAX_DRAIN = 32_000_000         # how much of a refused request is read and thrown away before answering
MAX_HISTORY = 400_000         # characters of earlier messages sent with a new one
# The same policy as the shell's window (tauri.conf.json), so the tests see what a user's window would refuse.
DEV_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'"
RELEASES = "https://api.github.com/repos/VishStack01/Propelo/releases"
SYSTEM = ("You are Propelo, an AI assistant running in a desktop app on the user's computer. Today is {today}. "
          "In this version you can only chat: you cannot see the screen, open files, browse or take actions, so never say you did. "
          "Be direct and accurate, and say when you don't know. Answer in the language the person writes in.")
PROPELO = "propelo"
SIGN_IN = "Sign in to use Propelo's AI. It's in Settings, under Account."
SETTINGS = {"defaultProvider": "", "theme": "system", "wake": True, "talk": True, "notch": True, "monthlyTokenLimit": 0, "maxOutputTokens": 4096}


class Runtime:
    def __init__(self, store: Store, keys, token: str, ui_dir: str | None = None, the_hunt: hunt.Hunt | None = None, voice_dir: str | Path | None = None):
        self.store, self.keys, self.token, self.ui_dir, self.hunt = store, keys, token, ui_dir, the_hunt
        # Propelo's own AI comes with the account, and it is the only one a person can reach. The code for other providers
        # stays for the tests and for building, behind this switch. Nobody is shown it.
        self.own_keys = os.environ.get("PROPELO_OWN_KEYS") == "1"
        self.team = Team(store, the_hunt) if the_hunt else None
        self.apply = Apply(store, the_hunt) if the_hunt else None
        if the_hunt:
            self.team.applying = self.apply.public
        self.agent = Agent(store, self.apply.engine, the_hunt, self.team, self.apply, self.ai) if the_hunt else None
        self.voice = Voice(store, voice_dir, self.names) if voice_dir else None
        self.account = Account(store, keys, browser=lambda url: the_hunt.opener(url)) if the_hunt else None
        if the_hunt:
            self.apply.ai = self.ai
            self.apply.may_start = self.account.may_apply
            self.apply.on_sent = lambda: threading.Thread(target=self.account.refresh, daemon=True).start()
            if self.account._token():               # signed in: ask once at the start what is left
                self.apply.on_sent()
        # Development and tests only (--serve-ui): the pages this runtime may hand out, listed once at start.
        # A request picks one of these by name; no path is ever built from what a request says.
        self.ui_files: dict[str, tuple[bytes, str]] = {}
        if ui_dir:
            types = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                     ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".ico": "image/x-icon", ".json": "application/json"}
            for f in sorted(Path(ui_dir).iterdir()):
                if f.is_file() and f.suffix in types:
                    self.ui_files[f.name] = (f.read_bytes(), types[f.suffix])
        self.live: dict[str, dict] = {}       # message id -> {"cancel": Event, "resp": connection}
        self.lock = threading.Lock()
        self.turns: dict[str, threading.Lock] = {}   # conversation id -> one question and answer at a time
        self.server: ThreadingHTTPServer | None = None

    def now(self) -> list[dict]:
        """What is worth showing at the top of the screen, most pressing first: what waits for the person, what is being done,
        what came of it. Each names a job and a step, never an answer or anything private."""
        out = []

        def card(kind, key, bot, title, text="", **more):
            out.append({"kind": kind, "id": key, "bot": bot, "title": title, "text": text, **more})
        a = self.agent.public()
        plan = [p for p in a["plan"] if p["state"] != "out"] if a else []
        steps = [{"text": p["why"] or p["tool"], "state": p["state"]} for p in plan]
        if a and a["state"] in ("thinking", "doing"):
            step = next((p for p in plan if p["state"] == "now"), None) or next((p for p in plan if p["state"] == "todo"), None)
            card("busy", "ask:" + a["startedAt"], "guide", (step or {}).get("why") or "Thinking it through", a["goal"], word="Working" if step else "Thinking", steps=steps, done=sum(p["state"] == "done" for p in plan), total=len(plan), stop="ask", place={"view": "ask"})
        elif a and a["state"] in ("yes", "question"):
            card(a["state"], f"ask:{a['startedAt']}:{a['wants'].get('seal', '')}", "guide", a["wants"]["text"], f"From “{a['wants']['skill']}”, a skill you added" if a["wants"].get("skill") else a["goal"], steps=steps, seal=a["wants"].get("seal", ""), choices=a["wants"].get("choices") or [], place={"view": "ask"})
        elif a:
            card("news", f"ask:{a['startedAt']}:{a['state']}", "guide", {"done": "Done", "answered": "Here's what I found", "stopped": "Stopped"}.get(a["state"], "Not all of it worked"), (a["say"] or a["why"])[:600], goal=a["goal"], steps=steps, place={"view": "ask"})
        r = self.apply.public()
        if r:
            who, key, there = f"{r['title']} at {r['company']}", f"apply:{r['startedAt']}:", {"view": "apps", "app": r["id"]}
            need = {"asking": (f"{r['left']} question{'' if r['left'] == 1 else 's'} for you" if r["left"] else "Check your answers", "Answer" if r["left"] else "Check them"),
                    "yours": ("Yours to finish" if r["hold"] else "Shall I send it?", "Show me"), "stuck": ("I need a hand", "Have a look"), "unsure": ("Did it go through?", "Tell me")}.get(r["state"])
            if r["state"] in ("opening", "filling") or r.get("sending"):
                word = "Sending" if r.get("sending") else {"opening": "Reading", "filling": "Filling in"}[r["state"]]
                card("busy", key + "busy", "tailor", {"Reading": f"Reading {r['company']}'s form", "Filling in": f"Filling in {r['company']}'s form"}.get(word, f"Sending it to {r['company']}"), who, word=word, done=r["done"], total=r.get("total") or 0, stop="apply", place=there)
            elif need:
                card("needs", f"{key}{r['state']}:{r['state'] == 'yours' and not r['hold']}", "tailor", need[0], who, press=need[1], place=there)
            elif r["state"] == "sent":
                card("news", key + "sent", "tracker", f"{r['company']} has your application", f"Their page said: {r['say']}", place=there)
        h = self.hunt._run or {}
        if h.get("state") == "running":
            card("busy", "find:" + h.get("startedAt", ""), "scout", "Looking for jobs", h.get("text", ""), word="Looking", done=0, total=0, stop="hunt", place={"view": "jobs"})
        elif h.get("state") == "completed" and h.get("added"):
            card("news", "found:" + h.get("startedAt", ""), "scout", f"{h['added']} new job{'' if h['added'] == 1 else 's'} fit", h.get("text", ""), press="Go through them", place={"view": "jobs"})
        return sorted(out, key=lambda c: ("yes", "question", "needs", "busy", "news").index(c["kind"]))

    def hello(self, said: str = "") -> bool:
        """Is it time to say good morning? Once a day, after five. Three "not now" in a row and it rests for five days."""
        h, today = self.store.get("notch:hello") or {"day": "", "nahs": 0}, date.today()
        if said in ("seen", "nah"):
            self.store.put("notch:hello", {"day": today.isoformat(), "nahs": h["nahs"] + 1 if said == "nah" else 0})
            return False
        wait = 5 if h["nahs"] >= 3 else 1
        return bool(self.store.get("hunt:profile")) and time.localtime().tm_hour >= 5 and (not h["day"] or (today - date.fromisoformat(h["day"])).days >= wait)

    def names(self) -> list[str]:
        """Names likely to be said aloud: the person's own, and the employers on their list. They stay on this computer."""
        if not self.hunt:
            return []
        d = self.store.get("hunt:details") or {}
        jobs = [j for j in self.store.hunt_jobs() if j["stage"] not in ("skipped", "rejected")]
        return [x for x in dict.fromkeys([d.get("first_name", ""), d.get("last_name", ""), *(j["company"] for j in jobs[:300])]) if x]

    # ---- providers and settings
    def provider_ids(self) -> list[str]:
        return [p for p in providers.PROVIDERS if (p != PROPELO) == self.own_keys]

    def key_of(self, pid: str) -> str:
        return self.keys.get(ACCOUNT_KEY if pid == PROPELO else pid) or ""

    def ai(self) -> dict:
        """The AI that does the work, or a plain reason why there isn't one. Never another one instead."""
        if not self.own_keys:
            p = self.provider_public(PROPELO)
            if not p["ready"]:
                raise ValueError(SIGN_IN)
            return {"provider": PROPELO, "key": self.key_of(PROPELO), "base": p["baseUrl"], "model": providers.STEPS, "writing": providers.WRITING}
        pid = self.settings()["defaultProvider"]
        if pid not in providers.PROVIDERS:              # none marked: the only one that is set up is meant
            has = [p for p in self.provider_ids() if self.provider_public(p)["ready"]]
            pid = has[0] if len(has) == 1 else ""
        if not pid:
            raise ValueError("I need an AI provider to understand requests. Add one in Settings.")
        p = self.provider_public(pid)
        if not p["ready"]:
            raise ValueError(f"{p['name']} isn't set up yet. Finish it in Settings.")
        if providers.PROVIDERS[pid]["needsKey"] and not providers.safe_address(p["baseUrl"]):
            raise ValueError(f"The address for {p['name']} must start with https://. Change it in Settings.")
        limit, used = self.store.get("monthlyTokenLimit", 0), self.store.usage_this_month()
        if limit and used["inputTokens"] + used["outputTokens"] >= limit:
            raise ValueError(f"You've reached the monthly limit you set ({limit:,} tokens). Raise it in Settings to keep going.")
        return {"provider": pid, "key": self.keys.get(pid) if p["needsKey"] else "", "base": p["baseUrl"], "model": p["model"]}

    def provider_conf(self, pid: str) -> dict:
        c = self.store.get(f"provider:{pid}", {}) or {}
        return {"baseUrl": c.get("baseUrl") or providers.PROVIDERS[pid]["baseUrl"], "model": c.get("model") or providers.default_model(pid),
                "models": c.get("models") or [], "checkedAt": c.get("checkedAt") or ""}

    def provider_public(self, pid: str) -> dict:
        if pid == PROPELO:
            base, key = (self.account.site if getattr(self, "account", None) else ACCOUNT_SITE) + "/api/ai", self.key_of(PROPELO)
            return {"id": pid, "name": providers.PROVIDERS[pid]["name"], "needsKey": True, "local": False, "keyHelp": "", "keySaved": bool(key), "keyHint": "",
                    "ready": bool(key), "defaultBaseUrl": base, "baseUrl": base, "model": providers.STEPS, "models": [], "checkedAt": ""}
        p, c = providers.PROVIDERS[pid], self.provider_conf(pid)
        key = self.keys.get(pid) if p["needsKey"] else ""
        ready = bool(c["model"]) and (bool(key) if p["needsKey"] else bool(c["checkedAt"]))
        return {"id": pid, "name": p["name"], "needsKey": p["needsKey"], "local": p["local"], "keyHelp": p["keyHelp"], "keySaved": bool(key),
                "keyHint": keystore.hint(key), "ready": ready, "defaultBaseUrl": p["baseUrl"], **c}

    def settings(self) -> dict:
        s = {k: self.store.get(k, v) for k, v in SETTINGS.items()}
        ready = [p for p in self.provider_ids() if self.provider_public(p)["ready"]]
        if s["defaultProvider"] not in ready:
            s["defaultProvider"] = ready[0] if ready else ""
        if not self.own_keys:
            s["defaultProvider"] = PROPELO
        return {**s, "ownKeys": self.own_keys, "keysPersist": self.keys.persistent, "version": VERSION, "damagedCopy": self.store.damaged_copy}

    # ---- chat
    def history(self, conv: dict) -> list[dict]:
        out, size = [], 0
        for m in reversed(conv["messages"]):
            if m["role"] not in ("user", "assistant") or not m["content"].strip():
                continue
            size += len(m["content"])
            if size > MAX_HISTORY and out:
                break
            out.append({"role": m["role"], "content": m["content"]})
        out.reverse()
        while out and out[0]["role"] != "user":   # providers want the first turn to be the user's
            out.pop(0)
        merged: list[dict] = []
        for m in out:                              # two turns in a row from one side (a stopped reply) become one
            if merged and merged[-1]["role"] == m["role"]:
                merged[-1]["content"] += "\n\n" + m["content"]
            else:
                merged.append(dict(m))
        return merged

    def cancel_conversation(self, cid: str) -> None:
        with self.lock:
            mids = [m for m, v in self.live.items() if v.get("conversation") == cid]
        for m in mids:
            self.cancel(m)

    def cancel(self, mid: str) -> bool:
        with self.lock:
            live = self.live.get(mid)
        if not live:
            return False
        live["cancel"].set()
        resp = live.get("resp")
        try:   # stop the provider sending (and billing) more
            if resp is not None:
                resp.close()
        except Exception:  # noqa: BLE001
            pass
        return True


def _json(h: BaseHTTPRequestHandler, status: int, body) -> None:
    data = json.dumps(body).encode()
    h.finish_reading()   # an unread body would be taken for the next request on this connection
    h.send_response(status)
    h.send_header("Content-Type", "application/json")
    h.send_header("Content-Length", str(len(data)))
    h.send_header("Cache-Control", "no-store")
    if h.close_connection:
        h.send_header("Connection", "close")
    h.end_headers()
    h.wfile.write(data)


def make_handler(rt: Runtime):
    class Handler(BaseHTTPRequestHandler):
        server_version = "PropeloRuntime"
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        # -- gates
        def _allowed(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):      # a web page pointed at us through DNS tricks
                _json(self, 403, {"error": "forbidden"})
                return False
            auth = self.headers.get("Authorization") or ""
            if not hmac.compare_digest(auth.encode(), f"Bearer {rt.token}".encode()):
                _json(self, 401, {"error": "unauthorized"})
                return False
            return True

        def _body(self, most: int = MAX_BODY, what: str = "that message is too long") -> dict:
            n = self._unread
            if n > most:
                raise ValueError(what)
            raw, self._unread = (self.rfile.read(n) if n else b""), 0
            d = json.loads(raw or b"{}")
            if not isinstance(d, dict):
                raise ValueError("body must be an object")
            return d

        def begin_reading(self) -> None:
            try:
                self._unread = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._unread = -1
            if self._unread < 0 or self.headers.get("Transfer-Encoding"):
                self._unread, self.close_connection = 0, True

        def finish_reading(self) -> None:
            left, self._unread = getattr(self, "_unread", 0), 0
            if left > MAX_DRAIN:
                self.close_connection = True
                return
            while left > 0:
                got = self.rfile.read(min(left, 65536))
                if not got:
                    break
                left -= len(got)

        def do_OPTIONS(self):
            self.begin_reading()
            _json(self, 403, {"error": "forbidden"})

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def do_PUT(self):
            self._route("PUT")

        def do_PATCH(self):
            self._route("PATCH")

        def do_DELETE(self):
            self._route("DELETE")

        def _static(self, path: str) -> None:
            found = rt.ui_files.get(path.lstrip("/") or "index.html")
            if found is None:
                return _json(self, 404, {"error": "not found"})
            data, kind = found
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", DEV_CSP)
            self.end_headers()
            self.wfile.write(data)

        def _route(self, method: str) -> None:
            self.begin_reading()
            url = urllib.parse.urlsplit(self.path)
            path, q = url.path.rstrip("/") or "/", urllib.parse.parse_qs(url.query)
            if not path.startswith("/v1"):
                if rt.ui_dir and method == "GET":
                    return self._static(url.path)
                return _json(self, 404, {"error": "not found"})
            if not self._allowed():
                return
            try:
                self._api(method, path, q)
            except LLMError as e:
                _json(self, 502, {"error": str(e)})
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                _json(self, 400, {"error": f"bad request: {e}"})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:  # noqa: BLE001 - the window must always get an answer it can show
                _json(self, 500, {"error": f"Propelo couldn't do that: {e}"[:300]})

        # -- the API
        def _api(self, method: str, path: str, q: dict) -> None:
            s = rt.store
            if (method, path) == ("GET", "/v1/health"):
                return _json(self, 200, {"ok": True, "version": VERSION})
            if (method, path) == ("POST", "/v1/shutdown"):
                _json(self, 200, {"ok": True})
                threading.Thread(target=rt.server.shutdown, daemon=True).start()
                return
            if rt.hunt and re.match(r"/v1/(hunt|team|apply|agent|skills|account)(/|$)", path):
                try:   # a refusal here is written for the person, so it is shown as it is
                    done = rt.account.api(method, path, self._body) if path.startswith("/v1/account") else rt.team.api(method, path, self._body) if path.startswith("/v1/team") else rt.apply.api(method, path, self._body) if path.startswith("/v1/apply") else \
                        rt.agent.api(method, path, self._body) if path.startswith("/v1/agent") else \
                        rt.agent.skills.api(method, path, lambda: self._body(MAX_FILE_BODY, "That file is too large to be a skill.")) if path.startswith("/v1/skills") else \
                        rt.hunt.api(method, path, q, lambda: self._body(MAX_FILE_BODY, "That file is larger than 5 MB."))
                except ValueError as e:
                    return _json(self, 400, {"error": str(e)})
                return _json(self, 200, done) if done is not None else _json(self, 404, {"error": "not found"})
            if (method, path) == ("GET", "/v1/now"):
                return _json(self, 200, {"cards": rt.now() if rt.hunt else [], "hello": bool(rt.hunt) and rt.settings()["notch"] and rt.hello()})
            if (method, path) == ("POST", "/v1/now/hello"):
                rt.hello(str(self._body().get("said") or ""))
                return _json(self, 200, {"ok": True})
            if rt.voice and path.startswith("/v1/voice"):
                try:
                    if (method, path) == ("POST", "/v1/voice/hear"):       # sound, not JSON: it comes from the shell and is never written down
                        n = self._unread
                        if n > MAX_SOUND:
                            raise ValueError("That's longer than 5 minutes. Say it in parts.")
                        data, self._unread = self.rfile.read(n), 0
                        return _json(self, 200, rt.voice.hear(data))
                    done = rt.voice.api(method, path, self._body)
                except ValueError as e:
                    return _json(self, 400, {"error": str(e)})
                return _json(self, 200, done) if done is not None else _json(self, 404, {"error": "not found"})
            if (method, path) == ("GET", "/v1/providers"):
                return _json(self, 200, {"providers": [rt.provider_public(p) for p in rt.provider_ids()]})
            m = re.fullmatch(r"/v1/providers/([a-z]+)(/key|/check)?", path)
            if m and m.group(1) in rt.provider_ids() and m.group(1) != PROPELO:      # Propelo's AI has nothing to set up
                pid, sub = m.group(1), m.group(2)
                if method == "PUT" and not sub:
                    b, conf = self._body(), s.get(f"provider:{pid}", {}) or {}
                    if "baseUrl" in b:
                        base = str(b["baseUrl"] or "").strip().rstrip("/")
                        if base and not re.fullmatch(r"https?://[^\s/]+(/[^\s]*)?", base):
                            raise ValueError("the address must start with http:// or https://")
                        if base and providers.PROVIDERS[pid]["needsKey"] and not providers.safe_address(base):
                            raise ValueError("use an https:// address, so your key can't be read on the way")
                        conf["baseUrl"] = base
                        conf["checkedAt"], conf["models"] = "", []
                    if "apiKey" in b and providers.PROVIDERS[pid]["needsKey"]:
                        key = str(b["apiKey"]).strip()
                        if not key or len(key) > 500 or any(ch.isspace() for ch in key):
                            raise ValueError("that doesn't look like an API key")
                        rt.keys.set(pid, key)
                    if "model" in b:
                        conf["model"] = str(b["model"] or "").strip()[:200]
                    s.put(f"provider:{pid}", conf)
                    return _json(self, 200, rt.provider_public(pid))
                if method == "DELETE" and sub == "/key":
                    rt.keys.delete(pid)
                    return _json(self, 200, rt.provider_public(pid))
                if method == "POST" and sub == "/check":   # lists the models the key can use; spends no tokens
                    c = rt.provider_conf(pid)
                    if providers.PROVIDERS[pid]["needsKey"]:
                        if not rt.keys.get(pid):
                            raise LLMError("Paste your API key first.")
                        if not providers.safe_address(c["baseUrl"]):
                            raise LLMError("Use an https:// address, so your key can't be read on the way.")
                    models = providers.list_models(pid, rt.keys.get(pid), c["baseUrl"])
                    conf = s.get(f"provider:{pid}", {}) or {}
                    conf["models"], conf["checkedAt"] = models[:2000], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    if not rt.provider_conf(pid)["model"] and len(models) == 1:
                        conf["model"] = models[0]
                    s.put(f"provider:{pid}", conf)
                    return _json(self, 200, {**rt.provider_public(pid), "ok": True})
            if (method, path) == ("GET", "/v1/settings"):
                return _json(self, 200, rt.settings())
            if (method, path) == ("PUT", "/v1/settings"):
                b = self._body()
                if "defaultProvider" in b and b["defaultProvider"] in rt.provider_ids() and rt.own_keys:
                    s.put("defaultProvider", b["defaultProvider"])
                if b.get("theme") in ("system", "light", "dark"):
                    s.put("theme", b["theme"])
                for k in ("wake", "talk", "notch"):
                    if isinstance(b.get(k), bool):
                        s.put(k, b[k])
                for k, top in (("monthlyTokenLimit", 10_000_000_000), ("maxOutputTokens", 64_000)):
                    if k in b:
                        s.put(k, max(0, min(top, int(b[k] or 0))))
                return _json(self, 200, rt.settings())
            if (method, path) == ("GET", "/v1/usage"):
                return _json(self, 200, {**s.usage_this_month(), "monthlyTokenLimit": s.get("monthlyTokenLimit", 0)})
            if (method, path) == ("GET", "/v1/update"):
                return _json(self, 200, check_update())
            if (method, path) == ("GET", "/v1/export"):
                return _json(self, 200, s.export_all())
            if (method, path) == ("DELETE", "/v1/data"):
                for mid in list(rt.live):
                    rt.cancel(mid)
                for pid in providers.PROVIDERS:
                    rt.keys.delete(pid)
                if rt.hunt:
                    rt.agent.stop()
                    rt.apply.delete_everything()
                    rt.account.delete_everything()
                    rt.hunt.delete_everything()
                if rt.voice:
                    rt.voice.delete_everything()
                s.delete_everything()
                return _json(self, 200, {"ok": True})
            if (method, path) == ("GET", "/v1/conversations"):
                return _json(self, 200, {"conversations": s.conversations((q.get("q") or [""])[0])})
            if (method, path) == ("POST", "/v1/conversations"):
                return _json(self, 200, s.new_conversation())
            m = re.fullmatch(r"/v1/conversations/([0-9a-f]{32})(/messages)?", path)
            if m:
                cid, sub = m.group(1), m.group(2)
                conv = s.conversation(cid)
                if not conv:
                    return _json(self, 404, {"error": "That chat no longer exists."})
                if method == "GET" and not sub:
                    return _json(self, 200, conv)
                if method == "PATCH" and not sub:
                    s.rename(cid, str(self._body().get("title") or "").strip())
                    return _json(self, 200, s.conversation(cid))
                if method == "DELETE" and not sub:
                    rt.cancel_conversation(cid)   # the provider would otherwise keep writing, and charging
                    s.delete_conversation(cid)
                    return _json(self, 200, {"ok": True})
                if method == "POST" and sub:
                    with rt.lock:
                        turn = rt.turns.setdefault(cid, threading.Lock())
                    with turn:   # the main and the quick window can write to one chat; the second waits its turn
                        conv = s.conversation(cid)
                        return self._send(conv) if conv else _json(self, 404, {"error": "That chat no longer exists."})
            m = re.fullmatch(r"/v1/messages/([0-9a-f]{32})/cancel", path)
            if m and method == "POST":
                return _json(self, 200, {"ok": rt.cancel(m.group(1))})
            _json(self, 404, {"error": "not found"})

        def _event(self, name: str, data: dict) -> None:
            self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()

        def _send(self, conv: dict) -> None:
            s, b = rt.store, self._body()
            text = str(b.get("content") or "").strip()
            if not text:
                raise ValueError("write a message first")
            pid = (b.get("provider") or rt.settings()["defaultProvider"]) if rt.own_keys else PROPELO
            if pid not in dict.fromkeys(rt.provider_ids()):       # a dict, so something that isn't a name at all is a wrong type, as before
                return _json(self, 409, {"error": "Set up an AI provider in Settings first.", "code": "no_provider"})
            pub = rt.provider_public(pid)
            if pid == PROPELO and not pub["ready"]:
                return _json(self, 409, {"error": SIGN_IN, "code": "no_provider"})
            model = str(b.get("model") or pub["model"]).strip() if rt.own_keys else pub["model"]
            if not pub["ready"] and not (model and (pub["keySaved"] or not pub["needsKey"])):
                return _json(self, 409, {"error": f"{pub['name']} isn't set up yet. Add it in Settings.", "code": "no_provider"})
            if not model:
                return _json(self, 409, {"error": f"Choose a model for {pub['name']} in Settings.", "code": "no_model"})
            limit, used = s.get("monthlyTokenLimit", 0), s.usage_this_month()
            if limit and used["inputTokens"] + used["outputTokens"] >= limit:
                return _json(self, 402, {"error": f"You've reached the monthly limit you set ({limit:,} tokens). Raise it in Settings to keep going.", "code": "limit"})
            if providers.PROVIDERS[pid]["needsKey"] and not providers.safe_address(pub["baseUrl"]):
                return _json(self, 409, {"error": f"The address for {pub['name']} must start with https://. Change it in Settings.", "code": "no_provider"})
            ms = conv["messages"]   # "Try again" after a failed reply replaces that attempt instead of repeating the question
            if len(ms) >= 2 and ms[-1]["role"] == "assistant" and ms[-1]["status"] == "error" and ms[-2]["role"] == "user" and ms[-2]["content"] == text:
                s.delete_messages([ms[-1]["id"], ms[-2]["id"]])
            if not conv["messages"] and not conv["title"]:
                s.rename(conv["id"], re.sub(r"\s+", " ", text)[:60])
            s.add_message(conv["id"], "user", text)
            reply = s.add_message(conv["id"], "assistant", "", "streaming", pid, model)
            cancel, live = threading.Event(), {"conversation": conv["id"]}
            live["cancel"] = cancel
            with rt.lock:
                rt.live[reply["id"]] = live
            out: queue.Queue = queue.Queue()
            history = rt.history(s.conversation(conv["id"]))

            def work():
                for attempt in (1, 2):
                    got = False
                    try:
                        for kind, val in providers.stream_chat(pid, rt.key_of(pid), pub["baseUrl"], model, history,
                                                               SYSTEM.format(today=date.today().isoformat()), s.get("maxOutputTokens", 4096) or 4096,
                                                               on_open=lambda r: live.__setitem__("resp", r)):
                            if cancel.is_set():
                                return
                            got = got or kind == "delta"
                            out.put((kind, val))
                        out.put(("end", None))
                        return
                    except LLMError as e:
                        if cancel.is_set():
                            return
                        # One more try, same model, only when nothing has been shown yet and the failure looks passing.
                        if attempt == 1 and not got and getattr(e, "status", 0) in (0, 429, 500, 502, 503, 529):
                            out.put(("retry", None))
                            if cancel.wait(1.5):
                                return
                            continue
                        out.put(("error", str(e)))
                        return
                    except Exception as e:  # noqa: BLE001 - never leave the reply spinning
                        if cancel.is_set():
                            return
                        out.put(("error", f"Something went wrong while reading the reply: {e}"[:300]))
                        return

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            threading.Thread(target=work, daemon=True).start()
            text_out, usage, status, error, saved_at = "", {"input": 0, "output": 0}, "done", "", time.monotonic()
            try:
                self._event("start", {"messageId": reply["id"], "provider": pid, "model": model})
                while True:
                    if cancel.is_set():
                        status = "stopped"
                        break
                    try:
                        kind, val = out.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    if kind == "delta":
                        text_out += val
                        self._event("delta", {"text": val})
                        if time.monotonic() - saved_at > 1:   # a crash loses at most the last second
                            s.save_partial(reply["id"], text_out)
                            saved_at = time.monotonic()
                    elif kind == "usage":
                        usage = val
                    elif kind == "note":
                        error = val
                    elif kind == "retry":
                        self._event("retry", {})
                    elif kind == "error":
                        # Stop closes the provider's connection, which can surface here as a failure; it is still a stop.
                        status, error = ("stopped", "") if cancel.is_set() else ("error", val)
                        break
                    elif kind == "end":
                        break
            except (BrokenPipeError, ConnectionResetError):   # the window went away: stop the provider too
                status = "stopped"
                rt.cancel(reply["id"])
            finally:
                with rt.lock:
                    rt.live.pop(reply["id"], None)
                if status != "done" and text_out:   # the provider charges for a reply cut short but never says how much: estimate, about 4 characters a token
                    usage = {"input": usage["input"] or sum(len(m["content"]) for m in history) // 4 + 1, "output": max(usage["output"], len(text_out) // 4 + 1)}
                s.finish_message(reply["id"], text_out, status, error, usage["input"], usage["output"], pid, model)
            try:
                self._event("done", {"messageId": reply["id"], "status": status, "error": error,
                                     "inputTokens": usage["input"], "outputTokens": usage["output"]})
            except (BrokenPipeError, ConnectionResetError):
                pass

    return Handler


def _ver(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def check_update(fetch=None) -> dict:
    """Is there a newer desktop release on GitHub? Asked only when the user presses the button."""
    try:
        if fetch is None:
            req = urllib.request.Request(RELEASES + "?per_page=30", headers={"User-Agent": "propelo-desktop", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                rels = json.loads(r.read().decode())
        else:
            rels = fetch()
        tags = [(r["tag_name"], r.get("html_url", "")) for r in rels if str(r.get("tag_name", "")).startswith("desktop-v") and not r.get("draft") and not r.get("prerelease")]
        if not tags:
            return {"current": VERSION, "latest": "", "available": False, "url": "", "note": "No desktop release has been published yet."}
        tag, url = max(tags, key=lambda t: _ver(t[0]))
        return {"current": VERSION, "latest": tag.removeprefix("desktop-v"), "available": _ver(tag) > _ver(VERSION), "url": url, "note": ""}
    except Exception as e:  # noqa: BLE001 - offline is normal
        return {"current": VERSION, "latest": "", "available": False, "url": "", "note": f"Couldn't check for updates: {e}"[:200]}


def serve(data_dir: str, token: str, port: int = 0, ui_dir: str | None = None, keys=None, announce=True, watch_stdin=False,
          feed_base: str = hunt.FEED_BASE, opener=hunt.open_in_browser) -> tuple[ThreadingHTTPServer, Runtime]:
    store = Store(Path(data_dir) / "propelo-desktop.db")
    rt = Runtime(store, keys if keys is not None else keystore.default_keys(), token, ui_dir, hunt.Hunt(store, data_dir, feed_base, opener), Path(data_dir) / "voice")
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(rt))
    srv.daemon_threads = True
    rt.server = srv
    if announce:
        print("PROPELO_RUNTIME " + json.dumps({"port": srv.server_address[1], "version": VERSION, "keysPersist": rt.keys.persistent}), flush=True)
    if watch_stdin:
        def watch():   # the shell holds the other end; when it closes, the app is gone
            try:
                while sys.stdin.buffer.read(1024):
                    pass
            except Exception:  # noqa: BLE001
                pass
            os._exit(0)
        threading.Thread(target=watch, daemon=True).start()
    return srv, rt


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="propelo-runtime", description="Propelo Desktop's local runtime (started by the app).")
    ap.add_argument("--data-dir", default="")
    ap.add_argument("--check-network", action="store_true", help="the build check: report whether this program can make a secure connection, then stop")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--serve-ui", default=None, help="development only: also serve the app's pages from this folder")
    ap.add_argument("--ephemeral-keys", action="store_true", help="development only: keep API keys in memory, not the credential store")
    ap.add_argument("--no-stdin-watch", action="store_true", help="development only: keep running when standard input closes")
    a = ap.parse_args(argv)
    net.use_system_certificates()
    if a.check_network:
        found = net.check(hunt.FEED_BASE + "/summary.json")
        print(json.dumps(found), flush=True)
        return 0 if found["ok"] else 1
    if not a.data_dir:
        ap.error("--data-dir is required")
    token = os.environ.get("PROPELO_DESKTOP_TOKEN") or ""
    if len(token) < 24:
        if not a.serve_ui:
            print("PROPELO_DESKTOP_TOKEN is missing.", file=sys.stderr)
            return 2
        token = secrets.token_urlsafe(32)
        print("PROPELO_DEV_TOKEN " + token, flush=True)
    try:
        srv, rt = serve(a.data_dir, token, a.port, a.serve_ui, keystore.MemoryKeys() if a.ephemeral_keys else None, watch_stdin=not a.no_stdin_watch)
    except (NewerData, sqlite3.Error, OSError) as e:   # say why, so the window can
        why = f"{e} Install the latest Propelo Desktop to open them." if isinstance(e, NewerData) else f"Propelo couldn't open its data file: {e}."
        print("PROPELO_RUNTIME_ERROR " + json.dumps({"error": why}), flush=True)
        return 3
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        rt.agent.close()
        rt.apply.close()
        rt.store.close()
    return 0
