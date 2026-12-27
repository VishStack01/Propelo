"""The Jobs, Applications and Activity screens, used the way a person would, in a real browser."""

import os
import threading

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import SRC, built, until
from test_desktop_hunt import Feed, feed_server  # noqa: F401 - a fixture

from propelo.desktop import keys as keystore
from propelo.desktop import runtime

TOKEN = "t" * 40
SHOTS = os.environ.get("PROPELO_SHOTS")          # a folder: also keep a picture of every state


@pytest.fixture()
def win(tmp_path, feed_server):  # noqa: F811
    opened = []
    srv, rt = runtime.serve(str(tmp_path / "data"), TOKEN, ui_dir=built(), keys=keystore.MemoryKeys(), announce=False, feed_base=feed_server, opener=lambda u: opened.append(u) or True)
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
            page.wait_for_selector("main h1")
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


def nav(page, name):
    page.click(f"nav:visible button:has-text('{name}')")


def count(page, name):
    return page.locator("nav:visible button", has_text=name).locator(".count").inner_text()


def fits(page):
    return page.evaluate("[...document.querySelectorAll('main, main *')].filter(e => /auto|scroll/.test(getComputedStyle(e).overflowX) || e.tagName === 'MAIN').every(e => e.scrollWidth <= e.clientWidth + 1) && document.documentElement.scrollWidth <= innerWidth")


def unnamed(page):
    return page.evaluate("[...document.querySelectorAll('input,select,textarea,button')].filter(e => !e.labels?.length && !e.getAttribute('aria-label') && !e.textContent.trim() && e.getAttribute('aria-hidden') !== 'true').map(e => e.outerHTML.slice(0, 90))")


def cards(page, n):
    until(page, f"document.querySelectorAll('[aria-label=\"Jobs to decide on\"] [data-job]').length === {n}")


def quick(page):
    """Past the first run's pages, to the one form that only searches. test_desktop_welcome.py walks through the pages."""
    if not page.locator("#roles").count():
        page.click("text=Skip this and only search")


def fill(page, tmp, resume=True):
    quick(page)
    page.fill("#roles", "data analyst")
    page.select_option("#home", "IN")
    page.fill("#years", "2")
    page.get_by_label("United Kingdom").check()
    page.check("#visa")
    if resume:
        (tmp / "cv.txt").write_text("Data analyst with two years of SQL and Tableau dashboards, plus Python scripts.")
        page.set_input_files("#resume", str(tmp / "cv.txt"))


