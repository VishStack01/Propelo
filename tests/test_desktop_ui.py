"""Propelo Desktop's window, driven in a real browser against the real local runtime and a stand-in AI provider.

This covers the first-run path a new user takes: no provider → set one up → chat → stop → restart → still there.
It runs the same pages the desktop shell shows; the shell itself (shortcut, tray, installer) is checked by the
`desktop` workflow on macOS and Windows.
"""

import threading
from http.server import ThreadingHTTPServer

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import built, until
from test_desktop_runtime import TOKEN, Upstream

from propelo.desktop import keys as keystore
from propelo.desktop import runtime


@pytest.fixture()
def app(tmp_path):
    Upstream.fail_first, Upstream.slow, Upstream.seen = 0, 0.0, []
    up = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=up.serve_forever, daemon=True).start()
    keys, ui = keystore.MemoryKeys(), built()

    def start():
        srv, rt = runtime.serve(str(tmp_path), TOKEN, ui_dir=ui, keys=keys, announce=False)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv, rt
    srv, rt = start()
    try:
        with sync_api.sync_playwright() as pw:
            try:
                browser = pw.chromium.launch()
            except Exception as e:  # noqa: BLE001
                pytest.skip(f"no browser to run the window in: {e}")
            box = {"srv": srv, "rt": rt, "start": start, "browser": browser, "upstream": f"http://127.0.0.1:{up.server_address[1]}"}
            yield box
            browser.close()
    finally:
        box_srv = locals().get("box", {}).get("srv", srv)
        box_srv.shutdown()
        up.shutdown()


def _open(app, **ctx):
    page = app["browser"].new_context(**ctx).new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    # The browser logs every refused request; the refusals this test causes on purpose (wrong key, limit) aren't script errors.
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.goto(f"http://127.0.0.1:{app['srv'].server_address[1]}/index.html#token={TOKEN}")
    page.wait_for_selector("main h1")
    page.click("nav:visible button:has-text('Chat')")                                # these tests are about the chat; the app opens on Jobs
    return page, errors


