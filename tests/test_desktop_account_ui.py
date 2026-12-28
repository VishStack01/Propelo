"""Signing in and the six free applications, in the window, the way a person meets them."""

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import SRC
from test_desktop_account import Site, sent
from test_desktop_hunt import feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import fits, nav, shot, unnamed, win  # noqa: F401 - win is a fixture


@pytest.fixture()
def site():
    s = Site()
    yield s
    s.srv.shutdown()


@pytest.mark.parametrize("look", ["light", "dark", "narrow"])
def test_from_the_side_menu_to_signed_in_and_out_again(win, site, look):
    acc = win.rt.account
    acc.site, acc.pause = site.url, .05
    sent(acc, 2)
    page = win.start(**{"light": {}, "dark": {"color_scheme": "dark", "reduced_motion": "reduce"}, "narrow": {"viewport": {"width": 420, "height": 760}, "reduced_motion": "reduce"}}[look])
    axe, bad = (SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0", []

    def pic(name):
        page.wait_for_timeout(400)
        shot(page, f"account-{look}-{name}")
        page.evaluate(axe)
        found = page.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")
        bad.extend([f"{name}: {f}" for f in found] + ([] if fits(page) else [f"{name}: wider than its window"]) + [f"{name}: no name on {x}" for x in unnamed(page)])
    if look == "narrow":                       # no side menu on a narrow window: the way in is Settings
        nav(page, "Settings")
    else:
        card = page.locator("[data-account]")
        assert card.inner_text().split("\n") == ["4 of 6 free applications left", "Sign in"]
        pic("1-menu")
        card.click()
    part = page.locator("section[aria-labelledby=s-account]")
    part.locator("text=Propelo works without an account").wait_for()
    assert "4 of 6 free applications left." in part.inner_text() and "aren't counted" in part.inner_text()
    pic("2-signed-out")
    # Signing in opens their own browser and shows a code to compare. Nothing secret is on the screen.
    part.locator("button", has_text="Sign in").click()
    part.locator("[data-code]").wait_for()
    assert part.locator("[data-code]").inner_text() == "ABCD-EFGH" and win.opened[-1] == site.url + "/link?code=ABCD-EFGH"
    assert "s" * 64 not in page.content()
    pic("3-code")
    site.confirmed = True                       # they pressed Connect on the website
    part.locator("text=Signed in as").wait_for(timeout=10_000)
    assert "maya@example.com" in part.inner_text() and "a" * 64 not in page.content()
    if look != "narrow":
        assert page.locator("[data-account]").inner_text().split("\n") == ["4 of 6 free applications left", "maya@example.com"]
    pic("4-signed-in")
    part.locator("button", has_text="My account on the website").click()
    page.wait_for_timeout(200)
    assert win.opened[-1] == site.url + "/account"
    part.locator("button", has_text="Sign out").click()
    part.locator("text=Propelo works without an account").wait_for()
    assert "Signed out. Nothing on this computer was deleted." in page.locator("[role=status]").all_inner_texts().__str__() and site.signed_out
    # While accounts aren't open, pressing Sign in says so and opens nothing.
    site.on, n = False, len(win.opened)
    part.locator("button", has_text="Sign in").click()
    page.locator("text=Accounts aren't open yet").wait_for()
    assert len(win.opened) == n
    pic("5-not-open")
    assert page.errors == [] and not bad, "\n".join(bad + page.errors)