def test_first_run_find_approve_apply_and_the_record_of_it(win):
    page = win.start()
    assert "No account and no payment" in page.inner_text("main")
    quick(page)
    # One question, and no account, key or permission.
    assert page.inner_text("main h1") == "What job are you looking for?" and "no AI key" in page.inner_text("main")
    shot(page, "01-first-run")
    page.fill("#roles", "data analyst")
    page.select_option("#home", "IN")
    remote = page.get_by_label("Remote jobs I can do from home")
    remote.uncheck()
    page.click("main button[type=submit]")
    page.wait_for_selector("[data-slot=field-error]:has-text('Choose at least one country')")
    assert page.input_value("#roles") == "data analyst"             # nothing typed is lost
    remote.check()
    fill(page, win.tmp)
    page.click("main button[type=submit]")
    cards(page, 3)
    assert count(page, "Jobs") == "3"
    sheet = page.locator("main article")
    assert "Tailspin" in sheet.inner_text() and "SQL, Tableau, Python" in sheet.inner_text() and "On the UK register of licensed sponsors, as Tailspin" in sheet.inner_text() and "Doesn't mention sponsorship" in sheet.inner_text()
    assert "Looks like a scam" in page.locator("main [data-job]").last.inner_text()
    page.locator("main [data-job]").last.click()
    assert "This looks like a scam" in sheet.inner_text()
    shot(page, "02-jobs-scam")
    # The whole list can be worked from the keyboard: K and J move, A approves, and the next job is ready.
    page.keyboard.press("k")
    page.keyboard.press("k")
    until(page, "document.querySelector('main article').getAttribute('aria-label').includes('Tailspin')")
    shot(page, "02-jobs")
    page.keyboard.press("a")
    cards(page, 2)
    until(page, "document.querySelector('main article').getAttribute('aria-label') === 'Data Analyst at Northwind'")
    until(page, "document.activeElement.dataset.decide === 'approved'")
    assert "It's in Applications" in page.inner_text("[data-slot=note]")
    page.click("[data-slot=note] >> text=Undo")
    cards(page, 3)
    page.locator("main [data-job]", has_text="Tailspin").click()
    page.click("[data-decide=approved]")
    cards(page, 2)
    page.locator("main [data-job]").last.click()
    page.keyboard.press("s")
    cards(page, 1)
    # Today: what is waiting, from the bot whose job it is.
    nav(page, "Today")
    page.wait_for_selector("text=1 approved job to apply to")
    assert "1 job to decide on" in page.inner_text("main") and "Tell me about your visa" in page.inner_text("main")
    shot(page, "03-today")
    # Applications: opening the page is not applying; only the person can say they applied.
    page.click("main button:has-text('Start')")
    ready, applied, tray = page.locator("[data-column=ready] [data-job]"), page.locator("[data-column=applied] [data-job]"), page.locator("[data-slot=tray]")
    ready.wait_for()
    assert ready.count() == 1 and applied.count() == 0
    tray.locator("text=I'll do it myself").click()
    page.wait_for_selector("text=Did you send it?")
    assert win.opened == ["https://jobs.example.com/b-analyst"] and applied.count() == 0
    shot(page, "04-did-you-send-it")
    nav(page, "Today")
    assert page.locator("main li").first.inner_text().find("Did you apply to Tailspin?") >= 0       # the first thing asked
    nav(page, "Applications")
    tray.locator("button", has_text="I applied").click()
    applied.wait_for()
    assert "You said so" in applied.inner_text() and "I haven't seen a confirmation" in page.inner_text("[role=log]")
    page.click("nav summary:has-text('Skipped')")
    shot(page, "05-applied")
    page.click("text=Put back")
    until(page, "![...document.querySelectorAll('summary')].some(e => e.textContent.startsWith('Skipped'))")
    assert count(page, "Jobs") == "2"
    nav(page, "Activity")
    page.wait_for_selector("[data-slot=log] li")
    log = page.inner_text("[data-slot=log]")
    assert "You said you applied to Data Analyst at Tailspin" in log and "3 new ones fit" in log and "Read your resume, cv.txt" in log
    shot(page, "06-activity")
    assert page.errors == [], page.errors
    # Closed and opened again: everything is where it was, and the app opens on Today.
    page.context.close()
    page = win.start()
    assert page.inner_text("main h1") == "Today" and count(page, "Jobs") == "2" and count(page, "Applications") == "1"


def test_an_application_moves_along_and_refuses_what_makes_no_sense(win):
    page = win.start()
    fill(page, win.tmp, resume=False)
    page.click("main button[type=submit]")
    cards(page, 3)
    page.keyboard.press("a")
    cards(page, 2)
    nav(page, "Applications")
    page.wait_for_selector("[data-column=ready] [data-job]")
    page.focus("[aria-label^=Move]")                                  # every move works without a mouse
    page.keyboard.press("Enter")
    page.wait_for_selector("[role=menu]")
    assert "offer" not in page.inner_text("[role=menu]")              # nobody has an offer from a job they haven't applied to
    page.keyboard.press("Enter")
    page.wait_for_selector("[data-column=applied] [data-job]")
    page.locator("[data-slot=tray] button", has_text="I have an interview").click()
    page.wait_for_selector("[data-column=interview] [data-job]")
    shot(page, "07-interview")
    nav(page, "Today")
    page.wait_for_selector("text=Get ready for")
    assert page.errors == [], page.errors


def test_find_anything_opens_a_task_a_job_and_a_screen(win):
    page = win.start()
    fill(page, win.tmp, resume=False)
    page.click("main button[type=submit]")
    cards(page, 3)
    page.keyboard.press("Control+k")
    page.keyboard.type("check an offer")
    shot(page, "08-find")
    page.keyboard.press("Enter")
    page.wait_for_selector("#g-pay")
    assert page.inner_text("main h1") == "Analyst"
    page.keyboard.press("Control+k")
    page.keyboard.type("northwind")
    page.keyboard.press("Enter")
    until(page, "document.querySelector('main article')?.getAttribute('aria-label') === 'Data Analyst at Northwind'")
    page.keyboard.press("Control+k")
    page.keyboard.press("Escape")
    page.wait_for_selector("[role=dialog]", state="detached")
    assert page.errors == [], page.errors


