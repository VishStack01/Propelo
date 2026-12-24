"""The Jobs, Applications and Activity screens, used the way a person would, in a real browser."""

import os
import threading
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from test_desktop_hunt import Feed, feed_server  # noqa: F401 - a fixture

from propelo.desktop import keys as keystore
from propelo.desktop import runtime

UI = Path(__file__).resolve().parent.parent / "desktop" / "ui"
TOKEN = "t" * 40
SHOTS = os.environ.get("PROPELO_SHOTS")          # a folder: also keep a picture of every state


@pytest.fixture()
def win(tmp_path, feed_server):  # noqa: F811
    opened = []
    srv, rt = runtime.serve(str(tmp_path / "data"), TOKEN, ui_dir=str(UI), keys=keystore.MemoryKeys(), announce=False, feed_base=feed_server, opener=lambda u: opened.append(u) or True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"no browser to run the window in: {e}")

        def start(**ctx):
            page = browser.new_context(**{"viewport": {"width": 1100, "height": 720}, **ctx}).new_page()
            page.errors = []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html#token={TOKEN}")
            page.wait_for_selector("#app:not([hidden])")
            return page
        yield type("W", (), {"start": staticmethod(start), "opened": opened, "rt": rt, "tmp": tmp_path})
        browser.close()
    srv.shutdown()
    rt.hunt.stop()
    rt.hunt.wait(5)
    rt.store.close()


def shot(page, name):
    if SHOTS:
        page.screenshot(path=f"{SHOTS}/{name}.png")


def fill(page, tmp, resume=True):
    page.fill("#f-roles", "data analyst")
    page.select_option("#f-home", "IN")
    page.fill("#f-years", "2")
    page.check("[name=country][value=GB]")
    page.check("#f-visa")
    if resume:
        (tmp / "cv.txt").write_text("Data analyst with two years of SQL and Tableau dashboards, plus Python scripts.")
        page.set_input_files("#f-resume", str(tmp / "cv.txt"))


def test_first_run_find_approve_apply_and_the_record_of_it(win):
    page = win.start()
    # The app opens on one question, and asks for no account, key or permission.
    assert "What job are you looking for?" in page.inner_text("#jobs-body") and "no AI key" in page.inner_text("#jobs-body")
    shot(page, "01-first-run")
    page.fill("#f-roles", "data analyst")
    page.select_option("#f-home", "IN")
    page.uncheck("#f-remote")
    page.click("#look-go")
    page.wait_for_selector("#look-err:has-text('Choose at least one country')")
    assert page.input_value("#f-roles") == "data analyst"           # nothing typed is lost
    page.check("#f-remote")
    fill(page, win.tmp)
    page.click("#look-go")
    page.wait_for_selector("[data-job]")
    assert page.locator("[data-job]").count() == 3 and page.inner_text("#n-jobs") == "3"
    first = page.locator("[data-job]").first
    assert "Tailspin" in first.inner_text() and "SQL, Tableau, Python" in first.inner_text() and "UK sponsor register" in first.inner_text()
    assert "This looks like a scam" in page.locator("[data-job]").last.inner_text()
    first.locator("summary").click()
    shot(page, "02-jobs")
    # Approve from the keyboard: the card leaves and the next one is ready.
    first.locator("[data-to=approved]").focus()
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelectorAll('#jobs-body [data-job]').length === 2")
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Approve Data Analyst at Northwind"
    assert "It's in Applications" in page.inner_text("#toast")
    page.click("#toast [data-undo]")
    page.wait_for_function("document.querySelectorAll('#jobs-body [data-job]').length === 3")
    page.locator("[data-job] [data-to=approved]").first.click()
    page.wait_for_function("document.querySelectorAll('#jobs-body [data-job]').length === 2")
    page.locator("[data-job] [data-to=skipped]").last.click()
    page.wait_for_function("document.querySelectorAll('#jobs-body [data-job]').length === 1")
    # Applications: opening the page is not applying; only the person can say they applied.
    page.click('[data-view="apps"]')
    row = page.locator("#apps-body section [data-job]")
    row.wait_for()
    assert row.count() == 1 and "Ready to apply" in page.inner_text("#apps-body") and "doesn't fill in forms yet" in page.inner_text("#apps-body")
    row.locator("[data-open]").click()
    page.wait_for_selector("text=Did you send it?")
    assert win.opened == ["https://jobs.example.com/b-analyst"] and "Applied" not in page.inner_text("#apps-body section h2")
    shot(page, "03-did-you-send-it")
    page.click("[data-to=applied]")
    page.wait_for_selector("text=You said you applied")
    assert "hasn't checked that it arrived" in page.inner_text("#apps-body")
    page.click(".skipped summary")
    shot(page, "04-applied")
    page.click(".skipped [data-to=found]")
    page.wait_for_function("document.querySelector('#n-jobs').textContent === '2'")
    page.click('[data-view="activity"]')
    page.wait_for_selector(".log li")
    log = page.inner_text(".log")
    assert "You said you applied to Data Analyst at Tailspin" in log and "3 new ones fit" in log and "Read your resume, cv.txt" in log
    shot(page, "05-activity")
    assert page.errors == [], page.errors
    # Closed and opened again: everything is where it was.
    page.context.close()
    page = win.start()
    assert page.locator("#jobs-body [data-job]").count() == 2 and page.inner_text("#n-apps") == "1"