def test_first_run_to_first_answer_then_stop_and_restart(app):
    page, errors = _open(app)
    # Nothing is set up: the app says so and the message box is off, rather than failing on send.
    assert "Connect an AI provider to start" in page.inner_text("#thread") and page.is_disabled("#composer")
    page.click("#welcome-setup")
    assert page.inner_text("main h1") == "Settings" and "Not built yet" in page.inner_text("main")
    page.click("[data-prov=anthropic] summary")
    # A wrong key is reported in plain words and nothing is marked ready.
    page.fill("#b-anthropic", app["upstream"])
    page.fill("#k-anthropic", "wrong-key-9999")
    page.click('[data-save="anthropic"]')
    page.wait_for_selector('[data-msg="anthropic"][data-tone=err]')
    assert "Check your API key" in page.inner_text('[data-msg="anthropic"]')
    page.fill("#k-anthropic", "good-key-1234")
    page.click('[data-save="anthropic"]')
    page.wait_for_selector('[data-msg="anthropic"][data-tone=ok]')
    card = page.inner_text('[data-prov="anthropic"]')
    assert "Ready" in card and "ends …1234" in card and "good-key-1234" not in page.content()
    assert page.input_value("#k-anthropic") == ""                                    # the key isn't echoed back
    page.select_option("#m-anthropic", "model-b")
    page.click('[data-save="anthropic"]')
    page.wait_for_selector('[data-msg="anthropic"][data-tone=ok]')
    # Chat: the reply streams in and shows its model and token counts.
    page.click("nav:visible button:has-text('Chat')")
    page.fill("#composer", "Say hello")
    page.keyboard.press("Enter")
    page.wait_for_selector("[data-msg=assistant] [data-slot=meta] >> text=tokens in")
    assert page.inner_text("[data-msg=assistant] p") == "Hello there"
    assert "model-b" in page.inner_text("[data-msg=assistant] [data-slot=meta]") and "11 tokens in, 2 out" in page.inner_text("[data-msg=assistant] [data-slot=meta]")
    assert page.inner_text("main h1") == "Say hello" and page.inner_text("#chats") == "Say hello"
    assert Upstream.seen[-1][1]["model"] == "model-b"
    # Stop: the reply ends at once, keeps what arrived, and is labelled.
    Upstream.slow = 1.2
    page.fill("#composer", "A long one")
    page.keyboard.press("Enter")
    page.wait_for_selector("[data-slot=meta] >> text=Writing…")
    assert page.is_visible("#stop") and not page.is_visible("#send")
    page.click("#stop")
    page.wait_for_selector("[data-status=stopped]")
    assert page.inner_text("[data-msg=assistant]:last-child p") == "Hello" and page.inner_text("#status") == "Stopped."
    Upstream.slow = 0.0
    # A provider failure is shown on the reply with a way to try again, and trying again doesn't repeat the question.
    Upstream.fail_first = 5
    page.fill("#composer", "Will fail")
    page.keyboard.press("Enter")
    page.wait_for_selector("[data-status=error]")
    assert "HTTP 503" in page.inner_text("[data-status=error]")
    Upstream.fail_first = 0
    page.click("[data-retry]")
    page.wait_for_selector("[data-msg=assistant]:last-child [data-slot=meta] >> text=tokens in")
    assert page.locator("[data-msg=user]", has_text="Will fail").count() == 1
    # Usage is counted, and the limit the user sets is kept.
    page.keyboard.press("Control+,")
    page.wait_for_selector("#usage:has-text('33 tokens sent')")                      # two finished replies and the stopped one, 11 in each
    page.fill("#limit", "10")
    page.click("#limit-form button")
    page.click("nav:visible button:has-text('Chat')")
    page.fill("#composer", "Over the limit")
    page.keyboard.press("Enter")
    page.wait_for_selector("#notice")
    assert "monthly limit you set" in page.inner_text("#notice") and page.input_value("#composer") == "Over the limit"
    assert errors == [], errors
    # Close and reopen the app: the chat and the saved key are still there.
    page.context.close()
    app["srv"].shutdown()
    app["rt"].store.close()
    app["srv"], app["rt"] = app["start"]()
    page, errors = _open(app)
    assert page.inner_text("#chats") == "Say hello"
    page.click("[data-conv]")
    page.wait_for_selector("[data-msg=assistant]")
    assert page.locator("[data-msg]").count() == 6 and not page.is_disabled("#composer")
    # Delete the chat, with a confirmation.
    page.click("#chat-delete")
    assert "can't be brought back" in page.inner_text("[role=dialog]")
    page.click("[role=dialog] button[type=submit]")
    page.wait_for_selector("#chats >> text=Your chats will appear here")
    assert errors == [], errors


def test_dark_theme_narrow_window_and_keyboard_only(app):
    page, errors = _open(app, color_scheme="dark", viewport={"width": 420, "height": 700})
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(38, 35, 61)"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.reload()
    page.wait_for_selector("main h1")
    page.keyboard.press("Tab")                                                       # in a window just opened, the skip link is first
    assert page.evaluate("document.activeElement.textContent") == "Skip to content"
    page.keyboard.press("Control+,")
    page.wait_for_selector("#providers [data-prov]")
    assert page.evaluate("[...document.querySelectorAll('input,select,textarea')].filter(e => !e.labels.length && !e.getAttribute('aria-label')).map(e => e.id)") == []
    page.select_option("#theme", "light")
    until(page, "!document.documentElement.classList.contains('dark')")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(189, 182, 252)"
    assert errors == [], errors