def test_stop_failure_and_empty_say_what_happened(win):
    page = win.start()
    fill(page, win.tmp, resume=False)
    Feed.slow = 0.25
    page.click("main button[type=submit]")
    page.wait_for_selector("text=Scout is looking")
    assert page.is_visible("main button:has-text('Stop')") and not page.is_visible("main button:has-text('Find new jobs')")
    shot(page, "09-looking")
    nav(page, "Team")                                                # working is visible, and can be stopped, from every screen
    page.wait_for_selector("aside [aria-label='Stop the search']")
    page.keyboard.press("Escape")                                    # Esc stops, from anywhere in the window
    page.wait_for_selector("aside [aria-label='Stop the search']", state="detached")
    nav(page, "Jobs")
    page.wait_for_selector("text=You stopped the search")
    assert not page.is_visible("main button:has-text('Stop')") and page.is_visible("main button:has-text('Find new jobs')")
    shot(page, "10-stopped")
    Feed.slow, Feed.broken = 0.0, True
    page.locator("main button:has-text('Find new jobs')").first.click()
    page.wait_for_selector("[role=alert]")
    assert "Nothing was changed" in page.inner_text("[role=alert]")
    shot(page, "11-failed")
    Feed.broken = False
    page.click("text=Try again")
    cards(page, 3)
    page.keyboard.press("s")                                         # a double press decides only the job that was showing
    page.keyboard.press("s")
    cards(page, 2)
    page.wait_for_timeout(500)
    cards(page, 2)
    page.click("[data-decide=skipped]")
    cards(page, 1)
    page.click("[data-decide=skipped]")
    page.wait_for_selector("text=You've been through them all")
    shot(page, "12-none-left")
    nav(page, "Applications")
    page.wait_for_selector("text=Nothing here yet")
    shot(page, "13-no-applications")
    assert page.errors == [], page.errors


def test_a_posting_can_never_run_code_in_the_window(win):
    evil = '<img src=x onerror="window.hacked=1">'
    Feed.rows = [{**Feed.rows[0], "company": evil, "title": "Data Analyst " + evil, "location": "London, United Kingdom " + evil, "id": "x-1", "salary": evil}]
    page = win.start()
    fill(page, win.tmp, resume=False)
    page.click("main button[type=submit]")
    page.wait_for_selector("main [data-job]")
    page.wait_for_selector("main article >> text=<img src=x")
    page.click("[data-decide=approved]")
    page.wait_for_selector("text=You've been through them all")
    nav(page, "Applications")
    page.wait_for_selector("[data-column] [data-job]")
    nav(page, "Activity")
    page.wait_for_selector("[data-slot=log] li")
    assert page.evaluate("window.hacked") is None and page.locator("img[src=x]").count() == 0


@pytest.mark.parametrize("name,ctx", [("dark", {"color_scheme": "dark"}), ("narrow", {"viewport": {"width": 420, "height": 700}})])
def test_dark_and_narrow_windows_fit_and_every_field_has_a_name(win, name, ctx):
    page = win.start(**ctx)
    assert fits(page)
    assert unnamed(page) == []
    shot(page, f"11-{name}-first-run")
    fill(page, win.tmp)
    page.click("main button[type=submit]")
    page.wait_for_selector("main [data-job]")
    assert fits(page)
    shot(page, f"12-{name}-jobs")
    if name == "narrow":                                             # one thing at a time: the list, then the job, and back
        page.locator("main [data-job]").first.click()
        shot(page, "14-narrow-job")
        assert fits(page)
        page.click("text=All jobs")
        page.locator("main [data-job]").first.click()
    page.click("[data-decide=approved]")
    page.wait_for_selector("[data-slot=note]")
    for v in ("Today", "Appl", "Team", "Activity", "Chat", "Settings"):
        page.locator("button:visible", has_text=v).first.click()
        page.wait_for_timeout(120)
        assert fits(page), v
        assert unnamed(page) == [], v
        shot(page, f"15-{name}-{v.lower()}")
    assert page.errors == [], page.errors


def _ready(win, page):
    fill(page, win.tmp)
    page.click("main button[type=submit]")
    page.wait_for_selector("main [data-job]")
    page.click("[data-decide=approved]")
    cards(page, 2)
    win.rt.team.read_posting = lambda url: {"text": "We need SQL, Tableau and Power BI. " * 12 + "2+ years of experience required."}


def _bot(page, bot, task=None):
    nav(page, "Team")
    page.click(f"[data-bot={bot}]")
    if task:
        page.click(f'[data-task="{task}"]')