def test_stop_failure_and_empty_say_what_happened(win):
    page = win.start()
    fill(page, win.tmp, resume=False)
    Feed.slow = 0.25
    page.click("#look-go")
    page.wait_for_selector("#hunt-stop:visible")
    assert "Looking for jobs" in page.inner_text("#jobs-body") and not page.is_visible("#hunt-find")
    shot(page, "06-looking")
    page.keyboard.press("Escape")                                    # Esc stops, from anywhere in the window
    page.wait_for_selector("text=You stopped the search")
    assert not page.is_visible("#hunt-stop") and page.is_visible("#hunt-find")
    shot(page, "07-stopped")
    Feed.slow, Feed.broken = 0.0, True
    page.click("#hunt-find")
    page.wait_for_selector("#jobs-body .notice.bad")
    assert page.inner_text("#hunt-status") == ""
    assert "Nothing was changed" in page.inner_text("#jobs-body .notice.bad")
    shot(page, "08-failed")
    Feed.broken = False
    page.click("[data-again]")
    page.wait_for_selector("[data-job]")
    for left in (2, 1, 0):
        page.locator("[data-to=skipped]").first.click()
        page.wait_for_function(f"document.querySelectorAll('#jobs-body [data-job]').length === {left}")
    assert "You've been through them all" in page.inner_text("#jobs-body")
    shot(page, "09-none-left")
    page.click('[data-view="apps"]')
    page.wait_for_selector("text=Nothing here yet")
    shot(page, "10-no-applications")
    assert page.errors == [], page.errors


def test_a_posting_can_never_run_code_in_the_window(win):
    evil = '<img src=x onerror="window.hacked=1">'
    Feed.rows = [{**Feed.rows[0], "company": evil, "title": "Data Analyst " + evil, "location": "London, United Kingdom " + evil, "id": "x-1", "salary": evil}]
    page = win.start()
    fill(page, win.tmp, resume=False)
    page.click("#look-go")
    page.wait_for_selector("[data-job]")
    page.locator("[data-to=approved]").click()
    page.click('[data-view="apps"]')
    page.wait_for_selector("#apps-body [data-job]")
    page.click('[data-view="activity"]')
    page.wait_for_selector(".log li")
    assert page.evaluate("window.hacked") is None and page.locator("#app img[src=x]").count() == 0


@pytest.mark.parametrize("name,ctx", [("dark", {"color_scheme": "dark"}), ("narrow", {"viewport": {"width": 420, "height": 700}})])
def test_dark_and_narrow_windows_fit_and_every_field_has_a_name(win, name, ctx):
    page = win.start(**ctx)
    fits = "[...document.querySelectorAll('.main:not([hidden]) .page')].every(e => e.scrollWidth <= e.clientWidth) && document.documentElement.scrollWidth <= innerWidth"
    assert page.evaluate(fits)
    assert page.evaluate("[...document.querySelectorAll('input,select,textarea')].filter(e => !e.labels.length && !e.getAttribute('aria-label')).map(e => e.id)") == []
    shot(page, f"11-{name}-first-run")
    fill(page, win.tmp)
    page.click("#look-go")
    page.wait_for_selector("[data-job]")
    assert page.evaluate(fits)
    shot(page, f"12-{name}-jobs")
    page.locator("[data-to=approved]").first.click()
    page.click('[data-view="apps"]')
    page.wait_for_selector("#apps-body [data-job]")
    assert page.evaluate(fits)
    shot(page, f"13-{name}-applications")
    if name == "narrow":
        page.click("[data-settings]")
        assert page.is_visible("#view-settings")
    assert page.errors == [], page.errors


def _ready(win, page):
    fill(page, win.tmp)
    page.click("#look-go")
    page.wait_for_selector("[data-job]")
    page.locator("[data-to=approved]").first.click()
    page.wait_for_function("document.querySelector('#n-apps').textContent === '1'")
    win.rt.team.read_posting = lambda url: {"text": "We need SQL, Tableau and Power BI. " * 12 + "2+ years of experience required."}


def _bot(page, bot, task=None):
    page.click('[data-view="team"]')
    page.click(f"[data-bot={bot}]")
    if task:
        page.click(f'[data-task="{task}"]')


