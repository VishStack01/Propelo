"""The first run: from a resume to the first search, the way a person does it. The resumes are made up."""

import sys
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import SRC, until
from test_desktop_hunt import feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import cards, fits, shot, unnamed, win  # noqa: F401 - win is a fixture

from propelo.apply import answers as A

ROOT = Path(__file__).resolve().parent.parent
CV = """ASHA MENON
Data Analyst
Leeds, United Kingdom | asha.menon@example.com | +44 7700 900123 | linkedin.com/in/asha-menon-example
SUMMARY
Analyst who likes clear numbers.
EXPERIENCE
Data Analyst, Northwind Foods, Leeds, Jan 2023 - Present
- Built SQL and Tableau dashboards used by 40 people
Reporting Assistant, Tailspin Toys, Leeds, Jan 2021 - Dec 2022
- Cut the weekly report from 5 hours to 1 with Python
EDUCATION
MSc Data Science, University of Leeds, 2019-2020
SKILLS
SQL, Python, Tableau, Excel"""
LOOKS = {"light": {}, "dark": {"color_scheme": "dark", "reduced_motion": "reduce"}, "narrow": {"viewport": {"width": 420, "height": 760}, "reduced_motion": "reduce"}}


def upload(page, text=CV, name="cv.txt"):
    page.get_by_label("Your resume", exact=True).set_input_files({"name": name, "mimeType": "text/plain", "buffer": text.encode()})


def go_on(page, h1):
    page.locator("main button[type=submit]").click()
    page.wait_for_selector(f"main h1:has-text(\"{h1}\")")


def brief(page):
    return page.get_by_label("Your brief", exact=True).inner_text()


