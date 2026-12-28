"""The website's pages in a real browser, under the headers Cloudflare will send. The service behind them is stood in for
here; it has its own tests in service/test, which run on Cloudflare's own local runtime."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "service" / "public"
CSP = re.search(r"Content-Security-Policy: (.+)", (PUBLIC / "_headers").read_text(encoding="utf-8")).group(1)
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png", ".woff2": "font/woff2"}
PAGES = ["", "signup", "signin", "account", "link", "privacy", "nothing-here"]


class Site(BaseHTTPRequestHandler):
    signed_in, builds, posthog, asked, jobs, signin = False, [], None, [], None, True

    def log_message(self, *a):
        pass

    def reply(self, status, data, kind="application/json"):
        data = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/config":
            return self.reply(200, {"signin": Site.signin, "turnstile": "key", "posthog": Site.posthog, "builds": Site.builds})
        if path == "/api/me":
            if not Site.signed_in:
                return self.reply(401, {"error": "Sign in first."})
            return self.reply(200, {"email": "maya@example.com", "plan": "free", "until": None, "onSale": {"pro": False, "ultra": False}, "places": [
                {"id": "a", "kind": "web", "name": "A browser", "seen": 1, "here": True}, {"id": "b", "kind": "app", "name": "Maya's <b>Mac", "seen": 1766000000000, "here": False}]})
        if path == "/files/jobs/summary.json":
            return self.reply(200, Site.jobs) if Site.jobs else self.reply(404, {"error": "no"})
        files = {"/" + p.relative_to(PUBLIC).as_posix(): p for p in PUBLIC.rglob("*") if p.is_file()}      # only files that exist are ever opened
        name = "/" + (path.strip("/") or "index")
        f = files.get(name) or files.get(name + ".html")
        ok, f = bool(f), f or PUBLIC / "404.html"
        return self.reply(200 if ok else 404, f.read_bytes(), TYPES[f.suffix])

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        Site.asked.append((self.command, self.path, body))
        if self.path == "/api/signin/check":
            Site.signed_in = body["code"] == "123456"
            return self.reply(200, {"ok": True}) if Site.signed_in else self.reply(401, {"error": "That code isn't right, or it has expired."})
        return self.reply(200, {"ok": True, "say": "If maya@example.com can receive email, a code is on its way.", "name": "Maya's <b>Mac"})

    do_DELETE = do_POST


@pytest.fixture()
def site():
    Site.signed_in, Site.builds, Site.posthog, Site.asked, Site.jobs = False, [], None, [], None
    Site.signin = True
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"no browser: {e}")

        def start(path="", **ctx):
            page = browser.new_context(**ctx).new_page()
            page.errors = []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
            page.outside = []

            def away(route):
                page.outside.append(route.request.url)
                if "turnstile" in route.request.url:
                    return route.fulfill(content_type="text/javascript", body="window.turnstile={render:()=>1,getResponse:()=>'person',reset(){}}")
                return route.abort()
            page.route(lambda u: "127.0.0.1" not in u, away)
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/{path}", wait_until="networkidle")
            return page
        yield start
        browser.close()
    srv.shutdown()


def test_nothing_is_promised_that_cannot_be_downloaded(site):
    page = site()
    assert "aren't out yet" in page.inner_text("#get-note") and not page.is_visible("text=Download for Mac")
    Site.builds = ["Propelo_0.3.0_aarch64.dmg", "Propelo_0.3.0_x64.dmg", "Propelo_0.3.0_x64-setup.exe"]
    page.reload(wait_until="networkidle")
    assert page.locator("[data-get=mac]").first.get_attribute("href") == "/files/app/Propelo_0.3.0_aarch64.dmg"
    assert page.locator("[data-get=win]").first.get_attribute("href") == "/files/app/Propelo_0.3.0_x64-setup.exe"
    assert "Intel" in page.inner_text("#get-note")
    assert not page.is_visible("#live")                                 # no number is shown unless it was just read
    Site.jobs = {"openings": 120000, "companies": 34711, "generatedAt": "2026-12-24T09:59:08Z"}
    page.reload(wait_until="networkidle")
    assert "120,000 open jobs from 34,711 employers" in page.inner_text("#live")
    assert page.errors == [] and page.outside == []


def test_the_wake_key_works_on_the_page_and_says_its_answers_are_examples(site):
    page = site()
    helper = page.locator("#helper")
    assert "⌘" in page.inner_text("#key") and "Command" in page.inner_text(".lead") and "Ctrl" not in page.inner_text("body")
    page.keyboard.press("Meta+c")
    page.keyboard.down("Meta")
    page.wait_for_timeout(450)
    page.keyboard.up("Meta")
    assert not helper.is_visible()                                      # a shortcut and a long hold aren't a tap
    page.keyboard.press("Meta")
    helper.wait_for()
    page.click("text=How long is my visa?")
    page.wait_for_selector("text=This is an example")
    page.keyboard.press("Escape")
    assert not helper.is_visible()
    page.click("#key")
    helper.wait_for()
    page.mouse.click(5, 5)
    assert not helper.is_visible() and page.errors == []


def test_signing_in_the_account_and_connecting_the_app(site):
    page = site("link?code=ABCD-EFGH")
    page.wait_for_url("**/signin?next=*")
    page.fill("#email", "maya@example.com")
    page.click("text=Email me a code")
    page.fill("#code", "000000")
    page.click("#code-form button[type=submit]")
    page.wait_for_selector(".say.bad >> text=isn't right")
    page.fill("#code", "123456")
    page.click("#code-form button[type=submit]")
    page.wait_for_url("**/link?code=ABCD-EFGH")                         # back to where they were going
    page.wait_for_selector("#shown")
    assert page.inner_text("#where") == "Maya's <b>Mac" and page.inner_text("#shown") == "ABCD-EFGH"
    page.click("#yes")
    page.wait_for_selector(".say.good >> text=Connected")
    page.goto(page.url.split("/link")[0] + "/account", wait_until="networkidle")
    assert "The app on Maya's <b>Mac" in page.inner_text("#places") and page.inner_text("#buy") == ""
    page.click("[aria-label^='Sign out Maya']")
    page.wait_for_selector(".say.good")
    page.click("main summary")
    page.fill("#sure", "maya@example.com")
    page.click("text=Delete my account >> nth=1")
    page.wait_for_selector("text=Your account is deleted")
    assert [a[:2] for a in Site.asked[-2:]] == [("DELETE", "/api/me/places/b"), ("DELETE", "/api/me")] and page.errors == []


def test_a_link_can_only_lead_back_into_the_site(site):
    Site.signed_in = False
    page = site("signin?next=https://evil.example/")
    page.fill("#email", "maya@example.com")
    page.click("text=Email me a code")
    page.fill("#code", "123456")
    page.click("#code-form button[type=submit]")
    page.wait_for_url("**/account")


def test_nobody_is_counted_before_they_say_yes(site):
    Site.posthog = "phc_test"
    page = site()
    page.wait_for_selector(".consent")
    assert page.outside == []
    page.click(".consent button >> nth=1")
    page.reload(wait_until="networkidle")
    assert not page.is_visible(".consent") and page.outside == []       # a no is kept, and not asked again
    page = site()
    page.click(".consent button >> nth=0")
    page.wait_for_timeout(300)
    assert any("posthog" in u for u in page.outside)


@pytest.mark.parametrize("ctx", [{"color_scheme": "light"}, {"color_scheme": "dark"}, {"viewport": {"width": 360, "height": 740}}], ids=["light", "dark", "phone"])
def test_every_page_fits_and_passes_the_accessibility_scan(site, ctx):
    source = ROOT / "desktop" / "ui" / "node_modules" / "axe-core" / "axe.min.js"
    if not source.exists():
        pytest.skip("run `npm ci` in desktop/ui for the accessibility scanner")
    Site.signed_in = True
    bad = []
    for name in PAGES:
        page = site(name, reduced_motion="reduce", **ctx)
        page.evaluate(source.read_text(encoding="utf-8") + ";0")
        if name == "":
            page.click("#key")
        page.wait_for_timeout(150)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || ''))))")
        bad += [f"/{name}: {f}" for f in found] + [f"/{name}: {e}" for e in page.errors]
        page.context.close()
    assert not bad, "\n".join(bad)


def test_the_pages_follow_the_house_rules():
    for f in PUBLIC.glob("*.html"):
        text = f.read_text(encoding="utf-8")
        assert "—" not in text and "style=" not in text and "onclick=" not in text, f.name
        assert not re.search(r"guaranteed? (?:job|interview|offer)|\d+% (?:of|more)|testimonial", text, re.I), f.name
        for link in re.findall(r'(?:href|src|srcset)="/([^"#?]*)', text):
            assert not link or link in {"jobs"} or link.startswith("api/") or (PUBLIC / link).exists() or (PUBLIC / f"{link}.html").exists(), f"{f.name}: {link}"


def test_sign_in_says_so_while_accounts_are_closed(site):
    Site.signin = False
    page = site("signin")
    page.wait_for_selector("text=Accounts aren't open yet")
    assert not page.is_visible("#email") and page.outside == [] and page.errors == []


def test_an_account_is_made_in_two_steps_and_the_first_can_be_done_again(site):
    page = site("signup")
    assert page.inner_text("h1") == "Create your account" and "no password" in page.inner_text("#lede")
    page.fill("#email", "maya@example.com")
    page.click("text=Email me a code")
    page.wait_for_selector("h1 >> text=Check your email")
    assert "maya@example.com" in page.inner_text("#lede") and "10 minutes" in page.inner_text("#lede") and not page.is_visible("#swap")
    assert page.evaluate("document.activeElement.id") == "code"          # ready to type in
    page.click("#again")
    assert page.inner_text("h1") == "Create your account" and page.input_value("#email") == "maya@example.com" and page.is_visible("#swap")
    page.click("#swap >> text=Sign in")
    page.wait_for_url("**/signin")
    assert page.errors == []


def test_every_button_on_the_account_page_is_one_of_ours(site):
    Site.signed_in = True
    page = site("account")
    page.wait_for_selector("#places button")
    assert page.evaluate("[...document.querySelectorAll('main button')].filter(b => !b.className.includes('gel')).map(b => b.innerText)") == []


def test_the_account_pages_wear_the_websites_header_and_footer():
    """One site to the person: the same menu and footer, from the same style sheet."""
    web = ROOT / "website"
    assert (PUBLIC / "frame.css").read_bytes() == (web / "assets" / "frame.css").read_bytes(), "copy website/assets/frame.css to service/public"
    words = lambda t, tag: re.sub(r"<[^>]+>", " ", re.search(rf"<{tag}.*?</{tag}>", t, re.S).group(0)).split()  # noqa: E731
    want = (web / "guide.html").read_text(encoding="utf-8")
    for f in PUBLIC.glob("*.html"):
        text = f.read_text(encoding="utf-8")
        assert [w for w in words(text, "header") if w != "Account"] == words(want, "header") and words(text, "footer") == words(want, "footer"), f.name
