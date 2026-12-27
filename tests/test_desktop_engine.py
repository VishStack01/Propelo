"""The engine: the gate is code, a yes covers only what was shown, nothing that can't be undone happens twice, and a crash
at any moment leaves the truth behind."""

import json
import os
import subprocess
import sys
import threading
import time
from collections import Counter
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from propelo.desktop.engine import NEVER, SCOPES, Engine, NeedsYou, NotDone, Proof, Refused, Tool, seal
from propelo.desktop.store import Store

HERE = Path(__file__).parent
YES = lambda t, a, r: Proof(True, "a look at it")  # noqa: E731


@pytest.fixture()
def eng(tmp_path):
    s = Store(tmp_path / "e.db")
    yield Engine(s)
    s.close()


def test_every_use_goes_through_the_gate_and_every_answer_is_written_down(eng):
    did = []
    eng.add(Tool("look", "Read jobs", "jobs:read", lambda t, a: did.append("look"), repeat=True, check=YES),
            Tool("type", "Type in a form", "form:type", lambda t, a: did.append(a["words"]), {"words": str, "site": str}, lambda a: a["site"], check=YES))
    t = eng.begin("test", "Try the gate")["id"]
    assert eng.do(t, "look")["state"] == "done"
    args = {"words": "Asha", "site": "a.example"}
    with pytest.raises(NeedsYou) as e:
        eng.do(t, "type", args)
    assert e.value.step["state"] == "waiting" and did == ["look"]
    eng.grant(t, "type", args, "you")
    for other in ({**args, "words": "Someone else"}, {**args, "site": "b.example"}):          # a yes to one thing is not a yes to another
        with pytest.raises(NeedsYou):
            eng.do(t, "type", other)
    assert eng.do(t, "type", args)["state"] == "done" and did == ["look", "Asha"]
    with pytest.raises(NeedsYou):                                                              # and it is used up
        eng.do(t, "type", args)
    assert [g["decision"] for g in eng.seen(t)] == ["allow", "ask", "ask", "ask", "allow", "ask"]


def test_some_things_no_yes_can_allow(eng):
    did = []
    eng.add(*(Tool(s, "Never", s, lambda t, a: did.append(1), check=YES) for s in sorted(NEVER)))
    t = eng.begin("test", "Try what is never done")["id"]
    for s in NEVER:
        with pytest.raises(Refused):
            eng.grant(t, s, {}, "you")
        with pytest.raises(Refused, match="never does this"):
            eng.do(t, s)
    assert not did and {g["decision"] for g in eng.seen(t)} == {"refuse"} and not NEVER & set(SCOPES)
    with pytest.raises(ValueError, match="scope that doesn't exist"):
        eng.add(Tool("x", "x", "anything:goes", lambda t, a: None))


def test_wrong_details_unknown_tools_and_finished_tasks_are_refused(eng):
    eng.add(Tool("n", "Count", "jobs:read", lambda t, a: None, {"n": int}, check=YES))
    t = eng.begin("test", "x")["id"]
    for bad in ({}, {"n": "1"}, {"n": True}, {"n": 1, "extra": 2}, []):
        with pytest.raises(Refused):
            eng.do(t, "n", bad)
    for call in ((t, "nope", {}), ("no-task", "n", {"n": 1})):
        with pytest.raises(Refused):
            eng.do(*call)
    eng.mark(t, "stopped")
    eng.mark(t, "running")                                                                     # over is over
    with pytest.raises(Refused, match="task is over"):
        eng.do(t, "n", {"n": 1})


def test_what_can_happen_only_once_happens_once_even_from_two_tasks_and_ten_threads(eng):
    did, slow = [], threading.Event()
    eng.add(Tool("send", "Send", "jobs:write", lambda t, a: (did.append(a["to"]), slow.wait(.2)) and None, {"to": str}, check=YES, key=lambda a: "send:" + a["to"]))
    tasks, got = [eng.begin("test", "x")["id"] for _ in range(10)], []

    def go(t):
        try:
            got.append(eng.do(t, "send", {"to": "northwind"})["state"])
        except Refused as e:
            got.append(str(e))
    ts = [threading.Thread(target=go, args=(t,)) for t in tasks]
    [x.start() for x in ts]
    [x.join() for x in ts]
    assert did == ["northwind"] and got.count("done") == 1 and sum("never happens twice" in g for g in got) == 9
    step = eng.taken("send:northwind")
    eng.settle(step["id"], Proof(False, "you", "It never went."))                               # only when it is known not to have happened
    assert eng.do(tasks[1], "send", {"to": "northwind"})["state"] == "done" and len(did) == 2


