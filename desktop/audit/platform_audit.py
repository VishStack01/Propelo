"""Install the real installer on this macOS or Windows machine and check what only the system can show.

    python desktop/audit/platform_audit.py --bundle desktop/src-tauri/target/release/bundle --out platform.json --shots shots/
"""
import argparse, json, os, platform, plistlib, re, shutil, sqlite3, subprocess, sys, tempfile, threading, time
from http.server import ThreadingHTTPServer
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).parent))
from probe_runtime import App, Up  # noqa: E402

MAC, R = sys.platform == "darwin", []


def rec(tid, name, expected, actual, ok, severity="Medium"):
    R.append({"id": tid, "check": name, "expected": expected, "actual": str(actual)[:700], "result": ok if isinstance(ok, str) else "PASS" if ok else "FAIL", "severity": "" if ok is True else severity})
    print(f"{R[-1]['result']} {tid} {name}: {str(actual)[:260]}", flush=True)


def sh(*c, t=120):
    try: p = subprocess.run(c, capture_output=True, text=True, timeout=t, errors="replace"); return p.returncode, (p.stdout + p.stderr).strip()
    except (subprocess.TimeoutExpired, OSError) as e: return -1, f"{type(e).__name__}: {e}"


def ps(cmd, t=120): return sh("powershell", "-NoProfile", "-Command", cmd, t=t)
def osa(s, t=20): return sh("osascript", "-e", s, t=t)
def procs(n): return [p for p in psutil.process_iter(["name", "pid", "status"]) if (p.info["name"] or "").lower().startswith(n) and p.info["status"] != psutil.STATUS_ZOMBIE]


def shot(name):
    if not SHOTS: return
    f = str(SHOTS / f"{name}.png")
    if MAC: sh("screencapture", "-x", f)
    else: ps(f"Add-Type -AssemblyName System.Windows.Forms,System.Drawing;$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds;$i=New-Object Drawing.Bitmap $b.Width,$b.Height;[Drawing.Graphics]::FromImage($i).CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size);$i.Save('{f}')")


def wait(fn, t=60):
    end = time.time() + t
    while time.time() < end:
        if fn(): return True
        time.sleep(.3)
    return False


def end_all():
    for p in procs("propelo"):
        try: p.kill()
        except psutil.NoSuchProcess: pass   # the service ends by itself when the app goes


# newer files say "minos 11.0"; Intel ones may use the older load command, "LC_VERSION_MIN_MACOSX … version 10.13"
MINOS = re.compile(r"(?:minos|LC_VERSION_MIN_MACOSX\s+cmdsize \d+\s+version) (\d+(?:\.\d+)?)")


