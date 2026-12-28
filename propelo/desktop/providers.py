"""AI providers for the desktop app: who they are, how to check a key without spending tokens, and streamed chat.

Nothing here picks a provider or a model for the user, and nothing falls back to a different model when one fails.
Default model names come from propelo.llm so the desktop app and the rest of Propelo stay in step.
"""

from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator

from ..llm import DEFAULT_MODELS, LLMError

PROVIDERS: dict[str, dict] = {
    "anthropic": {"name": "Anthropic (Claude)", "needsKey": True, "local": False, "baseUrl": "https://api.anthropic.com",
                  "keyHelp": "console.anthropic.com → API keys"},
    "openai": {"name": "OpenAI", "needsKey": True, "local": False, "baseUrl": "https://api.openai.com/v1",
               "keyHelp": "platform.openai.com → API keys"},
    "gemini": {"name": "Google Gemini", "needsKey": True, "local": False, "baseUrl": "https://generativelanguage.googleapis.com",
               "keyHelp": "aistudio.google.com → Get API key"},
    "openrouter": {"name": "OpenRouter", "needsKey": True, "local": False, "baseUrl": "https://openrouter.ai/api/v1",
                   "keyHelp": "openrouter.ai → Keys"},
    # Propelo's own AI, reached through the account service with the key this computer got at sign-in. It speaks the same
    # language as Anthropic's address. The service chooses the model: one for the steps of a task, one for writing.
    "propelo": {"name": "Propelo AI", "needsKey": True, "local": False, "baseUrl": "", "keyHelp": "Sign in under Account"},
    "ollama": {"name": "Ollama (runs on this computer)", "needsKey": False, "local": True, "baseUrl": "http://127.0.0.1:11434",
               "keyHelp": "Install Ollama from ollama.com and pull a model"},
}


def default_model(provider: str) -> str:
    """The model Propelo suggests for a provider. OpenRouter and Ollama have none: the user picks from their own list."""
    return (DEFAULT_MODELS.get(provider) or {}).get("default", "") if provider in ("anthropic", "openai", "gemini") else ""


STEPS, WRITING = "propelo-steps", "propelo-writing"


def wire(provider: str) -> str:
    """Whose language a provider speaks."""
    return "anthropic" if provider == "propelo" else provider


def _headers(provider: str, key: str) -> dict:
    if provider == "propelo":
        return {"Authorization": f"Bearer {key}", "anthropic-version": "2023-06-01"}
    if provider == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if provider == "gemini":
        return {"x-goog-api-key": key}
    if provider in ("openai", "openrouter"):
        return {"Authorization": f"Bearer {key}"}
    return {}