@pytest.mark.parametrize("look", LOOKS)
def test_from_a_resume_to_the_first_jobs(win, look):  # noqa: F811
    s, page, bad = win.rt.store, win.start(**LOOKS[look]), []
    page.evaluate((SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0")

    def pic(name):
        page.wait_for_timeout(450)
        shot(page, f"welcome-{look}-{name}")
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")
        bad.extend([f"{name}: {f}" for f in found] + ([] if fits(page) else [f"{name}: wider than its window"]) + [f"{name}: no name on {x}" for x in unnamed(page)])
    assert page.inner_text("main h1") == "Start with your resume" and "No account" in page.inner_text("main")
    pic("1-resume")
    upload(page)
    page.wait_for_selector("main h1:has-text('Is this you?')")
    got = {k: page.input_value(f"#w-{k}") for k in ("first_name", "last_name", "email", "phone", "job_title", "company")}
    assert got == {"first_name": "Asha", "last_name": "Menon", "email": "asha.menon@example.com", "phone": "+44 7700 900123", "job_title": "Data Analyst", "company": "Northwind Foods"}
    assert "Asha Menon" in brief(page) and "Data Analyst at Northwind Foods" in brief(page) and "SQL, Python, Tableau, Excel" in brief(page)
    page.click("text=What I read on your resume")
    assert "Reporting Assistant, Tailspin Toys" in page.inner_text("main form") and "MSc Data Science, University of Leeds" in page.inner_text("main form")
    assert not s.get("hunt:details") and not s.get("hunt:profile")                                 # read, and used for nothing yet
    pic("2-you")
    page.fill("#w-email", "nonsense")
    page.locator("main button[type=submit]").click()
    page.wait_for_selector("text=That email address doesn't look right.")
    page.fill("#w-email", "asha@example.com")
    go_on(page, "Where do you live?")
    assert "Your resume says Leeds, United Kingdom." in page.inner_text("main")
    page.locator("main button[type=submit]").click()
    page.wait_for_selector("text=Choose the country you live in.")
    page.select_option("#w-home", "GB")
    page.fill("#w-city", "Leeds")
    pic("3-live")
    go_on(page, "Where can you work?")
    page.get_by_label("United Kingdom").check()
    page.select_option("#w-add", "DE")
    assert page.locator("[role=radio][aria-checked=true]").count() == 0                              # nothing is answered for them
    page.locator("[data-right=GB-may-yes]").click()
    page.locator("[data-right=GB-needs-yes]").click()
    assert "United Kingdom, needs sponsorship" in brief(page) and "Germany" in brief(page) and "Germany," not in brief(page)
    pic("4-work")
    go_on(page, "What job are you looking for?")
    years = float(page.input_value("#w-years"))
    assert years >= 5.5 and f"add up to {years:g}" in page.inner_text("main") and page.locator("#w-visa").get_attribute("aria-checked") == "true"
    assert "Ready" not in brief(page)
    page.locator("main button", has_text="Data Analyst").first.click()
    page.fill("#w-role", "Data engineer")
    page.keyboard.press("Enter")                                                                      # Enter adds a title; it doesn't start the search
    assert page.inner_text("main h1") == "What job are you looking for?" and "Data Analyst, Data engineer" in brief(page)
    page.fill("#w-years", "2")
    pic("5-job")
    page.locator("main button[type=submit]").click()
    page.wait_for_selector("main h1:text-is('Jobs')")
    p, d, r = s.get("hunt:profile"), s.get("hunt:details"), s.get("hunt:rights")
    assert p == {"roles": ["Data Analyst", "Data engineer"], "years": 2.0, "home": "GB", "countries": ["GB", "DE"], "remote": True, "needsVisa": True}
    assert (d["first_name"], d["email"], d["city"], d["degree"], d["linkedin"]) == ("Asha", "asha@example.com", "Leeds", "MSc Data Science", "https://linkedin.com/in/asha-menon-example")
    assert set(r) == {"GB"} and r["GB"]["authorized"] is True and r["GB"]["needs_sponsorship"] is True and r["GB"]["checked_on"]
    assert s.get("hunt:welcome") is None and bad == [] and page.errors == [], (bad, page.errors)


def test_what_was_typed_is_still_there_after_the_app_is_closed(win):  # noqa: F811
    page = win.start()
    page.click("text=I'll type it instead")
    page.fill("#w-first_name", "Asha")
    page.click("text=Do this later")
    page.select_option("#w-home", "IE")
    page.wait_for_selector("text=Saved on this computer")
    page.locator("nav:visible button", has_text="Today").first.click()                               # looking around first is fine
    page.locator("nav:visible button", has_text="Jobs").first.click()
    assert page.inner_text("main h1") == "Where do you live?" and page.input_value("#w-home") == "IE"
    page.reload()
    page.wait_for_selector("main h1:has-text('Where do you live?')")
    assert page.input_value("#w-home") == "IE" and "Ireland" in brief(page)
    page.locator("main button", has_text="Back").click()
    assert page.input_value("#w-first_name") == "Asha"
    page.click("text=Do this later")
    go_on(page, "Where can you work?")
    page.get_by_label("Ireland").check()
    go_on(page, "What job are you looking for?")
    page.fill("#w-role", "analyst")
    page.locator("main button[type=submit]").click()                                                 # typed and never added: it still counts
    page.wait_for_selector("text=Add your details before your first application")
    s = win.rt.store
    assert s.get("hunt:profile")["roles"] == ["analyst"] and not s.get("hunt:details") and not s.get("hunt:rights") and page.errors == [], page.errors


def test_a_second_resume_never_replaces_what_was_typed(win):  # noqa: F811
    page = win.start()
    upload(page)
    page.wait_for_selector("main h1:has-text('Is this you?')")
    page.fill("#w-phone", "+44 7700 900999")
    page.locator("main button", has_text="Back").click()
    assert "I have cv.txt" in page.inner_text("main")
    upload(page, CV.replace("900123", "900555").replace("Northwind Foods", "Contoso"), "new.txt")
    page.wait_for_selector("main h1:has-text('Is this you?')")
    assert page.input_value("#w-phone") == "+44 7700 900999"


@pytest.mark.parametrize("name, data, why", [("cv.docx", b"PK\x03\x04", "Choose a PDF or a text file"), ("cv.pdf", b"%PDF-1.4 broken", "couldn't read that PDF"), ("cv.txt", b"hi", "no readable text")])
def test_a_file_that_cannot_be_read_says_so_and_stops_nothing(win, name, data, why):  # noqa: F811
    page = win.start()
    page.get_by_label("Your resume", exact=True).set_input_files({"name": name, "mimeType": "application/octet-stream", "buffer": data})
    page.wait_for_selector(f"text={why}")
    page.click("text=I'll type it instead")
    page.wait_for_selector("main h1:has-text('Is this you?')")
    assert page.errors == [], page.errors


def test_a_dropped_resume_is_read(win):  # noqa: F811
    page = win.start()
    page.evaluate("""cv => { const d = new DataTransfer(); d.items.add(new File([cv], 'dropped.txt', {type: 'text/plain'}));
      const b = [...document.querySelectorAll('main button')].find(x => x.textContent.includes('drop it here')); b.dispatchEvent(new DragEvent('drop', {dataTransfer: d, bubbles: true, cancelable: true})); }""", CV)
    page.wait_for_selector("main h1:has-text('Is this you?')")
    assert page.input_value("#w-last_name") == "Menon"


def test_somebody_who_only_wants_to_search_can(win):  # noqa: F811
    page = win.start()
    page.click("text=Skip this and only search")
    page.wait_for_selector("#roles")
    page.locator("main button", has_text="Back").click()
    assert page.inner_text("main h1") == "Start with your resume"


def test_the_two_resume_readers_are_one():
    sys.path.insert(0, str(ROOT / "scripts"))
    import sync_resume_reader as r
    assert r.TO.read_text(encoding="utf-8") == r.reader(), "run python3 scripts/sync_resume_reader.py"


@pytest.mark.parametrize("label, value", [("Street address", "1 Mill Lane"), ("Address*", "1 Mill Lane"), ("ZIP / Postal code", "LS1 1AA"), ("Postcode", "LS1 1AA"), ("State/Province", "Yorkshire"), ("County", "Yorkshire"),
                                         ("Email address", "a@example.com"), ("Which state are you licensed in?", None), ("IP address", None), ("Region you support", None)])
def test_an_address_goes_only_in_boxes_that_ask_for_one(label, value):
    ctx = A.Context({"identity": {"address": "1 Mill Lane", "postcode": "LS1 1AA", "state": "Yorkshire", "email": "a@example.com"}}, {}, {}, {})
    got = A.resolve(A.Field(key="x", label=label, type="text"), ctx)
    assert got.value == value, got