def test_rename_with_enter_drafts_per_chat_and_a_busy_chat_says_so(app):
    page, errors = _open(app)
    page.click("#welcome-setup")
    page.click("[data-prov=openai] summary")
    page.fill("#b-openai", app["upstream"])
    page.fill("#k-openai", "good-key-1234")
    page.click('[data-save="openai"]')
    page.wait_for_selector('[data-msg="openai"][data-tone=ok]')
    page.click("nav:visible button:has-text('Chat')")
    for t in ("First", "Second"):
        page.click("#new-chat")
        page.fill("#composer", t)
        page.keyboard.press("Enter")
        page.wait_for_selector("[data-msg=assistant] [data-slot=meta] >> text=tokens in")
    page.click("#chat-rename")                                                       # Enter means OK, not Cancel
    page.fill("[role=dialog] input", "Renamed")
    page.keyboard.press("Enter")
    page.wait_for_selector("#chats >> text=Renamed")
    page.fill("#composer", "half a thought")                                         # it stays with the chat it was typed in
    page.click("#chats >> text=First")
    until(page, "document.querySelector('main h1').textContent === 'First'")
    assert page.input_value("#composer") == ""
    page.click("#chats >> text=Renamed")
    until(page, "document.querySelector('#composer').value === 'half a thought'")
    # On a slow computer the chat takes a moment to open. Until it has, Enter must not send its draft to the chat being left.
    page.fill("#composer", "for Renamed only")
    page.click("#chats >> text=First")
    until(page, "document.querySelector('main h1').textContent === 'First'")
    page.evaluate("""() => { const real = window.fetch; window.unslow = () => { window.fetch = real; };
      window.fetch = async (u, o) => { if (/conversations\\/\\w+$/.test(u) && o.method === 'GET') await new Promise(r => setTimeout(r, 1500)); return real(u, o); }; }""")
    page.click("#chats >> text=Renamed")
    assert page.input_value("#composer") == ""
    page.focus("#composer")
    page.keyboard.press("Enter")
    until(page, "document.querySelector('#composer').value === 'for Renamed only'")
    assert page.inner_text("main h1") == "Renamed" and page.locator("[data-msg=user]").count() == 1
    page.evaluate("window.unslow()")
    Upstream.slow = 1.5                                                              # one chat is being answered; asking in another says so
    page.keyboard.press("Enter") if page.evaluate("document.activeElement.id") == "composer" else (page.focus("#composer"), page.keyboard.press("Enter"))
    page.wait_for_selector("[data-slot=meta] >> text=Writing…")
    page.click("#chats >> text=First")
    until(page, "document.querySelector('main h1').textContent === 'First'")
    page.fill("#composer", "Wait for me")
    page.keyboard.press("Enter")
    page.wait_for_selector("#notice >> text=still writing in")
    assert page.input_value("#composer") == "Wait for me"
    assert errors == [], errors


def test_a_message_is_never_lost_when_the_service_is_gone(app):
    page, _ = _open(app)
    page.click("#welcome-setup")
    page.click("[data-prov=openai] summary")
    page.fill("#b-openai", app["upstream"])
    page.fill("#k-openai", "good-key-1234")
    page.click('[data-save="openai"]')
    page.wait_for_selector('[data-msg="openai"][data-tone=ok]')
    page.click("nav:visible button:has-text('Chat')")
    page.route("**/v1/**", lambda r: r.abort())
    page.fill("#composer", "Don't lose this")
    page.keyboard.press("Enter")
    page.wait_for_selector("#notice >> text=wasn't sent", timeout=20000)
    assert page.input_value("#composer") == "Don't lose this"


def test_typing_straight_after_opening_the_chat_is_never_lost(app):
    """Opening a screen moves the focus to its heading. It must not take it from the box somebody is already typing in."""
    page, _ = _open(app)
    page.click("#welcome-setup")
    page.click("[data-prov=openai] summary")
    page.fill("#b-openai", app["upstream"])
    page.fill("#k-openai", "good-key-1234")
    page.click('[data-save="openai"]')
    page.wait_for_selector('[data-msg="openai"][data-tone=ok]')
    page.click("nav:visible button:has-text('Chat')")
    until(page, "document.activeElement.id === 'composer'")
    page.locator("button:visible", has_text="Settings").first.click()
    # The screen changes and the box is used before the next frame is drawn, which is when the heading is given the focus.
    page.evaluate("""() => { [...document.querySelectorAll('nav button')].find(b => b.textContent.includes('Chat') && b.offsetParent).click();
      return new Promise(r => queueMicrotask(() => { document.querySelector('#composer')?.focus(); r(); })); }""")
    page.wait_for_timeout(200)
    assert page.evaluate("document.activeElement.id") == "composer"
    page.keyboard.type("Hello")
    page.keyboard.press("Enter")
    page.wait_for_selector("[data-msg=user] >> text=Hello")
