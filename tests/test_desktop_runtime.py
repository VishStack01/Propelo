"""Propelo Desktop's local runtime: the token gate, provider setup, streamed chat, Stop, limits and deletion.

The AI providers are played by a small local server that speaks each provider's real streaming format, so the
parsing, retry and cancel paths run for real without an account or a cost.
"""

import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from propelo.desktop import keys as keystore
from propelo.desktop import providers, runtime
from propelo.desktop.store import NewerData, Store
from propelo.llm import LLMError

TOKEN = "t" * 40


class Upstream(BaseHTTPRequestHandler):
    """Anthropic, OpenAI-style, Gemini and Ollama in one: enough of each to stream 'Hello there' with token counts."""
    fail_first = 0        # how many chat requests to refuse with 503 before answering
    slow = 0.0            # seconds between pieces
    seen: list = []

    def log_message(self, *a):
        pass

    def _send(self, status, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        key = self.headers.get("x-api-key") or self.headers.get("x-goog-api-key") or (self.headers.get("Authorization") or "").removeprefix("Bearer ")
        if self.path.startswith("/api/tags"):
            return self._send(200, {"models": [{"name": "llama3.1:8b"}]})
        if key != "good-key-1234":
            return self._send(401, {"error": {"message": "invalid key"}})
        if self.path.startswith("/v1beta/models"):
            return self._send(200, {"models": [{"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]}, {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]}]})
        if self.path.startswith("/key"):
            return self._send(200, {"data": {}})
        return self._send(200, {"data": [{"id": "model-b"}, {"id": "model-a"}]})

    def do_POST(self):
        cls = type(self)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        cls.seen.append((self.path, body))
        if cls.fail_first > 0:
            cls.fail_first -= 1
            return self._send(503, {"error": {"message": "overloaded"}})
        self.send_response(200)
        self.end_headers()

        def w(s):
            self.wfile.write(s.encode())
            self.wfile.flush()
            time.sleep(cls.slow)
        try:
            if self.path == "/v1/messages":
                w('event: message_start\ndata: {"type":"message_start","message":{"usage":{"input_tokens":11}}}\n\n')
                for t in ("Hello", " there"):
                    w('data: ' + json.dumps({"type": "content_block_delta", "delta": {"type": "text_delta", "text": t}}) + "\n\n")
                w('data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":2}}\n\ndata: {"type":"message_stop"}\n\n')
            elif self.path == "/chat/completions":
                for t in ("Hello", " there"):
                    w("data: " + json.dumps({"choices": [{"delta": {"content": t}}]}) + "\n\n")
                w('data: {"choices":[],"usage":{"prompt_tokens":11,"completion_tokens":2}}\n\ndata: [DONE]\n\n')
            elif "streamGenerateContent" in self.path:
                for t in ("Hello", " there"):
                    w("data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": t}]}}], "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 2}}) + "\n\n")
                w('data: {"candidates":[{"finishReason":"STOP"}]}\n\n')
            elif self.path == "/api/chat":
                for t in ("Hello", " there"):
                    w(json.dumps({"message": {"content": t}, "done": False}) + "\n")
                w(json.dumps({"message": {"content": ""}, "done": True, "prompt_eval_count": 11, "eval_count": 2}) + "\n")
        except (BrokenPipeError, ConnectionResetError):
            pass


@pytest.fixture()
def world(tmp_path):
    Upstream.fail_first, Upstream.slow, Upstream.seen = 0, 0.0, []
    up = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=up.serve_forever, daemon=True).start()
    srv, rt = runtime.serve(str(tmp_path), TOKEN, keys=keystore.MemoryKeys(), announce=False)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base, upstream = f"http://127.0.0.1:{srv.server_address[1]}", f"http://127.0.0.1:{up.server_address[1]}"

    def call(method, path, body=None, token=TOKEN, host=None, raw=False):
        req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", **({"Host": host} if host else {})})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read().decode()
                return r.status, (data if raw else json.loads(data))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode() or "{}")

    def events(raw):
        out = []
        for block in raw.strip().split("\n\n"):
            name = next(x[7:] for x in block.split("\n") if x.startswith("event: "))
            out.append((name, json.loads(next(x[6:] for x in block.split("\n") if x.startswith("data: ")))))
        return out

    def setup(pid, model="model-a"):
        call("PUT", f"/v1/providers/{pid}", {"baseUrl": upstream, **({"apiKey": "good-key-1234"} if providers.PROVIDERS[pid]["needsKey"] else {})})
        st, p = call("POST", f"/v1/providers/{pid}/check")
        assert st == 200, p
        call("PUT", f"/v1/providers/{pid}", {"model": model})
        call("PUT", "/v1/settings", {"defaultProvider": pid})

    yield type("W", (), {"call": staticmethod(call), "events": staticmethod(events), "setup": staticmethod(setup), "rt": rt, "upstream": upstream, "tmp": tmp_path})
    srv.shutdown()
    up.shutdown()
    rt.store.close()


