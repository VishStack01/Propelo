"""The Mail screen, used the way a person does: connect, write, send, and what it says when something is off."""

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import SRC, until
from mail_provider import Provider
from test_desktop_hunt import PROFILE, feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import fits, shot, unnamed, win  # noqa: F401 - win is a fixture

LOOKS = {"light": {}, "dark": {"color_scheme": "dark", "reduced_motion": "reduce"}, "narrow": {"viewport": {"width": 420, "height": 760}, "reduced_motion": "reduce"}}
RULES = "axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))"


@pytest.fixture()
def world(win):  # noqa: F811
    p = Provider()
    h = win.rt.hunt
    h.save_profile(PROFILE)
    h.find()
    h.wait(20)
    win.rt.store.put("hunt:details", {"first_name": "Asha", "last_name": "Menon"})
    h.move("b-analyst", "approved")
    h.move("b-analyst", "applied")
    yield type("X", (), {"p": p, "win": win, "rt": win.rt, "mail": win.rt.mail})
    p.close()


def to(page, name):
    page.locator("aside[aria-label=Propelo] button:visible, nav[aria-label=Sections] button:visible").filter(has_text=name).first.click()


def send_button(page):
    return page.locator("[class*=tray] button").first


@pytest.mark.parametrize("look", LOOKS)
def test_from_an_application_to_a_letter_that_went_out(world, look):
    world.p.stand_in(world.mail)
    page, bad = world.win.start(**LOOKS[look]), []
    page.evaluate((SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0")

    def pic(name):
        page.wait_for_timeout(450)
        shot(page, f"mail-{look}-{name}")
        bad.extend([f"{name}: {f}" for f in page.evaluate(RULES)] + ([] if fits(page) else [f"{name}: wider than its window"]) + [f"{name}: no name on {x}" for x in unnamed(page)])
        pink = page.locator("main .gel-pink:visible").count()
        bad.extend([f"{name}: {pink} main buttons at once"] if pink > 1 else [])
    to(page, "Mail")
    page.wait_for_selector("text=No letters yet")
    pic("1-empty")
    to(page, "Apply" if look == "narrow" else "Applications")
    if look == "narrow":
        page.click("[data-job=b-analyst]")
    page.get_by_role("button", name="Write to someone").click()
    page.get_by_role("menuitem", name="The hiring manager").click()
    page.wait_for_selector("text=Then you can send this from here.")
    pic("2-draft")
    assert page.get_by_role("button", name="Send").count() == 0
    send_button(page).click()
    assert page.evaluate("document.activeElement.textContent") == "Connect Gmail"
    page.get_by_role("button", name="Connect Gmail").click()
    page.wait_for_selector("text=Finish signing in, in your browser.")
    pic("3-signing-in")
    assert world.p.person(world.win.opened[-1]) == 200
    page.wait_for_selector("text=Add the address it goes to.")
    page.fill("#l-to", "lena@northwind.example")
    page.wait_for_selector("text=It still says [their name].")
    pic("4-gap")
    body = page.input_value("textarea[aria-label=Message]")
    assert "Asha Menon" in body
    page.fill("textarea[aria-label=Message]", body.replace("[their name]", "Lena").replace("[One sentence on why this team, in your own words]", "I use your maps every day."))
    page.get_by_role("button", name="Send to lena@northwind.example").click()
    page.wait_for_selector("text=Gmail took it on")
    pic("5-sent")
    [got] = world.p.taken
    assert got["To"] == "lena@northwind.example" and got.get_content().replace("\r\n", "\n").strip() == page.locator("section[aria-label=Letter] .whitespace-pre-wrap").inner_text().strip()
    assert page.locator("[class*=tray] button").count() == 0                         # nothing left to press
    to(page, "Settings")
    page.wait_for_selector("text=Can send, can't read.")
    page.locator("#s-mail").scroll_into_view_if_needed()
    pic("6-settings")
    assert not page.errors and not bad, "\n".join(bad + page.errors)


def test_what_was_typed_last_is_what_goes(world):
    """Send pressed the moment after typing: never the version from before."""
    world.p.stand_in(world.mail)
    world.mail.connect("google")
    world.p.person(world.win.opened[-1])
    page = world.win.start()
    to(page, "Mail")
    page.get_by_role("button", name="Write an email").click()
    page.fill("#l-to", "lena@northwind.example")
    page.fill("#l-subject", "Hello")
    page.fill("textarea[aria-label=Message]", "One")
    page.wait_for_selector("text=Goes out once, exactly as written above.")
    page.locator("textarea[aria-label=Message]").press_sequentially(" two three four five six", delay=15)
    page.get_by_role("button", name="Send to lena@northwind.example").click()
    page.wait_for_selector("text=Gmail took it on")
    assert [m.get_content().strip() for m in world.p.taken] == ["One two three four five six"]


def test_a_draft_survives_leaving_the_screen_and_closing_the_window(world):
    page = world.win.start()
    to(page, "Mail")
    page.get_by_role("button", name="Write an email").click()
    page.fill("textarea[aria-label=Message]", "Half a thought")
    to(page, "Jobs")
    page.wait_for_selector("main h1:has-text('Jobs')")
    to(page, "Mail")
    until(page, "document.querySelector('textarea[aria-label=Message]')?.value === 'Half a thought'")
    again = world.win.start()
    to(again, "Mail")
    until(again, "document.querySelector('textarea[aria-label=Message]')?.value === 'Half a thought'")


def test_when_nobody_knows_the_person_says(world):
    world.p.stand_in(world.mail)
    world.mail.connect("google")
    world.p.person(world.win.opened[-1])
    world.p.mood = "drop"
    page = world.win.start()
    to(page, "Mail")
    page.get_by_role("button", name="Write an email").click()
    page.fill("#l-to", "lena@northwind.example")
    page.fill("#l-subject", "Hello")
    page.fill("textarea[aria-label=Message]", "Hello Lena")
    page.get_by_role("button", name="Send to lena@northwind.example").click()
    page.wait_for_selector("text=Look in your Sent folder")
    shot(page, "mail-light-unsure")
    page.get_by_role("button", name="Yes, it's there").click()
    page.wait_for_selector("text=You said it went.")
    assert len(world.p.taken) == 1


def test_without_a_registration_it_says_so_and_still_helps(world):
    page = world.win.start()
    to(page, "Mail")
    page.wait_for_selector("text=can't be connected yet")
    assert page.get_by_role("button", name="Connect Gmail").is_disabled() and page.get_by_role("button", name="Connect Outlook").is_disabled()
    page.click("text=Use your own registration")
    page.fill("#own-id", "123456-abc.apps.example")
    page.fill("#own-secret", "hush")
    page.locator("form:has(#own-id) button[type=submit]").click()
    until(page, "![...document.querySelectorAll('button')].find(b => b.textContent === 'Connect Gmail').disabled")
    assert world.rt.keys.get("mail-client-google") == "hush" and "hush" not in page.content()


def test_a_likely_scam_warns_before_you_write_to_it(world):
    world.rt.hunt.move("f-scam", "approved")
    world.mail.write("f-scam", "refer")
    page = world.win.start()
    to(page, "Mail")
    page.wait_for_selector("text=This job has signs of a scam.")
    shot(page, "mail-light-scam")
