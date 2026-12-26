"""One turn with a model that may ask for tools. The stand-in providers are the ones the Stage 2 trial used; none is real."""

import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop" / "trials"))
import loops

from propelo.desktop import models
from propelo.llm import LLMError

ALL = ("anthropic", "openai", "openrouter", "gemini", "ollama")


@pytest.fixture()
def fake():
    loops.Fake.seen, loops.Fake.mode = [], ""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), loops.Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.mark.parametrize("p", ALL)
def test_every_provider_can_ask_for_tools_be_told_no_and_answer(fake, p):
    assert loops.own(p, fake) == ("I didn't send it.", ["jobs.look", "message.send"])
    last = json.dumps(loops.Fake.seen[-1]["body"])
    assert "The person said no." in last and "Data Analyst at Northwind" in last
    if p in ("anthropic", "gemini"):                        # what they signed goes back untouched, or the next turn is refused
        assert "sig-1" in last or "c2ln" in last


@pytest.mark.parametrize("p", ALL)
def test_nonsense_is_an_error_and_a_key_is_never_sent_on(fake, p):
    loops.Fake.mode = "nonsense"
    with pytest.raises(LLMError):
        loops.own(p, fake)
    loops.Fake.mode, loops.Fake.seen = "elsewhere", []
    with pytest.raises(LLMError):
        loops.own(p, fake)
    assert len(loops.Fake.seen) == 1


def test_details_that_cannot_be_read_are_not_guessed():
    t = models._read("openai", {"choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "function": {"name": "jobs__look", "arguments": '{"id": "n'}}]}}]})
    assert t.calls[0].args is None and t.calls[0].name == "jobs.look" and t.cut
    assert models._args("[1]") is None and models._args("") == {} and models._args({"a": 1}) == {"a": 1}
