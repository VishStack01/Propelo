"""A resume for one job, used the way a person would: look, add, choose words, and see it attached to the form."""

import base64
import json

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
pytest.importorskip("fcntl")

from desktop_window import SRC
from propelo.desktop.browser import Chrome
from test_desktop_apply import CHROME, ME, job, needs_chrome, site, unread  # noqa: F401 - site is a fixture
from test_desktop_fit import POSTING, RESUME, Model
from test_desktop_hunt import feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import fits, nav, shot, unnamed, win  # noqa: F401 - win is a fixture


@pytest.fixture()
def desk(win, tmp_path, site):  # noqa: F811
    a, h, f = win.rt.apply, win.rt.hunt, win.rt.fit
    a._chrome, a.patience, a.read_posting = Chrome(tmp_path / "chrome", CHROME, ("--headless=new", "--no-sandbox", "--disable-background-networking")), 2, unread
    f.program, f.extra = CHROME, ("--no-sandbox",)
    a.store.put("hunt:profile", {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": False, "needsVisa": True})
    a.store.hunt_apply([job(site + "/form.html", source="Greenhouse", posting=POSTING)], set())
    h.move("n1", "approved")
    h.save_resume("maya.txt", base64.b64encode(RESUME.encode()).decode())
    a.save_details(ME)
    yield win
    a.close()


def ideas(rt, *pairs):
    by = {r["text"]: r["id"] for r in rt.fit.public("n1")["rows"]}
    return Model(json.dumps({"lines": [{"id": by[a], "text": b} for a, b in pairs]}))


@needs_chrome
@pytest.mark.parametrize("look", ["light", "dark", "narrow"])
def test_from_the_first_look_to_the_resume_in_the_form(desk, look):
    rt = desk.rt
    page = desk.start(**{"light": {}, "dark": {"color_scheme": "dark", "reduced_motion": "reduce"}, "narrow": {"viewport": {"width": 420, "height": 760}, "reduced_motion": "reduce"}}[look])
    axe = (SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0"
    bad = []

    def pic(name, to=None):
        if to:
            page.locator(to).first.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        shot(page, f"fit-{look}-{name}")
        page.evaluate(axe)
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")
        bad.extend([f"{name}: {f}" for f in found] + ([] if fits(page) else [f"{name}: wider than its window"]) + [f"{name}: no name on {x}" for x in unnamed(page)])
    nav(page, "Appl")
    page.locator("[data-job=n1]").click()
    card = page.locator("section[aria-label='Your resume for this job']")
    pic("1-offer", "section[aria-label='Your resume for this job']")
    card.locator("button", has_text="Fit my resume").click()
    card.locator("text=things this job asks for").wait_for()
    assert "Moved up" in card.inner_text() and card.locator("button", has_text="Suggest other words").count() == 0      # no AI, no button for it
    pic("2-fitted")
    # What is missing is offered as a question, in the person's own words.
    card.locator("button", has_text="dbt").click()
    page.keyboard.type("Moved the bed report models to dbt")
    pic("3-add")
    card.locator("button", has_text="Add this line").click()
    card.locator("text=You added this").wait_for()
    assert card.locator("button", has_text="dbt").count() == 0
    # Suggestions change nothing until they are chosen, and a lie is shown as thrown away.
    rt.store.put("provider:ollama", {"baseUrl": "http://127.0.0.1:9", "model": "m", "checkedAt": "2026-12-28"})
    page.reload()
    nav(page, "Appl")
    page.locator("[data-job=n1]").click()
    rt.fit._ask = ideas(rt, ("Wrote SQL queries for the weekly bed report", "Wrote the weekly bed report queries in SQL"), ("Kept the booking records correct", "Maintained accurate booking records"),
                        ("Built 14 dashboards in Tableau used by three hospital teams every week", "Led 40 dashboards in Tableau"))
    card.locator("button", has_text="Suggest other words").click()
    card.locator("[data-idea]").nth(1).wait_for()
    assert "Led 40" not in card.locator("[data-idea]").all_inner_texts().__str__() and "1 suggestion thrown away" in card.inner_text()
    pic("4-ideas", "[data-idea]")
    card.locator("[data-idea]", has_text="queries in SQL").locator("button", has_text="Use these words").click()
    card.locator("text=Your words were").wait_for()
    card.locator("[data-idea]", has_text="accurate").locator("button", has_text="Keep mine").click()
    page.wait_for_timeout(200)
    assert card.locator("[data-idea]").count() == 0
    card.locator("[data-line]", has_text="ward managers").locator("button", has_text="Leave out").click()
    card.locator("text=Left out for this job").wait_for()
    card.locator("button", has_text="Use this for this job").click()
    card.locator("text=This job gets its own resume").wait_for(timeout=30_000)
    pic("5-ready", "section[aria-label='Your resume for this job']")
    card.locator("button", has_text="See the PDF").click()
    page.wait_for_timeout(200)
    assert desk.opened[-1].endswith("Maya-Rao-resume.pdf")
    # And it is the one in the form.
    page.locator("[data-slot=tray] button:enabled", has_text="Start the application").click()
    page.wait_for_selector("text=May you work in the United Kingdom today?", timeout=30_000)
    row = next(r for r in rt.apply.run["rows"] if r["type"] == "file" and "resume" in r["raw"].lower())
    assert row["value"] == rt.fit.file("n1") and page.locator("section[aria-label='Your resume for this job']").count() == 0
    assert page.errors == [] and not bad, "\n".join(bad + page.errors)