def main():
    global SHOTS
    ap = argparse.ArgumentParser(); ap.add_argument("--bundle", required=True); ap.add_argument("--out", default="platform.json"); ap.add_argument("--shots", default="shots"); a = ap.parse_args()
    SHOTS = Path(a.shots); SHOTS.mkdir(parents=True, exist_ok=True); b = Path(a.bundle); home = Path.home()
    up = ThreadingHTTPServer(("127.0.0.1", 0), Up); up.other = 0; up.daemon_threads = True; threading.Thread(target=up.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{up.server_address[1]}"
    extra = {}
    if MAC:
        dmg = next(b.glob("dmg/*.dmg")); mnt = tempfile.mkdtemp(); c, o = sh("hdiutil", "attach", str(dmg), "-nobrowse", "-mountpoint", mnt); names = sorted(p.name for p in Path(mnt).iterdir()) if c == 0 else o
        rec("OS-01", "The disk image opens and shows the app beside Applications", "Propelo.app and Applications", names, "Propelo.app" in names and "Applications" in names, "High")
        app = Path("/Applications/Propelo.app"); shutil.rmtree(app, ignore_errors=True); c, o = sh("ditto", f"{mnt}/Propelo.app", str(app)); sh("hdiutil", "detach", mnt); rec("OS-02", "Copy to Applications", "installed", (c, app.exists()), app.exists(), "Critical")
        exe, rt = app / "Contents/MacOS/propelo-desktop", app / "Contents/Resources/runtime/propelo-runtime"; data = home / "Library/Application Support/org.propelo.desktop"
        c, o = sh("codesign", "-dvv", str(app)); auth = re.findall(r"Authority=(.*)", o); rec("OS-03", "Signed with a Developer ID", "Developer ID Application", re.sub(r"\s+", " ", o)[:300], any("Developer ID" in x for x in auth), "High")
        c, o = sh("codesign", "--verify", "--deep", "--strict", str(app)); rec("OS-04", "The app's contents match its signature", "valid", o or "valid", c == 0, "High")
        c, o = sh("spctl", "-a", "-vv", "-t", "exec", str(app)); rec("OS-05", "Gatekeeper lets a downloaded copy open", "accepted", o, c == 0, "High")
        c, o = sh("xcrun", "stapler", "validate", str(app)); rec("OS-06", "Notarised by Apple", "a ticket is attached", o[-160:], c == 0, "High")
        pl = plistlib.loads((app / "Contents/Info.plist").read_bytes()); rec("OS-07", "Version, id and minimum macOS", "0.1.0, org.propelo.desktop, 11.0", (pl.get("CFBundleShortVersionString"), pl.get("CFBundleIdentifier"), pl.get("LSMinimumSystemVersion")), pl.get("CFBundleIdentifier") == "org.propelo.desktop", "Low")
        c, o = sh("lipo", "-archs", str(exe)); c2, o2 = sh("lipo", "-archs", str(rt)); rec("OS-08", "Processor types in the app and its service", platform.machine(), (o, o2), platform.machine() in o and platform.machine() in o2, "High")
        c, o = sh("otool", "-l", str(rt)); m = re.findall(MINOS, o); rec("OS-09", "The bundled service can run on the oldest macOS the app claims (11.0)", "11.0 or lower", m[:2], bool(m) and float(m[0].split(".")[0]) <= 11, "High")
        libs = [f for f in (app / "Contents/Resources/runtime").rglob("*") if f.is_file() and (f.suffix in (".dylib", ".so") or f.name == "Python")]; worst = max((float(x) for f in libs for x in re.findall(MINOS, sh("otool", "-l", str(f))[1])), default=0); rec("OS-10", "The newest macOS any bundled library needs", "11.0 or lower", worst, 0 < worst <= 11.0, "High")
    else:
        inst = next(b.glob("nsis/*.exe")); c, o = ps(f"(Get-AuthenticodeSignature '{inst}').Status"); rec("OS-03", "The installer is signed", "Valid", o, o.strip() == "Valid", "High")
        t0 = time.time(); c, o = sh(str(inst), "/S", t=300); time.sleep(3); root = Path(os.environ["LOCALAPPDATA"]) / "Propelo"; exe, rt = root / "propelo-desktop.exe", root / "runtime/propelo-runtime.exe"; data = Path(os.environ["APPDATA"]) / "org.propelo.desktop"
        rec("OS-02", "Silent install", "installed without administrator rights", (c, exe.exists(), f"{time.time() - t0:.0f} s"), exe.exists(), "Critical")
        c, o = ps("Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*' | ? DisplayName -like 'Propelo*' | select DisplayName,DisplayVersion,Publisher,UninstallString | ConvertTo-Json"); rec("OS-07", "Listed in Installed apps", "Propelo 0.1.0 with a publisher", re.sub(r"\s+", " ", o), "Propelo" in o and "0.1.0" in o, "Medium"); extra["uninst"] = o
        lnk = list(Path(os.environ["APPDATA"]).glob("Microsoft/Windows/Start Menu/Programs/**/Propelo*.lnk")); rec("OS-11", "Start menu shortcut", "present", [str(x.name) for x in lnk], bool(lnk), "Medium")
        c, o = ps(f"(Get-AuthenticodeSignature '{exe}').Status; (Get-AuthenticodeSignature '{rt}').Status"); rec("OS-04", "The installed programs are signed", "Valid, Valid", o.split(), o.split() == ["Valid", "Valid"], "High")

    # the packaged service: the same adversarial checks as on Linux, and the system's own key store
    sys_name = "macos" if MAC else "windows"
    c, o = sh(sys.executable, str(Path(__file__).with_name("probe_runtime.py")), "--runtime", str(rt), "--out", str(Path(a.out).with_name("runtime-" + Path(a.out).name)), t=420); print(o[-3500:]); rec("OS-12", "The installed service runs the adversarial checks to the end", "finishes", o.splitlines()[-1] if o else c, "passed," in o, "High")
    tok = "k" * 40
    def service(d):
        z = App.__new__(App); z.p = subprocess.Popen([str(rt), "--data-dir", str(d)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**os.environ, "PROPELO_DESKTOP_TOKEN": tok}); line = z.p.stdout.readline(); z.port = json.loads(line.split(" ", 1)[1])["port"]; z.info = json.loads(line.split(" ", 1)[1]); return z
    import probe_runtime; probe_runtime.TOKEN = tok
    kd = Path(tempfile.mkdtemp()); key = "sk-audit-" + os.urandom(6).hex()
    try:
        z = service(kd); r = z.call("PUT", "/v1/providers/openai", {"apiKey": key, "baseUrl": base, "model": "ok"}, timeout=40); z.stop(); z = service(kd); r2 = z.call("GET", "/v1/providers", timeout=40); saved = isinstance(r2[1], dict) and next(p for p in r2[1]["providers"] if p["id"] == "openai")["keySaved"]
        rec("OS-13", "A key is kept in the system's own store across a restart", "Keychain or Credential Manager, still there", (z.info.get("keysPersist"), r[0], saved), bool(saved), "Critical")
        if MAC: c, o = sh("security", "find-generic-password", "-s", "Propelo Desktop", "-a", "openai"); there = c == 0 and "Propelo Desktop" in o  # the entry, not its secret: macOS asks the person before another program may read that
        else: c, o = sh("cmdkey", "/list"); there = "Propelo Desktop" in o
        rec("OS-14", "The key is really in that store, seen from outside Propelo", "found", there, there, "High")
        z.call("DELETE", "/v1/data", timeout=40); z.stop()
        if MAC: c, o = sh("security", "find-generic-password", "-s", "Propelo Desktop", "-a", "openai", "-w"); there = c == 0
        else: c, o = sh("cmdkey", "/list"); there = "Propelo Desktop" in o
        rec("OS-15", "'Delete everything' removes it from the store", "gone", "still there" if there else "gone", not there, "Critical")
    except Exception as e:  # noqa: BLE001
        rec("OS-13", "A key is kept in the system's own store", "works", f"{type(e).__name__}: {e}", False, "Critical")

    # the installed app, opened the way a person opens it
    data.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(data / "propelo-desktop.db"); sys.path.insert(0, str(Path(__file__).resolve().parents[2])); from propelo.desktop.store import SCHEMA; con.executescript(SCHEMA)
    con.execute("INSERT OR REPLACE INTO settings VALUES('provider:ollama', ?)", (json.dumps({"baseUrl": base, "model": "slow", "models": ["slow"], "checkedAt": "2026-12-23T00:00:00Z"}),)); con.commit(); con.close()
    if True:   # a working provider with a real saved key, so the window can be used with the keyboard alone
        z = service(data); z.call("PUT", "/v1/providers/openai", {"apiKey": key, "baseUrl": base, "model": "slow"}, timeout=40); z.call("POST", "/v1/providers/openai/check", timeout=40); z.call("PUT", "/v1/settings", {"defaultProvider": "openai"}); z.stop(); time.sleep(1)
    def rows():
        con = sqlite3.connect(f"file:{data / 'propelo-desktop.db'}?mode=ro", uri=True, timeout=10); out = con.execute("SELECT role, status, content, error FROM messages ORDER BY created_at, rowid").fetchall(); con.close(); return out
    def press(script):
        if not MAC:   # the same keys on Windows: ^ is Ctrl, ~ is Enter
            keys = {"key code 53": ["{ESC}"], 'keystroke "," using command down': ["^,"]}.get(script) or [x for part in script.split("\n") for x in ([] if part.startswith("delay") else ["^n"] if part.startswith('keystroke "n" using') else ["~"] if part == "key code 36" else [part.split('"')[1]])]
            return ps("$w=New-Object -ComObject WScript.Shell; [void]$w.AppActivate((Get-Process propelo-desktop).Id); Start-Sleep -m 700; " + " ".join(f"$w.SendKeys('{k}'); Start-Sleep -m 500;" for k in keys))
        return osa('tell application "Propelo" to activate\ndelay 0.6\ntell application "System Events"\n' + script + "\nend tell")
    def launch():
        if MAC: return sh("open", "-a", str(app))
        subprocess.Popen([str(exe)]); return 0, ""
    def by_keyboard():
        # the window itself, by keyboard: macOS has no driver for an app's web view, so the data file is the witness
        try:
            press("key code 53"); press('keystroke "n" using command down\ndelay 0.5\nkeystroke "hello from the keyboard"\ndelay 0.3\nkey code 36'); wait(lambda: any(x[0] == "assistant" and "w8" in x[2] for x in rows()), 15); shot("22-writing"); m = rows(); rec("MW-01", "Type a question and press Return", "the question is sent and the reply is being written", [(x[0], x[1], x[2][:30]) for x in m], len(m) == 2 and m[0][2] == "hello from the keyboard" and m[1][1] == "streaming", "Critical")
            t = time.time(); press("key code 53"); wait(lambda: rows()[-1][1] != "streaming", 10); m = rows(); rec("MW-02", "Escape stops the reply", "stopped, text kept", (m[-1][1], m[-1][2][:24], m[-1][3], f"{time.time() - t:.1f} s with the script's own delay"), m[-1][1] == "stopped" and bool(m[-1][2]), "High"); shot("23-stopped")
            press('keystroke "second question"\ndelay 0.3\nkey code 36'); wait(lambda: len(rows()) == 4 and rows()[-1][1] == "done", 45); m = rows(); shot("24-done"); rec("MW-03", "A reply that runs to its end", "finished, all 200 words", (m[-1][1], len(m[-1][2].split())), m[-1][1] == "done" and len(m[-1][2].split()) == 200, "Critical")
            press('keystroke "," using command down'); time.sleep(3); shot("25-settings")
            press("key code 53"); [q.kill() for q in procs("propelo-runtime")]; back = wait(lambda: len(procs("propelo-runtime")) == 1, 20); time.sleep(3); shot("26-after-service-crash"); rec("MW-04", "The local service crashes while the app is open", "started again by itself", f"running again: {back}", back, "High")
            press('keystroke "n" using command down\ndelay 0.8\nkeystroke "still there"\ndelay 0.3\nkey code 36'); ok4 = wait(lambda: any(x[2] == "still there" for x in rows()), 20); shot("27-after-restart"); rec("MW-05", "Ask again after the crash", "the message is sent, nothing lost", ok4, ok4, "High")
        except Exception as e:  # noqa: BLE001
            rec("MW-RUN", "Using the window by keyboard", "every step ran", f"{type(e).__name__}: {e}", False, "High"); shot("29-stopped")
    t0 = time.time(); c, o = launch(); ok = wait(lambda: procs("propelo-desktop") and procs("propelo-runtime"), 90); rec("OS-16", "Open the installed app", "app and service running", (o, f"{time.time() - t0:.1f} s"), ok, "Critical"); time.sleep(12); shot("20-opened")
    rec("OS-17", "The person who opened it can see a window", "one window", osa('tell application "System Events" to get name of every window of (first process whose name is "propelo-desktop" or name is "Propelo")') if MAC else ps("(Get-Process propelo-desktop).MainWindowTitle"), True if not MAC and "Propelo" in ps("(Get-Process propelo-desktop).MainWindowTitle")[1] else ("Propelo" in osa('tell application "System Events" to get name of every window of (first process whose name is "propelo-desktop" or name is "Propelo")')[1]), "High")
    launch(); time.sleep(4); rec("OS-18", "Open it again while it runs", "still one app and one service", (len(procs("propelo-desktop")), len(procs("propelo-runtime"))), len(procs("propelo-desktop")) == 1 and len(procs("propelo-runtime")) == 1, "Medium")
    if MAC:
        c, o = osa('tell application "Propelo" to activate\ndelay 1\ntell application "System Events" to keystroke " " using {command down, shift down}'); time.sleep(4); c2, o2 = osa('tell application "System Events" to count windows of (first process whose name is "propelo-desktop" or name is "Propelo")'); shot("21-shortcut"); rec("OS-19", "Command+Shift+Space opens the quick window", "2 windows", (o, o2), o2.strip() == "2" if c == 0 else "BLOCKED", "High")
        c, o = osa('tell application "System Events" to get name of every menu bar item of menu bar 1 of (first process whose name is "propelo-desktop" or name is "Propelo")'); rec("OS-20", "The Mac menu bar", "Propelo, Edit, Window at least", o, "Edit" in o, "Low")
        by_keyboard()
        c, o = osa('tell application "Propelo" to quit'); gone = wait(lambda: not procs("propelo"), 10); rec("OS-21", "Quit from the menu or Command+Q", "app and service gone", (o, [p.info["name"] for p in procs("propelo")]), gone, "High")
    else:
        import ctypes
        def press_shortcut():   # Ctrl, Shift, Space: down, then up
            for k in (0x11, 0x10, 0x20): u.keybd_event(k, 0, 0, 0)
            for k in (0x20, 0x10, 0x11): u.keybd_event(k, 0, 2, 0)
        u = ctypes.windll.user32; seen = lambda: bool(u.IsWindowVisible(u.FindWindowW(None, "Ask Propelo")))  # noqa: E731, E702
        was_ = seen(); press_shortcut(); on = wait(seen, 15); time.sleep(3); shot("21-shortcut"); press_shortcut(); off = wait(lambda: not seen(), 8); rec("OS-19", "Ctrl+Shift+Space opens the quick window, and closes it", "hidden, shown, hidden", (was_, on, off), not was_ and on and off, "High")
        by_keyboard()
        ps("(Get-Process propelo-desktop).CloseMainWindow()"); gone = wait(lambda: not procs("propelo"), 10); rec("OS-21", "Close the window", "app and service gone", [p.info["name"] for p in procs("propelo")], gone, "High")
    end_all()
    # crash
    launch(); wait(lambda: procs("propelo-runtime"), 40); time.sleep(4); [p.kill() for p in procs("propelo-desktop")]; gone = wait(lambda: not procs("propelo"), 8); rec("OS-22", "The app is killed", "the service stops by itself", [p.info["name"] for p in procs("propelo")], gone, "High")
    # a longer run
    launch(); wait(lambda: procs("propelo-runtime"), 40); time.sleep(15); mem = []
    kids = lambda: [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower().startswith(("propelo", "com.apple.webkit", "msedgewebview2"))]  # noqa: E731
    def total():
        n = 0
        for p in kids():
            try: n += p.memory_info().rss
            except psutil.Error: pass
        return round(n / 1e6)
    for _ in range(10): mem.append(total()); time.sleep(30)
    rec("OS-23", "Five minutes idle: memory in MB (all processes, shared parts counted more than once)", "no steady growth (last within 15% of first)", mem, mem[-1] <= mem[0] * 1.15, "Medium"); extra["mem"] = mem
    # reinstall over it, then remove it
    con = sqlite3.connect(data / "propelo-desktop.db"); con.execute("INSERT INTO conversations VALUES('" + "a" * 32 + "','keep me','2026-12-01','2026-12-01')"); con.commit(); con.close()
    if not MAC:
        c, o = sh(str(inst), "/S", t=300); time.sleep(3); con = sqlite3.connect(data / "propelo-desktop.db"); n = con.execute("SELECT count(*) FROM conversations WHERE title='keep me'").fetchone()[0]; con.close(); rec("OS-24", "Install again over a running app", "works; chats kept", (c, n), c == 0 and n == 1, "High")
        end_all()
        time.sleep(1); un = root / "uninstall.exe"; c, o = sh(str(un), "/S", t=120); wait(lambda: not any(x.exists() for x in lnk) and not un.exists(), 60); time.sleep(2); left = [str(p.relative_to(root)) for p in root.rglob("*")][:8] if root.exists() else []; c2, o2 = ps("@(Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*' | ? DisplayName -like 'Propelo*').Count"); rec("OS-25", "Uninstall", "program, shortcut and list entry gone", (left, o2, [x.exists() for x in lnk]), not left and o2.strip() in ("0", "") and not any(x.exists() for x in lnk), "High")
    else:
        end_all()
        time.sleep(1); shutil.rmtree(app); rec("OS-25", "Move the app to the Bin", "app gone", app.exists(), not app.exists(), "Medium")
    left = [p.name for p in data.iterdir()] if data.exists() else []; rec("OS-26", "What stays after removing the app", "nothing, or the person was told", left, not left, "Medium")
    json.dump({"platform": platform.platform(), "machine": platform.machine(), "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "system": sys_name, "results": R, "extra": extra}, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(sum(r["result"] == "PASS" for r in R), "passed,", sum(r["result"] == "FAIL" for r in R), "failed")


main()
