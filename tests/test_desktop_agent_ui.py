"""The Ask screen, used the way a person would. The AI provider is a stand-in on this computer that follows a script."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import SRC, until
from test_desktop_agent import job, plan
from test_desktop_hunt import feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import fits, nav, shot, unnamed, win  # noqa: F401 - win is a fixture


@pytest.fixture()
def model():
    class Fake(BaseHTTPRequestHandler):
        says, hold = [], threading.Event()

        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            s = Fake.says.pop(0)
            if s == "wait":
                Fake.hold.wait(20)
                s = Fake.says.pop(0)
            code = s if isinstance(s, int) else 200
            msg = {"role": "assistant", "content": s if isinstance(s, str) else "", **({"tool_calls": [{"function": {"name": n.replace(".", "__"), "arguments": a}} for n, a in s]} if isinstance(s, list) else {})}
            raw = json.dumps({"error": {"message": "This model is not available."}} if code != 200 else {"model": "x", "done": True, "done_reason": "stop", "prompt_eval_count": 900, "eval_count": 40, "message": msg}).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    Fake.at = f"http://127.0.0.1:{srv.server_port}"
    yield Fake
    Fake.hold.set()
    srv.shutdown()


@pytest.mark.parametrize("look", ["light", "dark", "narrow"])
def test_asking_from_the_first_word_to_what_was_really_done(win, model, look):  # noqa: F811
    s = win.rt.store
    s.put("hunt:profile", {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": False, "needsVisa": True})
    s.hunt_apply([job("n1", "Northwind"), job("t1", "Tailspin")], set())
    page = win.start(**{"light": {}, "dark": {"color_scheme": "dark", "reduced_motion": "reduce"}, "narrow": {"viewport": {"width": 420, "height": 760}, "reduced_motion": "reduce"}}[look])
    page.evaluate((SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0")
    bad = []

    def pic(name):
        page.wait_for_timeout(650)
        shot(page, f"ask-{look}-{name}")
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")
        bad.extend([f"{name}: {f}" for f in found] + ([] if fits(page) else [f"{name}: wider than its window"]) + [f"{name}: no name on {x}" for x in unnamed(page)])
    ask = lambda: page.locator("nav:visible button", has_text="Ask").first.click()  # noqa: E731
    tray, board = page.locator("[data-slot=tray]"), page.locator("[role=log]")
    ask()
    page.wait_for_selector("text=I need an AI provider to understand requests")                   # nothing pretends to work without one
    pic("1-no-provider")
    s.put("provider:ollama", {"baseUrl": model.at, "model": "stand-in", "checkedAt": "2026-12-26"})
    page.locator("nav:visible button", has_text="Today").first.click()
    ask()
    page.wait_for_selector("text=Which of my jobs say they sponsor visas?")
    pic("2-start")
    model.says[:] = ["wait", [("person.ask", {"question": "Which job do you mean?", "choices": ["Northwind", "Tailspin"]})]]
    page.keyboard.type("Approve that job and tell me if it sponsors")                               # the box is ready to type in
    page.keyboard.press("Enter")
    page.wait_for_selector("text=Reading what you asked")
    pic("3-thinking")
    model.says[1:1] = []
    model.hold.set()
    tray.locator("button", has_text="Northwind").wait_for()
    pic("4-question")
    model.says[:] = [[("plan.make", {"steps": [{"tool": "jobs.look", "why": "Read what the posting says about visas"}, {"tool": "jobs.decide", "why": "Approve it, if you say yes"}]})],
                     [("jobs.look", {"job": "n1"})], [("jobs.decide", {"job": "n1", "to": "approved"})]]
    tray.locator("button", has_text="Northwind").click()
    page.wait_for_selector("text=Approve Data Analyst at Northwind?")
    assert s.hunt_job("n1")["stage"] == "found" and "Read what the posting says" in board.inner_text()
    pic("5-yes-or-no")
    model.says[:] = ["Northwind is approved. Its posting says it sponsors visas."]
    tray.locator("button", has_text="Yes, do it").click()
    page.wait_for_selector("text=What I did")
    assert s.hunt_job("n1")["stage"] == "approved" and board.locator("[data-step=done]").count() == 2 and "2 steps done" in tray.inner_text()
    pic("6-done")
    until(page, "[...document.querySelectorAll('nav button')].some(b => /Applications\\s*1|Apply/.test(b.textContent))")
    # It says no to the person's face when it didn't work, whatever the model writes.
    page.click("main button:has-text('Ask something else')")
    page.wait_for_selector("text=Asked before")
    pic("7-before")
    model.says[:] = [plan("resume.check"), [("resume.check", {})], "Your resume is great!"]
    page.fill("textarea", "Check my resume")
    tray.locator("button[aria-label=Ask]").click()
    page.wait_for_selector("text=In the AI's own words")
    said = board.inner_text()
    assert said.index("Not done") < said.index("In the AI's own words") < said.index("Your resume is great!")      # the app's verdict comes first
    assert board.locator("[data-step=no]").count() == 1 and "0 steps done" in tray.inner_text()
    pic("8-partly")
    page.click("main button:has-text('Ask something else')")
    # A step the plan no longer needs stays on the board, marked, so nothing is dropped quietly.
    model.says[:] = [plan("jobs.look", "jobs.decide"), [("jobs.look", {"job": "t1"})], [("plan.make", {"steps": [{"tool": "jobs.look", "why": "Read the posting"}]})], "Its posting doesn't say it, so I left the job as it is."]
    page.fill("textarea", "Approve Tailspin only if it pays over 90,000")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=What I did")
    assert board.locator("[data-step=out]").count() == 1 and "Left out when the plan changed" in board.inner_text() and "1 step done" in tray.inner_text()
    pic("8b-left-out")
    page.click("main button:has-text('Ask something else')")
    model.says[:] = [404]
    page.fill("textarea", "Hello")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=I had to stop.")
    assert "not available" in board.inner_text()
    pic("9-provider-failed")
    assert page.errors == [], page.errors
    assert not bad, "\n".join(bad)
