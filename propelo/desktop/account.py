"""Signing in, and what comes free.

Propelo works without an account: everything stays on this computer. An account is for what a computer can't keep by itself:
the six free applications that can't be reset by installing again, and later a pass.

Signing in never happens inside the app. The app shows a short code and opens the website; the person signs in there, in
their own browser, and checks that the codes match. The app never sees a password, an email code or a cookie. What it gets
back is one key for this computer, kept in the system's keychain and nowhere else.

Six applications sent through the app are free. They are counted here from the record of what was sent, so the count is right
without an account too. With an account it is the account's count that matters. While no pass is on sale, running out stops
nothing: saying "buy a pass" to someone who can't buy one would only be a dead end.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import threading
import time
import urllib.error
import urllib.request

from .hunt import open_in_browser
from .store import Store

SITE = "https://propelo.propelo.workers.dev"          # where the account service lives; PROPELO_ACCOUNT_SITE changes it
FREE = 6
KEY = "account"
CLOSED = "Accounts aren't open yet. Propelo works without one, and nothing you do is lost."
AWAY = "Propelo couldn't reach its website. Check your internet connection and try again."


class Account:
    def __init__(self, store: Store, keys, site: str | None = None, opener=None, browser=None):
        self.store, self.keys = store, keys
        self.site = (site or os.environ.get("PROPELO_ACCOUNT_SITE") or SITE).rstrip("/")
        self.open, self.browser = opener or urllib.request.urlopen, browser or open_in_browser
        self.linking: dict | None = None             # {"code", "url", "until"} while the person is confirming on the website
        self.trouble = ""
        self._stop, self._lock = threading.Event(), threading.Lock()
        self.pause = 2.0

    # ---- talking to the website
    def _call(self, method: str, path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
        """One request. The answer's status and what it said; 0 when the website couldn't be reached at all."""
        req = urllib.request.Request(self.site + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "Origin": self.site, "User-Agent": "Propelo Desktop",
                                              **({"Authorization": "Bearer " + token} if token else {})})
        try:
            with self.open(req, timeout=15) as r:
                return r.status, json.loads(r.read(200_000) or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read(20_000) or b"{}")
            except ValueError:
                return e.code, {}
        except (OSError, ValueError):
            return 0, {}

    def _token(self) -> str:
        try:
            return self.keys.get(KEY)
        except Exception:  # noqa: BLE001 - a keychain that can't be read is the same as no key
            return ""

    # ---- what was sent, counted from this computer's own record
    def sent(self) -> list[str]:
        """The jobs whose form Propelo filled in and that went. Doing one by hand isn't counted."""
        return [j["id"] for j in self.store.hunt_jobs("applied") if (j.get("apply") or {}).get("how") == "filled"]

    def _ref(self, jid: str) -> str:
        """What the website is told about an application: a number that says nothing about the job or the employer."""
        seed = self.store.get("account:seed")
        if not seed:
            seed = hashlib.sha256(os.urandom(32)).hexdigest()
            self.store.put("account:seed", seed)
        return hashlib.sha256(f"{seed}:{jid}".encode()).hexdigest()

    def public(self) -> dict:
        me = self.store.get("account:me") or {}
        used = max(len(self.sent()), int((me.get("applications") or {}).get("used", 0)))
        lifted = bool(me) and (me.get("applications") or {}).get("left", 0) is None
        return {"email": me.get("email", ""), "plan": me.get("plan", "free"), "until": me.get("until"), "onSale": bool(me.get("onSale")),
                "applications": {"free": FREE, "used": used, "left": None if lifted else max(0, FREE - used)},
                "ai": me.get("ai"),      # how much of Propelo's AI is used, as the website last said: {"on", "used" (of 100), "left", "renews"}
                "linking": {k: self.linking[k] for k in ("code", "url")} if self.linking else None, "trouble": self.trouble, "site": self.site}

    def may_apply(self) -> str:
        """Why another application can't be started through the app, in words for the person. Empty when it can."""
        p = self.public()
        if p["applications"]["left"] == 0 and p["onSale"]:
            return f"Your {FREE} free applications are used. A pass lifts the limit, and you can still fill in this one yourself."
        return ""

    # ---- signing in
    def start(self) -> dict:
        with self._lock:
            if self._token():
                raise ValueError("You're signed in already.")
            if self.linking:
                return self.public()
            status, conf = self._call("GET", "/api/config")
            if status == 0:
                raise ValueError(AWAY)
            if status != 200 or not conf.get("signin"):
                raise ValueError(CLOSED)
            status, got = self._call("POST", "/api/link", {"name": (platform.node() or "A computer").split(".")[0][:60]})
            if status != 200 or not got.get("secret"):
                raise ValueError(AWAY if status == 0 else got.get("error") or CLOSED)
            url = f"{self.site}/link?code={got['code']}"
            self.linking, self.trouble = {"code": got["code"], "url": url, "secret": got["secret"], "until": time.monotonic() + 60 * int(got.get("minutes") or 10)}, ""
            self._stop.clear()
            threading.Thread(target=self._collect, daemon=True).start()
        self.browser(url)
        return self.public()

    def _collect(self) -> None:
        """Ask until the person has confirmed on the website, or the code runs out. The key is given once."""
        mine = self.linking
        while mine and self.linking is mine and not self._stop.wait(self.pause):
            if time.monotonic() > mine["until"]:
                self.linking, self.trouble = None, "That code ran out before it was confirmed. Press Sign in to get a new one."
                return
            status, got = self._call("POST", "/api/link/collect", {"secret": mine["secret"]})
            if status == 200 and got.get("token"):
                try:
                    self.keys.set(KEY, got["token"])
                except Exception:  # noqa: BLE001
                    self.linking, self.trouble = None, "This computer wouldn't keep the sign-in. Nothing was saved."
                    return
                self.linking = None
                self.refresh()
                me = self.store.get("account:me") or {}
                self.store.log("account", "done", f"Signed in as {me.get('email') or 'your account'}. This computer holds one key for it, in the system keychain.")
                return
            if status == 404:
                self.linking, self.trouble = None, "That code ran out before it was confirmed. Press Sign in to get a new one."
                return

    def cancel(self) -> dict:
        self._stop.set()
        self.linking = None
        return self.public()

    def refresh(self) -> dict:
        """Ask the website who this is and what is left. Tells it about applications it hasn't counted yet."""
        t = self._token()
        if not t:
            self.store.put("account:me", None)
            return self.public()
        status, me = self._call("GET", "/api/me", token=t)
        if status == 401:                       # signed out from the website, or the key ran out
            self.keys.delete(KEY)
            self.store.put("account:me", None)
            self.trouble = "This computer was signed out. Sign in again when you want to."
            return self.public()
        if status != 200:
            return self.public()                 # away for now: what we knew last still stands
        told, allowance = set(self.store.get("account:told") or []), (me.get("allowance") or {}).get("applications") or {}
        for jid in self.sent():
            ref = self._ref(jid)
            if ref in told:
                continue
            status, got = self._call("POST", "/api/use", {"ref": ref}, t)
            if status == 200:
                told.add(ref)
                allowance = (got.get("allowance") or {}).get("applications") or allowance
            elif status == 402:                 # out, and this one was sent all the same: it stays counted here
                told.add(ref)
            else:
                break
        self.store.put("account:told", sorted(told))
        self.store.put("account:me", {"email": me.get("email", ""), "plan": me.get("plan", "free"), "until": me.get("until"), "onSale": any((me.get("onSale") or {}).values()),
                                      "applications": {"used": int(allowance.get("used", 0)), "left": allowance.get("left", 0)}, "ai": (me.get("allowance") or {}).get("ai")})
        self.trouble = ""
        return self.public()

    def signout(self) -> dict:
        t = self._token()
        if t:
            self._call("POST", "/api/signout", {}, t)
            self.keys.delete(KEY)
        self.store.put("account:me", None)
        self.cancel()
        self.trouble = ""
        return self.public()

    def delete_everything(self) -> None:
        """Delete everything on this computer: the key goes too. The account itself is deleted on the website."""
        self.signout()
        for k in ("account:told", "account:seed"):
            self.store.put(k, None)

    def api(self, method: str, path: str, body) -> dict | None:
        if (method, path) == ("GET", "/v1/account"):
            return self.public()
        if (method, path) == ("POST", "/v1/account/signin"):
            return self.start()
        if (method, path) == ("POST", "/v1/account/cancel"):
            return self.cancel()
        if (method, path) == ("POST", "/v1/account/refresh"):
            return self.refresh()
        if (method, path) == ("POST", "/v1/account/signout"):
            return self.signout()
        if (method, path) == ("POST", "/v1/account/open"):
            return {"ok": bool(self.browser(self.site + "/account"))}
        return None