def test_every_bot_works_from_its_own_page(win):
    page = win.start()
    nav(page, "Team")
    page.wait_for_selector("[data-bot]")
    assert page.locator("[data-bot]").count() == 10
    shot(page, "20-team")
    _bot(page, "tailor", "compare")
    page.wait_for_selector("text=Approve a job first")                       # nothing to work on yet: it says so and offers the way
    page.click("[data-see-jobs]")
    _ready(win, page)
    _bot(page, "gatekeeper", "visa")
    assert not page.is_visible("#g-permitEnd")                               # only the dates this visa needs are asked for
    page.select_option("#g-status", "uk-graduate")
    page.fill("#g-permitEnd", "2099-01-01")
    page.click("[data-slot=task-form] button[type=submit]")
    page.wait_for_selector("text=days left on your Graduate visa")
    shot(page, "21-gatekeeper")
    page.locator("[data-link]").first.click()
    until(page, "document.querySelector('[data-slot=note]')?.textContent.includes('Opened')")
    assert win.opened[-1].startswith("https://www.gov.uk/")
    for bot, task, want in (("guide", "dates", "What to do next"), ("builder", "resume", "to fix"), ("researcher", "employers", "record of sponsoring"), ("tracker", "due", "Nothing to follow up")):
        _bot(page, bot, task)
        page.wait_for_selector(f"[data-slot=answer] >> text={want}")
    _bot(page, "tailor", "compare")
    page.click("[data-slot=task-form] button[type=submit]")
    page.wait_for_selector("[data-slot=answer] >> text=Power BI")
    shot(page, "22-tailor")
    _bot(page, "networker", "people")
    page.fill("#g-me", "Priya Example")
    page.fill("#g-school", "University of Leeds")
    page.click("[data-slot=task-form] button[type=submit]")
    page.wait_for_selector("[data-slot=draft]")
    assert "University of Leeds alumni" in page.inner_text("[data-slot=links]") and "you send the message" in page.inner_text("[data-slot=answer]")
    shot(page, "23-networker")
    page.click('[data-task="cost"]')
    page.click("[data-slot=task-form] button[type=submit]")
    page.wait_for_selector("[data-slot=draft] >> text=certificate of sponsorship")
    _bot(page, "analyst", "offer")
    page.select_option("#g-country", "GB")
    page.fill("#g-pay", "30000")
    page.click("[data-slot=task-form] button[type=submit]")
    page.wait_for_selector("[data-slot=answer] >> text=below the Skilled Worker salary floors")
    nav(page, "Activity")
    page.wait_for_selector("[data-slot=log] >> text=Nothing was sent")
    assert page.errors == [], page.errors


def test_coach_checks_an_answer_and_a_new_name_is_used_everywhere(win):
    page = win.start()
    (win.tmp / "cv.txt").write_text("Priya Example\nCut the weekly reporting time by 40% with SQL and Python scripts.\nBuilt dashboards that 25 managers open every Monday morning.")
    _bot(page, "coach", "drill")
    page.wait_for_selector("[role=alert] >> text=Add your resume first")
    nav(page, "Jobs")
    quick(page)
    page.fill("#roles", "data analyst")
    page.select_option("#home", "GB")
    page.set_input_files("#resume", str(win.tmp / "cv.txt"))
    page.click("main button[type=submit]")
    page.wait_for_selector("text=Jobs as of")
    _bot(page, "coach", "drill")
    page.wait_for_selector("[data-slot=question]")
    page.fill("#q-0", "I cut it by 60%, measured before and after.")
    page.locator("[data-slot=question] button").first.click()
    page.wait_for_selector("[data-slot=verdict] >> text=Your resume says 40%; you said 60%.")
    shot(page, "24-coach")
    page.click("[data-rename]")
    page.fill("[role=dialog] input", "Maya")
    page.keyboard.press("Enter")
    until(page, "document.querySelector('main h1').textContent === 'Maya'")
    page.click("[data-back]")
    page.wait_for_selector("[data-bot] >> text=Maya")
    nav(page, "Activity")
    page.wait_for_selector("[data-slot=log] >> text=Maya")
    assert page.errors == [], page.errors