def test_every_bot_works_from_its_own_page(win):
    page = win.start()
    page.click('[data-view="team"]')
    page.wait_for_selector(".bot")
    assert page.locator(".bot").count() == 10
    shot(page, "20-team")
    _bot(page, "tailor", "compare")
    page.wait_for_selector("text=Approve a job first")                       # nothing to work on yet: it says so and offers the way
    page.click("[data-see-jobs]")
    _ready(win, page)
    _bot(page, "gatekeeper", "visa")
    assert not page.is_visible("#g-permitEnd")                               # only the dates this visa needs are asked for
    page.select_option("#g-status", "uk-graduate")
    page.fill("#g-permitEnd", "2099-01-01")
    page.click("#bot-form button[type=submit]")
    page.wait_for_selector("text=days left on your Graduate visa")
    shot(page, "21-gatekeeper")
    page.locator("[data-link]").first.click()
    page.wait_for_function("document.querySelector('#toast').textContent.includes('Opened')")
    assert win.opened[-1].startswith("https://www.gov.uk/")
    for bot, task, want in (("guide", "dates", "What to do next"), ("builder", "resume", "to fix"), ("researcher", "employers", "record of sponsoring"), ("tracker", "due", "Nothing to follow up")):
        _bot(page, bot, task)
        page.wait_for_selector(f"#bot-answer .answer >> text={want}")
    _bot(page, "tailor", "compare")
    page.click("#bot-form button[type=submit]")
    page.wait_for_selector(".answer >> text=Power BI")
    shot(page, "22-tailor")
    _bot(page, "networker", "people")
    page.fill("#g-me", "Priya Example")
    page.fill("#g-school", "University of Leeds")
    page.click("#bot-form button[type=submit]")
    page.wait_for_selector(".draft")
    assert "University of Leeds alumni" in page.inner_text(".links") and "you send the message" in page.inner_text(".answer")
    shot(page, "23-networker")
    page.click('[data-task="cost"]')
    page.click("#bot-form button[type=submit]")
    page.wait_for_selector(".draft >> text=certificate of sponsorship")
    _bot(page, "analyst", "offer")
    page.select_option("#g-country", "GB")
    page.fill("#g-pay", "30000")
    page.click("#bot-form button[type=submit]")
    page.wait_for_selector(".answer >> text=below the Skilled Worker salary floors")
    page.click('[data-view="activity"]')
    page.wait_for_selector(".log >> text=Nothing was sent")
    assert page.errors == [], page.errors


def test_coach_checks_an_answer_and_a_new_name_is_used_everywhere(win):
    page = win.start()
    (win.tmp / "cv.txt").write_text("Priya Example\nCut the weekly reporting time by 40% with SQL and Python scripts.\nBuilt dashboards that 25 managers open every Monday morning.")
    _bot(page, "coach", "drill")
    page.wait_for_selector("#bot-answer .bad >> text=Add your resume first")
    page.click('[data-view="jobs"]')
    page.fill("#f-roles", "data analyst")
    page.select_option("#f-home", "GB")
    page.set_input_files("#f-resume", str(win.tmp / "cv.txt"))
    page.click("#look-go")
    page.wait_for_function("document.querySelector('#hunt-status').textContent.includes('Checked')")
    _bot(page, "coach", "drill")
    page.wait_for_selector(".ask")
    page.fill("#q-0", "I cut it by 60%, measured before and after.")
    page.locator(".ask button").first.click()
    page.wait_for_selector(".said >> text=Your resume says 40%; you said 60%.")
    shot(page, "24-coach")
    page.click("#bot-rename")
    page.fill("#dialog-input", "Maya")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('#team-title').textContent === 'Maya'")
    page.click("#bot-back")
    page.wait_for_selector(".bot >> text=Maya")
    page.click('[data-view="activity"]')
    page.wait_for_selector(".log >> text=Maya")
    assert page.errors == [], page.errors


@pytest.mark.parametrize("name,ctx", [("dark", {"color_scheme": "dark"}), ("narrow", {"viewport": {"width": 420, "height": 700}})])
def test_the_team_fits_dark_and_narrow_windows(win, name, ctx):
    page = win.start(**ctx)
    page.click('[data-view="team"]')
    page.wait_for_selector(".bot")
    fits = "[...document.querySelectorAll('.main:not([hidden]) .page')].every(e => e.scrollWidth <= e.clientWidth) && document.documentElement.scrollWidth <= innerWidth"
    assert page.evaluate(fits)
    shot(page, f"25-{name}-team")
    page.click("[data-bot=networker]")
    assert page.evaluate(fits)
    shot(page, f"26-{name}-networker")
    assert page.errors == [], page.errors