def test_nothing_answers_without_the_launch_token(world):
    assert world.call("GET", "/v1/health")[0] == 200
    assert world.call("GET", "/v1/health", token="wrong")[0] == 401
    assert world.call("GET", "/v1/conversations", token="")[0] == 401
    assert world.call("GET", "/v1/health", host="evil.example")[0] == 403          # DNS rebinding
    assert world.call("OPTIONS", "/v1/health")[0] == 403                             # no cross-origin preflight
    assert world.call("GET", "/")[0] == 404                                          # no pages unless asked to serve them


def test_a_key_is_checked_for_free_and_never_shown_again(world):
    st, p = world.call("PUT", "/v1/providers/anthropic", {"apiKey": "bad-key-0000", "baseUrl": world.upstream})
    assert st == 200 and p["keySaved"] and p["keyHint"] == "…0000" and "bad-key" not in json.dumps(p)
    st, err = world.call("POST", "/v1/providers/anthropic/check")
    assert st == 502 and "Check your API key" in err["error"]
    world.call("PUT", "/v1/providers/anthropic", {"apiKey": "good-key-1234"})
    st, p = world.call("POST", "/v1/providers/anthropic/check")
    assert st == 200 and p["models"] == ["model-a", "model-b"] and p["ready"]
    assert Upstream.seen == []                                                       # the check sent no chat, so spent no tokens
    everything = json.dumps([world.call("GET", "/v1/providers")[1], world.call("GET", "/v1/settings")[1], world.call("GET", "/v1/export")[1]])
    assert "good-key-1234" not in everything
    assert "good-key-1234" not in (world.tmp / "propelo-desktop.db").read_bytes().decode("latin-1")   # not in the file either
    assert world.call("PUT", "/v1/providers/openai", {"apiKey": "has space"})[0] == 400
    assert world.call("DELETE", "/v1/providers/anthropic/key")[1]["keySaved"] is False


@pytest.mark.parametrize("pid,path", [("anthropic", "/v1/messages"), ("openai", "/chat/completions"), ("openrouter", "/chat/completions"),
                                      ("gemini", "streamGenerateContent"), ("ollama", "/api/chat")])
def test_chat_streams_from_every_provider(world, pid, path):
    world.setup(pid, "llama3.1:8b" if pid == "ollama" else "gemini-x" if pid == "gemini" else "model-a")
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    st, raw = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "Say hello"}, raw=True)
    ev = world.events(raw)
    assert st == 200 and ev[0][0] == "start" and ev[0][1]["provider"] == pid
    assert "".join(d["text"] for n, d in ev if n == "delta") == "Hello there"
    assert ev[-1] == ("done", {"messageId": ev[0][1]["messageId"], "status": "done", "error": "", "inputTokens": 11, "outputTokens": 2})
    assert path in Upstream.seen[-1][0]
    conv = world.call("GET", f"/v1/conversations/{cid}")[1]
    assert conv["title"] == "Say hello" and [m["content"] for m in conv["messages"]] == ["Say hello", "Hello there"]
    assert world.call("GET", "/v1/usage")[1]["inputTokens"] == 11
    # The next turn carries the whole chat, and a search finds it.
    world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "Again"}, raw=True)
    sent = json.dumps(Upstream.seen[-1][1])
    assert "Say hello" in sent and "Hello there" in sent and "Again" in sent
    assert [c["id"] for c in world.call("GET", "/v1/conversations?q=hello+there")[1]["conversations"]] == [cid]