def test_not_knowing_is_never_called_done(eng):
    def boom(t, a):
        raise OSError("the line dropped")

    def nothing(t, a):
        raise NotDone("It hadn't started.")
    eng.add(Tool("unchecked", "x", "jobs:read", lambda t, a: None), Tool("wrong", "x", "jobs:read", lambda t, a: None, check=lambda t, a, r: Proof(False, "a look at it")),
            Tool("safe", "x", "jobs:read", boom, repeat=True, check=YES), Tool("once", "x", "jobs:read", boom, check=YES), Tool("certain", "x", "jobs:read", nothing, check=YES))
    t = eng.begin("test", "x")["id"]
    assert (eng.do(t, "unchecked")["state"], eng.do(t, "wrong")["state"]) == ("unsure", "failed")
    for name, err in (("safe", OSError), ("once", OSError), ("certain", NotDone)):
        with pytest.raises(err):
            eng.do(t, name)
    assert {s["tool"]: s["state"] for s in eng.steps(t)} == {"unchecked": "unsure", "wrong": "failed", "safe": "failed", "once": "unsure", "certain": "failed"}


def test_a_crash_leaves_each_step_in_its_true_state(eng):
    eng.add(Tool("safe", "x", "jobs:read", lambda t, a: None, repeat=True, check=YES), Tool("asks", "x", "jobs:read", lambda t, a: None, check=YES),
            Tool("looks", "x", "jobs:read", lambda t, a: None, check=YES, settle=lambda t, a: Proof(True, "the world")))
    t = eng.begin("test", "x")["id"]
    for n in ("safe", "asks", "looks"):
        eng.do(t, n)
    eng.store._q("UPDATE steps SET state='doing'")                                              # as it was at the moment of the crash
    assert {s["tool"]: s["state"] for s in eng.recover("test")[0]["steps"]} == {"safe": "ready", "asks": "unsure", "looks": "done"}
    assert eng.do(t, "safe")["tries"] == 2 and len(eng.steps(t)) == 3                             # carried on, not written down twice
    with pytest.raises(NeedsYou):
        eng.add(Tool("later", "x", "form:type", lambda t, a: None, check=YES))
        eng.do(t, "later")
    eng.mark(t, "stopped")
    assert eng.steps(t)[-1]["state"] == "dropped"                                                 # nothing waits in a task that is over


def test_several_writes_are_all_kept_or_none(tmp_path):
    s = Store(tmp_path / "t.db")
    with pytest.raises(RuntimeError), s.together():
        s.put("a", 1)
        with s.together():
            s.put("b", 2)
        raise RuntimeError("half way")
    assert s.get("a") is None and s.get("b") is None
    with s.together():
        s.put("a", 1)
    assert s.get("a") == 1
    s.close()


def test_a_file_from_the_last_version_opens_and_keeps_everything(tmp_path):
    s = Store(tmp_path / "old.db")
    s.put("hunt:details", {"first_name": "Asha"})
    for t in ("gate", "grants", "steps", "tasks"):
        s._q(f"DROP TABLE {t}")
    s._q("PRAGMA user_version=3")
    s.close()
    s = Store(tmp_path / "old.db")
    assert s.get("hunt:details") == {"first_name": "Asha"} and Engine(s).begin("test", "x")["state"] == "running" and s._q("PRAGMA user_version")[0]["user_version"] == 4
    assert "tasks" in s.export_all()
    s.delete_everything()
    assert s._q("SELECT COUNT(*) n FROM tasks")[0]["n"] == 0
    s.close()


def test_a_yes_from_the_window_counts_only_for_the_answers_on_the_screen(tmp_path):
    from propelo.desktop.apply import Apply
    from propelo.desktop.hunt import Hunt
    s = Store(tmp_path / "s.db")
    a = Apply(s, Hunt(s, tmp_path))
    a.run = {"id": "n1", "task": "t", "state": "asking", "rows": [{"k": "1", "raw": "Name", "value": "Asha", "state": "ok", "type": "text", "source": "you"}]}
    was = a._seal()
    a.run["rows"][0]["value"] = "Someone else"
    for old in (was, "", None):
        with pytest.raises(ValueError, match="answer changed since you looked"):
            a.api("POST", "/v1/apply/fill", lambda old=old: {"seal": old})
    s.close()


