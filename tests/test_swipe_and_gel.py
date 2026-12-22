"""The glossy buttons and the swipe view of Fresh roles.

Buttons: one definition (scripts/gel.css) is copied into every page family by scripts/sync_gel.py; the copies
must be current and the main button on each page must actually render with it.
Swipe: right saves, left passes, nothing is ever applied to; buttons and keys do everything a drag does
(WCAG 2.5.1 and 2.5.7); the last action can be undone; "Not this company" reaches the settings.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dashboard" / "index.html"
PRIMARY = {"website/index.html": ".hero .btn:not(.light)", "dashboard/index.html": ".btn.solid",
           "propelo/cloud/static/auth.html": "form .btn:not(.ghost):not(.prov)", "propelo/cloud/static/notfound.html": ".btn:not(.ghost)"}


def test_every_copy_of_the_button_style_is_current():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "sync_gel.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_button_style_keeps_its_fallbacks():
    css = (ROOT / "scripts" / "gel.css").read_text()
    for needle in ("prefers-contrast:more", "prefers-reduced-motion", ":disabled"):
        assert needle in css, needle
    assert "\u2014" not in css


def test_a_swipe_can_only_save_or_pass():
    src = (ROOT / "dashboard" / "app.html").read_text()
    body = src.split("function swAct(", 1)[1].split("\nfunction swUndo", 1)[0]
    assert "saved: true" in body and "stage: 'skipped'" in body
    for never in ("applied", "start-app", "submit", "queue"):
        assert never not in body, never
    deck = src.split("function renderSwipe(", 1)[1].split("\nfunction swSay", 1)[0]
    for act in ("swipe-pass", "swipe-undo", "swipe-save"):          # a button for everything a drag does
        assert f'data-act="{act}"' in deck, act
    assert "it never applies" in deck


@pytest.fixture(scope="module")
def browser():
    sync = pytest.importorskip("playwright.sync_api")
    try:
        pw = sync.sync_playwright().start()
        b = pw.chromium.launch()
    except Exception as e:  # noqa: BLE001 - no browser on this machine
        pytest.skip(f"Chromium isn't available: {e}")
    yield b
    b.close()
    pw.stop()


def _page(browser, path, **ctx):
    c = browser.new_context(viewport={"width": 1280, "height": 900}, **ctx)
    page = c.new_page()
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())   # no network
    page.goto((ROOT / path).as_uri() + ("#today" if path.startswith("dashboard") else ""))
    page.wait_for_timeout(900)
    return page


@pytest.mark.parametrize("path", sorted(PRIMARY))
def test_the_main_button_is_glossy_on_every_page_family(browser, path):
    page = _page(browser, path)
    got = page.eval_on_selector(PRIMARY[path], "e => { const c = getComputedStyle(e); return [c.backgroundImage, c.borderRadius, e.getBoundingClientRect().height]; }")
    assert got[0].startswith("radial-gradient") and "linear-gradient" in got[0], (path, got[0][:80])
    assert float(re.match(r"[\d.]+", got[1]).group()) >= 20 and got[2] >= 36, (path, got)
    page.context.close()


def test_the_glossy_button_goes_flat_when_more_contrast_is_asked_for(browser):
    page = _page(browser, "website/index.html", forced_colors="none", reduced_motion="reduce")
    page.emulate_media(contrast="more") if hasattr(page, "emulate_media") else None
    img = page.eval_on_selector(PRIMARY["website/index.html"], "e => getComputedStyle(e).backgroundImage")
    if "radial-gradient" in img:
        pytest.skip("this browser build does not emulate prefers-contrast")
    assert img == "none"
    page.context.close()


def _swipe(browser, **ctx):
    page = _page(browser, "dashboard/index.html", **ctx)
    page.click('.fview [data-v="swipe"]')
    page.wait_for_selector(".swcard.top")
    return page


def _top(page):
    return page.inner_text(".swcard.top h3")


def _drag(page, dx, hold=0):
    box = page.locator(".swcard.top").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + 40
    page.mouse.move(x, y)
    page.mouse.down()
    steps = max(4, abs(dx) // 14)
    for i in range(1, steps + 1):
        page.mouse.move(x + dx * i / steps, y, steps=1)
        page.wait_for_timeout(12)
    page.wait_for_timeout(hold)
    page.mouse.up()
    page.wait_for_timeout(800)


def test_dragging_right_saves_and_a_short_drag_does_nothing(browser):
    page = _swipe(browser)
    first = _top(page)
    _drag(page, 40, hold=250)                                   # under the threshold: the card comes back
    assert _top(page) == first and page.eval_on_selector(".swcard.top", "e => e.style.transform") == ""
    _drag(page, 210)
    assert _top(page) != first
    assert page.inner_text("#sw-live").startswith(f"Saved {first}")
    assert "1 saved" in page.inner_text(".swcount")
    page.click('.fview [data-v="list"]')                        # saved, and still only a fresh role
    card = page.locator("#fresh-sec .jcard", has_text=first)
    assert card.locator('[data-act="save-job"]').inner_text() == "Unsave"
    assert card.locator('[data-act="start-app"]').count() == 1
    page.context.close()


def test_keys_and_buttons_do_everything_a_drag_does(browser):
    page = _swipe(browser)
    first = _top(page)
    page.focus("#swipe")
    page.keyboard.press("ArrowLeft")
    page.wait_for_timeout(500)
    assert _top(page) != first and page.locator(".swwhy").count() == 1
    assert page.evaluate("document.activeElement.dataset.act") == "swipe-pass"     # focus stays on the controls
    page.keyboard.press("u")
    page.wait_for_timeout(400)
    assert _top(page) == first and "is back" in page.inner_text("#sw-live")
    n = 0
    while page.locator('[data-act="swipe-save"]').count() and n < 20:
        page.click('[data-act="swipe-save"]')
        page.wait_for_timeout(150)
        n += 1
    page.wait_for_timeout(500)
    assert n >= 2 and page.locator(".swdone").count() == 1 and page.locator(".swghost").count() == 0
    page.context.close()


def test_not_this_company_hides_the_company_and_undo_takes_it_back(browser):
    page = _swipe(browser)
    page.click('[data-act="swipe-pass"]')
    page.wait_for_timeout(400)
    page.click('.swwhy [data-r="company"]')
    page.wait_for_timeout(300)
    toast = page.inner_text("#toast")
    company = re.match(r"Roles from (.+) are hidden from now on", toast).group(1)
    page.goto(APP.as_uri() + "#setup")
    page.wait_for_selector("#s-block")
    assert company in page.input_value("#s-block")
    page.goto(APP.as_uri() + "#today")
    page.wait_for_selector(".swact")
    page.click('[data-act="swipe-undo"]')
    page.wait_for_timeout(300)
    page.goto(APP.as_uri() + "#setup")
    page.wait_for_selector("#s-block")
    assert company not in page.input_value("#s-block")
    page.context.close()


def test_the_deck_fits_a_phone_and_keeps_its_buttons_above_the_dock(browser):
    page = _swipe(browser, has_touch=True, is_mobile=True)
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(300)
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    heights = page.evaluate("[...document.querySelectorAll('.swact .btn')].map(b => b.getBoundingClientRect().height)")
    assert min(heights) >= 44, heights                           # touch targets
    page.locator(".swcard.top").scroll_into_view_if_needed()
    dock = page.evaluate("(document.querySelector('.dock') || {getBoundingClientRect: () => ({top: innerHeight})}).getBoundingClientRect().top")
    bottoms = page.evaluate("[...document.querySelectorAll('.swact .btn')].map(b => b.getBoundingClientRect().bottom)")
    assert max(bottoms) <= dock, (bottoms, dock)
    page.context.close()


def test_reduced_motion_swaps_the_fly_out_for_a_fade(browser):
    page = _swipe(browser, reduced_motion="reduce")
    first = _top(page)
    page.click('[data-act="swipe-save"]')
    moved = page.evaluate("[...document.querySelectorAll('.swghost')].map(g => g.style.transform)")
    assert all("rotate" not in t for t in moved), moved
    page.wait_for_timeout(500)
    assert _top(page) != first
    page.context.close()


def test_first_questions_keep_their_margins_on_a_phone():
    src = (ROOT / "dashboard" / "app.html").read_text()
    assert "@media (max-width:900px){.today > .hl.qs{padding:20px 16px}" in src