def test_a_passing_failure_is_retried_once_on_the_same_model_and_a_lasting_one_is_reported(world):
    world.setup("openai")
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    Upstream.fail_first = 1
    ev = world.events(world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "hi"}, raw=True)[1])
    assert [n for n, _ in ev].count("retry") == 1 and ev[-1][1]["status"] == "done"
    assert {b["model"] for _, b in Upstream.seen} == {"model-a"}                    # never a different model
    Upstream.fail_first = 5
    ev = world.events(world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "hi again"}, raw=True)[1])
    assert ev[-1][1]["status"] == "error" and "HTTP 503" in ev[-1][1]["error"]
    last = world.call("GET", f"/v1/conversations/{cid}")[1]["messages"][-1]
    assert last["status"] == "error" and last["content"] == ""
    Upstream.fail_first = 0                          # "Try again" replaces the failed attempt
    world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "hi again"}, raw=True)
    ms = world.call("GET", f"/v1/conversations/{cid}")[1]["messages"]
    assert [(m["role"], m["status"]) for m in ms] == [("user", "done"), ("assistant", "done")] * 2 and ms[2]["content"] == "hi again"


def test_stop_ends_the_reply_at_once_and_keeps_what_arrived(world):
    world.setup("anthropic")
    Upstream.slow = 1.0
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    got = {}

    def run():
        got["raw"] = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "long one"}, raw=True)[1]
    t = threading.Thread(target=run)
    t.start()
    deadline = time.time() + 10
    while time.time() < deadline and not world.rt.live:
        time.sleep(0.02)
    mid = next(iter(world.rt.live))
    time.sleep(1.3)                                  # "Hello" has arrived, " there" has not
    t0 = time.time()
    assert world.call("POST", f"/v1/messages/{mid}/cancel")[1]["ok"] is True
    t.join(5)
    assert time.time() - t0 < 1.0                    # not after the next piece, now
    ev = world.events(got["raw"])
    assert ev[-1][1]["status"] == "stopped"
    last = world.call("GET", f"/v1/conversations/{cid}")[1]["messages"][-1]
    assert last["status"] == "stopped" and last["content"].startswith("Hello") and "there" not in last["content"]
    assert world.call("POST", f"/v1/messages/{mid}/cancel")[1]["ok"] is False        # nothing left to stop


def test_the_monthly_limit_the_user_set_is_kept_and_nothing_is_sent_past_it(world):
    world.setup("openai")
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    world.call("PUT", "/v1/settings", {"monthlyTokenLimit": 10})
    assert world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "one"}, raw=True)[0] == 200   # 13 tokens used
    n = len(Upstream.seen)
    st, err = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "two"})
    assert st == 402 and err["code"] == "limit" and len(Upstream.seen) == n


def test_no_provider_means_a_clear_refusal_not_a_guess(world):
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    st, err = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "hi"})
    assert st == 409 and err["code"] == "no_provider"
    assert world.call("GET", "/v1/settings")[1]["defaultProvider"] == ""


