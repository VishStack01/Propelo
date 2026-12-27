"""Talking, the way a person sees it. The windows are the real ones and so is the local service; the shell is played by a
small stand-in, because a browser has no notch and the build computers have no microphone. The shell itself is tested in Rust."""

import json
import re
import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from desktop_window import SRC, until
from test_desktop_hunt import feed_server  # noqa: F401 - a fixture
from test_desktop_hunt_ui import TOKEN, fits, nav, shot, unnamed, win  # noqa: F401 - win is a fixture
from test_desktop_voice import clip

SHELL = """
(() => { const on = {}, calls = []; let sound = null;
  const go = async (method, path, body) => { const r = await fetch(path, {method, headers: {Authorization: 'Bearer TOKEN', 'Content-Type': 'application/json'}, body: body == null ? undefined : JSON.stringify(body)}); return {status: r.status, body: await r.json().catch(() => ({}))}; };
  const does = { rt: a => go(a.method, a.path, a.body), app_info: () => ({version: '0.4.0', wake: 'Command', shortcut: 'Command+Shift+Space', shortcutOk: true, platform: 'macos', runtime: 'ready', elapsedMs: 1}), notch_shape: () => (CAMERA),
    mic_start: () => { if (window.noMic) throw window.noMic; }, mic_stop: async a => { if (!a.keep) return null; const r = await fetch('/v1/voice/hear', {method: 'POST', headers: {Authorization: 'Bearer TOKEN', 'Content-Type': 'audio/wav'}, body: new Uint8Array(CLIP)}); const b = await r.json(); if (!r.ok) throw b.error; return b; } };
  window.shell = {calls, emit: (name, payload) => (on[name] || []).forEach(f => f({payload}))};
  window.__TAURI__ = {core: {invoke: async (cmd, a) => { calls.push([cmd, a]); return does[cmd] ? does[cmd](a || {}) : null; }, Channel: class {}}, event: {listen: async (n, f) => { (on[n] ||= []).push(f); }}}; })()
"""


@pytest.fixture()
def talk(win, monkeypatch):  # noqa: F811
    """A window whose microphone hears whatever the test says next."""
    v, said = win.rt.voice, []
    monkeypatch.setattr(v, "why", lambda: "")
    v.here = {"quick"}
    monkeypatch.setattr(v, "_here", lambda which: which in v.here)
    v.save({"model": "quick"})

    def hear(data):
        assert data[:4] == b"RIFF"
        raw = said.pop(0)
        from propelo.desktop.voice import tidy
        text = tidy(raw, v._conf()["words"], v.names(), v._conf()["short"])
        return {"text": text, "raw": raw, "seconds": 2.0, "took": .1, "say": "" if text else "I didn't hear anything. Try again, a little closer to the microphone."}
    monkeypatch.setattr(v, "hear", hear)

    def start(query="", camera=None, **ctx):
        page = win.start(**ctx) if not query else None
        base = page or win.start(**ctx)
        base.context.add_init_script(SHELL.replace("TOKEN", TOKEN).replace("CLIP", json.dumps(list(clip(.05)))).replace("CAMERA", json.dumps(camera or {"real": False, "width": 0, "height": 0})))
        base.goto(base.url.replace("index.html", "index.html" + query))
        base.reload()
        base.errors.clear()
        base.wait_for_selector("[data-notch]" if "notch" in query else "[data-slot=helper]" if "quick" in query else "main h1", state="attached")
        return base
    return type("T", (), {"start": staticmethod(start), "said": said, "v": v, "rt": win.rt, "win": win})


def calls(page, name):
    return [a for c, a in page.evaluate("shell.calls") if c == name]


def levels(page):
    page.evaluate("[.1, .5, .9, .6, .8, .3, .7, .5, .9, .4, .6, .8].forEach((level, i) => shell.emit('mic-level', {level, seconds: i / 4}))")


