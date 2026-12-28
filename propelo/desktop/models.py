"""One turn with a model that may ask for tools: what we send each provider, and what comes back, in one shape.

The model only ever proposes. Nothing here runs a tool; the engine does, after its gate. What a provider sent is kept
as it came (`raw`) and handed back untouched on the next turn, because some of them sign their own messages.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from ..llm import LLMError
from . import providers


@dataclass
class Call:
    id: str
    name: str
    args: dict | None           # None: what the model wrote could not be read as details


@dataclass
class Turn:
    text: str
    calls: list[Call]
    raw: object                 # the provider's own message, to send back
    usage: dict = field(default_factory=lambda: {"input": 0, "output": 0})
    cut: bool = False           # it ran out of room, so what it proposed may be half a sentence


def _out(name: str) -> str:     # providers allow letters, digits, _ and - in a name
    return name.replace(".", "__")


def _in(name: str) -> str:
    return str(name).replace("__", ".")


def _args(v) -> dict | None:
    if isinstance(v, str):
        try:
            v = json.loads(v or "{}")
        except ValueError:
            return None
    return v if isinstance(v, dict) else None


def ask(provider: str, key: str, base: str, model: str, system: str, history: list[dict], tools: list[dict], max_tokens: int = 2000, timeout: float = 90) -> Turn:
    """`history` is a list of {"user": text}, {"turn": Turn.raw} and {"results": [{"id", "name", "text", "error"}]}.
    `tools` is a list of {"name", "does", "schema"}."""
    asked, provider = provider, providers.wire(provider)
    base, schema = base.rstrip("/"), [{"name": _out(t["name"]), "description": t["does"], "schema": t["schema"]} for t in tools]
    if provider == "anthropic":
        msgs = []
        for h in history:
            msgs.append({"role": "user", "content": h["user"]} if "user" in h else {"role": "assistant", "content": h["turn"]} if "turn" in h else
                        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": r["id"], "content": r["text"], "is_error": bool(r.get("error"))} for r in h["results"]]})
        url, body = f"{base}/v1/messages", {"model": model, "max_tokens": max_tokens, "system": system, "messages": msgs,
                                            "tools": [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]} for t in schema]}
    elif provider in ("openai", "openrouter", "ollama"):
        msgs = [{"role": "system", "content": system}]
        for h in history:
            if "user" in h:
                msgs.append({"role": "user", "content": h["user"]})
            elif "turn" in h:
                msgs.append(h["turn"])
            else:
                msgs += [{"role": "tool", "content": r["text"], **({"tool_name": _out(r["name"])} if provider == "ollama" else {"tool_call_id": r["id"]})} for r in h["results"]]
        url = f"{base}/api/chat" if provider == "ollama" else f"{base}/chat/completions"
        body = {"model": model, "messages": msgs, "stream": False, "tools": [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["schema"]}} for t in schema]}
        if provider == "openai":
            body["max_completion_tokens"] = max_tokens
        elif provider == "openrouter":
            body["max_tokens"] = max_tokens
        else:
            body["options"] = {"num_predict": max_tokens}
    elif provider == "gemini":
        msgs = []
        for h in history:
            msgs.append({"role": "user", "parts": [{"text": h["user"]}]} if "user" in h else h["turn"] if "turn" in h else
                        {"role": "user", "parts": [{"functionResponse": {"name": _out(r["name"]), "response": {"error" if r.get("error") else "result": r["text"]}, **({"id": r["id"]} if r["id"] and not r["id"].startswith("n") else {})}} for r in h["results"]]})
        url = f"{base}/v1beta/models/{urllib.parse.quote(model, safe='')}:generateContent"
        body = {"contents": msgs, "systemInstruction": {"parts": [{"text": system}]}, "generationConfig": {"maxOutputTokens": max_tokens},
                "tools": [{"functionDeclarations": [{"name": t["name"], "description": t["description"], "parameters": t["schema"]} for t in schema]}]}
    else:
        raise LLMError(f"Unknown provider {provider!r}.")
    if not schema:
        body.pop("tools")
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json", "User-Agent": "propelo-desktop", **providers._headers(asked, key)})
    try:
        with providers._open(req, timeout=timeout) as r:
            d = json.loads(r.read(20_000_000).decode("utf-8"))
        return _read(provider, d)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        if isinstance(e, LLMError):
            raise
        raise providers._fail(e) from None


def _read(provider: str, d: dict) -> Turn:
    if provider == "anthropic":
        c, u = d["content"], d.get("usage") or {}
        return Turn("".join(b.get("text", "") for b in c if b["type"] == "text"), [Call(b["id"], _in(b["name"]), _args(b.get("input"))) for b in c if b["type"] == "tool_use"], c,
                    {"input": u.get("input_tokens") or 0, "output": u.get("output_tokens") or 0}, d.get("stop_reason") == "max_tokens")
    if provider == "gemini":
        if (why := (d.get("promptFeedback") or {}).get("blockReason")):
            raise LLMError(f"The provider wouldn't answer this ({why}).")
        c, u = d["candidates"][0], d.get("usageMetadata") or {}
        msg = c.get("content") or {"role": "model", "parts": []}
        parts = msg.get("parts") or []
        return Turn("".join(p.get("text", "") for p in parts if not p.get("thought")), [Call(p["functionCall"].get("id") or f"n{i}", _in(p["functionCall"]["name"]), _args(p["functionCall"].get("args") or {})) for i, p in enumerate(parts) if "functionCall" in p], msg,
                    {"input": u.get("promptTokenCount") or 0, "output": (u.get("candidatesTokenCount") or 0) + (u.get("thoughtsTokenCount") or 0)}, c.get("finishReason") == "MAX_TOKENS")
    if d.get("error"):
        raise LLMError(str((d["error"] or {}).get("message") if isinstance(d["error"], dict) else d["error"])[:400])
    m = d["message"] if provider == "ollama" else d["choices"][0]["message"]
    why = d.get("done_reason") if provider == "ollama" else d["choices"][0].get("finish_reason")
    u = d.get("usage") or {"prompt_tokens": d.get("prompt_eval_count"), "completion_tokens": d.get("eval_count")}
    return Turn(m.get("content") or "", [Call(c.get("id") or f"n{i}", _in(c["function"]["name"]), _args(c["function"].get("arguments"))) for i, c in enumerate(m.get("tool_calls") or [])], m,
                {"input": u.get("prompt_tokens") or 0, "output": u.get("completion_tokens") or 0}, why == "length")