def test_chats_survive_a_restart_and_delete_everything_removes_them_and_the_keys(world, tmp_path):
    world.setup("openai")
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "remember me"}, raw=True)
    world.rt.store._q("UPDATE messages SET status='streaming' WHERE role='assistant'")   # as if the app died mid-reply
    srv2, rt2 = runtime.serve(str(tmp_path), TOKEN, keys=world.rt.keys, announce=False)
    try:
        conv = rt2.store.conversation(cid)
        assert conv["messages"][0]["content"] == "remember me" and conv["messages"][1]["status"] == "stopped"
    finally:
        srv2.server_close()
        rt2.store.close()
    assert world.call("DELETE", "/v1/data")[1] == {"ok": True}
    assert world.call("GET", "/v1/conversations")[1]["conversations"] == []
    assert world.rt.keys.get("openai") == "" and world.call("GET", "/v1/providers")[1]["providers"][1]["keySaved"] is False


def test_update_check_reads_only_desktop_releases():
    rels = [{"tag_name": "v2.16.2"}, {"tag_name": "desktop-v99.0.0", "html_url": "https://example.test/r"}, {"tag_name": "desktop-v100.0.0", "prerelease": True}]
    u = runtime.check_update(lambda: rels)
    assert u["available"] and u["latest"] == "99.0.0" and u["url"] == "https://example.test/r"
    assert runtime.check_update(lambda: [{"tag_name": "v2.16.2"}])["available"] is False
    assert "Couldn't check" in runtime.check_update(lambda: (_ for _ in ()).throw(OSError("offline")))["note"]


