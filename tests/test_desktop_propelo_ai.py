"""Propelo's own AI, as a person gets it: it comes with the account, it is the only AI in the app, and nobody types a key.
The account service is a stand-in that answers like service/src/ai.ts does: Anthropic's own shapes, passed on."""

import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from propelo.desktop import keys as keystore
from propelo.desktop import models, providers, runtime

TOKEN, KEY = "t" * 40, "a" * 64


class Service:
    def __init__(self):
        self.asked, self.refuse, me = [], "", self
        self.share = {"on": True, "used": 42, "left": True, "renews": False}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.headers.get("Authorization") != "Bearer " + KEY:
                    return self._json(401, {"error": "Sign in first."})
                self._json(200, {"email": "maya@example.com", "plan": "free", "until": None, "onSale": {"pro": False, "ultra": False},
                                 "allowance": {"applications": {"free": 6, "used": 0, "left": 6}, "ai": me.share}, "places": []})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                me.asked.append((self.path, body, dict(self.headers)))
                if self.headers.get("Authorization") != "Bearer " + KEY:
                    return self._json(401, {"error": "Sign in first."})
                if self.path != "/api/ai/v1/messages":
                    return self._json(404, {"error": "There is nothing at this address."})
                if me.refuse:
                    return self._json(402, {"error": me.refuse})
                if not body.get("stream"):
                    return self._json(200, {"content": [{"type": "tool_use", "id": "1", "name": "answer", "input": {"answer": "38,000 GBP a year", "why": "An estimate.", "need": ""}}],
                                            "usage": {"input_tokens": 700, "output_tokens": 40}, "stop_reason": "tool_use"})
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for line in ('event: message_start\ndata: {"type":"message_start","message":{"usage":{"input_tokens":11}}}\n\n',
                             'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hello there"}}\n\n',
                             'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":2}}\n\ndata: {"type":"message_stop"}\n\n'):
                    self.wfile.write(line.encode())
                    self.wfile.flush()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}"


@pytest.fixture()
def world(tmp_path, monkeypatch):
    service = Service()
    monkeypatch.delenv("PROPELO_OWN_KEYS")                       # as a person has it
    monkeypatch.setenv("PROPELO_ACCOUNT_SITE", service.url)
    srv, rt = runtime.serve(str(tmp_path), TOKEN, keys=keystore.MemoryKeys(), announce=False)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(method, path, body=None, raw=False):
        req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read().decode()
                return r.status, (data if raw else json.loads(data))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode() or "{}")
    yield type("W", (), {"call": staticmethod(call), "rt": rt, "service": service})
    srv.shutdown()
    service.srv.shutdown()
    rt.store.close()


def test_propelo_ai_is_the_only_ai_and_nobody_types_a_key(world):
    rt = world.rt
    st, got = world.call("GET", "/v1/providers")
    assert st == 200 and [(p["id"], p["name"], p["ready"]) for p in got["providers"]] == [("propelo", "Propelo AI", False)]
    assert world.call("GET", "/v1/settings")[1]["defaultProvider"] == "propelo" and world.call("GET", "/v1/settings")[1]["ownKeys"] is False
    for pid in ("anthropic", "openai", "ollama", "propelo"):                            # there is nowhere to put a key of one's own
        assert world.call("PUT", f"/v1/providers/{pid}", {"apiKey": "sk-own-key-1234", "baseUrl": "https://example.com"})[0] == 404
        assert world.call("POST", f"/v1/providers/{pid}/check")[0] == 404
    assert rt.keys.get("anthropic") == "" and world.call("PUT", "/v1/settings", {"defaultProvider": "openai"})[1]["defaultProvider"] == "propelo"

    # Without an account there is no AI, and the app says where to get it.
    with pytest.raises(ValueError, match="Sign in to use Propelo's AI. It's in Settings, under Account."):
        rt.ai()
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    st, err = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "Say hello"})
    assert (st, err["error"], err["code"]) == (409, "Sign in to use Propelo's AI. It's in Settings, under Account.", "no_provider")
    assert world.service.asked == []

    rt.keys.set("account", KEY)                                                         # what signing in leaves on this computer
    c = rt.ai()
    assert c == {"provider": "propelo", "key": KEY, "base": world.service.url + "/api/ai", "model": "propelo-steps", "writing": "propelo-writing"}
    assert KEY not in json.dumps([world.call("GET", "/v1/providers")[1], world.call("GET", "/v1/settings")[1]])
    assert rt.account.refresh()["ai"] == {"on": True, "used": 42, "left": True, "renews": False}


def test_a_chat_and_a_step_go_through_the_account_service_and_its_words_reach_the_person(world):
    rt = world.rt
    rt.keys.set("account", KEY)
    cid = world.call("POST", "/v1/conversations")[1]["id"]
    st, raw = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "Say hello", "provider": "openai", "model": "gpt-own"}, raw=True)
    assert st == 200 and "Hello there" in raw
    path, body, headers = world.service.asked[-1]
    assert path == "/api/ai/v1/messages" and body["model"] == "propelo-steps" and body["stream"] is True
    assert headers["Authorization"] == "Bearer " + KEY and "x-api-key" not in {k.lower() for k in headers}
    m = world.call("GET", f"/v1/conversations/{cid}")[1]["messages"][-1]
    assert (m["content"], m["provider"], m["model"]) == ("Hello there", "propelo", "propelo-steps")

    # A step of a task, the way the agent and the answers ask: one question, a tool to answer with.
    c = rt.ai()
    t = models.ask(c["provider"], c["key"], c["base"], c["writing"], "Write it.", [{"user": "What pay?"}], [{"name": "answer", "does": "Hand it over.", "schema": {"type": "object"}}])
    assert t.calls[0].args["answer"] == "38,000 GBP a year" and t.usage == {"input": 700, "output": 40}
    assert world.service.asked[-1][1]["model"] == "propelo-writing" and world.service.asked[-1][1].get("stream") is None

    # When the plan's AI is used up, the service's own words are what the person reads.
    world.service.refuse = "You've used the AI that comes free. A pass gives you more every month."
    with pytest.raises(Exception, match="^You've used the AI that comes free. A pass gives you more every month.$"):
        models.ask(c["provider"], c["key"], c["base"], c["model"], "s", [{"user": "x"}], [])
    st, raw = world.call("POST", f"/v1/conversations/{cid}/messages", {"content": "Again"}, raw=True)
    assert "You've used the AI that comes free. A pass gives you more every month." in raw and "API key" not in raw


def test_propelo_ai_speaks_anthropics_language_with_the_accounts_key():
    assert providers.wire("propelo") == "anthropic" and providers.wire("openai") == "openai"
    assert providers._headers("propelo", "k") == {"Authorization": "Bearer k", "anthropic-version": "2023-06-01"}
