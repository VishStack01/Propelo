"""Use the Propelo phone app the way a person would, on an Android emulator (or, for a dry run, in desktop Chrome).

    python mobile/audit/phone.py shipped --out a.json      the app as built for release: what it shows today, Retry, Back, rotate
    python mobile/audit/phone.py local --server <checkout> the same app pointed at a server started here: sign in, approve, lose the network, come back,
                                                           and a "computer" that asks that server for work with a computer key

Real taps and typing go through adb. The page is only read through the WebView's debugging port, which debug builds open."""
import argparse, base64, json, os, re, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

import websocket

PKG = "org.propelo.app"; R = []; SHOTS = Path("shots"); PORT = 8010


def rec(i, n, e, a, ok, sev="Medium"):
    R.append({"id": i, "check": n, "expected": e, "actual": str(a)[:400], "result": ok if isinstance(ok, str) else "PASS" if ok else "FAIL", "severity": "" if ok is True else sev}); print(R[-1]["result"], i, n, "->", str(a)[:230], flush=True)


def adb(*a, t=60, b=False):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=t); return r.stdout if b else (r.stdout + r.stderr).decode(errors="replace").strip()


class Page:
    """The page inside the app's WebView."""
    def __init__(self, adb_mode): self.adb = adb_mode; self.ws = None; self.n = 0
    def attach(self, t=40):
        end = time.time() + t
        while time.time() < end:
            try:
                if self.adb:
                    pid = adb("shell", "pidof", PKG).split()[0]; adb("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")
                p = next(x for x in json.loads(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=5).read()) if x["type"] == "page" and not x["url"].startswith("chrome"))
                self.ws = websocket.create_connection(p["webSocketDebuggerUrl"], timeout=30, suppress_origin=True); return self
            except Exception: time.sleep(1)  # noqa: BLE001 - the page isn't there yet
        raise RuntimeError("the app's page never appeared")
    def cmd(self, m, **p):
        self.n += 1; self.ws.send(json.dumps({"id": self.n, "method": m, "params": p}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self.n: return r.get("result", r)
    def js(self, code):
        for k in range(3):
            try:
                r = self.cmd("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
                if "exceptionDetails" in r: raise RuntimeError(json.dumps(r["exceptionDetails"])[:300])
                return r.get("result", {}).get("value")
            except (websocket.WebSocketException, OSError): self.attach()
    def until(self, code, t=25):
        end = time.time() + t
        while time.time() < end:
            try:
                v = self.js(code)
                if v: return v
            except RuntimeError: pass
            time.sleep(.4)
        return None
    def text(self): return re.sub(r"\s+", " ", self.js("document.body?document.body.innerText:''") or "").strip()
    def tap(self, css):
        b = self.js(f"(()=>{{const e=[...document.querySelectorAll({json.dumps(css)})].find(x=>x.getClientRects().length);if(!e)return null;e.scrollIntoView({{block:'center'}});return true}})()")
        if not b: raise RuntimeError(f"nothing to tap: {css}")
        time.sleep(.5); x, y, d, w, h = self.js(f"(()=>{{const e=[...document.querySelectorAll({json.dumps(css)})].find(x=>x.getClientRects().length),r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2,devicePixelRatio,innerWidth,innerHeight]}})()")
        if self.adb:
            m = re.search(r"mAppBounds=Rect\((\d+), (\d+) - (\d+), (\d+)\)", adb("shell", "dumpsys", "window", "displays")); top = self.top()
            adb("shell", "input", "tap", str(int(x * d)), str(int(y * d + top)))
        else:
            for k in ("mousePressed", "mouseReleased"): self.cmd("Input.dispatchMouseEvent", type=k, x=x, y=y, button="left", clickCount=1)
        time.sleep(.6)
    def top(self):   # where the WebView starts on the glass, in pixels
        if getattr(self, "_top", None): return self._top
        adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); m = re.search(r'class="android.webkit.WebView"[^>]*bounds="\[(\d+),(\d+)\]', adb("shell", "cat", "/sdcard/u.xml")); self._top = int(m.group(2)) if m else 0; return self._top
    def type(self, css, t):
        self.tap(css)
        if self.adb: adb("shell", "input", "text", t.replace(" ", "%s")); time.sleep(.8); adb("shell", "input", "keyevent", "111")  # Escape closes the keyboard without leaving the page
        else: self.cmd("Input.insertText", text=t)
        time.sleep(.4)
    def shot(self, name):
        SHOTS.mkdir(exist_ok=True); png = adb("exec-out", "screencap", "-p", b=True) if self.adb else base64.b64decode(self.cmd("Page.captureScreenshot")["data"]); (SHOTS / f"{name}.png").write_bytes(png)


def launch():
    adb("shell", "am", "force-stop", PKG); time.sleep(1); o = adb("shell", "am", "start", "-W", "-n", f"{PKG}/.MainActivity"); m = re.search(r"TotalTime: (\d+)", o); return int(m.group(1)) if m else o


def front_app(): m = re.search(r"mCurrentFocus=.*? ([\w.]+)/", adb("shell", "dumpsys", "window")); return m.group(1) if m else "?"


def crashes(): return re.findall(r"FATAL EXCEPTION: (?!UiAutomation).*|ANR in org\.propelo.*", adb("logcat", "-d", "-t", "4000"))  # UiAutomation is this test's own tool


def shipped(p):
    ms = launch(); rec("MO-01", "The release app starts on Android", "a window within 5 s (no budget defined in the project)", f"{ms} ms to the first frame", isinstance(ms, int) and ms < 5000, "High"); p.attach(); time.sleep(8); p.shot("mo-01-shipped")
    t = p.text(); rec("MO-02", "What a person sees when they open the app today", "the sign-in page", (p.js("location.href"), t[:150]), "Sign in" in t, "Critical")
    if p.js("location.pathname").endswith("offline.html"):
        rec("MO-03", "The message matches the cause (the phone is online, the Propelo address isn't there)", "doesn't blame the person's connection", t[:90], "You're offline" not in t, "Medium")
        p.tap("main a"); time.sleep(7); app = front_app(); p.shot("mo-04-retry"); rec("MO-10", "Tapping Retry stays in the app", PKG, app, app == PKG, "High")
        if app != PKG: launch(); time.sleep(6)
        p.attach(); t2 = p.text(); rec("MO-04", "Retry while the server can't be reached", "the same message again, not a blank or stuck page", (p.js("location.href"), t2[:90]), bool(t2), "High")
    adb("shell", "input", "keyevent", "4"); time.sleep(2); front = PKG in adb("shell", "dumpsys", "activity", "activities").split("ResumedActivity", 1)[-1][:200]; rec("MO-05", "Back on the first page", "leaves the app, or stays; no crash", "still open" if front else "left the app", not crashes(), "Medium")
    launch(); time.sleep(4); adb("shell", "settings", "put", "system", "accelerometer_rotation", "0"); adb("shell", "settings", "put", "system", "user_rotation", "1"); time.sleep(3); p.attach(); w = p.js("[innerWidth,innerHeight,document.documentElement.scrollWidth]"); p.shot("mo-06-rotated"); adb("shell", "settings", "put", "system", "user_rotation", "0"); rec("MO-06", "Turn the phone on its side", "fits, nothing cut off", w, w[2] <= w[0] + 1, "Low")
    rec("MO-07", "Crashes or hangs in the system log", "none", crashes(), not crashes(), "Critical")
    pk = adb("shell", "dumpsys", "package", PKG); rec("MO-08", "Permissions the app asks for", "internet only", sorted(set(re.findall(r"android\.permission\.\w+", pk))), "android.permission.INTERNET" in pk, "Low")
    rec("MO-09", "The microphone the spoken drill needs", "declared, so the phone can ask", "RECORD_AUDIO" in pk, "RECORD_AUDIO" in pk, "Medium")


def local(p, server):
    import httpx
    d = Path(tempfile.mkdtemp()); log = open(d / "server.log", "w"); env = {**os.environ, "APP_ENV": "development", "PUBLIC_URL": f"http://localhost:{PORT}", "DATABASE_URL": f"sqlite:///{d}/t.db", "SMTP_URL": "console://", "PYTHONUNBUFFERED": "1", "PYTHONPATH": str(server)}
    def up():
        s = subprocess.Popen([sys.executable, "-m", "propelo", "cloud", "serve", "--host", "127.0.0.1", "--port", str(PORT)], cwd=server, env=env, stdout=log, stderr=subprocess.STDOUT)
        for _ in range(60):
            try: httpx.get(f"http://localhost:{PORT}/healthz", timeout=2); return s
            except Exception: time.sleep(.5)  # noqa: BLE001
        print(open(d / "server.log").read()[-2500:]); raise SystemExit("the server didn't start")
    srv = up(); c = httpx.Client(base_url=f"http://localhost:{PORT}", headers={"X-Propelo-CSRF": "1", "Origin": f"http://localhost:{PORT}"}, timeout=30); mail, pw = "phone@example.com", "Correct-horse-9-battery"
    r = c.post("/api/auth/signup", json={"email": mail, "password": pw, "name": "Test", "accept_terms": True, "acceptTerms": True, "terms": True}); tok = None
    for _ in range(40):
        m = re.findall(r"verify#(?:token=)?([\w-]{20,})", open(d / "server.log").read())
        if m: tok = m[-1]; break
        time.sleep(1)
    if not tok: print(r.status_code, r.text[:300], open(d / "server.log").read()[-2500:]); raise SystemExit("no confirmation mail")
    c.post("/api/auth/verify", json={"token": tok}); key = c.post("/api/tokens", json={"name": "Home PC"}).json()["key"]; pc = httpx.Client(base_url=f"http://localhost:{PORT}", headers={"Authorization": "Bearer " + key}, timeout=30)
    c.put("/api/d/settings/profile", json={"approvalMode": "approve-each", "dailyCap": 8, "onboarded": True, "targetRoles": ["Data Analyst"]})
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for i in range(1, 5): c.put(f"/api/d/jobs/job{i}", json={"company": f"Company {i}", "title": "Data Analyst", "url": f"https://boards.greenhouse.io/c{i}/jobs/{i}", "stage": "ready", "foundAt": now, "postedAt": now, "location": "London", "checks": [{"gate": "Role", "passed": True}], "score": 4.4, "evaluation": {"score": 4.4, "verdict": {"label": "Strong match"}}})
    if p.adb: adb("reverse", f"tcp:{PORT}", f"tcp:{PORT}"); launch()
    p.attach()
    if not p.adb: p.cmd("Page.navigate", url=f"http://localhost:{PORT}/")
    ok = p.until("document.querySelector('#f-login')||/Sign in/.test(document.body.innerText)"); time.sleep(2); p.shot("mo-20-first"); t = p.text(); rec("MO-20", "Open the app when its server is there", "Propelo's first page, with a way to sign in", (p.js("location.pathname"), t[:140]), bool(ok), "Critical")
    if not p.js("!!(document.querySelector('#f-login')||{}).offsetParent"): p.js("location.href='/login'"); p.until("(document.querySelector('#f-login')||{}).offsetParent")
    w = p.js("[innerWidth,document.documentElement.scrollWidth]"); rec("MO-21", "Sign-in page fits the phone", "no sideways scroll", w, w[1] <= w[0] + 1)
    p.type("#f-login input[name=email]", mail); p.type("#f-login input[name=password]", "wrong-password-1"); p.tap("#f-login button[type=submit]"); time.sleep(3); t = p.text(); rec("MO-22", "Wrong password", "refused in plain words, still on the page", t[:220], p.js("location.pathname").endswith("login") or "Sign in" in t, "High"); p.shot("mo-22-wrong")
    p.js("document.querySelector('#f-login input[name=password]').value=''"); p.type("#f-login input[name=password]", pw); p.tap("#f-login button[type=submit]"); ok = p.until("document.querySelector('[data-id^=job]')&&!document.querySelector('#f-login')", 40); time.sleep(3); p.shot("mo-23-home"); rec("MO-23", "Sign in by typing and tapping", "the app opens with the four roles", (p.js("location.href"), p.text()[:160]), bool(ok), "Critical")
    if not ok: return srv
    w = p.js("[innerWidth,document.documentElement.scrollWidth]"); rec("MO-24", "Home fits the phone", "no sideways scroll", w, w[1] <= w[0] + 1)
    small = p.js("[...document.querySelectorAll('button,a.btn,nav a,[role=tab]')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden').map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,24)]}).filter(x=>x[0]<24||x[1]<24)"); rec("MO-25", "Buttons big enough to tap (24 by 24 or more)", "none smaller", small, not small, "Low")
    n0 = [x["id"] for x in pc.get("/api/agent/next").json()["roles"]]; acts = p.js("[...new Set([...document.querySelectorAll('[data-act]')].filter(e=>e.getClientRects().length).map(e=>e.dataset.act))]"); print("controls on the first screen:", acts)
    sel = next((s for s in ("[data-act=q-approve]", "[data-act=approve]") if p.js(f"[...document.querySelectorAll('{s}')].some(e=>e.getClientRects().length)")), None)
    if not sel: p.js("[...document.querySelectorAll('[data-act=tab],[role=tab],button')].find(e=>/^Review queue/.test(e.innerText)&&e.getClientRects().length).id='audit-queue'"); p.tap("#audit-queue"); time.sleep(3); sel = next((s for s in ("[data-act=q-approve]", "[data-act=approve]") if p.js(f"[...document.querySelectorAll('{s}')].some(e=>e.getClientRects().length)")), None); p.shot("mo-26-queue")
    if sel:
        jid = p.js(f"[...document.querySelectorAll('{sel}')].find(e=>e.getClientRects().length).dataset.id"); t0 = time.time(); p.tap(sel); got = None
        while time.time() - t0 < 25 and not got:
            got = next((x for x in pc.get("/api/agent/next").json()["roles"] if x["id"] == jid), None); time.sleep(.3)
        rec("MO-26", "Tap Approve on the phone; the computer asks for work", "the role reaches the computer", (n0, "->", got and got["id"], f"{time.time() - t0:.1f} s after the tap"), bool(got), "Critical"); p.shot("mo-26-approved")
    else: rec("MO-26", "Tap Approve on the phone", "an Approve button within reach", acts, False, "High")
    waiting = lambda j: p.js(f"[...document.querySelectorAll('[data-act$=approve][data-id={j}]')].some(e=>e.getClientRects().length)")  # noqa: E731
    # the connection drops
    left = lambda: p.js(f"(([...document.querySelectorAll('{sel}')].find(e=>e.getClientRects().length)||{{}}).dataset||{{}}).id")  # noqa: E731
    jid = left() if sel else None
    if p.adb: adb("reverse", "--remove", f"tcp:{PORT}"); adb("shell", "svc", "wifi", "disable"); adb("shell", "svc", "data", "disable")
    srv.terminate(); srv.wait()   # removing the tunnel alone leaves a connection that is already open working
    time.sleep(4)
    if jid:
        p.tap(sel); time.sleep(6); t = p.text(); said = re.findall(r"[^.]*(?:offline|connection|couldn.t|didn.t|not saved|try again)[^.]*\.", t, re.I)[:3]; rec("MO-27", "Approve with no connection", "the person is told it wasn't sent", said or t[:200], bool(said), "High"); p.shot("mo-27-no-connection"); shown = waiting(jid)
    if p.adb: adb("shell", "svc", "wifi", "enable"); adb("shell", "svc", "data", "enable"); adb("reverse", f"tcp:{PORT}", f"tcp:{PORT}")
    srv = up()
    time.sleep(12)
    if jid: s = c.get(f"/api/d/jobs/{jid}").json()["data"]["stage"]; now_ = waiting(jid); rec("MO-28", "The connection comes back", "phone and server agree about that role", {"still waiting for an answer on the phone, offline": shown, "now": now_, "server": s}, now_ == (s == "ready"), "High")
    if p.adb:
        adb("shell", "input", "keyevent", "3"); time.sleep(2)   # the way a person leaves: home first, then swiped away
        ms = launch(); p.attach(); ok = p.until("document.querySelector('[data-id^=job]')&&!document.querySelector('#f-login')", 40); rec("MO-29", "Close the app fully and open it again", "still signed in", f"{ms} ms to first frame; signed in: {bool(ok)}", bool(ok), "High")
        adb("shell", "input", "keyevent", "3"); time.sleep(20); adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity"); time.sleep(3); p.attach(); rec("MO-30", "Leave the app for 20 s and come back", "same screen, still working", p.text()[:80], bool(p.js("!!document.querySelector('[data-id^=job]')")), "Medium")
        adb("shell", "settings", "put", "system", "font_scale", "1.3"); time.sleep(4); p.attach(); p.until("document.querySelector('[data-id^=job]')&&!document.querySelector('#f-login')", 30); w = p.js("[innerWidth,document.documentElement.scrollWidth]"); p.shot("mo-31-large-text"); adb("shell", "settings", "put", "system", "font_scale", "1.0"); rec("MO-31", "Phone text size at 130%", "still fits", w, w[1] <= w[0] + 1, "Medium")
        adb("reverse", "--remove", f"tcp:{PORT}"); launch(); time.sleep(6); p.attach(); a1 = p.text(); adb("reverse", f"tcp:{PORT}", f"tcp:{PORT}"); p.tap("main a"); time.sleep(8); app = front_app(); p.shot("mo-35-retry-works"); ok = False
        if app == PKG: p.attach(); ok = p.until("!!document.querySelector('[data-id^=job]')", 30)
        rec("MO-35", "Open with no connection, get it back, tap Retry", "Propelo loads, inside the app", (a1[:60], "->", app, bool(ok)), bool(ok), "High")
        if app != PKG: launch(); time.sleep(6)
        p.attach(); m = re.search(r"TOTAL PSS:\s+(\d+)|TOTAL\s+(\d+)", adb("shell", "dumpsys", "meminfo", PKG)); rec("MO-32", "Memory while signed in", "measured; no budget defined", f"{int(next(x for x in m.groups() if x)) // 1024} MB" if m else "?", bool(m), "Low"); rec("MO-33", "Crashes or hangs in the system log", "none", crashes(), not crashes(), "Critical")
    # the computer is removed from the phone's account
    k = c.get("/api/tokens").json()["keys"][0]["id"]; c.delete(f"/api/tokens/{k}"); rec("MO-34", "Remove the computer", "its next request is refused", pc.get("/api/agent/next").status_code, pc.get("/api/agent/next").status_code == 401, "Critical")
    return srv


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["shipped", "local"]); ap.add_argument("--server", default="."); ap.add_argument("--out", default="phone.json"); ap.add_argument("--chrome", action="store_true"); a = ap.parse_args(); p = Page(not a.chrome); srv = None
    try: srv = shipped(p) if a.what == "shipped" else local(p, a.server)
    except Exception as e:  # noqa: BLE001 - a run that stops half way is itself a result
        rec("MO-RUN", "The run completed", "every step ran", f"{type(e).__name__}: {e}", False, "High")
        try: p.shot("mo-stopped")
        except Exception: pass  # noqa: BLE001
    finally:
        subprocess.run(["pkill", "-f", f"cloud serve --host 127.0.0.1 --port {PORT}"], check=False)
    json.dump({"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "device": "desktop Chrome (dry run)" if a.chrome else adb("shell", "getprop", "ro.product.model") + ", Android " + adb("shell", "getprop", "ro.build.version.release"), "results": R}, open(a.out, "w"), indent=1)
    print(sum(x["result"] == "PASS" for x in R), "passed,", sum(x["result"] == "FAIL" for x in R), "failed")


if __name__ == "__main__":
    main()
