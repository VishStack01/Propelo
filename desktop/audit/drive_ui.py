"""Drive the installed desktop app's real windows (Linux and Windows) through tauri-driver, the way a person would.

    python desktop/audit/drive_ui.py <path to propelo-desktop> --native <WebKitWebDriver or msedgedriver> --out ui-results.json --shots shots/
"""
import argparse, json, os, platform, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).parent))
from probe_runtime import SEEN, Up  # noqa: E402

R = []
WIN = os.name == "nt"
ENTER, ESC, SHIFT, CTRL, NUL = "\ue007", "\ue00c", "\ue008", "\ue009", "\ue000"


def rec(tid, name, expected, actual, ok, severity="Medium"):
    R.append({"id": tid, "check": name, "expected": expected, "actual": str(actual)[:400], "result": ok if isinstance(ok, str) else "PASS" if ok else "FAIL", "severity": "" if ok is True else severity})
    print(f"{R[-1]['result']} {tid} {name}: {str(actual)[:180]}", flush=True)


class WD:
    url = "http://127.0.0.1:4444"
    def __init__(self, app): self.s = None; self.s = self.r("POST", "/session", {"capabilities": {"alwaysMatch": {"tauri:options": {"application": app}, "browserName": "wry"}}})["sessionId"]
    def r(self, m, p, b=None, timeout=90):
        u = self.url + (f"/session/{self.s}" if self.s else "") + p
        q = urllib.request.Request(u, method=m, data=json.dumps(b if b is not None else {}).encode() if m == "POST" else None, headers={"Content-Type": "application/json"})
        try: return json.loads(urllib.request.urlopen(q, timeout=timeout).read())["value"]
        except urllib.error.HTTPError as e: raise RuntimeError(e.read().decode()[:300]) from None
    def js(self, code, *a): return self.r("POST", "/execute/sync", {"script": code, "args": list(a)})
    def el(self, css): return list(self.r("POST", "/element", {"using": "css selector", "value": css}).values())[0]
    def click(self, css): self.r("POST", f"/element/{self.el(css)}/click")
    def type(self, css, t, clear=False):
        e = self.el(css)
        if clear: self.r("POST", f"/element/{e}/clear")
        self.r("POST", f"/element/{e}/value", {"text": t})
    def keys(self, *ks):
        acts = [{"type": "keyDown", "value": k} for k in ks] + [{"type": "keyUp", "value": k} for k in reversed(ks)]
        self.r("POST", "/actions", {"actions": [{"type": "key", "id": "kb", "actions": acts}]})
    def text(self, css): return self.js("const e=document.querySelector(arguments[0]);return e?e.innerText:null", css)
    def vis(self, css): return self.js("const e=document.querySelector(arguments[0]);return !!(e&&e.offsetParent!==null&&!e.hidden)", css)
    def until(self, code, t=20, *a):
        end = time.time() + t
        while time.time() < end:
            try:
                v = self.js(code, *a)
                if v: return v
            except RuntimeError: pass
            time.sleep(0.15)
        return None
    def shot(self, name):
        import base64
        if SHOTS: (SHOTS / f"{name}.png").write_bytes(base64.b64decode(self.r("GET", "/screenshot")))
    def quit(self):
        try: self.r("DELETE", "")
        except Exception: pass  # noqa: BLE001


def procs(name):   # running ones only: an exited child that nobody has collected yet is not "running"
    return [p for p in psutil.process_iter(["name", "pid", "status"]) if (p.info["name"] or "").lower().startswith(name) and p.info["status"] != psutil.STATUS_ZOMBIE]


def press_shortcut():
    if WIN:
        import ctypes
        u = ctypes.windll.user32
        for k in (0x11, 0x10, 0x20): u.keybd_event(k, 0, 0, 0)
        for k in (0x20, 0x10, 0x11): u.keybd_event(k, 0, 2, 0)
    else: subprocess.run(["xdotool", "key", "ctrl+shift+space"], check=False)