class _StayPut(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: Python would send the API key on to wherever it points."""

    def redirect_request(self, *a, **k):
        return None


_open = urllib.request.build_opener(_StayPut).open


def safe_address(base: str) -> bool:
    """A key may travel over plain http only inside this computer or the local network."""
    u = urllib.parse.urlsplit(base)
    host = (u.hostname or "").lower()
    if u.scheme == "https":
        return True
    if host == "localhost" or host.endswith((".localhost", ".local", ".lan", ".internal")) or "." not in host and ":" not in host:
        return True
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


def _fail(e: Exception) -> LLMError:
    if isinstance(e, urllib.error.HTTPError):
        detail = ""
        try:
            payload = json.loads(e.read().decode("utf-8", "replace"))
            err = payload.get("error", payload) if isinstance(payload, dict) else payload
            if isinstance(err, str) and isinstance(payload, dict):      # Propelo's own service: its words are written for the person
                said = LLMError(err[:400])
                said.status = e.code  # type: ignore[attr-defined]
                return said
            detail = err.get("message") if isinstance(err, dict) else str(err)
        except Exception:  # noqa: BLE001 - any unreadable body
            pass
        hint = {401: " Check your API key.", 403: " Your key can't use this.", 404: " Check the model name.",
                429: " Rate limited or out of credit; try again later."}.get(e.code, "")
        if 300 <= e.code < 400:
            hint = " The address sends requests somewhere else; Propelo didn't follow, so your key stays private. Check the address in Settings."
        err = LLMError(f"The provider refused the request (HTTP {e.code}).{hint} {detail or ''}"[:400].strip())
        err.status = e.code  # type: ignore[attr-defined]
        return err
    if isinstance(e, urllib.error.URLError):
        err = LLMError(f"Couldn't reach the provider: {e.reason}")
        err.status = 0  # type: ignore[attr-defined]
        return err
    err = LLMError(f"No usable reply from the provider: {e}")
    err.status = 0  # type: ignore[attr-defined]
    return err


def _get(url: str, headers: dict, timeout: float = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "propelo-desktop", **headers})
    try:
        with _open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise _fail(e) from None


def list_models(provider: str, key: str, base: str) -> list[str]:
    """The models this key can use. Doubles as the key check: it costs no tokens."""
    base = base.rstrip("/")
    h = _headers(provider, key)
    if provider == "anthropic":
        return sorted(m["id"] for m in _get(f"{base}/v1/models?limit=1000", h).get("data", []) if m.get("id"))
    if provider == "openai":
        return sorted(m["id"] for m in _get(f"{base}/models", h).get("data", []) if m.get("id"))
    if provider == "openrouter":
        _get(f"{base}/key", h)  # the model list is public, so check the key itself first
        return sorted(m["id"] for m in _get(f"{base}/models", h).get("data", []) if m.get("id"))
    if provider == "gemini":
        ms = _get(f"{base}/v1beta/models?pageSize=1000", h).get("models", [])
        return sorted(m["name"].removeprefix("models/") for m in ms if "generateContent" in (m.get("supportedGenerationMethods") or []))
    if provider == "ollama":
        return sorted(m["name"] for m in _get(f"{base}/api/tags", {}).get("models", []) if m.get("name"))
    raise LLMError(f"Unknown provider {provider!r}.")


def _lines(resp) -> Iterator[str]:
    for raw in resp:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if line:
            yield line


def stream_chat(provider: str, key: str, base: str, model: str, messages: list[dict], system: str = "",
                max_tokens: int = 4096, timeout: float = 60, on_open=None) -> Iterator[tuple[str, object]]:
    """Yield ("delta", text) as the reply arrives, ("usage", {"input": n, "output": n}) when the provider reports it, and
    ("note", why) when the provider ended the reply before the model was done. A reply that just stops arriving is an error.

    `messages` is [{"role": "user"|"assistant", "content": str}]. `timeout` is how long to wait for the next piece.
    `on_open(response)` hands the open connection to the caller, so a Stop can close it.
    """
    base = base.rstrip("/")
    h = {"Content-Type": "application/json", "User-Agent": "propelo-desktop", **_headers(provider, key)}
    provider = wire(provider)
    if provider == "anthropic":
        url, body = f"{base}/v1/messages", {"model": model, "max_tokens": max_tokens, "messages": messages, "stream": True}
        if system:
            body["system"] = system
    elif provider in ("openai", "openrouter"):
        msgs = ([{"role": "system", "content": system}] if system else []) + messages
        url, body = f"{base}/chat/completions", {"model": model, "messages": msgs, "stream": True, "stream_options": {"include_usage": True}}
    elif provider == "gemini":
        url = f"{base}/v1beta/models/{urllib.parse.quote(model, safe='')}:streamGenerateContent?alt=sse"
        body = {"contents": [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages],
                "generationConfig": {"maxOutputTokens": max_tokens}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
    elif provider == "ollama":
        msgs = ([{"role": "system", "content": system}] if system else []) + messages
        url, body = f"{base}/api/chat", {"model": model, "messages": msgs, "stream": True}
    else:
        raise LLMError(f"Unknown provider {provider!r}.")
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=h)
    try:
        resp = _open(req, timeout=timeout)
    except (urllib.error.URLError, TimeoutError) as e:
        raise _fail(e) from None
    if on_open:
        on_open(resp)
    usage = {"input": 0, "output": 0}
    ended, why = False, ""   # did the provider say the reply is over, and its reason
    try:
        with resp:
            for line in _lines(resp):
                if provider == "ollama":
                    d = json.loads(line)
                    if d.get("error"):
                        raise LLMError(str(d["error"])[:400])
                    text = (d.get("message") or {}).get("content") or ""
                    if text:
                        yield "delta", text
                    if d.get("done"):
                        ended, why = True, d.get("done_reason") or ""
                        usage = {"input": d.get("prompt_eval_count") or 0, "output": d.get("eval_count") or 0}
                    continue
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    ended = True
                    continue
                if not data:
                    continue
                d = json.loads(data)
                if provider == "anthropic":
                    t = d.get("type")
                    if t == "message_start":
                        usage["input"] = ((d.get("message") or {}).get("usage") or {}).get("input_tokens") or 0
                        yield "usage", dict(usage)
                    elif t == "content_block_delta" and (d.get("delta") or {}).get("type") == "text_delta":
                        yield "delta", d["delta"].get("text") or ""
                    elif t == "message_stop":
                        ended = True
                    elif t == "message_delta":
                        why = (d.get("delta") or {}).get("stop_reason") or why
                        usage["output"] = (d.get("usage") or {}).get("output_tokens") or usage["output"]
                    elif t == "error":
                        raise LLMError(str((d.get("error") or {}).get("message") or "The provider reported an error.")[:400])
                elif provider == "gemini":
                    blocked = (d.get("promptFeedback") or {}).get("blockReason")
                    if blocked:
                        raise LLMError(f"The provider wouldn't answer this message ({blocked}).")
                    for c in d.get("candidates") or []:
                        if c.get("finishReason"):
                            ended, why = True, c["finishReason"]
                        text = "".join(p.get("text", "") for p in ((c.get("content") or {}).get("parts") or []))
                        if text:
                            yield "delta", text
                    um = d.get("usageMetadata") or {}
                    if um:
                        usage = {"input": um.get("promptTokenCount") or 0, "output": um.get("candidatesTokenCount") or 0}
                else:  # openai, openrouter
                    if d.get("error"):
                        raise LLMError(str((d["error"] or {}).get("message") or d["error"])[:400])
                    for c in d.get("choices") or []:
                        if c.get("finish_reason"):
                            ended, why = True, c["finish_reason"]
                        text = (c.get("delta") or {}).get("content") or ""
                        if text:
                            yield "delta", text
                    u = d.get("usage") or {}
                    if u:
                        usage = {"input": u.get("prompt_tokens") or 0, "output": u.get("completion_tokens") or 0}
    except (TimeoutError, OSError, ValueError, json.JSONDecodeError) as e:
        if isinstance(e, LLMError):
            raise
        raise _fail(e) from None
    yield "usage", usage
    if not ended:
        err = LLMError("The connection to the provider ended before the reply was finished.")
        err.status = 0  # type: ignore[attr-defined]
        raise err
    if str(why).lower() in ("max_tokens", "length"):
        yield "note", "The reply reached its length limit, so it may stop mid-way. Ask Propelo to continue."
    elif str(why).lower() in ("content_filter", "refusal", "safety", "recitation", "prohibited_content", "blocklist", "spii"):
        yield "note", "The provider ended this reply under its own content rules."
