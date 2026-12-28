"""Signing in through the website, and the six free applications. The website here is a stand-in that answers like the
account service does (service/src): a code to confirm, one key for the computer, a count kept for the account."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from propelo.desktop.account import AWAY, CLOSED, FREE, Account
from propelo.desktop.keys import MemoryKeys
from propelo.desktop.store import Store

TOKEN = "a" * 64


class Site:
    """What the account service would answer. `confirmed` is the person pressing Connect in their browser."""

    def __init__(self):
        self.on, self.confirmed, self.used, self.plan, self.sale, self.calls, self.signed_out = True, False, set(), "free", False, [], False
        site = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _go(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                site.calls.append((self.command, self.path, body, self.headers.get("Authorization", "")))
                status, out = site.answer(self.command, self.path, body, self.headers.get("Authorization", ""))
                data = json.dumps(out).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            do_GET = do_POST = _go
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}"

    ai = None       # what the service says about Propelo's AI for this account, once a test sets it

    def allowance(self):
        return {"applications": {"free": 6, "used": len(self.used), "left": None if self.plan != "free" else max(0, 6 - len(self.used))}, **({"ai": self.ai} if self.ai else {})}

    def answer(self, method, path, body, auth):
        if path == "/api/config":
            return 200, {"signin": self.on}
        if path == "/api/link":
            return 200, {"code": "ABCD-EFGH", "secret": "s" * 64, "minutes": 10}
        if path == "/api/link/collect":
            if body.get("secret") != "s" * 64:
                return 404, {"error": "That code has expired."}
            return (200, {"token": TOKEN}) if self.confirmed else (200, {"waiting": True})
        if auth != "Bearer " + TOKEN or self.signed_out:
            return 401, {"error": "Sign in first."}
        if path == "/api/me":
            return 200, {"email": "maya@example.com", "plan": self.plan, "until": None, "onSale": {"pro": self.sale, "ultra": False}, "allowance": self.allowance(), "places": []}
        if path == "/api/use":
            if body["ref"] not in self.used and self.allowance()["applications"]["left"] == 0:
                return 402, {"error": "Your 6 free applications are used."}
            self.used.add(body["ref"])
            return 200, {"allowance": self.allowance()}
        if path == "/api/signout":
            self.signed_out = True
            return 200, {"ok": True}
        return 404, {}


@pytest.fixture()
def site():
    s = Site()
    yield s
    s.srv.shutdown()


@pytest.fixture()
def me(tmp_path, site):
    store, opened = Store(tmp_path / "p.db"), []
    a = Account(store, MemoryKeys(), site.url, browser=lambda url: opened.append(url) or True)
    a.pause, a.opened = .05, opened
    yield a
    a.cancel()
    store.close()


def sent(a, n):
    """n applications that Propelo filled in and that went, and one done by hand, which never counts."""
    jobs = [{"id": f"j{i}", "title": "Analyst", "company": f"Firm {i}", "url": f"https://example.com/{i}", "checks": [], "skills": []} for i in range(n + 1)]
    a.store.hunt_apply(jobs, set())
    for i, j in enumerate(jobs):
        a.store.hunt_save({**j, "apply": {"state": "sent", "how": "filled" if i < n else "hand"}}, "applied")


def until(what, seconds=5):
    end = time.monotonic() + seconds
    while not what():
        assert time.monotonic() < end
        time.sleep(.02)


def test_without_an_account_everything_works_and_six_are_counted(me):
    assert me.public() == {"email": "", "plan": "free", "until": None, "onSale": False, "applications": {"free": 6, "used": 0, "left": 6}, "ai": None, "linking": None, "trouble": "", "site": me.site}
    sent(me, 2)
    assert me.public()["applications"] == {"free": FREE, "used": 2, "left": 4}
    sent(me, 9)
    assert me.public()["applications"]["left"] == 0 and me.may_apply() == "", "nothing is on sale, so running out stops nobody"


def test_signing_in_happens_in_the_browser_and_the_app_gets_one_key(me, site):
    sent(me, 2)
    p = me.start()
    assert p["linking"] == {"code": "ABCD-EFGH", "url": site.url + "/link?code=ABCD-EFGH"} and me.opened == [site.url + "/link?code=ABCD-EFGH"]
    assert "secret" not in json.dumps(p) and me.keys.get("account") == ""
    time.sleep(.2)
    assert me.public()["email"] == "" and me.public()["linking"], "it waits for the person"
    site.confirmed = True
    until(lambda: me.public()["email"])
    p = me.public()
    assert (p["email"], p["linking"], p["trouble"]) == ("maya@example.com", None, "") and me.keys.get("account") == TOKEN
    assert TOKEN not in json.dumps(p) and TOKEN not in json.dumps(me.store.export_all()), "the key is in the keychain and nowhere else"
    # The two it had sent are told to the account, each as a number that says nothing about the job.
    assert p["applications"] == {"free": 6, "used": 2, "left": 4} and len(site.used) == 2
    told = [c[2]["ref"] for c in site.calls if c[1] == "/api/use"]
    assert all(len(r) == 64 and "j0" not in r and "Firm" not in r for r in told)
    assert any("Signed in as maya@example.com" in x["text"] for x in me.store.activity())
    with pytest.raises(ValueError, match="signed in already"):
        me.start()
    # Told again, nothing is counted twice.
    me.refresh()
    assert len([c for c in site.calls if c[1] == "/api/use"]) == 2


def test_the_accounts_count_is_the_one_that_matters(me, site):
    site.confirmed, site.used = True, {"x" * 64, "y" * 64, "z" * 64}          # three sent from another computer
    me.start()
    until(lambda: me.public()["email"])
    assert me.public()["applications"] == {"free": 6, "used": 3, "left": 3}
    sent(me, 3)
    assert me.refresh()["applications"] == {"free": 6, "used": 6, "left": 0}
    assert me.may_apply() == ""
    site.sale = True                                                             # once a pass can be bought, running out is said
    me.refresh()
    assert "6 free applications are used" in me.may_apply() and "yourself" in me.may_apply()
    site.plan = "pro"                                                            # and a pass lifts it
    assert me.refresh()["applications"]["left"] is None and me.may_apply() == ""


def test_when_accounts_are_not_open_or_the_website_is_away(me, site, tmp_path):
    site.on = False
    with pytest.raises(ValueError, match="aren't open yet"):
        me.start()
    assert CLOSED.endswith("nothing you do is lost.") and me.opened == [] and me.public()["linking"] is None
    away = Account(me.store, MemoryKeys(), "http://127.0.0.1:9", browser=lambda url: True)
    with pytest.raises(ValueError) as e:
        away.start()
    assert str(e.value) == AWAY


def test_a_code_nobody_confirmed_and_signing_out(me, site):
    me.start()
    me.linking["until"] = 0
    until(lambda: not me.public()["linking"])
    assert "ran out" in me.public()["trouble"] and me.keys.get("account") == ""
    site.confirmed = True
    me.start()
    until(lambda: me.public()["email"])
    assert me.signout()["email"] == "" and me.keys.get("account") == "" and site.signed_out
    # Signed out from the website: the app notices, drops its key and says so.
    me.keys.set("account", TOKEN)
    assert me.refresh()["email"] == "" and me.keys.get("account") == "" and "signed out" in me.public()["trouble"]


def test_deleting_everything_takes_the_key_too(me, site):
    site.confirmed = True
    me.start()
    until(lambda: me.public()["email"])
    me.delete_everything()
    assert me.keys.get("account") == "" and me.store.get("account:me") is None and me.store.get("account:seed") is None