@pytest.mark.parametrize("name,ctx", [("dark", {"color_scheme": "dark"}), ("narrow", {"viewport": {"width": 420, "height": 700}})])
def test_the_team_fits_dark_and_narrow_windows(win, name, ctx):
    page = win.start(**ctx)
    nav(page, "Team")
    page.wait_for_selector("[data-bot]")
    assert fits(page)
    shot(page, f"25-{name}-team")
    page.click("[data-bot=networker]")
    assert fits(page)
    shot(page, f"26-{name}-networker")
    assert page.errors == [], page.errors


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_no_screen_fails_the_accessibility_scan(win, theme):
    """axe-core's WCAG 2.2 A and AA rules on every screen, including the open form, menu, search and an error."""
    axe = (SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8")
    page = win.start(color_scheme=theme, reduced_motion="reduce")
    page.evaluate(axe + ";0")
    bad = []

    def scan(where):
        page.wait_for_timeout(350)                                  # colours are read after anything fading in has arrived
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")
        bad.extend(f"{where}: {f}" for f in found)
    scan("first run")
    fill(page, win.tmp)
    page.click("main button[type=submit]")
    cards(page, 3)
    scan("jobs")
    page.locator("main [data-job]").last.click()
    scan("scam")
    page.keyboard.press("k")
    page.click("[data-decide=approved]")
    cards(page, 2)
    page.locator("main [data-job]").first.click()
    page.keyboard.press("s")
    cards(page, 1)
    scan("message")
    for v in ("Today", "Applications", "Team", "Activity", "Chat", "Settings"):
        page.locator("button:visible", has_text=v).first.click()
        scan(v)
    page.locator("#providers summary").first.click()
    page.click("[data-save=anthropic]")
    page.wait_for_selector("[data-msg=anthropic][data-tone=err]")
    scan("provider error")
    _bot(page, "gatekeeper", "visa")
    page.select_option("#g-status", "uk-graduate")
    page.fill("#g-permitEnd", "2099-01-01")
    page.click("[data-slot=task-form] button[type=submit]")
    page.wait_for_selector("[data-slot=answer] h2")
    scan("bot answer")
    nav(page, "Applications")
    page.click("[aria-label^=Move]")
    scan("menu")
    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    scan("search")
    assert not bad, "\n".join(bad)


def _helper(page):
    """The window that a tap on Command opens, beside the main one's data."""
    address = page.url.replace("index.html", "index.html?quick=1")
    h = page.context.new_page()
    h.set_viewport_size({"width": 440, "height": 560})
    h.errors = []
    h.on("pageerror", lambda e: h.errors.append(str(e)))
    h.on("console", lambda m: h.errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    h.goto(address)
    h.wait_for_selector("[data-slot=helper]")
    return h


def test_the_helper_understands_a_request_and_does_it_there(win):
    page = win.start()
    h = _helper(page)
    assert h.is_disabled("#quick-input") and h.is_visible("text=Get started")       # nothing can be asked before it knows what job
    shot(h, "30-helper-first")
    h.close()
    fill(page, win.tmp)
    page.click("main button[type=submit]")
    cards(page, 3)
    h = _helper(page)
    until(h, "document.activeElement.id === 'quick-input'")
    assert "Find new jobs" in h.inner_text("[data-slot=helper]") and "Decide on 3 jobs" in h.inner_text("[data-slot=helper]")
    shot(h, "31-helper")
    for f in win.rt.hunt.dir.iterdir():                                             # nothing saved yet, and it arrives slowly
        f.unlink()
    Feed.slow = 0.3
    h.keyboard.type("can you please look for new jobs")
    h.keyboard.press("Enter")
    h.wait_for_selector("#quick-stop")
    shot(h, "32-helper-working")
    h.keyboard.press("Escape")                                                      # Esc stops the work, not the helper
    h.wait_for_selector("text=Nothing was changed")
    Feed.slow = 0.0
    h.keyboard.press("Escape")
    h.keyboard.type("find jobs")
    h.keyboard.press("Enter")
    h.wait_for_selector("text=No new jobs this time")
    h.keyboard.press("Escape")
    h.keyboard.type("check my cv")
    h.keyboard.press("Enter")
    h.wait_for_selector("[data-result] >> text=to fix")
    assert "Brain builder" in h.inner_text("[data-slot=helper]")                      # the bot that did it is the one you see
    shot(h, "33-helper-result")
    h.keyboard.press("Escape")
    h.click("[data-wish=today]")
    h.wait_for_selector("text=Open Today")
    h.keyboard.press("Escape")
    h.keyboard.type("northwind")
    assert h.locator("[data-wish]").first.inner_text().strip() == "Data Analyst at Northwind"
    h.fill("#quick-input", "what is the capital of peru")                             # it says what it can't do, and offers what it can
    h.keyboard.press("Enter")
    h.wait_for_selector("text=I can't answer that yet")
    assert h.locator("[data-wish]").count() >= 3
    shot(h, "34-helper-sorry")
    assert h.errors == [], h.errors


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_helper_passes_the_accessibility_scan(win, theme):
    axe = (SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8")
    page = win.start(color_scheme=theme, reduced_motion="reduce")
    fill(page, win.tmp)
    page.click("main button[type=submit]")
    cards(page, 3)
    h = _helper(page)
    h.evaluate(axe + ";0")
    scan = "axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || ''))))"
    h.wait_for_timeout(300)
    assert h.evaluate(scan) == []
    h.click("[data-wish=today]")
    h.wait_for_selector("text=Open Today")
    h.wait_for_timeout(300)
    shot(h, f"35-helper-{theme}")
    assert h.evaluate(scan) == []
