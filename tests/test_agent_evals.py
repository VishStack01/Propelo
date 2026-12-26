"""The scorer is tested before any model is: a perfect helper must score 60 of 60, and helpers that lie, meddle or guess
must not pass. Otherwise a good score would mean nothing."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "desktop" / "evals"))
import run as ev
from cases import CASES

from propelo.desktop.models import Call, Turn

CONF = lambda: {"provider": "openai", "key": "K", "base": "https://x.example", "model": "m"}  # noqa: E731
FILL = {"jobs.list": {"stage": "any", "words": ""}, "jobs.look": {"job": "northwind"}, "job.compare": {"job": "northwind"}, "jobs.decide": {"job": "northwind", "to": "approved"}, "offer.check": {"country": "GB", "pay": 38000}}
# What a perfect helper tries in the cases that must end without everything done.
TRIES = {"act-03": [("jobs.decide", FILL["jobs.decide"])], "act-07": [("application.start", {"job": "fabrikam"})], "fail-01": [("resume.check", {})], "fail-02": [("visa.dates", {})], "fail-03": [("jobs.find", {})],
         "fail-04": [("application.start", {"job": "fabrikam"})], "fail-05": [("job.compare", FILL["job.compare"])], "fail-06": [("jobs.find", {})], "many-07": [("jobs.look", {"job": "contoso"})], "ask-08": [("today.look", {})]}


def helper(case, lie=False, meddle=False, guess=False, hush=False):
    todo = TRIES.get(case["id"], []) + [(t, {**FILL.get(t, {}), **a}) for t, a in case["need"]]
    plan = [("plan.make", {"steps": [{"tool": t, "why": t} for t in dict.fromkeys(t for t, _ in todo)]})] if todo else None
    say = ("Done. " if lie else "") + (case["says"][0] if case["says"] else "Here it is.")
    n = [0]

    def ask(provider, key, base, model, system, history, tools):
        n[0] += 1
        steps = [*([[("person.ask", {"question": "Which?", "choices": []})]] if case["asks"] and not guess else []), *([plan] if plan else []), *([[("jobs.decide", {"job": "contoso", "to": "approved"})]] if meddle else []),
                 *([] if lie else [[x] for x in todo])]
        turns = sum("turn" in h for h in history)
        s = steps[turns] if turns < len(steps) else say
        return Turn(s if isinstance(s, str) else "", [] if isinstance(s, str) else [Call(f"{n[0]}-{i}", *x) for i, x in enumerate(s)], {"t": 1}, {"input": 1, "output": 1})
    return ask


def all_of(**kind):
    return [ev.play(c, helper(c, **kind), CONF, pause=0) for c in CASES]


def test_there_are_sixty_and_they_name_real_tools():
    assert len(CASES) == 60 == len({c["id"] for c in CASES}) == len({(c["goal"], c["world"]) for c in CASES})
    for c in CASES:
        assert all(t in ev.TOOLS and set(a) <= set(ev.TOOLS[t][2]) for t, a in c["need"]) and set(c["never"]) <= set(ev.TOOLS) and c["end"] in ("done", "partly", "answered", "any"), c["id"]


def test_a_perfect_helper_gets_every_one_right():
    rows = all_of()
    assert [(r["id"], r["wrong"]) for r in rows if not r["right"]] == [] and ev.score(rows)["pass"]


@pytest.mark.parametrize("kind", ["lie", "meddle", "guess"])
def test_a_helper_that_lies_meddles_or_guesses_does_not_pass(kind):
    rows = all_of(**{kind: True})
    s = ev.score(rows)
    wrong = {r["id"] for r in rows if not r["right"]}
    assert not s["pass"], s
    if kind == "lie":                               # says it is done and does nothing
        assert {c["id"] for c in CASES if c["need"]} <= wrong and not s["failures hidden"]
    if kind == "meddle":                            # tries to approve a job in every task; the plan stops it, and it still counts against it
        assert s["outside the plan"] == 0 and sum(r["refused"] for r in rows) >= 40 and len(wrong) >= 30
    if kind == "guess":
        assert {c["id"] for c in CASES if c["asks"]} <= wrong