def test_a_seal_is_the_same_for_the_same_things_and_different_for_any_other():
    assert seal({"a": 1, "b": "é"}) == seal({"b": "é", "a": 1}) != seal({"a": 1, "b": "e"})


# ---- the whole application, killed
class Employer(SimpleHTTPRequestHandler):
    sent = Counter()                                            # by the run that sent it, so one that comes late is never taken for another's

    def log_message(self, *a):
        pass

    def do_POST(self):
        type(self).sent[parse_qs(urlsplit(self.path).query)["run"][0]] += 1
        self.send_response(204)
        self.end_headers()


def _run(folder, url, program, die_at, truth="no"):
    r = subprocess.run([sys.executable, str(HERE / "kill_driver.py"), str(folder), url, program, str(die_at), truth], capture_output=True, text=True, timeout=120)
    return r.returncode, json.loads(r.stdout) if r.stdout.strip() else r.stderr[-1500:]


def test_the_kill_used_here_is_the_end(tmp_path):
    """If a thread could go on after its kill, the test below would blame the app for what the test did (AG-28)."""
    pytest.importorskip("fcntl")
    code = "import os, sys, threading, time; sys.path[:0] = sys.argv[2:]; import kill_driver as k\ndef go():\n    k.die(); os.mkdir(sys.argv[1])\nthreading.Thread(target=go).start()\nwhile True: time.sleep(.03)"
    for i in range(40):
        r = subprocess.run([sys.executable, "-c", code, str(tmp_path / str(i)), str(HERE), str(HERE.parent)], capture_output=True, text=True, timeout=60)
        assert r.returncode == -9, r.stderr[-500:]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("who", ["person", "propelo"])
def test_killed_at_any_write_it_tells_the_truth_and_nothing_is_sent_twice(tmp_path, who, monkeypatch):
    """Every write by default is too slow for each change, so the suite takes every sixth. PROPELO_KILL=1 takes them all."""
    pytest.importorskip("fcntl")
    monkeypatch.setenv("PRESSES", who)
    between = (-3, -4) if who == "propelo" else (-1, -2)            # the moments nothing is written: about to be pressed, and just pressed
    from test_desktop_apply import program
    chrome = program()
    if not chrome:
        pytest.skip("no Chrome on this computer")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Employer, directory=HERE / "fixtures" / "apply"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}/form.html?post&run="
    Employer.sent.clear()
    code, clean = _run(tmp_path / "0", url + "0", chrome, 0)
    assert code == 0 and clean["stage"] == "applied" and clean["apply"] == "sent" and Employer.sent["0"] == 1, clean
    step, bad, seen = int(os.environ.get("PROPELO_KILL") or 6), [], {}
    for at in [*between, *range(1, clean["writes"] + 1, step)]:
        folder, mine = tmp_path / str(at), url + str(at)
        code, _ = _run(folder, mine, chrome, at)
        assert code == -9, (at, code, _)
        for _ in range(40):                                     # the window must go with the app
            left = subprocess.run(["pgrep", "-f", str(folder / "chrome")], capture_output=True, text=True).stdout.split()
            if not left:
                break
            time.sleep(.1)
        before = Employer.sent[str(at)]
        code, out = _run(folder, mine, chrome, 0, "yes" if before else "no")
        if code:
            bad.append((at, "did not start again", out))
            continue
        seen[at] = (before, out["found"]["apply"], out["found"]["stage"])
        again = [s for s in out["steps"] if s[2] > 1 and s[0] not in out["repeatable"]]
        checks = {"Chrome was left open": not left, "sent once": Employer.sent[str(at)] == 1, "ends applied": out["stage"] == "applied" and out["apply"] in ("sent", "told"),
                  "a step ran twice": not again, "nothing left under way": not [s for s in out["steps"] if s[1] in ("doing", "ready")], "one confirmation in the list": out["logs"] <= 1,
                  # what it said on opening again was true, or a question
                  "told the truth": out["found"]["apply"] == "unsure" or (out["found"]["stage"] == "applied") == bool(before)}
        if at < 0:                                              # nobody can know, so it must ask
            checks |= {"it asked": out["found"] == {"stage": "approved", "apply": "unsure"}, "the case is the one meant": before == (at == between[1])}
        bad += [(at, k, out, before) for k, ok in checks.items() if not ok]
    srv.shutdown()
    twice = {k: n for k, n in Employer.sent.items() if n != 1}   # also what came after its run was over
    assert not twice, twice
    print(f"\nkilled {len(seen)} times; a clean run makes {clean['writes']} writes:", seen)
    assert not bad, "\n".join(map(str, bad))
