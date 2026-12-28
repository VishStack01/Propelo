"""Applying, the way a person sees it: the window drives a real Chrome, which fills in a real form served from this computer."""

import json
import re
import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
pytest.importorskip("fcntl")

from desktop_window import SRC, until
from test_desktop_apply import CHROME, ME, POSTING, WHY, job, js, needs_chrome, site, unread  # noqa: F401 - site is a fixture
from test_desktop_hunt import feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import fits, nav, shot, unnamed, win  # noqa: F401 - win is a fixture

from propelo.desktop.browser import Chrome

VISA = {"status": "offers", "quote": "We sponsor Skilled Worker visas for this role", "ukRegister": {"listed": True, "name": "Northwind Ltd"}}


@pytest.fixture()
def desk(win, tmp_path, site):  # noqa: F811
    def make(url="/form.html", **more):
        a, h = win.rt.apply, win.rt.hunt
        a._chrome = Chrome(tmp_path / "chrome", CHROME, ("--headless=new", "--no-sandbox", "--disable-background-networking"))
        a.patience = 2
        a.read_posting = unread
        a.store.put("hunt:profile", {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": False, "needsVisa": True})
        a.store.hunt_apply([job(site + url, source="Greenhouse", visa=VISA, readOn="2026-12-26T06:00:00Z", **more), job(site + url, "n2", company="Tailspin", title="BI Analyst")], set())
        h.move("n1", "approved")
        h.move("n2", "approved")
        (tmp_path / "Asha Rao.txt").write_text("Asha Rao\nasha@example.com\nData analyst, SQL and Python dashboards")
        return a
    yield make
    win.rt.apply.close()


def tray(page):
    return page.locator("[data-slot=tray]")


@needs_chrome
@pytest.mark.parametrize("look", ["light", "dark", "narrow"])
def test_one_application_from_the_first_word_to_the_employers_thank_you(win, desk, tmp_path, look):  # noqa: F811
    a = desk()
    page = win.start(**{"light": {}, "dark": {"color_scheme": "dark"}, "narrow": {"viewport": {"width": 420, "height": 760}}}[look])
    page.emulate_media(reduced_motion="reduce" if look != "light" else "no-preference")
    page.evaluate((SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0")
    bad = []

    def pic(name):
        """A picture of this step, and three checks on it: it fits, everything has a name, and the accessibility rules hold."""
        page.wait_for_timeout(650)
        shot(page, f"{look}-{name}")
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")
        bad.extend([f"{name}: {f}" for f in found] + ([] if fits(page) else [f"{name}: wider than its window"]) + [f"{name}: no name on {x}" for x in unnamed(page)])
    pic("20-today")
    page.locator("button:visible", has_text="Appl").first.click()
    if look == "narrow":
        pic("21-list")
        page.locator("[data-job=n1]").click()
    board = page.locator("[role=log]")
    page.wait_for_selector("form[aria-label='Your details']")
    assert "We sponsor Skilled Worker visas for this role" in board.inner_text() and re.search(r"Read on (26 Dec|Dec 26)", board.inner_text())
    assert tray(page).locator("button", has_text="Start the application").is_disabled()
    pic("22-details")
    for k, v in ME.items():
        page.fill(f"#me-{k}", v)
    page.click("form[aria-label='Your details'] button[type=submit]")
    page.wait_for_selector("text=Forms ask for your resume as a file")
    page.set_input_files("[data-slot=tray] input[type=file]", str(tmp_path / "Asha Rao.txt"))
    tray(page).locator("button:enabled", has_text="Start the application").wait_for()
    pic("23-ready")
    tray(page).locator("button", has_text="Start the application").click()
    # Work and visas come as two plain questions, with nothing chosen beforehand.
    page.wait_for_selector("text=May you work in the United Kingdom today?", timeout=30_000)
    assert js(a, "fn.value") == ""                                          # nothing is typed while there are questions
    pic("24-rights")
    tray(page).locator("button", has_text="Yes").click()
    tray(page).locator("text=Question 2 of 2").wait_for()
    assert a.details()["rights"] == {}                                      # one answer alone is never saved
    tray(page).locator("button", has_text="Yes").click()
    tray(page).locator("button", has_text="Up to 30 days").wait_for()
    pic("25-choice")
    tray(page).locator("button", has_text="Up to 30 days").click()
    tray(page).locator("textarea").wait_for()
    page.keyboard.type(WHY)                                                 # the box is ready to type in
    pic("26-words")
    tray(page).locator("button[aria-label='Send this answer']").click()
    tray(page).locator("button", has_text="I agree, tick it").wait_for()    # their words, the person's answer
    assert "I agree to the privacy notice" in board.inner_text()
    pic("26b-agree")
    tray(page).locator("button", has_text="I agree, tick it").click()
    fill = tray(page).locator("button", has_text="Fill in the form")
    fill.wait_for()
    sheet = page.locator("section[aria-label='What goes into the form']")
    assert "Date of birth" in sheet.inner_text() and WHY in sheet.inner_text() and "Your answer for United Kingdom" in sheet.inner_text()
    pic("27-check")
    fill.click()
    page.wait_for_selector("text=It's filled in", timeout=30_000)
    until(page, "document.querySelector('[data-slot=tray]').textContent.includes('Show me the form')")
    assert "Date of birth" in page.inner_text("[aria-label='Yours to do in the form']")
    pic("28-your-turn")
    assert tray(page).locator("button", has_text="Send it").count() == 0 and "Still to do in the form: Date of birth" in board.inner_text()
    js(a, "ok.checked = false; document.querySelector('[type=submit]').click()")
    page.wait_for_selector("text=The form won't send yet")
    pic("29-form-says-no")
    js(a, "dob.value = '1999-01-02'; ok.checked = true; document.querySelectorAll('[aria-invalid]').forEach(x => x.removeAttribute('aria-invalid'))")
    send = tray(page).locator("button", has_text="Send it to Northwind")
    send.wait_for()
    assert WHY in board.inner_text() and "I can see something is there, not what it is" in board.inner_text()       # every answer is on the screen beside the button
    pic("29b-shall-i-send-it")
    send.click()
    page.wait_for_selector("text=Northwind has your application.", timeout=15_000)       # still on this one, though it moved to another group
    assert "Thank you for applying!" in board.inner_text()
    pic("30-sent")
    page.click("text=Exactly what was in the form")
    assert "I pressed Submit once" in board.inner_text()
    assert "Not kept" in board.inner_text() and "1999" not in board.inner_text()
    tray(page).locator("button", has_text="I have an interview").click()
    page.wait_for_selector("text=Let's practise")
    pic("31-interview")
    if look == "narrow":
        page.locator("main button", has_text="All").first.click()
    page.click("main button:has-text('My details')")
    page.wait_for_selector("[data-rights=GB]")
    assert "Will need sponsorship" in page.inner_text("[data-rights=GB]") and "Up to 30 days" in page.inner_text("main")
    pic("32-my-details")
    assert page.errors == [], page.errors
    assert not bad, "\n".join(bad)


@needs_chrome
def test_change_an_answer_leave_one_for_later_and_stop(win, desk):  # noqa: F811
    a = desk()
    a.save_details(ME)
    page = win.start()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    page.locator("[data-slot=tray] >> text=Choose the file").or_(page.locator("[data-slot=tray] >> text=Add your resume")).wait_for()
    a.hunt.save_resume("cv.txt", "QXNoYSBSYW8gYW5hbHlzdCB3aXRoIFNRTCBhbmQgUHl0aG9u")
    page.reload()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    tray(page).locator("button", has_text="Start the application").click()
    page.wait_for_selector("text=May you work in", timeout=30_000)
    tray(page).locator("button", has_text="No").click()
    tray(page).locator("button", has_text="Back").click()                    # a slip can be taken back before anything is saved
    tray(page).locator("text=Question 1 of 2").wait_for()
    tray(page).locator("button", has_text="Yes").click()
    tray(page).locator("text=Question 2 of 2").wait_for()
    tray(page).locator("button", has_text="No").click()
    tray(page).locator("button", has_text="Up to 30 days").wait_for()
    tray(page).locator("button", has_text="I'll do it in the form").click()
    tray(page).locator("textarea").wait_for()
    page.keyboard.type("Because of the forecasts.")
    page.keyboard.press("Tab")
    tray(page).locator("button[aria-label='Send this answer']").click()
    tray(page).locator("button", has_text="I agree, tick it").click()
    tray(page).locator("button", has_text="Fill in the form").wait_for()
    page.click("[aria-label='Change the answer to Why do you want to work here?']")
    tray(page).locator("textarea").wait_for()
    page.keyboard.type("Because the numbers are checked.")
    tray(page).locator("button[aria-label='Send this answer']").click()
    tray(page).locator("button", has_text="Fill in the form").wait_for()
    assert [r["state"] for r in a.public()["rows"] if "Notice" in r["label"]] == ["hand"]
    page.locator("nav[aria-label='Your applications'] [data-job=n2]").click()              # one at a time
    assert tray(page).locator("button", has_text="Start the application").is_disabled() and "Finish your application to Northwind first" in tray(page).inner_text()
    nav(page, "Today")
    page.wait_for_selector("text=Check your application to Northwind")
    page.click("main button:has-text('Check it')")
    tray(page).locator("button", has_text="Stop").click()
    page.wait_for_selector("text=nothing was sent")
    assert a.run is None and page.errors == [], page.errors


@needs_chrome
@pytest.mark.parametrize(("url", "words", "press"), [("/closed.html", "I think this one is gone", "Skip this job"), ("/account.html", "I need a hand", "Look again")])
def test_when_there_is_no_form_it_says_so(win, desk, url, words, press):  # noqa: F811
    a = desk(url)
    a.save_details(ME)
    a.hunt.save_resume("cv.txt", "QXNoYSBSYW8gYW5hbHlzdCB3aXRoIFNRTCBhbmQgUHl0aG9u")
    page = win.start()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    tray(page).locator("button", has_text="Start the application").click()
    page.wait_for_selector(f"text={words}", timeout=30_000)
    shot(page, "33-stuck" + url[1:-5])
    tray(page).locator("button", has_text=press).click()
    if press == "Skip this job":
        page.wait_for_selector("text=Skipped, 1")
    assert page.errors == [], page.errors


@needs_chrome
def test_it_reads_the_posting_first_and_shows_the_sentence_that_rules_you_out(win, desk):  # noqa: F811
    a = desk()
    a.save_details(ME)
    a.hunt.save_resume("cv.txt", "QXNoYSBSYW8gYW5hbHlzdCB3aXRoIFNRTCBhbmQgUHl0aG9u")
    a.read_posting = lambda url: {"text": POSTING.format("You must be based in London three days a week. We are unable to sponsor visas for this role.")}
    page = win.start()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    tray(page).locator("button", has_text="Start the application").click()
    page.wait_for_selector("text=Have a look at this first.", timeout=20_000)
    assert "We are unable to sponsor visas for this role." in page.locator("[role=log]").inner_text() and not a.chrome().open
    page.wait_for_timeout(400)
    shot(page, "35-ruled-out")
    a.read_posting = lambda url: {"text": POSTING.format("You must be based in London three days a week.")}
    tray(page).locator("button", has_text="Stop").click()
    tray(page).locator("button", has_text="Start the application").click()
    page.wait_for_selector("text=Nothing in it rules you out", timeout=30_000)
    page.wait_for_selector("text=May you work in", timeout=30_000)
    assert "You must be based in London three days a week." in page.locator("[role=log]").inner_text()
    page.locator("text=Nothing in it rules you out").scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    shot(page, "36-read-again")
    assert page.errors == [], page.errors


@needs_chrome
def test_no_confirmation_is_a_question_and_a_job_opened_by_hand_is_the_persons_word(win, desk):  # noqa: F811
    a = desk("/form.html?quiet")
    a.save_details(ME)
    a.hunt.save_resume("cv.txt", "QXNoYSBSYW8gYW5hbHlzdCB3aXRoIFNRTCBhbmQgUHl0aG9u")
    a.save_rights({"country": "GB", "authorized": True, "needs_sponsorship": True})
    page = win.start()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    tray(page).locator("button", has_text="Start the application").click()
    tray(page).locator("button", has_text="Immediate").click(timeout=30_000)
    tray(page).locator("textarea").fill(WHY)
    tray(page).locator("button[aria-label='Send this answer']").click()
    tray(page).locator("button", has_text="I agree, tick it").click()
    tray(page).locator("button", has_text="Fill in the form").click()
    tray(page).locator("button", has_text="Show me the form").wait_for(timeout=30_000)
    js(a, "dob.value = '1999-01-02'; ok.checked = true; document.querySelector('[type=submit]').click()")
    page.wait_for_selector("text=I couldn't confirm it", timeout=20_000)
    page.wait_for_timeout(450)
    shot(page, "34-unsure")
    tray(page).locator("button", has_text="Yes, it went through").click()
    page.wait_for_selector("text=That's your word for it")
    page.click("[data-job=n2]")
    tray(page).locator("button", has_text="I'll do it myself").click()
    page.wait_for_selector("text=Did you send it?")
    assert len(win.opened) == 1
    tray(page).locator("button", has_text="I applied").click()
    until(page, "document.querySelectorAll('[data-column=applied] [data-job]').length === 2")
    assert json.loads(page.evaluate("JSON.stringify([...document.querySelectorAll('[data-column=applied] [data-job]')].map(e => e.innerText.includes('Confirmed')))")) == [False, False]
    assert page.errors == [], page.errors


@needs_chrome
def test_a_late_refresh_never_takes_back_an_answer_or_what_is_being_typed(win, desk):  # noqa: F811
    """On a slow computer a refresh asked for before an answer could arrive after it, bring the old question back and
    empty the box. GitHub's slowest machine found it on 26 December."""
    a = desk()
    a.save_details(ME)
    a.hunt.save_resume("cv.txt", "QXNoYSBSYW8gYW5hbHlzdCB3aXRoIFNRTCBhbmQgUHl0aG9u")
    page = win.start()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    tray(page).locator("button", has_text="Start the application").click()
    page.wait_for_selector("text=May you work in the United Kingdom", timeout=30_000)
    late, held = [], [True]
    page.route("**/v1/apply", lambda route: late.append((route, route.fetch())) if held[0] else route.continue_())       # read now, delivered later
    tray(page).locator("button", has_text="Yes").click()
    tray(page).locator("text=Question 2 of 2").wait_for()
    tray(page).locator("button", has_text="Yes").click()
    tray(page).locator("button", has_text="Up to 30 days").wait_for()
    page.wait_for_timeout(400)
    tray(page).locator("button", has_text="Up to 30 days").click()
    tray(page).locator("textarea").fill("Because the numbers")
    assert late
    held[0] = False
    for route, was in late:                                                                # the oldest news arrives last
        route.fulfill(response=was)
    page.wait_for_timeout(900)
    assert tray(page).locator("textarea").input_value() == "Because the numbers"
    assert page.errors == [], page.errors


@needs_chrome
def test_the_ai_suggests_a_figure_and_writes_up_notes_and_the_person_sends_them(win, desk):  # noqa: F811
    """Help with an answer, as the person meets it: a button beside the box, what comes back in the box to read and change, and a line that
    says what it rests on and what to check. Nothing is an answer until they send it."""
    from propelo.desktop import models
    a = desk("/greenhouse2.html")
    a.save_details(ME)
    a.hunt.save_resume("cv.txt", "QXNoYSBSYW8gYW5hbHlzdCB3aXRoIFNRTCBhbmQgUHl0aG9u")
    say = {}
    a.ai = lambda: {"provider": "anthropic", "key": "k", "base": "https://ai.example", "model": "m"}
    a.ask = lambda *x, **k: models.Turn("", [models.Call("1", "answer", dict(say))], None, {"input": 10, "output": 5})
    page = win.start()
    nav(page, "Applications")
    page.click("[data-job=n1]")
    tray(page).locator("button", has_text="Start the application").click()
    end = time.monotonic() + 40
    while not (a.run and a.run["state"] == "asking"):
        assert time.monotonic() < end, a.run and (a.run["state"], a.run["say"])
        time.sleep(.1)
    row = lambda words: next(r for r in a.public()["rows"] if words in r["label"])  # noqa: E731
    for words, value in (("Country", "United Kingdom +44"), ("first hear", "Job board")):
        a.answer({"key": row(words)["id"], "value": value})
    page.reload()
    nav(page, "Applications")
    page.click("[data-job=n1]")

    say.update(answer="38,000 GBP a year", why="An estimate for a data analyst in Leeds with two years.", need="")
    tray(page).locator("[data-draft]", has_text="Suggest a figure").click(timeout=20_000)
    tray(page).locator("[data-tip]", has_text="An estimate for a data analyst in Leeds with two years. It's a suggestion. Change it if you know better.").wait_for()
    assert tray(page).locator("input[aria-label*='salary']").input_value() == "38,000 GBP a year" and row("salary")["value"] is None
    shot(page, "38-suggested-figure")
    assert fits(page) and unnamed(page) == []
    tray(page).locator("button[aria-label='Send this answer']").click()
    tray(page).locator("button", has_text="C1").click()

    tray(page).locator("textarea").wait_for()
    assert tray(page).locator("[data-draft]").inner_text() == "Write a draft"
    page.keyboard.type("I ran the nightly loads for two years")
    say.update(answer="Yes. I ran the nightly loads for two years and cut failures by 40%.", why="", need="")
    tray(page).locator("[data-draft]", has_text="Write it up from my notes").click()
    tray(page).locator("[data-tip]", has_text="I couldn't find 40% in what you gave me, so keep it only if true.").wait_for()
    assert tray(page).locator("textarea").input_value() == "Yes. I ran the nightly loads for two years and cut failures by 40%." and row("hands-on")["value"] is None
    shot(page, "39-draft-to-read")
    assert fits(page) and unnamed(page) == []
    tray(page).locator("textarea").fill("Yes. I ran the nightly loads for two years.")
    tray(page).locator("button[aria-label='Send this answer']").click()
    until(page, "!document.querySelector('[data-slot=tray] textarea')")
    assert row("hands-on")["value"] == "Yes. I ran the nightly loads for two years." and row("salary")["value"] == "38,000 GBP a year"
