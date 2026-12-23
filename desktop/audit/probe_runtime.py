"""Adversarial checks of the desktop app's local service, run against the real process with a stand-in provider.

    python desktop/audit/probe_runtime.py --out runtime-results.json

Each check records what should happen, what did happen and PASS or FAIL. No account, key or money is involved.
"""
import argparse, http.client, json, os, platform, socket, sqlite3, stat, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOKEN = "t" * 40
R: list[dict] = []
FAKE = "not-a-real-key-" + "x" * 12  # recognisable, and plainly not a secret
SEEN: list[dict] = []           # what the stand-in provider received
STREAMED = {"n": 0, "closed": 0}


def rec(tid, name, expected, actual, ok, severity=""):
    R.append({"id": tid, "check": name, "expected": expected, "actual": str(actual)[:400], "result": "PASS" if ok else "FAIL", "severity": "" if ok else severity})
    print(f"{'PASS' if ok else 'FAIL'} {tid} {name}: {str(actual)[:170]}", flush=True)


class Up(BaseHTTPRequestHandler):
    """An OpenAI-shaped provider. The model name chooses how it behaves."""
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _j(self, code, body, hdr=()):
        d = json.dumps(body).encode(); self.send_response(code); self.send_header("Content-Length", str(len(d))); self.send_header("Content-Type", "application/json")
        for k, v in hdr: self.send_header(k, v)
        self.end_headers(); self.wfile.write(d)
    def do_GET(self):
        SEEN.append({"path": self.path, "auth": self.headers.get("Authorization"), "port": self.server.server_address[1]})
        if self.path.startswith("/redir"):
            return self._j(302, {}, [("Location", f"http://127.0.0.1:{self.server.other}/stolen/models")])
        self._j(200, {"data": [{"id": m} for m in ("ok", "slow", "cut", "cutchunk", "garbage", "long", "e401", "e500", "partial-error", "length", "code", "xss")]})
    def _chunk(self, s):
        b = s.encode(); self.wfile.write(f"{len(b):x}\r\n".encode() + b + b"\r\n"); self.wfile.flush()
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        SEEN.append({"path": self.path, "auth": self.headers.get("Authorization"), "model": body.get("model"), "messages": body.get("messages")})
        m = body.get("model")
        if m == "e401": return self._j(401, {"error": {"message": "Incorrect API key provided"}})
        if m == "e500": return self._j(500, {"error": {"message": "boom"}})
        self.send_response(200); self.send_header("Content-Type", "text/event-stream")
        ev = lambda t, fin=None: "data: " + json.dumps({"choices": [{"delta": {"content": t}, "finish_reason": fin}]}) + "\n\n"  # noqa: E731
        if m == "cut":                      # the connection simply ends, with no [DONE] and no length
            self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
            self.wfile.write(ev("The first half of the ans").encode()); self.wfile.flush(); return
        self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        try:
            if m == "cutchunk":
                self._chunk(ev("Half an ans")); self.connection.shutdown(socket.SHUT_RDWR); self.close_connection = True; return
            if m == "garbage":
                self._chunk(ev("Fine so far")); self._chunk("data: {not json\n\n"); self._chunk("0"); return
            if m == "partial-error":
                self._chunk(ev("Some text")); self._chunk('data: {"error": {"message": "overloaded"}}\n\n'); self.wfile.write(b"0\r\n\r\n"); return
            if m == "code":
                for t in ("Here is code:\n\n```python\nprint('hi')\n", "```\n\n- one\n- two\n\nSee https://example.com and **bold**."): self._chunk(ev(t))
            if m == "xss":
                self._chunk(ev("<img src=x onerror=\"document.title='PWNED'\"><script>document.title='PWNED'</script> `<b>x</b>`"))
            n = {"slow": 200, "long": 4000, "code": 0, "xss": 0}.get(m, 3)
            for i in range(n):
                self._chunk(ev(f"w{i} ")); STREAMED["n"] += 1
                if m == "slow": time.sleep(0.1)
            self._chunk(ev("", "length" if m == "length" else "stop"))
            self._chunk("data: " + json.dumps({"choices": [], "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}) + "\n\ndata: [DONE]\n\n")
            self.wfile.write(b"0\r\n\r\n")
        except OSError:
            STREAMED["closed"] += 1


class App:
    default = [sys.executable, "-m", "propelo.desktop"]
    def __init__(self, d, extra=(), env=None, cmd=None):
        self.d = d
        self.p = subprocess.Popen([*(cmd or App.default), "--data-dir", str(d), "--ephemeral-keys", *extra], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, env={**os.environ, "PROPELO_DESKTOP_TOKEN": TOKEN, **(env or {})})
        line = self.p.stdout.readline()
        self.port = json.loads(line.split(" ", 1)[1])["port"] if line.startswith("PROPELO_RUNTIME {") else None
    def call(self, method, path, body=None, headers=None, raw=None, timeout=30):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        h = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", **(headers or {})}
        try:
            c.request(method, path, body=raw if raw is not None else (json.dumps(body) if body is not None else None), headers=h)
            r = c.getresponse(); d = r.read()
            try: return r.status, json.loads(d)
            except ValueError: return r.status, d.decode("utf-8", "replace")
        except (http.client.HTTPException, OSError) as e:
            return 0, f"{type(e).__name__}: {e}"
        finally: c.close()
    def chat(self, model, text="hi", cid=None, stop_after=None):
        cid = cid or self.call("POST", "/v1/conversations")[1]["id"]
        s, out = self.call("POST", f"/v1/conversations/{cid}/messages", {"content": text, "provider": "openai", "model": model}, timeout=60)
        return cid, s, out
    def conv(self, cid): return self.call("GET", f"/v1/conversations/{cid}")[1]
    def stop(self, kill=False):
        if self.p.poll() is None:
            self.p.kill() if kill else self.p.stdin.close()
            try: self.p.wait(8)
            except subprocess.TimeoutExpired: self.p.kill()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="runtime-results.json"); ap.add_argument("--runtime", default="", help="probe a packaged runtime program instead of the source"); a = ap.parse_args()
    if a.runtime: App.default = [a.runtime]
    up, evil = ThreadingHTTPServer(("127.0.0.1", 0), Up), ThreadingHTTPServer(("127.0.0.1", 0), Up)
    up.other = evil.server_address[1]
    for s in (up, evil): s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{up.server_address[1]}"
    d = Path(tempfile.mkdtemp()); app = App(d)

    # --- who may talk to it
    s = [app.call("GET", "/v1/health", headers={"Authorization": x})[0] for x in ("", "Bearer wrong", f"Bearer {TOKEN}x")]
    rec("RT-SEC-01", "Requests without this launch's token", "401 each", s, s == [401] * 3, "Critical")
    s = app.call("GET", "/v1/health", headers={"Host": "evil.example"})[0]; rec("RT-SEC-02", "A web page reaching it under another host name", "403", s, s == 403, "High")
    s = app.call("OPTIONS", "/v1/conversations", headers={"Origin": "https://evil.example"}); rec("RT-SEC-03", "Browser cross-origin preflight", "403, no CORS", s[0], s[0] == 403, "High")
    import psutil
    lis = [c.laddr.ip for c in psutil.Process(app.p.pid).net_connections(kind="inet") if c.status == "LISTEN"]
    rec("RT-SEC-04", "Which address it listens on", "127.0.0.1 only", lis, lis == ["127.0.0.1"], "Critical")
    app.call("PUT", "/v1/providers/openai", {"apiKey": FAKE, "baseUrl": base, "model": "ok"}); app.call("POST", "/v1/providers/openai/check")
    # --- replies
    cid, st, _ = app.chat("ok"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-01", "A normal reply", "done, text kept, tokens 1000/500", (m["status"], m["content"], m["input_tokens"], m["output_tokens"]), m["status"] == "done" and m["content"] == "w0 w1 w2 " and m["output_tokens"] == 500, "Critical")
    cid, st, _ = app.chat("cut"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-02", "The provider's connection ends half way (no end marker)", "marked as cut short", (m["status"], m["error"], m["content"]), m["status"] != "done", "High")
    cid, st, _ = app.chat("cutchunk"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-03", "The connection breaks inside a chunk", "marked failed, text kept", (m["status"], m["error"], m["content"]), m["status"] == "error" and "Half" in m["content"], "High")
    cid, st, _ = app.chat("garbage"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-04", "The provider sends unreadable data", "marked failed, text kept", (m["status"], m["error"][:80], m["content"]), m["status"] == "error" and m["content"] == "Fine so far", "Medium")
    cid, st, out = app.chat("length"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-05", "The reply hits the model's length limit", "the person is told it was cut", (m["status"], m["error"] or "no notice"), bool(m["error"]), "Medium")
    cid, st, _ = app.chat("e401"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-06", "The key is refused", "failed, says check the key, one request", (m["status"], m["error"], sum(1 for x in SEEN if x.get("model") == "e401")), m["status"] == "error" and "key" in m["error"] and sum(1 for x in SEEN if x.get("model") == "e401") == 1, "High")
    cid, st, _ = app.chat("e500"); m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-07", "The provider is down", "one retry on the same model, then failed", (m["status"], sum(1 for x in SEEN if x.get("model") == "e500")), m["status"] == "error" and sum(1 for x in SEEN if x.get("model") == "e500") == 2, "High")
    cid, st, _ = app.chat("partial-error", "Q1"); app.chat("ok", "Q1", cid)
    users = [x["content"] for x in app.conv(cid)["messages"] if x["role"] == "user"]
    rec("RT-CHAT-08", "Try again after a reply that failed part-way", "the question appears once", users, users == ["Q1"], "Low")
    s = app.call("POST", f"/v1/conversations/{cid}/messages", {"content": "   "}); rec("RT-CHAT-09", "An empty message", "refused with a reason", s, s[0] == 400, "Low")

    # --- stop, delete and close while a reply is being written
    def bg(cid, model="slow"): t = threading.Thread(target=app.chat, args=(model, "go", cid)); t.start(); time.sleep(1.2); return t
    cid = app.call("POST", "/v1/conversations")[1]["id"]; t = bg(cid); mid = app.conv(cid)["messages"][-1]["id"]; t0 = time.time(); app.call("POST", f"/v1/messages/{mid}/cancel"); t.join(10)
    dt = time.time() - t0; m = app.conv(cid)["messages"][-1]
    rec("RT-CHAT-10", "Stop", "ends within 1 s, keeps the text", (round(dt, 2), m["status"], m["content"][:20]), dt < 1 and m["status"] == "stopped" and m["content"], "High")
    rec("RT-COST-01", "Tokens counted for a stopped reply", "some usage recorded or flagged unknown", (m["input_tokens"], m["output_tokens"], m["error"]), (m["input_tokens"] + m["output_tokens"]) > 0, "Medium")
    n0 = STREAMED["n"]; cid = app.call("POST", "/v1/conversations")[1]["id"]; t = bg(cid); app.call("DELETE", f"/v1/conversations/{cid}"); time.sleep(1); n1 = STREAMED["n"]; time.sleep(2); n2 = STREAMED["n"]; alive = t.is_alive()
    rec("RT-CHAT-11", "Deleting a chat while its reply is being written", "the provider is stopped", f"{n2 - n1} more pieces streamed 1 to 3 s after deleting; still running: {alive}", n2 - n1 <= 1, "Medium")
    t.join(30)
    cid = app.call("POST", "/v1/conversations")[1]["id"]; ts = [threading.Thread(target=app.chat, args=("ok", f"Q{i}", cid)) for i in range(2)]; [t.start() for t in ts]; [t.join() for t in ts]
    roles = [x["role"] for x in app.conv(cid)["messages"]]
    rec("RT-CHAT-12", "Two messages sent to one chat at once (main and quick window)", "question, answer, question, answer", roles, roles == ["user", "assistant"] * 2, "Low")

    # --- cost control
    app.call("PUT", "/v1/settings", {"monthlyTokenLimit": 100}); st = app.chat("ok")[1]; rec("RT-COST-02", "Sending past the monthly limit", "402", st, st == 402, "High")
    used0 = app.call("GET", "/v1/usage")[1]; [app.call("DELETE", f"/v1/conversations/{c['id']}") for c in app.call("GET", "/v1/conversations")[1]["conversations"]]
    used1 = app.call("GET", "/v1/usage")[1]; st = app.chat("ok")[1]
    rec("RT-COST-03", "Deleting chats must not reset the month's usage or lift the limit", "usage unchanged, still 402", (used0["inputTokens"], used1["inputTokens"], st), used1["inputTokens"] == used0["inputTokens"] and st == 402, "High")
    app.call("PUT", "/v1/settings", {"monthlyTokenLimit": 0})

    # --- keys
    out = json.dumps([app.call("GET", p)[1] for p in ("/v1/providers", "/v1/settings", "/v1/export")]) + "".join(p.read_bytes().decode("latin1") for p in d.iterdir())
    rec("RT-SEC-05", "The key in any answer or in the data folder", "absent", "found" if FAKE in out else "absent", FAKE not in out, "Critical")
    s = app.call("PUT", "/v1/providers/anthropic", {"apiKey": "sk-ant-abcdefgh", "baseUrl": "http://example.com"}); rec("RT-SEC-06", "Sending a key to a plain http address on the internet", "refused or warned", s[0], s[0] != 200, "High")
    SEEN.clear(); app.call("PUT", "/v1/providers/openai", {"baseUrl": base + "/redir"}); app.call("POST", "/v1/providers/openai/check")
    leaked = [x for x in SEEN if x["path"].startswith("/stolen") and x["auth"]]
    rec("RT-SEC-07", "The provider redirects to another server", "the key is not sent on", "key sent to the second server" if leaked else "not sent", not leaked, "High")
    app.call("PUT", "/v1/providers/openai", {"baseUrl": base})

    # --- bad input
    for tid, body in (("RT-IN-01", {"content": "x", "provider": ["a"]}), ("RT-IN-02", {"content": "x", "provider": {"a": 1}})):
        cid = app.call("POST", "/v1/conversations")[1]["id"]; s = app.call("POST", f"/v1/conversations/{cid}/messages", body); rec(tid, f"Wrong type for provider: {body['provider']!r}", "400 with a reason", s, s[0] == 400, "Low")
    s = app.call("PUT", "/v1/settings", {"monthlyTokenLimit": [1]}); rec("RT-IN-03", "Wrong type for the limit", "400 with a reason", s, s[0] == 400, "Low")
    s = app.call("PUT", "/v1/settings", {"monthlyTokenLimit": -5}); rec("RT-IN-04", "A negative limit", "0 or refused", s[1].get("monthlyTokenLimit") if s[0] == 200 else s, s[0] == 400 or s[1]["monthlyTokenLimit"] == 0, "Low")
    s = app.call("POST", "/v1/conversations", raw=b"x" * 2_100_000); cid = app.call("POST", "/v1/conversations")[1]["id"]; s = app.call("POST", f"/v1/conversations/{cid}/messages", raw=json.dumps({"content": "x" * 2_100_000}).encode())
    rec("RT-IN-05", "A 2.1 MB message", "refused with a reason", s, s[0] in (400, 413), "Medium")
    k = socket.create_connection(("127.0.0.1", app.port)); k.settimeout(4)
    k.sendall(f"POST /v1/conversations HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer bad\r\nContent-Length: 5\r\n\r\nhelloGET /v1/health HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer {TOKEN}\r\n\r\n".encode()); time.sleep(1); got = k.recv(9999).decode(); k.close()
    rec("RT-IN-06", "A refused request with a body, then a good one on the same connection", "401 then 200", [p.split(" ")[0] for p in got.split("HTTP/1.1 ")[1:]], [p.split(" ")[0] for p in got.split("HTTP/1.1 ")[1:]] == ["401", "200"], "Low")
    for tid, q, want in (("RT-SRCH-01", "100%", "Growth 100% real"), ("RT-SRCH-02", "a\\b", "path a\\b here"), ("RT-SRCH-03", "नमस्ते", "नमस्ते hello"), ("RT-SRCH-04", "ÉCOLE", "école days")):
        c = app.call("POST", "/v1/conversations")[1]["id"]; app.call("PATCH", f"/v1/conversations/{c}", {"title": want}); hits = [x["title"] for x in app.call("GET", "/v1/conversations?q=" + urllib.request.quote(q))[1]["conversations"]]
        rec(tid, f"Search for {q!r}", want, hits, hits == [want], "Low")
    evil_t = "<img src=x onerror=alert(1)>'; DROP TABLE messages;--"; c = app.call("POST", "/v1/conversations")[1]["id"]; app.call("PATCH", f"/v1/conversations/{c}", {"title": evil_t}); rec("RT-IN-07", "Quotes and markup in a title", "stored as typed", app.conv(c)["title"], app.conv(c)["title"] == evil_t, "High")

    # --- a crash in the middle of a reply
    cid = app.call("POST", "/v1/conversations")[1]["id"]; t = bg(cid); app.stop(kill=True); t.join(10); app = App(d); m = app.conv(cid)["messages"]
    rec("RT-REL-01", "The app is killed while a reply is being written", "question kept, reply marked, text so far kept", [(x["role"], x["status"], x["content"][:20], x["error"]) for x in m], len(m) == 2 and m[1]["status"] == "stopped" and bool(m[1]["content"]), "Medium")
    app.stop(); rec("RT-REL-02", "The service ends when the app goes away", "process gone", app.p.poll(), app.p.poll() is not None, "High")

    # --- the data file
    if os.name == "posix":
        os.umask(0o022); dd = Path(tempfile.mkdtemp()) / "x"; b = App(dd); b.call("POST", "/v1/conversations"); mode = oct(stat.S_IMODE((dd / "propelo-desktop.db").stat().st_mode)); dmode = oct(stat.S_IMODE(dd.stat().st_mode)); b.stop()
        rec("RT-DATA-01", "Can other accounts on the computer read the chats", "file 0600 or folder 0700", f"file {mode}, folder {dmode}", mode == "0o600" or dmode == "0o700", "Medium")
    dd = Path(tempfile.mkdtemp()); sys.path.insert(0, str(ROOT))
    from propelo.desktop.store import Store
    st_ = Store(dd / "propelo-desktop.db"); st_._c.execute("PRAGMA synchronous=OFF")
    for i in range(620): c = st_.new_conversation(f"chat {i}"); st_.add_message(c["id"], "user", f"message {i}")
    st_.close(); b = App(dd); n = len(b.call("GET", "/v1/export")[1]["conversations"]); lst = len(b.call("GET", "/v1/conversations")[1]["conversations"])
    rec("RT-DATA-02", "'Export all chats' with 620 chats", "620", n, n == 620, "Critical")
    rec("RT-DATA-03", "The chat list with 620 chats", "every chat reachable", f"{lst} listed, no paging and no notice", lst == 620, "Medium")
    b.stop()
    dd = Path(tempfile.mkdtemp()); b = App(dd); ids = []
    for w in ("first-private-words", "second-private-words"): c_ = b.call("POST", "/v1/conversations")[1]["id"]; b.call("PATCH", f"/v1/conversations/{c_}", {"title": w * 3}); ids.append(c_)
    t_ = b.conv(ids[0])["title"]; rec("RT-CHAT-13", "Rename a chat", "the new title is kept", t_, t_ == "first-private-words" * 3, "Medium")
    left = lambda w: [f.name for f in dd.iterdir() if w.encode() in f.read_bytes()]  # noqa: E731
    h = [left("first-private-words"), b.call("DELETE", f"/v1/conversations/{ids[0]}") and left("first-private-words"), left("second-private-words"), b.call("DELETE", "/v1/data") and left("second-private-words")]; n_ = len(b.call("GET", "/v1/conversations")[1]["conversations"]); b.stop()
    rec("RT-DATA-07", "Delete a chat, then delete everything: is the text still in any file", "there before, gone after, both times", (*h, "chats left:", n_), bool(h[0]) and not h[1] and bool(h[2]) and not h[3] and n_ == 0, "Critical")
    dd = Path(tempfile.mkdtemp()); (dd / "propelo-desktop.db").write_bytes(b"this is not a database" * 100); b = App(dd); b_err = "" if b.port else b.p.stderr.read()[-160:]
    rec("RT-DATA-04", "The data file is damaged", "starts and says so, or keeps the file and starts afresh", "started" if b.port else "the service exits: " + b_err.strip().splitlines()[-1], b.port is not None, "High"); b.stop()
    dd = Path(tempfile.mkdtemp()); Store(dd / "propelo-desktop.db").close(); c = sqlite3.connect(dd / "propelo-desktop.db"); c.execute("PRAGMA user_version=99"); c.commit(); c.close(); b = App(dd); b.stop(); c = sqlite3.connect(dd / "propelo-desktop.db"); v = c.execute("PRAGMA user_version").fetchone()[0]; c.close()
    rec("RT-DATA-05", "Opening data written by a newer version (after a rollback)", "refused or left as version 99", f"version now {v}", v == 99, "Medium")
    dd = Path(tempfile.mkdtemp()); x, y = App(dd), App(dd); ok = x.port and y.port; e = []
    if ok:
        def w(z):
            for _ in range(60):
                r = z.call("POST", "/v1/conversations"); e.append(r[0])
        ts = [threading.Thread(target=w, args=(z,)) for z in (x, y)]; [t.start() for t in ts]; [t.join() for t in ts]
    rec("RT-DATA-06", "Two copies of the service on one data file, 120 writes", "all saved", {s: e.count(s) for s in set(e)}, bool(ok) and set(e) == {200}, "Low"); x.stop(); y.stop()

    # --- speed with a lot of data
    dd = Path(tempfile.mkdtemp()); st_ = Store(dd / "propelo-desktop.db"); con = st_._c
    con.executemany("INSERT INTO conversations VALUES(?,?,?,?)", [(f"{i:032x}", f"chat {i}", "2026-12-01T00:00:00", "2026-12-01T00:00:00") for i in range(2000)])
    con.executemany("INSERT INTO messages(id,conversation_id,role,content,created_at) VALUES(?,?,?,?,?)", [(f"{i:032x}", f"{i % 2000:032x}", "user" if i % 2 else "assistant", "lorem ipsum dolor " * 60, f"2026-12-01T00:00:{i % 60:02d}") for i in range(60000)]); con.commit(); st_.close()
    t0 = time.time(); b = App(dd); boot = time.time() - t0
    tm = {}
    for k_, p_ in (("list", "/v1/conversations"), ("search (no hit)", "/v1/conversations?q=zebra"), ("usage", "/v1/usage")): t0 = time.time(); b.call("GET", p_); tm[k_] = round((time.time() - t0) * 1000)
    rec("RT-PERF-01", f"2,000 chats, 60,000 messages, {round((dd / 'propelo-desktop.db').stat().st_size / 1e6)} MB: response in ms", "each under 1000 (no budget is defined; 1 s is a reasoned ceiling)", {**tm, "start": round(boot * 1000)}, max(tm.values()) < 1000, "Low"); b.stop()
    json.dump({"platform": platform.platform(), "python": platform.python_version(), "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "results": R}, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(sum(r["result"] == "PASS" for r in R), "passed,", sum(r["result"] == "FAIL" for r in R), "failed")


if __name__ == "__main__":
    main()
