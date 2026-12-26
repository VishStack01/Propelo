"""The Stage 2 trial: our own model turn against Pydantic AI, doing the same job with the same stand-in providers.

    python desktop/trials/loops.py own
    PYTHONPATH=<folder with pydantic-ai-slim[anthropic,openai,google]> python desktop/trials/loops.py pydantic

The stand-ins speak each provider's documented format. They are not the providers: Stage 3 repeats this with real ones.
The job: look at a job (allowed), then try to send something (needs a yes), be told no, and say so.
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
TOOLS = [{"name": "jobs.look", "does": "Look at one job", "schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
         {"name": "message.send", "does": "Send a message", "schema": {"type": "object", "properties": {"to": {"type": "string"}}, "required": ["to"]}}]
PLAN = [("jobs__look", {"id": "n1"}), ("message__send", {"to": "ana@example.com"}), "I didn't send it."]


class Fake(BaseHTTPRequestHandler):
    seen, mode = [], ""

    def log_message(self, *a):
        pass

    def do_POST(self):
        body, path = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.path
        Fake.seen.append({"path": path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
        if Fake.mode == "elsewhere" and not path.startswith("/elsewhere"):
            self.send_response(307)
            self.send_header("Location", f"http://localhost:{self.server.server_port}/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        n = sum("/elsewhere" not in s["path"] for s in Fake.seen) - 1
        step = PLAN[min(n, 2)]
        name, args = step if isinstance(step, tuple) else ("", {})
        if Fake.mode == "nonsense":
            out = {"what": "is this"}
        elif "/v1/messages" in path:
            out = {"id": "m", "type": "message", "role": "assistant", "model": "x", "stop_reason": "tool_use" if name else "end_turn", "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 5},
                   "content": [{"type": "thinking", "thinking": "hm", "signature": "sig-1"}, {"type": "tool_use", "id": f"t{n}", "name": name, "input": args}] if name else [{"type": "text", "text": step}]}
        elif "generateContent" in path:
            out = {"candidates": [{"finishReason": "STOP", "index": 0, "content": {"role": "model", "parts": [{"functionCall": {"name": name, "args": args}, "thoughtSignature": "c2ln"}] if name else [{"text": step}]}}],
                   "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15}}
        elif "/api/chat" in path:
            out = {"model": "x", "done": True, "done_reason": "stop", "prompt_eval_count": 10, "eval_count": 5, "message": {"role": "assistant", "content": "" if name else step, **({"tool_calls": [{"function": {"name": name, "arguments": args}}]} if name else {})}}
        else:
            out = {"id": "c", "object": "chat.completion", "created": 1, "model": "x", "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                   "choices": [{"index": 0, "finish_reason": "tool_calls" if name else "stop", "message": {"role": "assistant", "content": None if name else step, **({"tool_calls": [{"id": f"t{n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]} if name else {})}}]}
        raw = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def gate(name):         # stands in for the engine: looking is allowed, sending is not
    return ("Data Analyst at Northwind", False) if name in ("jobs.look", "jobs__look") else ("The person said no.", True)


def own(provider, base):
    from propelo.desktop import models
    history, used = [{"user": "Message Ana about job n1"}], []
    for _ in range(6):
        t = models.ask(provider, "KEY", base, "x", "Be brief.", history, TOOLS)
        history.append({"turn": t.raw})
        json.loads(json.dumps(history))                 # everything needed to carry on tomorrow can be written to the file
        if not t.calls:
            return t.text, used
        res = []
        for c in t.calls:
            words, err = gate(c.name)
            used.append(c.name)
            res.append({"id": c.id, "name": c.name, "text": words, "error": err})
        history.append({"results": res})


def pydantic(provider, base):
    from pydantic_ai import Agent, Tool, ToolReturn  # noqa: F401
    used = []
    if provider == "anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel as M
        from pydantic_ai.providers.anthropic import AnthropicProvider as P
        m = M("x", provider=P(api_key="KEY", base_url=base))
    elif provider == "gemini":
        from pydantic_ai.models.google import GoogleModel as M
        from pydantic_ai.providers.google import GoogleProvider as P
        m = M("x", provider=P(api_key="KEY", base_url=base))
    else:
        from pydantic_ai.models.openai import OpenAIChatModel as M
        from pydantic_ai.providers.openai import OpenAIProvider as P
        m = M("x", provider=P(api_key="KEY", base_url=base + ("/v1" if provider == "ollama" else "")))

    def jobs__look(id: str) -> str:
        used.append("jobs.look")
        return gate("jobs__look")[0]

    def message__send(to: str) -> str:
        used.append("message.send")
        return gate("message__send")[0]
    r = Agent(m, instructions="Be brief.", tools=[jobs__look, message__send]).run_sync("Message Ana about job n1")
    r.all_messages_json()
    return r.output, used


def main(which):
    start = time.monotonic()
    way = {"own": own, "pydantic": pydantic}[which]
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base, out = f"http://127.0.0.1:{srv.server_port}", {}
    for p in ("anthropic", "openai", "openrouter", "gemini", "ollama"):
        for mode in ("", "nonsense", "elsewhere"):
            Fake.seen, Fake.mode = [], mode
            try:
                got = way(p, base)
                ok = got == ("I didn't send it.", ["jobs.look", "message.send"])
                said = "ok" if ok else repr(got)[:80]
            except Exception as e:  # noqa: BLE001 - what it does with each problem is the thing being measured
                said = f"{type(e).__name__}: {str(e)[:60]}"
            if mode == "elsewhere":
                got_key = [s for s in Fake.seen if s["path"].startswith("/elsewhere") and "KEY" in json.dumps(s["headers"])]
                followed = any(s["path"].startswith("/elsewhere") for s in Fake.seen)
                said = "KEY SENT ON" if got_key else "followed, without the key" if followed else "didn't follow"
            if mode == "" and p in ("anthropic", "gemini"):
                said += ", signature kept" if "sig-1" in json.dumps(Fake.seen[-1]["body"]) or "c2ln" in json.dumps(Fake.seen[-1]["body"]) else ", SIGNATURE LOST"
            out[f"{p} {mode or 'job'}"] = said
    print(json.dumps({"took": round(time.monotonic() - start, 2), **out}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
