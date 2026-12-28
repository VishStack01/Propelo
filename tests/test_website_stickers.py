"""The website's stickers: a few, each in an agreed place, none of them a control, and no page scrolls sideways because of one.
The rules are in docs/design.md under Stickers."""

import functools
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from propelo import site
from test_site import write_feed

ROOT = Path(__file__).resolve().parent.parent
WEB, KEPT = ROOT / "website", ROOT / "website" / "assets" / "stickers"
# The page, and the stickers it carries in the order they come. Nothing else may carry one.
PLACES = {
    "index.html": ["w02-you-say-yes", "w07-follow-up-day", "w09-mug", "w08-stays-with-you"],
    "sponsor-check.html": ["w11-passport"], "check.html": ["w12-bait"], "404.html": ["w13-lost-suitcase"],
    "visa-jobs-uk.html": ["w14-tag-uk"], "visa-jobs-usa.html": ["w15-tag-us"], "visa-jobs-ireland.html": ["w16-tag-ireland"], "visa-jobs-netherlands.html": ["w17-tag-netherlands"],
}
FIRST_SCREEN = {"w02-you-say-yes", "w11-passport", "w12-bait", "w13-lost-suitcase", "w14-tag-uk", "w15-tag-us", "w16-tag-ireland", "w17-tag-netherlands"}
NOT_YET = ("w10-paid-once", "a08-six-free", "w01-boring-half")
IMG = re.compile(r"<img\b[^>]*\bclass=\"sticker\b[^>]*>")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The site as it is published, with the country pages that are made from the job list."""
    t = tmp_path_factory.mktemp("stickers")
    write_feed(t / "feed", n=12)
    site.build(t / "feed", t / "out", website=WEB, base_url="https://propelo.org/", log=lambda *_: None)
    return t / "out"


def attr(tag: str, name: str):
    m = re.search(rf'\b{name}="([^"]*)"', tag)
    return m.group(1) if m else None


def test_every_sticker_is_in_an_agreed_place_and_is_not_a_control(built):
    found = {p.name: IMG.findall(p.read_text(encoding="utf-8")) for p in sorted(built.glob("*.html"))}
    assert {k: [Path(attr(t, "src")).stem for t in v] for k, v in found.items() if v} == PLACES, "a sticker only where the design rules list one"
    tilts = []
    for page, tags in found.items():
        for t in tags:
            name = Path(attr(t, "src")).stem
            assert (KEPT / f"{name}.webp").is_file() and (built / "assets" / "stickers" / f"{name}.webp").is_file(), name
            assert attr(t, "alt") == "" and attr(t, "aria-hidden") == "true", f"{name}: it is decoration, so it is hidden from a screen reader"
            assert (attr(t, "width"), attr(t, "height")) == ("512", "512") and attr(t, "decoding") == "async", f"{name}: the page must not shift as it loads"
            assert (attr(t, "loading") == "lazy") == (name not in FIRST_SCREEN), f"{name}: lazy unless it is on the first screen"
            style = attr(t, "style")
            assert re.fullmatch(r"(--(w|tilt|pull):-?\d+(px|deg);?)+", style), f"{name}: only its size, turn and pull are set on it: {style}"
            tilt, w = int(re.search(r"--tilt:(-?\d+)deg", style).group(1)), int((re.search(r"--w:(\d+)px", style) or [0, 144])[1])
            assert 4 <= abs(tilt) <= 10 and 128 <= w <= 160, (name, tilt, w)
            tilts.append((page, tilt))
            assert "<a" not in t and "<button" not in t
    home = [t for p, t in tilts if p == "index.html"]
    assert all(a != b for a, b in zip(home, home[1:])) and {t > 0 for t in home} == {True, False}, "some left, some right, never the same twice in a row"
    by_country = [t for p, t in tilts if p.startswith("visa-jobs-")]
    assert all(a != b for a, b in zip(by_country, by_country[1:]))
    # Only what is placed is kept, and nothing that isn't ready is there.
    assert sorted(p.stem for p in KEPT.iterdir()) == sorted(n for v in PLACES.values() for n in v)
    assert not any(n in p.name for p in KEPT.iterdir() for n in NOT_YET)
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'class="stamp"' not in html and html.count("w09-mug") == 1, "the mug took the place of the small key stamp: one, not both"
    assert "scout" not in (WEB / "404.html").read_text(encoding="utf-8"), "the suitcase took the place of the 404 picture"


def test_nothing_is_added_to_a_sticker_by_the_styles():
    css = (WEB / "assets" / "stickers.css").read_text(encoding="utf-8")
    rules = re.findall(r"\.sticker[^{]*\{([^}]*)\}", css)
    assert rules, "one shared class, in one file"
    for forbidden in ("box-shadow", "border", "background", "filter", "outline", "cursor", ":hover", "infinite"):
        assert not any(forbidden in r for r in rules) and f".sticker{forbidden}" not in css, forbidden
    assert "pointer-events: none" in css and "sticker-land .35s var(--ease" in css and "scale: 1.12" in css and "calc(var(--tilt) + 6deg)" in css
    assert re.search(r"prefers-reduced-motion: reduce\) \{ \.sticker\.land \{ animation: none; \} \}", css)
    for other in ("home.css", "site.css", "frame.css"):                       # no second copy of the same styles
        assert ".sticker" not in (WEB / "assets" / other).read_text(encoding="utf-8")


def test_no_page_scrolls_sideways_and_one_sticker_is_in_view_at_a_time(built):
    sync_api = pytest.importorskip("playwright.sync_api")

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(built)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}/"

    def local(route):                                   # the 404 page asks the live site for its files: give it the built ones
        f = built / route.request.url.split("propelo.org/", 1)[1].split("?")[0]
        route.fulfill(path=str(f)) if f.is_file() else route.abort()
    look = """() => ({wide: document.documentElement.scrollWidth - document.documentElement.clientWidth, tall: innerHeight,
        all: [...document.querySelectorAll('img.sticker')].map(i => { const r = i.getBoundingClientRect(), s = getComputedStyle(i);
            return {name: i.src.split('/').pop().split('.')[0], shown: s.display !== 'none', w: i.offsetWidth, h: i.offsetHeight, top: r.top + scrollY, left: r.left, right: r.right,
                    events: s.pointerEvents, shadow: s.boxShadow, edge: s.borderTopWidth, back: s.backgroundColor, filter: s.filter, landed: i.classList.contains('land')} })})"""
    try:
        with sync_api.sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception as e:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"no browser: {e}")
            for width in (320, 390, 901, 1024, 1280, 1440):
                ctx = browser.new_context(viewport={"width": width, "height": 800}, reduced_motion="reduce")
                page = ctx.new_page()
                page.route("https://propelo.org/**", local)
                for name in PLACES:
                    page.goto(base + name, wait_until="load")
                    got = page.evaluate(look)
                    assert got["wide"] <= 0, f"{name} scrolls sideways at {width} px"
                    shown = [s for s in got["all"] if s["shown"]]
                    for s in shown:
                        assert s["w"] == s["h"] and (96 <= s["w"] <= 112 if width <= 720 else 128 <= s["w"] <= 160), (name, width, s)
                        assert (s["events"], s["shadow"], s["edge"], s["filter"], s["back"]) == ("none", "none", "0px", "none", "rgba(0, 0, 0, 0)"), (name, s)
                        assert s["left"] >= 0 and s["right"] <= width and not s["landed"], (name, width, s)
                    tops = sorted(s["top"] for s in shown)
                    assert all(b - a > got["tall"] for a, b in zip(tops, tops[1:])), f"{name} at {width} px: two stickers on one screen"
                    if width >= 1280:
                        assert len(shown) == len(PLACES[name]), (name, width)
                ctx.close()
            # With motion allowed, a sticker on the first screen lands once. Nothing else moves it.
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.goto(base + "check.html", wait_until="load")
            page.wait_for_function("document.querySelector('img.sticker').classList.contains('land')")
            assert page.evaluate("getComputedStyle(document.querySelector('img.sticker')).animationIterationCount") == "1"
            ctx.close()
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)      # without JavaScript it is simply there
            page = ctx.new_page()
            page.goto(base + "check.html", wait_until="load")
            assert page.locator("img.sticker").is_visible()
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()
