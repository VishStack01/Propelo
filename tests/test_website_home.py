"""The home page in a real browser: the moving sky, the prices, and what people who ask for less motion get."""
import functools
import http.server
import threading
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "website"


@pytest.fixture(scope="module")
def visit():
    sync = pytest.importorskip("playwright.sync_api")
    try:
        pw = sync.sync_playwright().start()
        browser = pw.chromium.launch()
    except Exception as e:  # noqa: BLE001 - no browser on this machine
        pytest.skip(f"Chromium isn't available: {e}")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(WEB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def go(width=1280, height=900, js=True, **ctx):
        page = browser.new_context(viewport={"width": width, "height": height}, java_script_enabled=js, **ctx).new_page()
        page.wrong = []
        page.on("pageerror", lambda e: page.wrong.append(str(e)))
        page.goto(f"http://127.0.0.1:{srv.server_port}/index.html")
        return page
    yield go
    browser.close()
    pw.stop()
    srv.shutdown()


def show(page, what):
    page.evaluate("s => document.querySelector(s).scrollIntoView({block: 'start', behavior: 'instant'})", what)


@pytest.mark.parametrize("width", [390, 1280])
def test_the_sky_moves_without_moving_the_page(visit, width):
    page = visit(width)
    show(page, "#sky")
    names = "() => [...document.querySelectorAll('.star, #sky-map h3')].map(e => e.style.transform).join()"
    page.wait_for_timeout(500)
    tall, still = page.evaluate("document.querySelector('#sky').offsetHeight"), page.evaluate(names)
    pressed = page.evaluate("""() => new Promise(done => { const core = document.querySelector('#core'), t0 = performance.now(); let deep = 0;
        const look = () => { deep = Math.max(deep, Number(core.style.getPropertyValue('--lit') || 0)); deep > .5 || performance.now() - t0 > 9000 ? done(deep) : requestAnimationFrame(look); }; look(); })""")
    assert pressed > .5                                              # a light arrived, and the key went down
    assert page.evaluate("document.querySelector('#sky').offsetHeight") == tall < 1400      # it once grew without end
    assert page.evaluate(names) == still                             # only the lights and the key move: the names can be read
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    # No name, title or the key covers another one.
    over = page.evaluate("""() => { const b = [...document.querySelectorAll('.star:not(.off), #sky-map h3:not([hidden]), #core')].map(e => [e.innerText, e.getBoundingClientRect()]), bad = [];
        b.forEach(([a, r], i) => b.slice(i + 1).forEach(([c, s]) => { if (r.left < s.right - 2 && s.left < r.right - 2 && r.top < s.bottom - 2 && s.top < r.bottom - 2) bad.push(a + ' / ' + c); })); return bad; }""")
    assert over == [] and page.wrong == []


def test_the_motion_can_be_paused(visit):
    page = visit()
    show(page, "#sky")
    picture = "document.querySelector('#sky-air').toDataURL()"
    page.wait_for_timeout(600)
    moving = page.evaluate(picture)
    page.wait_for_timeout(300)
    assert page.evaluate(picture) != moving
    page.click("#hush")
    page.wait_for_timeout(150)
    before = page.evaluate(picture)
    page.wait_for_timeout(500)
    assert page.evaluate(picture) == before and page.inner_text("#hush") == "Play the motion"


def test_people_who_ask_for_less_motion_get_a_still_page_with_everything_on_it(visit):
    page = visit(reduced_motion="reduce")
    show(page, "#sky")
    page.wait_for_timeout(300)
    picture = "document.querySelector('#sky-air').toDataURL()"
    before = page.evaluate(picture)
    page.wait_for_timeout(500)
    assert page.evaluate(picture) == before and page.locator(".wait").count() == 0 and not page.is_visible("#hush")


def test_the_page_is_complete_without_its_scripts(visit):
    page = visit(js=False)
    for what in ("#sky .star >> nth=0", "#pricing .plan >> nth=2", ".line-up img >> nth=0", "footer .ground"):
        assert page.locator(what).evaluate("e => getComputedStyle(e).opacity") == "1" and page.is_visible(what), what


def test_monthly_and_once(visit):
    page = visit()
    show(page, "#pricing")
    page.click("#seg >> text=Monthly")
    page.wait_for_function("document.querySelector('.plan.pro .cost b').textContent === '$39' && document.querySelector('.plan.ultra .cost b').textContent === '$79'")
    assert "A month" in page.inner_text(".plan.pro .cost")
    page.click("#seg >> text=90 days")
    page.wait_for_function("document.querySelector('.plan.pro .cost b').textContent === '$99' && document.querySelector('.plan.ultra .cost b').textContent === '$189'")


def test_everything_arrives_when_reached(visit):
    page = visit()
    assert page.locator(".wait").count() > 10
    for y in range(0, page.evaluate("document.documentElement.scrollHeight"), 500):
        page.evaluate("y => scrollTo({top: y, behavior: 'instant'})", y)
        page.wait_for_timeout(60)
    page.wait_for_timeout(300)
    assert page.locator(".wait").count() == 0 and page.wrong == []


def test_the_key_in_the_sky_opens_the_helper(visit):
    page = visit()
    show(page, "#sky")
    page.wait_for_timeout(300)
    page.evaluate("document.querySelector('#core').click()")
    assert page.is_visible("#helper")
    page.keyboard.press("Escape")
    assert not page.is_visible("#helper")
