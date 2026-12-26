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


def notch(talk, camera=None, **ctx):
    looking_for(talk)
    page = talk.start("?notch=1", camera=camera, viewport={"width": 640, "height": 420}, **ctx)
    page.evaluate("document.body.style.background = '#7ba7d9'")       # a screen behind it, so the pictures show its edge
    return page


def mode(page):
    return page.get_attribute("[data-notch]", "data-notch")


def size(page):
    return calls(page, "fit_notch")[-1] if calls(page, "fit_notch") else None


def resting(page):
    """The window has settled to exactly the size of the shape."""
    until(page, "(() => { const f = shell.calls.filter(c => c[0] === 'fit_notch').at(-1), b = document.querySelector('[data-notch]').getBoundingClientRect(), i = document.querySelector('[data-notch] > div').getBoundingClientRect(); return f && [b.width, i.width].every(w => Math.abs(f[1].width - w) < 1.5) && [b.height, i.height].every(h => Math.abs(f[1].height - h) < 1.5) })()")


def test_the_notch_is_only_the_camera_until_there_is_something_to_say(talk):
    page = notch(talk, MAC)
    page.wait_for_timeout(400)
    assert mode(page) == "rest" and size(page) == {"width": 185, "height": 32}
    page.hover("[data-notch]")
    page.wait_for_selector("text=Hold Command and tell me what you need.")
    resting(page)
    shot(page, "50-notch-hover")
    page.mouse.move(5, 400)
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    resting(page)
    assert size(page) == {"width": 185, "height": 32} and page.errors == [], page.errors


def test_without_a_camera_nothing_is_shown_until_it_is_needed(talk):
    page = notch(talk)
    page.wait_for_timeout(500)
    assert mode(page) == "hidden" and (size(page) is None or size(page) == {"width": 0, "height": 0})


@pytest.mark.parametrize("camera", [MAC, None], ids=["camera", "plain"])
def test_hold_say_what_you_need_let_go_and_it_is_done(talk, camera):
    page = notch(talk, camera)
    page.evaluate("shell.emit('talk', {state: 'listening'})")
    page.wait_for_selector("text=Listening…")
    levels(page)
    page.wait_for_selector("text=Let go when you're done")
    resting(page)
    shot(page, f"51-notch-listening-{'camera' if camera else 'plain'}")
    page.evaluate("shell.emit('talk', {state: 'writing'})")
    page.wait_for_selector("text=Writing that down")
    page.evaluate("shell.emit('talk', {state: 'heard', heard: {text: 'Find new jobs.', raw: 'find new jobs', say: ''}})")
    page.wait_for_selector("text=/\\d+ new jobs fit|No new jobs this time/", timeout=20_000)
    assert "“Find new jobs.”" in page.inner_text("[data-notch]") and talk.rt.store.hunt_jobs("found")
    resting(page)
    shot(page, f"52-notch-done-{'camera' if camera else 'plain'}")
    assert axe(page) == [] and page.errors == [], page.errors
    page.click("text=Go through them")
    assert calls(page, "open_main")[-1]["place"] == {"view": "jobs"}


def test_a_shortcut_after_all_forgets_and_a_silent_microphone_says_so(talk):
    page = notch(talk, MAC)
    page.evaluate("shell.emit('talk', {state: 'listening'})")
    page.wait_for_selector("text=Listening…")
    page.evaluate("shell.emit('talk', {state: 'never'})")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'rest'")
    page.evaluate("shell.emit('talk', {state: 'sorry', text: \"Your Mac isn't letting Propelo hear you. Allow it in System Settings, Privacy & Security, Microphone.\"})")
    page.wait_for_selector("[role=alert]:has-text('Privacy & Security')")
    resting(page)
    shot(page, "53-notch-sorry")
    page.click("[aria-label=Close]")
    until(page, "document.querySelector('[data-notch]').dataset.notch !== 'open'")


def card(talk, monkeypatch, c):
    monkeypatch.setattr(talk.rt, "now", lambda: c)


def test_it_shows_the_work_and_opens_when_the_person_is_needed(talk, monkeypatch):
    page = notch(talk, MAC)
    card(talk, monkeypatch, {"kind": "busy", "id": "apply:1:busy", "bot": "tailor", "title": "Filling in Northwind's form", "text": "Data Analyst at Northwind", "done": 3, "total": 11, "stop": "apply"})
    page.wait_for_selector("text=3/11")
    resting(page)
    assert mode(page) == "small" and size(page)["height"] == 32 and size(page)["width"] > 185        # beside the camera, no taller than it
    shot(page, "54-notch-working")
    page.hover("[data-notch]")
    page.wait_for_selector("text=Filling in Northwind's form")
    resting(page)
    shot(page, "55-notch-working-open")
    page.mouse.move(5, 400)
    card(talk, monkeypatch, {"kind": "needs", "id": "apply:1:yours", "bot": "tailor", "title": "Shall I send it?", "text": "Data Analyst at Northwind", "press": "Show me", "place": {"view": "apps"}})
    page.wait_for_selector("text=Shall I send it?")
    assert mode(page) == "open"
    resting(page)
    shot(page, "56-notch-needs-you")
    assert page.locator("button", has_text="Send").count() == 0                                     # every answer has to be seen first, so it only leads there
    page.click("text=Show me")
    assert calls(page, "open_main")[-1]["place"] == {"view": "apps"}
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'small'")
    assert page.errors == [], page.errors


def test_it_stays_small_while_the_person_is_in_the_main_window(talk, monkeypatch):
    """The question is already in front of them there."""
    page = notch(talk, {**MAC, "front": True})
    card(talk, monkeypatch, {"kind": "yes", "id": "ask:1:s", "bot": "guide", "title": "Open the form?", "text": "x", "seal": "abc", "choices": [], "place": {"view": "ask"}})
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'small'")
    page.wait_for_timeout(2200)
    assert mode(page) == "small"


def test_a_yes_is_pressed_never_said_and_a_question_can_be_answered_aloud(talk, monkeypatch):
    page, did = notch(talk, MAC), []
    monkeypatch.setattr(talk.rt.agent, "api", lambda method, path, body: did.append((path, body())) or {})
    card(talk, monkeypatch, {"kind": "yes", "id": "ask:1:s", "bot": "guide", "title": "Open the application form for Data Analyst at Northwind?", "text": "Start my Northwind application", "seal": "abc", "choices": [], "place": {"view": "ask"}})
    page.wait_for_selector("text=Yes, do it")
    resting(page)
    shot(page, "57-notch-yes")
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
    shot(page, "58-notch-question")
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
        c = talk.rt.now()
        assert (c["kind"], c["title"], c["press"]) == ("needs", "1 question for you", "Answer") and not re.search(r"asha|Why us", json.dumps(c))
        for state, title in (("filling", "Filling in Northwind's form"), ("yours", "Shall I send it?"), ("unsure", "Did it go through?"), ("stuck", "I need a hand"), ("sent", "Northwind has your application")):
            a.run = {**a.run, "state": state, "total": 1}
            assert talk.rt.now()["title"] == title
    finally:
        a.run = None