def main():
    global SHOTS
    ap = argparse.ArgumentParser(); ap.add_argument("app"); ap.add_argument("--native", required=True); ap.add_argument("--driver", default="tauri-driver"); ap.add_argument("--out", default="ui-results.json"); ap.add_argument("--shots", default=""); a = ap.parse_args()
    SHOTS = Path(a.shots) if a.shots else None
    if SHOTS: SHOTS.mkdir(parents=True, exist_ok=True)
    home = Path.home(); down = home / "Downloads"; down.mkdir(exist_ok=True)
    data = Path(os.environ["APPDATA"]) / "org.propelo.desktop" if WIN else Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / "org.propelo.desktop"
    rec("UI-00", "Clean start: no data from an earlier run", "no data folder", data.exists(), not data.exists())
    up = ThreadingHTTPServer(("127.0.0.1", 0), Up); up.other = 0; up.daemon_threads = True; threading.Thread(target=up.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{up.server_address[1]}"
    drvlog = open("tauri-driver.log", "w"); drv = subprocess.Popen([a.driver, "--native-driver", a.native], stdout=drvlog, stderr=subprocess.STDOUT)
    for _ in range(40):   # the first start on Windows can take a while
        time.sleep(1)
        try: urllib.request.urlopen(WD.url + "/status", timeout=3); break
        except urllib.error.HTTPError: break
        except OSError:
            if drv.poll() is not None: print("the test driver stopped:", drv.returncode, open("tauri-driver.log", errors="replace").read()[-800:], "| native driver exists:", Path(a.native).exists()); break
    d = None
    def step(fn):
        try: fn()
        except Exception as e:  # noqa: BLE001 - one broken step must not hide the rest
            rec(fn.__name__.upper().replace("_", "-"), (fn.__doc__ or fn.__name__), "the step completes", f"{type(e).__name__}: {e}", False, "High")
    done = "const m=[...document.querySelectorAll('.msg.assistant')].pop();return m&&!m.querySelector('.thinking,.writing')?m.innerText:null"
    def ask(t, model=None):
        if model: d.js("const p=state.providers.find(x=>x.id==='openai');p.model=arguments[0];renderThread()", model)
        n = d.js("return document.querySelectorAll('.msg.assistant').length"); d.type("#composer", t + ENTER)
        return d.until("const a=document.querySelectorAll('.msg.assistant');if(a.length<=arguments[0])return null;" + done, 25, n)
    try:
        t0 = time.time(); d = WD(a.app); d.until("return !document.querySelector('#app').hidden", 60)
        rec("UI-01", "First start reaches a working window", "window ready", f"{time.time() - t0:.1f} s including the test driver", d.vis("#app"), "Critical"); d.shot("01-first-run")

        def ui_02():
            "First run explains what to do"
            t = d.text("#thread"); rec("UI-02", "First run says a provider is needed, and Send is off", "a clear next step", t[:110], "Connect an AI provider" in t and d.js("return document.querySelector('#send').disabled"))
            d.click("#welcome-setup"); d.until("return document.querySelectorAll('.prov').length"); rec("UI-03", "'Set up a provider' opens Settings", "5 providers listed", d.js("return document.querySelectorAll('.prov').length"), d.js("return document.querySelectorAll('.prov').length") == 5); d.shot("02-settings")
        step(ui_02)

        def ui_04():
            "Provider set-up"
            d.click("[data-save=openai]"); time.sleep(1.5); m = d.text("[data-msg=openai]"); rec("UI-04", "Save and check with no key", "says a key is needed", m, "key" in (m or "").lower())
            d.type("#k-openai", "has a space"); d.click("[data-save=openai]"); time.sleep(1); rec("UI-05", "A key with spaces", "refused in plain words", d.text("[data-msg=openai]"), "API key" in d.text("[data-msg=openai]"), "Low")
            d.type("#k-openai", "sk-live-abcdef123456", True); d.type("#b-openai", "http://127.0.0.1:9", True); d.click("[data-save=openai]"); m = d.until("const t=document.querySelector('[data-msg=openai]').innerText;return /Checking/.test(t)?null:t"); rec("UI-06", "The provider can't be reached", "a plain message", m, "reach" in (m or ""))
            d.type("#b-openai", base, True); d.click("[data-save=openai]"); m = d.until("const t=document.querySelector('[data-msg=openai]').innerText;return /Connected/.test(t)?t:null"); rec("UI-07", "A working key and address", "Connected, with a model count", m, bool(m), "Critical")
            shown = d.js("return document.body.innerHTML.includes('sk-live-abcdef123456')"); rec("UI-08", "The key is not shown again", "only the last four characters", (shown, d.text("[data-prov=openai] label")), not shown, "Critical")
            d.js("const s=document.querySelector('#m-openai');s.value='ok'"); d.click("[data-save=openai]"); d.until("return /Connected/.test(document.querySelector('[data-msg=openai]').innerText)"); d.click("#close-settings"); time.sleep(.5)
            rec("UI-09", "The chosen model is shown in the chat", "OpenAI · ok", d.js("const s=document.querySelector('#model');return s.selectedOptions[0]?.text"), "ok" in (d.js("const s=document.querySelector('#model');return s.selectedOptions[0]?.text") or ""))
        step(ui_04)

        def ui_10():
            "Chat"
            r = ask("Hello **world**"); rec("UI-10", "Send with Enter and read the reply", "w0 w1 w2 and token counts", r, bool(r) and "w0 w1 w2" in r and "1000" in r.replace(",", "") and "early" not in r, "Critical")
            d.type("#composer", "line one"); d.keys(SHIFT, ENTER); d.type("#composer", "line two"); v = d.js("return document.querySelector('#composer').value"); rec("UI-11", "Shift+Enter makes a new line and doesn't send", "two lines", repr(v), "\n" in v and "line two" in v, "Low"); d.js("document.querySelector('#composer').value=''")
            r = ask("code please", "code"); rec("UI-12", "Code, lists and bold are shown", "code block, list, bold", d.js("const m=[...document.querySelectorAll('.msg.assistant')].pop();return [!!m.querySelector('pre code'),m.querySelectorAll('li').length,!!m.querySelector('b'),!!m.querySelector('a')]"), d.js("const m=[...document.querySelectorAll('.msg.assistant')].pop();return !!m.querySelector('pre code')&&m.querySelectorAll('li').length===2"), "Low")
            rec("UI-13", "A web address in a reply", "can be opened or copied as a link", "plain text, not a link", d.js("return !!document.querySelector('.msg.assistant a')"), "Low")
            d.click("[data-copy]"); time.sleep(.4); rec("UI-14", "Copy code", "the button says Copied", d.text("[data-copy]"), d.text("[data-copy]") == "Copied"); d.shot("03-chat")
            ask("try to run a script", "xss"); rec("UI-15", "Markup and scripts in a reply", "shown as text, nothing runs", d.js("return document.title"), d.js("return document.title!=='PWNED'&&!document.querySelector('.msg.assistant img')"), "Critical")
            r = ask("fail", "e401"); rec("UI-16", "A refused key while chatting", "Failed, the reason, Try again", r, "API key" in (r or "") and "Try again" in (r or ""), "High")
            d.js("state.providers.find(x=>x.id==='openai').model='ok'"); d.click("[data-retry]"); r = d.until(done); q = d.js("return [...document.querySelectorAll('.msg.user')].filter(e=>e.innerText==='fail').length"); rec("UI-17", "Try again", "answers; the question isn't repeated", (r[:30] if r else r, q), bool(r) and "w0" in r and q == 1, "High")
        step(ui_10)

        def ui_18():
            "Stop and switching while a reply is written"
            d.js("state.providers.find(x=>x.id==='openai').model='slow';renderThread()"); d.type("#composer", "slow one" + ENTER); d.until("return /w3/.test(document.querySelector('#thread').innerText)"); d.shot("04-writing"); t = time.time(); d.click("#stop"); r = d.until(done, 5); rec("UI-18", "The Stop button", "Stopped within 1 s, text kept", (round(time.time() - t, 2), (r or "")[-20:]), bool(r) and "Stopped" in r, "High")
            again = []
            for i in range(8):
                d.type("#composer", f"stop test {i}" + ENTER); d.until("return /w1/.test([...document.querySelectorAll('.msg.assistant')].pop().innerText)"); d.click("#stop"); x = d.until(done, 5) or ""; again.append("Stopped" if "Stopped" in x else "Failed" if "early" in x or "ailed" in x else x[-20:])
            rec("UI-51", "Stop, eight times", "8 labelled Stopped", {k: again.count(k) for k in set(again)}, again.count("Stopped") == 8, "High")
            d.type("#composer", "slow two" + ENTER); d.until("return /w3/.test([...document.querySelectorAll('.msg.assistant')].pop().innerText)"); d.keys(ESC); r = d.until(done, 5); rec("UI-19", "Escape stops a reply", "Stopped", (r or "")[-20:], bool(r) and "Stopped" in r)
            d.type("#composer", "slow three" + ENTER); d.until("return /w2/.test([...document.querySelectorAll('.msg.assistant')].pop().innerText)"); d.click("#new-chat"); time.sleep(.3); d.type("#composer", "second question" + ENTER); time.sleep(1); n = d.js("return document.querySelectorAll('.msg.user').length"); s = d.vis("#send"); rec("UI-20", "Ask in a new chat while another is still writing", "it sends, or says why it can't", f"sent: {bool(n)}; Send button visible: {s}; message: {d.text('#status')!r} {d.text('#notice')!r}", bool(n) or "wait" in (d.text("#status") or "") + (d.text("#notice") or "") or "wait" in (d.text("#status") or "").lower(), "Medium")
            d.js("document.querySelector('#composer').value=''"); d.click("#stop"); time.sleep(1)
        step(ui_18)

        def ui_21():
            "Managing chats"
            d.js("state.providers.find(x=>x.id==='openai').model='ok'"); d.click("#new-chat"); ask("Alpha topic"); d.click("#chat-rename"); time.sleep(.3); d.js("document.querySelector('#dialog-input').value=''"); d.type("#dialog-input", "Renamed chat"); d.click("#dialog-ok"); time.sleep(.6); rec("UI-21", "Rename", "the new name in the title and the list", (d.text("#chat-title"), "Renamed chat" in d.text("#chats")), d.text("#chat-title") == "Renamed chat" and "Renamed chat" in d.text("#chats"))
            d.click("#chat-rename"); time.sleep(.3); d.type("#dialog-input", "ZZZ"); d.keys(ESC); time.sleep(.4); rec("UI-22", "Rename, then Escape", "nothing changes", d.text("#chat-title"), d.text("#chat-title") == "Renamed chat", "Low")
            d.click("#chat-rename"); time.sleep(.3); d.js("document.querySelector('#dialog-input').value='Enter name'"); d.type("#dialog-input", ENTER); time.sleep(.6); rec("UI-23", "Rename, then Enter", "renamed", d.text("#chat-title"), d.text("#chat-title") == "Enter name", "Medium")
            d.type("#search", "alpha"); time.sleep(.8); n = d.js("return document.querySelectorAll('.chat-item').length"); rec("UI-24", "Search finds a message", "1 chat", n, n == 1); d.type("#search", "zzzz", True); time.sleep(.8); rec("UI-25", "Search with no match", "says so", d.text("#chats"), "No chat" in d.text("#chats"), "Low"); d.js("const s=document.querySelector('#search');s.value='';s.dispatchEvent(new Event('input'))"); time.sleep(.6)
            before = set(down.iterdir()); d.click("#chat-export"); time.sleep(1); new = [f for f in down.iterdir() if f not in before]; rec("UI-26", "Export a chat", "a .md file in Downloads with the text", ([f.name for f in new], d.text("#notice")), bool(new) and "Alpha topic" in new[0].read_text(encoding="utf-8")); d.click("#chat-export"); time.sleep(1); rec("UI-27", "Export it again", "a second file, nothing overwritten", len([f for f in down.iterdir() if f not in before]), len([f for f in down.iterdir() if f not in before]) == 2)
            n0 = d.js("return document.querySelectorAll('.chat-item').length"); d.click("#chat-delete"); time.sleep(.3); d.shot("05-delete-dialog"); d.click("#dialog .ghost"); time.sleep(.4); n1 = d.js("return document.querySelectorAll('.chat-item').length"); d.click("#chat-delete"); time.sleep(.3); d.click("#dialog-ok"); time.sleep(.7); n2 = d.js("return document.querySelectorAll('.chat-item').length"); rec("UI-28", "Delete a chat: Cancel, then Delete", "kept, then gone", (n0, n1, n2), n1 == n0 and n2 == n0 - 1, "High")
            d.click("#new-chat"); d.type("#composer", "an unsent draft"); d.click(".chat-item"); time.sleep(.6); v = d.js("return document.querySelector('#composer').value"); d.click("#new-chat"); time.sleep(.4); w = d.js("return document.querySelector('#composer').value"); rec("UI-29", "An unsent draft when another chat is opened", "stays with its own chat", f"in the other chat: {v!r}; back in its own: {w!r}", v == "" and w == "an unsent draft", "Low"); d.js("document.querySelector('#composer').value=''")
        step(ui_21)

        def ui_30():
            "Settings and keyboard"
            d.keys(CTRL, ","); time.sleep(.8); rec("UI-30", "Ctrl+comma opens Settings", "Settings", d.vis("#view-settings"), d.vis("#view-settings"), "Low")
            d.js("const s=document.querySelector('#theme');s.value='dark';s.dispatchEvent(new Event('change'))"); time.sleep(.6); rec("UI-31", "Dark theme", "dark background", d.js("return getComputedStyle(document.body).backgroundColor"), d.js("return document.documentElement.dataset.theme") == "dark", "Low"); d.shot("06-dark-settings")
            d.js("document.querySelector('#limit').value='100'"); d.click("#limit-form button"); time.sleep(.8); d.click("#close-settings"); time.sleep(.6); d.type("#composer", "past the limit" + ENTER); time.sleep(1.2); rec("UI-32", "Sending past the monthly limit", "refused, says why, keeps the text", (d.text("#notice"), d.js("return document.querySelector('#composer').value")), "limit" in (d.text("#notice") or "") and d.js("return document.querySelector('#composer').value") == "past the limit", "High"); d.shot("07-limit"); d.js("document.querySelector('#composer').value=''")
            d.keys(CTRL, ","); time.sleep(.6); d.js("document.querySelector('#limit').value='0'"); d.click("#limit-form button"); time.sleep(.6); d.click("#check-update"); m = d.until("const t=document.querySelector('#update-note').innerText;return t&&!/Checking/.test(t)?t:null", 15); rec("UI-33", "Check for updates", "an answer in words", m, bool(m), "Low"); rec("UI-34", "Settings shows whether the shortcut works", "names the shortcut", d.text("#about"), "Shift+Space" in d.text("#about"), "Low"); d.click("#close-settings"); time.sleep(.5)
            d.keys(CTRL, "k"); f = d.js("return document.activeElement.id"); d.keys(CTRL, "n"); time.sleep(.3); g = d.js("return document.activeElement.id"); rec("UI-35", "Ctrl+K and Ctrl+N", "search, then a new chat", (f, g), f == "search" and g == "composer", "Low")
        step(ui_30)

        def ui_45():
            "Forty short replies in a row"
            d.js("state.providers.find(x=>x.id==='openai').model='ok'"); d.click("#new-chat"); bad = []
            for i in range(40):
                r = ask(f"question {i}"); 
                if not r or "ended early" in r: bad.append((i, "shown as failed" if r else "no reply shown"))
            saved = d.js("const c=state.conv.id;return window.__TAURI__.core.invoke('rt',{method:'GET',path:'/v1/conversations/'+c,body:null}).then(r=>r.body.messages.filter(m=>m.role==='assistant'&&m.status==='done').length)")
            rec("UI-45", "40 replies the provider finished properly", "40 shown as finished", f"{len(bad)} of 40 shown to the person as 'Failed: the reply ended early'; the local service recorded {saved} of 40 as finished", not bad, "Critical"); d.shot("10-forty")
        step(ui_45)

        def ui_46():
            "Quick window"
            main_h = d.r("GET", "/window"); t0 = time.time(); press_shortcut(); hs = []
            while time.time() - t0 < 12 and len(hs) < 2: time.sleep(.2); hs = d.r("GET", "/window/handles")
            rec("UI-46", "The global shortcut opens the quick window", "a second window", (len(hs), f"{time.time() - t0:.1f} s"), len(hs) == 2, "High")
            if len(hs) < 2: return
            d.r("POST", "/window", {"handle": next(h for h in hs if h != main_h)}); d.until("return document.querySelector('#quick')&&!document.querySelector('#quick').hidden"); d.shot("11-quick")
            d.type("#quick-input", "quick question" + ENTER); r = d.until("const m=document.querySelector('#quick-answer .msg.assistant');return m&&!m.querySelector('.thinking,.writing')?m.innerText:null", 20); rec("UI-47", "Ask in the quick window", "an answer there", r, bool(r) and "w0" in r, "High"); d.shot("12-quick-answer")
            d.js("setTimeout(()=>document.querySelector('#quick-open').click(),150)"); time.sleep(1.2); d.r("POST", "/window", {"handle": main_h}); t = d.text("#chat-title"); rec("UI-48", "'Open app' shows the same chat in the main window", "quick question", t, t == "quick question")
            press_shortcut(); time.sleep(1.2); d.r("POST", "/window", {"handle": next(h for h in hs if h != main_h)}); left = d.text("#quick-answer"); d.js("setTimeout(()=>document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'})),150)"); time.sleep(.8); d.r("POST", "/window", {"handle": main_h}); rec("UI-49", "Open it again", "empty, ready for a new question", repr(left), not left, "Low")
        step(ui_46)

        def ui_52():
            "Main window after the quick window"
            for h in d.r("GET", "/window/handles"):
                d.r("POST", "/window", {"handle": h})
                if d.vis("#app"): return
        step(ui_52)

        def ui_36():
            "Window sizes"
            out = {}
            for w, h in ((420, 480), (640, 600), (1100, 720), (1900, 1000)):
                d.r("POST", "/window/rect", {"width": w, "height": h}); time.sleep(.5); out[f"{w}x{h}"] = d.js("return [document.documentElement.scrollWidth>innerWidth, innerWidth, innerHeight]"); d.shot(f"08-size-{w}")
            rec("UI-36", "Sizes from the smallest allowed to large", "no sideways scrolling", out, not any(v[0] for v in out.values()))
            for k in ("maximize", "minimize", "maximize"):
                try: d.r("POST", f"/window/{k}")
                except RuntimeError as e: out[k] = str(e)[:60]
                time.sleep(.4)
            rec("UI-37", "Maximise, minimise and come back", "still works", d.js("return state.view"), d.js("return state.view") == "chat", "Low"); d.r("POST", "/window/rect", {"width": 1100, "height": 720})
        step(ui_36)

        def ui_38():
            "The local service crashes while the app is open"
            d.click("#new-chat"); d.js("notice('')"); [p.kill() for p in procs("propelo-runtime")]; time.sleep(1.5); d.type("#composer", "are you there" + ENTER); time.sleep(4); n = d.text("#notice"); again = len(procs("propelo-runtime")); kept = d.js("return document.querySelector('#composer').value")
            rec("UI-38", "The local service crashes", "restarted by itself, or the person is told; no text lost", f"restarted: {bool(again)}; message shown: {n!r}; status line: {d.text('#status')!r}; typed text kept: {kept!r}", bool(again) or (bool(n) and bool(kept)), "High"); d.shot("09-service-crashed")
        step(ui_38)
        d.quit(); time.sleep(3)
        rec("UI-39", "Nothing keeps running after closing", "no Propelo process", [p.info["name"] for p in procs("propelo")], not procs("propelo"), "High")

        def ui_40():
            "Restart"
            nonlocal d
            d = WD(a.app); d.until("return !document.querySelector('#app').hidden", 60); n = d.js("return document.querySelectorAll('.chat-item').length"); r = d.js("return state.providers.find(p=>p.id==='openai').keySaved"); persist = d.js("return state.settings.keysPersist")
            rec("UI-40", "Chats and theme after a restart", "still there", (n, d.js("return document.documentElement.dataset.theme")), n > 0 and d.js("return document.documentElement.dataset.theme") == "dark", "Critical")
            rec("UI-41", "The saved key after a restart (system credential store)", "still saved", f"saved: {r}; this computer has a store: {persist}", r if persist else "BLOCKED", "High")
            t0 = time.time(); s = subprocess.Popen([a.app]); time.sleep(3); rec("UI-42", "Opening the app a second time", "one app, one service", (len(procs("propelo-desktop")), len(procs("propelo-runtime"))), len(procs("propelo-desktop")) == 1 and len(procs("propelo-runtime")) == 1)
        step(ui_40)

        def ui_43():
            "Delete everything"
            d.keys(CTRL, ","); time.sleep(.8); d.click("#export-all"); time.sleep(1); f = sorted(down.glob("propelo-chats*.json"), key=lambda p: p.stat().st_mtime); rec("UI-43", "Export all chats", "a readable JSON file", f[-1].name if f else None, bool(f) and len(json.loads(f[-1].read_text(encoding="utf-8"))["conversations"]) > 0)
            d.click("#delete-all"); time.sleep(.3); d.click("#dialog-ok"); time.sleep(1.5); left = d.js("return [state.convs.length, state.providers.filter(p=>p.keySaved).length]"); raw = b"".join(p.read_bytes() for p in data.iterdir() if p.is_file()); rec("UI-44", "Delete all chats and saved keys (files read while the app is still open)", "nothing left, also not in the file", (left, b"Alpha topic" in raw), left == [0, 0] and b"Alpha topic" not in raw, "Critical")
        step(ui_43)
        d.quit(); d = None; time.sleep(3); raw = b"".join(p.read_bytes() for p in data.iterdir() if p.is_file()); rec("UI-50", "The deleted text after the app is closed", "gone from the disk files", b"Alpha topic" in raw, b"Alpha topic" not in raw, "High")
    except Exception as e:  # noqa: BLE001
        rec("UI-RUN", "The run completed", "yes", f"{type(e).__name__}: {e}", False, "High")
    finally:
        if d: d.quit()
        drv.terminate()
        json.dump({"platform": platform.platform(), "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "results": R, "providerRequests": len(SEEN)}, open(a.out, "w"), indent=1, ensure_ascii=False)
        print(sum(r["result"] == "PASS" for r in R), "passed,", sum(r["result"] == "FAIL" for r in R), "failed")


main()