def axe(page, where="document"):
    page.evaluate((SRC / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8") + ";0")
    return page.evaluate(f"axe.run({where}, {{runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}}).then(r => r.violations.flatMap(v => v.nodes.map(n => v.id + ' | ' + n.target.join(' ') + ' | ' + (n.any[0]?.message || n.help || ''))))")


def with_ai(t):
    s = t.rt.store
    s.put("provider:ollama", {"model": "m", "models": ["m"], "checkedAt": "2026-12-27T00:00:00Z", "baseUrl": "http://127.0.0.1:9"})
    s.put("defaultProvider", "ollama")


def looking_for(t):
    t.rt.store.put("hunt:profile", {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": False, "needsVisa": True})


def test_talking_into_a_chat_puts_the_words_in_the_box_and_sends_nothing(talk):
    looking_for(talk)
    with_ai(talk)
    page = talk.start()
    nav(page, "Chat")
    page.fill("#composer", "Hello.")
    page.click("[aria-label='Talk instead of typing']")
    group = page.locator("[role=group][aria-label=Listening]")
    group.wait_for()
    levels(page)
    page.wait_for_timeout(120)
    assert "0:02" in group.inner_text()
    shot(page, "40-chat-listening")
    talk.said.append("um write to Nano Nets no wait to Nana Nets about the role")
    page.keyboard.press("Enter")                                      # Enter means "done talking", not "send"
    until(page, "document.querySelector('#composer').value.startsWith('Hello. Write to')")
    assert talk.rt.store.conversations() == [] and page.locator("#thread .bubble").count() == 0
    page.fill("#composer", "Write to Nanonets about the role")
    page.evaluate("0")
    # Esc forgets it.
    page.click("[aria-label='Talk instead of typing']")
    group.wait_for()
    page.keyboard.press("Escape")
    group.wait_for(state="detached")
    assert calls(page, "mic_stop")[-1] == {"keep": False} and page.input_value("#composer") == "Write to Nanonets about the role"
    # Nothing heard, and a microphone that can't be opened, are said in words.
    talk.said.append("um")
    page.click("[aria-label='Talk instead of typing']")
    page.click("[aria-label='Done talking']")
    page.wait_for_selector("text=I didn't hear anything")
    page.evaluate("window.noMic = 'I can\\'t find a microphone on this computer.'")
    page.click("[aria-label='Talk instead of typing']")
    page.wait_for_selector("text=I can't find a microphone")
    assert page.errors == [], page.errors


def test_the_first_time_it_asks_which_model_and_shows_the_size(talk):
    looking_for(talk)
    with_ai(talk)
    talk.v.here = set()
    got = []
    talk.v.get = lambda which: got.append(which) or setattr(talk.v, "getting", {"id": which, "done": 40_000_000, "total": 107_800_000, "step": "Downloading"}) or talk.v.public()
    page = talk.start()
    assert calls(page, "set_talk")[-1] == {"on": False}               # nothing listens for the key without a model
    nav(page, "Chat")
    page.click("[aria-label='Talk instead of typing']")
    box = page.locator("[role=dialog]")
    box.wait_for()
    assert "never leaves this computer" in box.inner_text() and "108 MB to download, once" in box.inner_text() and "488 MB" in box.inner_text() and got == [] and calls(page, "mic_start") == []
    page.wait_for_timeout(300)
    shot(page, "41-choose-a-model")
    assert axe(page, "document.querySelector('[role=dialog]')") == []
    page.click("[aria-label='Download Quick, 108 MB']")
    page.wait_for_selector("text=40 MB of 108 MB")
    assert got == ["quick"]
    shot(page, "42-downloading")
    talk.v.here, talk.v.getting = {"quick"}, None
    page.wait_for_selector("text=Ready. Press the microphone and talk.")
    box.wait_for(state="detached")
    until(page, "shell.calls.filter(c => c[0] === 'set_talk').at(-1)[1].on === true")
    assert page.errors == [], page.errors


@pytest.mark.parametrize("look", ["light", "dark", "narrow"])
def test_settings_for_talking(talk, look):
    looking_for(talk)
    page = talk.start(**{"light": {}, "dark": {"color_scheme": "dark"}, "narrow": {"viewport": {"width": 420, "height": 760}}}[look])
    page.locator("button:visible", has_text="Settings").first.click()
    page.fill("#voice-words", "Nanonets\nPower BI")
    page.click("text=Save names")
    page.wait_for_selector("text=Saved. I'll spell them that way.")
    page.fill("#short-say", "My portfolio link")
    page.fill("#short-put", "https://asha.example")
    page.locator("#s-talk ~ div button", has_text="Add").click()
    page.wait_for_selector("li:has-text('my portfolio link')")
    assert talk.v.public()["words"] == ["Nanonets", "Power BI"]
    page.locator("#s-talk").scroll_into_view_if_needed()
    page.wait_for_timeout(700)
    shot(page, f"43-settings-{look}")
    assert fits(page) and unnamed(page) == [] and axe(page) == []
    page.click("#talk")
    until(page, "shell.calls.filter(c => c[0] === 'set_talk').at(-1)[1].on === false")
    page.click("#notch")
    until(page, "shell.calls.filter(c => c[0] === 'set_notch').at(-1)[1].on === false")
    assert talk.rt.settings()["talk"] is False and talk.rt.settings()["notch"] is False
    assert page.errors == [], page.errors


# ---- the notch
MAC = {"real": True, "width": 185, "height": 32}


def notch(talk, camera=None, hello=False, **ctx):
    looking_for(talk)
    if not hello:
        talk.rt.hello("seen")
    page = talk.start("?notch=1", camera=camera, viewport={"width": 640, "height": 600}, **ctx)
    page.evaluate("document.body.style.background = 'linear-gradient(160deg, #6fa3df, #d7c4f2)'")       # a screen behind it, so the pictures show its edge
    return page


def mode(page):
    return page.get_attribute("[data-notch]", "data-notch")


def size(page):
    return calls(page, "fit_notch")[-1] if calls(page, "fit_notch") else None


def resting(page):
    """The shape is as big as what is in it, and the window as big as the shape with its shadow."""
    until(page, "(() => { const b = document.querySelector('[data-notch]').getBoundingClientRect(), i = document.querySelector('[data-inside]').getBoundingClientRect(), f = shell.calls.filter(c => c[0] === 'fit_notch').at(-1)[1]; return Math.abs(b.width - i.width) < 1.5 && Math.abs(b.height - i.height) < 1.5 && Math.abs(b.left + b.width / 2 - 320) < 1.5 && f.width >= b.width - 1 && f.width <= b.width + 46 && f.height >= b.bottom - 1 && f.height <= b.bottom + 28 })()")
    page.wait_for_timeout(120)


def leave(page):
    page.mouse.move(5, 560)


def test_the_notch_is_only_the_camera_until_it_is_pointed_at(talk):
    page = notch(talk, MAC)
    page.wait_for_timeout(500)
    assert mode(page) == "rest" and size(page)["height"] == 32 and size(page)["width"] == 185 + 20            # and the small curves beside it
    page.mouse.move(320, 10)
    page.wait_for_timeout(60)
    leave(page)                                                          # passing by does nothing
    page.wait_for_timeout(500)
    assert mode(page) == "rest"
    page.mouse.move(320, 10)
    page.wait_for_selector("text=Look for new jobs")
    assert "or hold ⌘" in " ".join(page.inner_text("[data-notch]").split())
    resting(page)
    shot(page, "50-notch-peek")
    assert axe(page) == [] and calls(page, "notch_open")[-1] == {"on": True}
    leave(page)
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    resting(page)
    assert size(page)["height"] == 32 and calls(page, "notch_open")[-1] == {"on": False} and page.errors == [], page.errors


def test_without_a_camera_it_is_a_sliver_that_opens(talk):
    page = notch(talk)
    page.wait_for_timeout(500)
    assert mode(page) == "rest" and size(page)["height"] <= 14 and size(page)["width"] <= 90              # it must not cover the tabs of a browser
    shot(page, "50-notch-rest-plain")
    page.mouse.move(320, 6)
    page.wait_for_selector("text=Look for new jobs")
    resting(page)
    shot(page, "50-notch-peek-plain")


def test_escape_closes_it_and_it_stays_closed_until_the_pointer_has_left(talk):
    page = notch(talk, MAC)
    page.mouse.move(320, 10)
    page.wait_for_selector("text=Look for new jobs")
    page.evaluate("shell.emit('notch-escape')")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    page.mouse.move(322, 12)
    page.wait_for_timeout(500)
    assert mode(page) == "rest"
    leave(page)
    page.wait_for_timeout(500)
    page.mouse.move(320, 10)
    page.wait_for_selector("text=Look for new jobs")


def test_where_the_pointer_is_comes_from_the_shell_when_the_system_says_nothing(talk):
    """A Mac tells a window behind others nothing about the pointer, and at rest the sliver lets clicks through."""
    page = notch(talk)
    page.wait_for_timeout(400)
    page.evaluate("shell.emit('notch-at', {on: true, x: 60, y: 4})")            # beside the sliver
    page.wait_for_timeout(300)
    assert mode(page) == "rest"
    page.evaluate("shell.emit('notch-at', {on: true, x: 5, y: 4})")
    page.wait_for_selector("text=Look for new jobs")
    resting(page)
    b = page.locator("button.notch-row").first.bounding_box()
    page.evaluate(f"shell.emit('notch-at', {{on: true, x: 0, y: {b['y'] + b['height'] / 2}}})")
    assert page.locator("button.notch-row[data-under]").count() == 1
    page.evaluate("shell.emit('notch-at', {on: false, x: 900, y: 500})")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    assert page.locator("[data-under]").count() == 0 and page.errors == [], page.errors


def test_typing_takes_the_keyboard_only_for_as_long_as_it_takes(talk):
    page = notch(talk, MAC)
    page.mouse.move(320, 10)
    page.wait_for_selector("text=Look for new jobs")
    assert calls(page, "notch_keys") == [] or calls(page, "notch_keys")[-1] == {"on": False}
    page.click("[aria-label='What do you need?']")
    assert calls(page, "notch_keys")[-1] == {"on": True}
    page.keyboard.type("find new jobs")
    leave(page)
    page.wait_for_timeout(700)
    assert mode(page) == "peek"                                          # someone is typing: it stays
    page.keyboard.press("Enter")
    page.wait_for_selector("text=/\\d+ new jobs fit|No new jobs this time/", timeout=20_000)
    assert calls(page, "notch_keys")[-1] == {"on": False} and page.errors == [], page.errors


@pytest.mark.parametrize("camera", [MAC, None], ids=["camera", "plain"])
def test_hold_say_what_you_need_let_go_and_it_is_done(talk, camera):
    page = notch(talk, camera)
    page.evaluate("shell.emit('talk', {state: 'listening'})")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'strip'")
    levels(page)
    page.wait_for_selector("[data-inside] >> text=Listening")
    resting(page)
    assert size(page)["height"] <= 45                                    # one line, as wide as its word
    shot(page, f"51-notch-listening-{'camera' if camera else 'plain'}")
    page.evaluate("shell.emit('talk', {state: 'writing'})")
    page.wait_for_selector("[data-inside] >> text=Writing")
    page.evaluate("shell.emit('talk', {state: 'heard', heard: {text: 'Find new jobs.', raw: 'find new jobs', say: ''}})")
    page.wait_for_selector("text=/\\d+ new jobs fit|No new jobs this time/", timeout=20_000)
    assert "Find new jobs." in page.inner_text("[data-inside]") and talk.rt.store.hunt_jobs("found")
    page.wait_for_selector("[aria-label='What you could do next'] >> text=What needs me today?")
    resting(page)
    shot(page, f"52-notch-done-{'camera' if camera else 'plain'}")
    assert axe(page) == [] and page.errors == [], page.errors
    page.click("text=What needs me today?")
    page.wait_for_selector("text=/\\d+ things? for you/")
    page.click("text=Open Today")
    assert calls(page, "open_main")[-1]["place"] == {"view": "today"}


def test_talking_with_a_click_when_no_key_can_be_held(talk):
    page = notch(talk, MAC)
    page.mouse.move(320, 10)
    page.click("[aria-label=Talk]")
    page.wait_for_selector("[aria-label='Done talking']")
    talk.said.append("find new jobs")
    page.click("[aria-label='Done talking']")
    page.wait_for_selector("text=/\\d+ new jobs fit|No new jobs this time/", timeout=20_000)
    assert calls(page, "mic_stop")[-1] == {"keep": True} and page.errors == [], page.errors


def test_a_shortcut_after_all_forgets_and_a_silent_microphone_says_so(talk):
    page = notch(talk, MAC)
    page.evaluate("shell.emit('talk', {state: 'listening'})")
    page.wait_for_selector("[data-inside] >> text=Listening")
    page.evaluate("shell.emit('talk', {state: 'never'})")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    page.evaluate("shell.emit('talk', {state: 'sorry', text: \"Your Mac isn't letting Propelo hear you. Allow it in System Settings, Privacy & Security, Microphone.\"})")
    page.wait_for_selector("[role=alert]:has-text('Privacy & Security')")
    resting(page)
    shot(page, "53-notch-sorry")
    page.click("[aria-label=Close]")
    until(page, "document.querySelector('[data-notch]').dataset.notch !== 'card'")


def card(talk, monkeypatch, *c):
    monkeypatch.setattr(talk.rt, "now", lambda: list(c))


FILLING = {"kind": "busy", "id": "apply:1:busy", "bot": "tailor", "title": "Filling in Northwind's form", "text": "Data Analyst at Northwind", "word": "Filling in", "done": 3, "total": 11, "stop": "apply", "place": {"view": "apps", "app": "n1"}}
SEND = {"kind": "needs", "id": "apply:1:yours", "bot": "tailor", "title": "Shall I send it?", "text": "Data Analyst at Northwind", "press": "Show me", "place": {"view": "apps", "app": "n1"}}


@pytest.mark.parametrize("camera", [MAC, None], ids=["camera", "plain"])
def test_it_shows_the_work_and_opens_when_the_person_is_needed(talk, monkeypatch, camera):
    name = "camera" if camera else "plain"
    page = notch(talk, camera)
    page.wait_for_timeout(300)
    card(talk, monkeypatch, FILLING)
    page.wait_for_selector("text=3/11")
    resting(page)
    page.wait_for_timeout(500)
    assert mode(page) == "strip" and size(page)["height"] <= 43 and "Filling in" in page.inner_text("[data-inside]")
    shot(page, f"54-notch-working-{name}")
    page.mouse.move(320, 14)
    page.wait_for_selector("text=Filling in Northwind's form")
    resting(page)
    shot(page, f"55-notch-peek-working-{name}")
    leave(page)
    card(talk, monkeypatch, SEND)
    page.wait_for_selector("text=Data Analyst at Northwind")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'card'")
    resting(page)
    shot(page, f"56-notch-needs-you-{name}")
    assert page.locator("button", has_text="Send").count() == 0                                     # every answer has to be seen first, so it only leads there
    page.click("text=Show me")
    assert calls(page, "open_main")[-1]["place"] == {"view": "apps", "app": "n1"}
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'strip'")
    assert page.errors == [], page.errors


def test_several_things_at_once_are_turned_like_pages(talk, monkeypatch):
    page = notch(talk, MAC)
    page.wait_for_timeout(300)
    news = {"kind": "news", "id": "found:1", "bot": "scout", "title": "15 new jobs fit", "text": "Checked 120,000 jobs.", "press": "Go through them", "place": {"view": "jobs"}}
    card(talk, monkeypatch, SEND, news)
    page.wait_for_selector("text=/[12]\\/2/")
    first = page.inner_text("[data-inside] b")
    page.click("[aria-label='The next one']")
    until(page, f"document.querySelector('[data-inside] b').innerText !== {json.dumps(first)}")
    shot(page, "57-notch-two")


def test_it_keeps_still_while_a_film_or_a_presentation_fills_the_screen(talk, monkeypatch):
    page = notch(talk)
    page.wait_for_timeout(300)
    page.evaluate("shell.emit('notch-quiet', true)")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'hidden'")
    card(talk, monkeypatch, SEND)
    page.wait_for_timeout(2300)
    assert mode(page) == "hidden"
    page.evaluate("shell.emit('notch-quiet', false)")
    until(page, "document.querySelector('[data-notch]').dataset.notch !== 'hidden'")


def test_good_morning_once_a_day_and_it_learns_to_rest(talk, monkeypatch):
    from propelo.desktop import runtime
    monkeypatch.setattr(runtime.time, "localtime", lambda *a: time.struct_time((2026, 12, 27, 9, 0, 0, 6, 361, 0)))
    page = notch(talk, MAC, hello=True)
    page.wait_for_selector("text=/things? for you today/")
    resting(page)
    page.wait_for_timeout(500)
    shot(page, "58-notch-hello")
    assert axe(page) == []
    page.click("text=Not now >> nth=-1")
    leave(page)
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    page.wait_for_timeout(2200)
    assert mode(page) == "rest" and talk.rt.hello() is False
    s, day = talk.rt.store, lambda n: (runtime.date.today() - __import__("datetime").timedelta(days=n)).isoformat()
    for nahs, ago, due in ((1, 1, True), (3, 1, False), (3, 5, True), (0, 0, False)):
        s.put("notch:hello", {"day": day(ago), "nahs": nahs})
        assert talk.rt.hello() is due, (nahs, ago)
    assert page.errors == [], page.errors


def test_it_stays_small_while_the_person_is_in_the_main_window(talk, monkeypatch):
    """The question is already in front of them there."""
    page = notch(talk, {**MAC, "front": True})
    card(talk, monkeypatch, {"kind": "yes", "id": "ask:1:s", "bot": "guide", "title": "Open the form?", "text": "x", "seal": "abc", "choices": [], "place": {"view": "ask"}})
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'strip'")
    page.wait_for_timeout(2200)
    assert mode(page) == "strip"


def test_a_yes_is_pressed_never_said_and_a_question_can_be_answered_aloud(talk, monkeypatch):
    page, did = notch(talk, MAC), []
    monkeypatch.setattr(talk.rt.agent, "api", lambda method, path, body: did.append((path, body())) or {})
    steps = [{"text": "Find the Northwind job", "state": "done"}, {"text": "Open its application form", "state": "now"}, {"text": "Tell you what it asks", "state": "todo"}]
    card(talk, monkeypatch, {"kind": "yes", "id": "ask:1:s", "bot": "guide", "title": "Open the application form for Data Analyst at Northwind?", "text": "Start my Northwind application", "steps": steps, "seal": "abc", "choices": [], "place": {"view": "ask"}})
    page.wait_for_selector("text=Yes, do it")
    resting(page)
    shot(page, "59-notch-yes")
    assert axe(page) == []
    page.evaluate("shell.emit('talk', {state: 'heard', heard: {text: 'Yes.', raw: 'yes', say: ''}})")
    page.wait_for_selector("text=I take a yes only from the button")
    assert did == []
    page.click("[aria-label=Close]")
    page.click("text=Yes, do it")
    end = time.monotonic() + 5
    while not did:
        assert time.monotonic() < end
        page.wait_for_timeout(30)
    assert did == [("/v1/agent/yes", {"seal": "abc"})]
    card(talk, monkeypatch, {"kind": "question", "id": "ask:1:q", "bot": "guide", "title": "Which country?", "text": "Find jobs", "seal": "", "choices": ["Ireland", "Netherlands"], "place": {"view": "ask"}})
    page.wait_for_selector("text=Which country?")
    page.evaluate("shell.emit('talk', {state: 'heard', heard: {text: 'Ireland, please.', raw: 'ireland please', say: ''}})")
    while len(did) < 2:
        page.wait_for_timeout(30)
    assert did[1] == ("/v1/agent/answer", {"text": "Ireland, please."}) and page.errors == [], page.errors


def test_anything_else_goes_to_the_ai_the_person_set_up_or_says_there_is_none(talk):
    page = notch(talk, MAC)
    page.evaluate("shell.emit('talk', {state: 'heard', heard: {text: 'Which of these would my grandmother like and why?', raw: 'x', say: ''}})")
    page.wait_for_selector("[role=alert]:has-text('I need an AI provider')")
    assert page.errors == [], page.errors


def test_the_card_never_holds_an_answer_or_anything_private(talk):
    a = talk.rt.apply
    a.run = {"id": "n1", "title": "Data Analyst", "company": "Northwind", "state": "asking", "say": "", "startedAt": "2026-12-27T01:00:00Z", "hold": "", "done": 0, "captcha": False, "own": "",
             "rows": [{"k": "p0", "raw": "Email", "label": "Email", "value": "asha@example.com", "state": "ok", "type": "text", "source": "x", "topic": "", "required": True}, {"k": "p1", "raw": "Why us?", "label": "Why us?", "value": None, "state": "ask", "type": "textarea", "source": "", "topic": "", "required": True}]}
    try:
        [c] = talk.rt.now()
        assert (c["kind"], c["title"], c["press"]) == ("needs", "1 question for you", "Answer") and not re.search(r"asha|Why us", json.dumps(c))
        for state, title in (("filling", "Filling in Northwind's form"), ("yours", "Shall I send it?"), ("unsure", "Did it go through?"), ("stuck", "I need a hand"), ("sent", "Northwind has your application")):
            a.run = {**a.run, "state": state, "total": 1}
            assert talk.rt.now()[0]["title"] == title
    finally:
        a.run = None