def test_the_runtime_announces_itself_and_stops_with_its_parent(tmp_path):
    import os
    import subprocess
    import sys
    p = subprocess.Popen([sys.executable, "-m", "propelo.desktop", "--data-dir", str(tmp_path), "--ephemeral-keys"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         env={**os.environ, "PROPELO_DESKTOP_TOKEN": TOKEN}, text=True)
    try:
        line = p.stdout.readline()
        assert line.startswith("PROPELO_RUNTIME ")
        port = json.loads(line.split(" ", 1)[1])["port"]
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/health", headers={"Authorization": f"Bearer {TOKEN}"})
        assert json.loads(urllib.request.urlopen(req, timeout=5).read())["ok"] is True
        p.stdin.close()                              # the shell is gone
        assert p.wait(5) == 0                        # so is the runtime: nothing is left running
    finally:
        if p.poll() is None:
            p.kill()
    noenv = subprocess.run([sys.executable, "-m", "propelo.desktop", "--data-dir", str(tmp_path)], capture_output=True, text=True,
                           env={k: v for k, v in os.environ.items() if k != "PROPELO_DESKTOP_TOKEN"}, timeout=20)
    assert noenv.returncode == 2 and "TOKEN is missing" in noenv.stderr


def test_the_development_page_server_hands_out_only_its_own_listed_pages(tmp_path):
    ui = tmp_path / "ui"
    ui.mkdir()
    (ui / "index.html").write_text("<p>hello</p>")
    (ui / "notes.txt").write_text("not a page")
    (tmp_path / "secret.html").write_text("outside")
    srv, _rt = runtime.serve(str(tmp_path / "data"), TOKEN, ui_dir=str(ui), keys=keystore.MemoryKeys(), announce=False)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        import http.client

        def get(path):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
            c.request("GET", path)                    # sent exactly as written: no client-side tidying of ".."
            r = c.getresponse()
            body = r.read()
            c.close()
            return r.status, body
        assert get("/") == (200, b"<p>hello</p>") and get("/index.html")[0] == 200
        for path in ("/../secret.html", "/..%2fsecret.html", "/%2e%2e/secret.html", "/notes.txt", "//etc/passwd", "/ui/../../secret.html", "/index.html%0d%0aX:y"):
            assert get(path)[0] == 404, path
    finally:
        srv.shutdown()


# ---------------------------------------------------------------- found by the 23 December 2026 audit
def test_every_chat_is_listed_and_exported_and_search_finds_what_was_typed(tmp_path):
    s = Store(tmp_path / "a.db")
    for i in range(620):
        s.new_conversation(f"chat {i}")
    assert len(s.export_all()["conversations"]) == 620 and len(s.conversations()) == 620
    for title in ("path a\\b here", "école days", "100% real"):
        s.new_conversation(title)
    assert [[c["title"] for c in s.conversations(q)] for q in ("a\\b", "ÉCOLE", "100%")] == [["path a\\b here"], ["école days"], ["100% real"]]
    s.close()


def test_deleted_text_is_gone_from_the_disk(tmp_path):
    s = Store(tmp_path / "a.db")
    for word in ("one-private-thing", "another-private-thing"):
        c = s.new_conversation(word)
        s.add_message(c["id"], "user", word * 50)
    def left(word):
        return [f.name for f in tmp_path.iterdir() if word.encode() in f.read_bytes()]
    s.delete_conversation(c["id"])
    assert left("another-private-thing") == [] and left("one-private-thing")
    s.delete_everything()
    assert left("one-private-thing") == []
    s.close()


def test_a_damaged_file_is_kept_and_the_app_still_opens_and_newer_data_is_left_alone(tmp_path):
    f = tmp_path / "a.db"
    f.write_bytes(b"this is not a database" * 100)
    s = Store(f)
    assert s.conversations() == [] and Path(s.damaged_copy).read_bytes().startswith(b"this is not")
    s._c.execute("PRAGMA user_version=99")
    s.close()
    with pytest.raises(NewerData):
        Store(f)
    c = sqlite3.connect(f)
    assert c.execute("PRAGMA user_version").fetchone()[0] == 99
    c.close()


def test_usage_survives_deleting_a_chat_and_old_files_carry_theirs_over(tmp_path):
    f = tmp_path / "a.db"
    s = Store(f)
    c = s.new_conversation("x")
    m = s.add_message(c["id"], "assistant", "", "streaming", "openai", "m")
    s.finish_message(m["id"], "hi", "done", "", 100, 20, "openai", "m")
    s._c.executescript("DROP TABLE usage; PRAGMA user_version=1;")   # what version 1 wrote
    s.close()
    s = Store(f)
    assert (s.usage_this_month()["inputTokens"], s.usage_this_month()["replies"]) == (100, 1)
    s.delete_conversation(c["id"])
    assert s.usage_this_month()["outputTokens"] == 20
    s.close()


@pytest.mark.skipif(os.name != "posix", reason="Windows keeps the folder private through the profile's own permissions")
def test_chats_are_private_to_this_account(tmp_path):
    s = Store(tmp_path / "d" / "a.db")
    assert oct((tmp_path / "d").stat().st_mode & 0o777) == "0o700" and oct((tmp_path / "d" / "a.db").stat().st_mode & 0o777) == "0o600"
    s.close()


def test_a_key_never_travels_in_the_clear_or_to_another_server():
    ok = ("https://api.example.com/v1", "http://127.0.0.1:1", "http://localhost:1", "http://192.168.1.5:8000", "http://nas.local", "http://[::1]:1")
    bad = ("http://example.com", "http://8.8.8.8/v1", "http://127.0.0.1.example.com")
    assert [providers.safe_address(u) for u in ok] == [True] * len(ok) and [providers.safe_address(u) for u in bad] == [False] * len(bad)
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/elsewhere")
            self.end_headers()

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with pytest.raises(LLMError, match="didn't follow"):
        providers.list_models("openai", "good-key-1234", f"http://127.0.0.1:{srv.server_address[1]}")
    assert seen == ["/models"]
    srv.shutdown()


def test_wrong_types_get_an_answer_and_a_refused_address_saves_nothing(world):
    world.setup("openai")
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    assert world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "x", "provider": ["a"]})[0] == 400
    assert world.call("PUT", "/v1/settings", {"monthlyTokenLimit": [1]})[0] == 400
    assert world.call("PUT", "/v1/providers/gemini", {"apiKey": "good-key-1234", "baseUrl": "http://example.com"})[0] == 400
    assert next(p for p in world.call("GET", "/v1/providers")[1]["providers"] if p["id"] == "gemini")["keySaved"] is False
    assert world.call("POST", "/v1/providers/gemini/check")[1]["error"] == "Paste your API key first."
