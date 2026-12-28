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


def test_motion_starts_when_the_browser_reports_late(visit):
    """A busy browser can hand over "not on screen" and "on screen" together. The last one counts."""
    page = visit()
    page.add_init_script("""{ const Real = window.IntersectionObserver;
        window.IntersectionObserver = class extends Real { constructor(tell, how) { let kept = [], timer; super((all, me) => { kept.push(...all); clearTimeout(timer); timer = setTimeout(() => { const k = kept; kept = []; tell(k, me); }, 400); }, how); } }; }""")
    page.reload()
    for part, moves in (("#sky", "document.querySelector('#sky-air').toDataURL()"), ("#pricing", "getComputedStyle(document.querySelector('.clouds .near')).transform")):
        page.reload()
        page.evaluate("scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(100)
        show(page, part)
        page.wait_for_timeout(1500)
        first = page.evaluate(moves)
        page.wait_for_timeout(400)
        assert page.evaluate(moves) != first, part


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
    assert not page.is_visible(".plan.pro .save")                       # the saving belongs to the 90 days
    page.click("#seg >> text=90 days")
    page.wait_for_function("document.querySelector('.plan.pro .cost b').textContent === '$99' && document.querySelector('.plan.ultra .cost b').textContent === '$189'")


@pytest.mark.parametrize("width", [390, 820, 1280])
def test_the_helpers_on_the_windows_cover_nothing(visit, width):
    page = visit(width, reduced_motion="reduce")
    assert page.evaluate("""() => { const box = (e) => e.getBoundingClientRect(), all = [...document.querySelectorAll('.perch')];
        const near = [...document.querySelectorAll('#seg, .pane')], hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
        return all.flatMap(p => near.filter(n => n !== p.nextElementSibling && hit(box(p), box(n))).map(n => n.className || n.id)); }""") == []
    if width == 1280:      # names, prices, buttons and lists start on the same lines in all three
        for what in (".cost", ".pane > .gel", ".gets"):
            assert len({round(y) for y in page.evaluate("s => [...document.querySelectorAll(s)].map(e => e.getBoundingClientRect().top)", what)}) == 1, what


def test_the_clouds_drift_and_can_be_paused(visit):
    page = visit()
    show(page, "#pricing")
    at = "getComputedStyle(document.querySelector('.clouds .near')).transform"
    page.wait_for_function("document.querySelector('#pricing').classList.contains('seen')")
    first = page.evaluate(at)
    page.wait_for_function(f"{at} !== '{first}'")
    page.click("#calm")
    page.wait_for_function("document.querySelector('.clouds .near').getAnimations()[0].playState === 'paused'")
    page.evaluate("() => document.querySelector('.clouds .near').getAnimations()[0].ready.then(() => true)")
    held = page.evaluate(at)
    page.wait_for_timeout(400)
    assert page.evaluate(at) == held and page.inner_text("#calm") == "Let the clouds drift"


@pytest.mark.parametrize("stride", [500, 4000])
def test_everything_arrives_when_reached(visit, stride):
    page = visit()
    assert page.locator(".wait").count() > 10
    for y in range(0, page.evaluate("document.documentElement.scrollHeight"), stride):
        page.evaluate("y => scrollTo({top: y, behavior: 'instant'})", y)
        page.wait_for_timeout(60)
    # What a long jump, or a slow computer, went straight past is still waiting. Each one arrives when it is seen.
    for el in page.locator(".wait").element_handles():
        el.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
        page.wait_for_function("e => !e.classList.contains('wait') && getComputedStyle(e).opacity === '1'", arg=el, timeout=5000)
    assert page.locator(".wait").count() == 0 and page.wrong == []


def test_the_key_in_the_sky_opens_the_helper(visit):
    page = visit()
    show(page, "#sky")
    page.wait_for_timeout(300)
    page.evaluate("document.querySelector('#core').click()")
    assert page.is_visible("#helper")
    page.keyboard.press("Escape")
    assert not page.is_visible("#helper")


def test_every_source_and_country_shows_its_own_logo_or_flag(visit):
    page = visit()
    show(page, "#sky")
    page.wait_for_function("(s => s.length === 19 && s.every(e => getComputedStyle(e).opacity === '1' && e.querySelector('img')?.naturalWidth))([...document.querySelectorAll('.star:not(.off)')])", timeout=15000)
    got = page.evaluate("""() => [...document.querySelectorAll('.star:not(.off)')].map(e => { const i = e.querySelector('img'); return [e.innerText.trim(), i && i.naturalWidth > 0, i && i.getAttribute('src'), Number(getComputedStyle(e).opacity)]; })""")
    assert len(got) == 19 and all(ok and seen == 1 for _, ok, _, seen in got), got
    assert sum("assets/logos/" in src for *_, src, _ in got) == 11 and sum("assets/flags/" in src for *_, src, _ in got) == 4


def test_from_found_to_applied_plays_by_itself_and_can_be_chosen_and_paused(visit):
    page = visit()
    now = "() => [...document.querySelectorAll('#steps button')].findIndex(b => b.getAttribute('aria-pressed') === 'true')"
    show(page, "#how")
    page.wait_for_function("document.querySelector('#how').classList.contains('auto')")
    assert page.evaluate(now) == 0 and page.locator(".scene.on").count() == 1
    page.wait_for_function(f"({now})() === 1", timeout=9000)            # it goes on alone
    page.click("#demo-stop")
    assert page.inner_text("#demo-stop") == "Play"
    left = "document.querySelector('.scene.on .sweep').getAnimations()[0].currentTime"
    page.wait_for_function("document.querySelector('.scene.on .sweep').getAnimations()[0].playState === 'paused'")
    page.evaluate("() => document.querySelector('.scene.on .sweep').getAnimations()[0].ready.then(() => true)")   # a pause takes a frame
    held = page.evaluate(left)
    page.wait_for_timeout(400)
    assert page.evaluate(left) == held                                   # and stands still when paused
    page.click("#steps button >> nth=2")
    page.wait_for_function("getComputedStyle(document.querySelector('.scene.on .y2')).opacity === '1'", timeout=12000)
    assert page.evaluate(now) == 2 and page.wrong == []                  # a chosen step plays to its end and stays


@pytest.mark.parametrize("how", [{"js": False}, {"reduced_motion": "reduce"}])
def test_the_story_is_told_without_motion_too(visit, how):
    page = visit(**how)
    for n in range(3):
        scene = page.locator(".scene").nth(n)
        assert scene.is_visible() and scene.evaluate("e => getComputedStyle(e).opacity") == "1"
    assert page.locator(".y2").evaluate("e => getComputedStyle(e).opacity") == "1" and page.locator(".y1").evaluate("e => getComputedStyle(e).opacity") == "0"


@pytest.mark.parametrize("width", [390, 1280])
def test_nothing_in_the_story_is_cut_off(visit, width):
    page = visit(width)
    show(page, "#how")
    for n in range(3):
        page.click(f"#steps button >> nth={n}")
        page.wait_for_timeout(200)
        assert page.evaluate("() => { const s = document.querySelector('.scene.on'); return s.scrollHeight <= s.clientHeight + 1 && s.scrollWidth <= s.clientWidth + 1; }"), n
