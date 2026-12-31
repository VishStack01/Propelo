"""Applying from the desktop app: a real Chrome, a real form served from this computer, and a person who presses Submit.
No employer's site is touched here."""

import base64
import json
import os
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from propelo.desktop import apply as apply_mod
from propelo.desktop.apply import Apply, apply_url, own_words
from propelo.desktop.engine import SCOPES
from propelo.desktop.hunt import Hunt
from propelo.desktop.reading import read_today, said
from propelo.desktop.store import Store
from propelo.sources.http import FetchError

pytest.importorskip("fcntl")
from propelo.desktop.browser import Chrome, find_chrome

FORMS = Path(__file__).parent / "fixtures" / "apply"
ME = {"first_name": "Asha", "last_name": "Rao", "email": "asha@example.com", "phone": "+44 7700 900123", "city": "Leeds", "linkedin": "linkedin.com/in/asha-example"}
WHY = "Your team publishes its forecasts, and I want to work where the numbers are checked."


def program() -> str:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            if os.path.exists(p.chromium.executable_path):
                return p.chromium.executable_path
    except Exception:  # noqa: BLE001
        pass
    return find_chrome()


CHROME = program()
needs_chrome = pytest.mark.skipif(not CHROME, reason="no Chrome on this computer")


@pytest.fixture(scope="module")
def site():
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=FORMS))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def job(url, jid="n1", **more):
    return {"id": jid, "title": "Data Analyst", "company": "Northwind", "location": "London, United Kingdom", "url": url, "checks": [], "risk": {"level": "ok", "reasons": []}, "skills": [], **more}


def unread(url):
    raise FetchError("no posting here")


@pytest.fixture()
def desk(tmp_path):
    made = []

    def make(url, me=True, resume=True, chrome=True, **more):
        store = Store(tmp_path / "p.db")
        hunt = Hunt(store, tmp_path)
        store.put("hunt:profile", {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": False, "needsVisa": True})
        store.hunt_apply([job(url, **more)], set())
        hunt.move("n1", "approved")
        a = Apply(store, hunt, Chrome(tmp_path / "chrome", CHROME, ("--headless=new", "--no-sandbox", "--disable-background-networking")) if chrome else None)
        a.patience = 2
        a.read_posting = unread
        if me:
            a.save_details(ME)
        if resume:
            hunt.save_resume("Asha Rao.txt", base64.b64encode(b"Asha Rao\nasha@example.com\nData analyst, SQL and Python dashboards").decode())
        made.append(a)
        return a
    yield make
    for a in made:
        a.close()
        a.store.close()


def until(a, *states, seconds=30):
    end = time.monotonic() + seconds
    while a.run and a.run["state"] not in states:
        assert time.monotonic() < end, (a.run["state"], a.run["say"])
        time.sleep(.05)
    return a.public()


def row(a, words):
    return next(r for r in a.public()["rows"] if words in r["label"])


def js(a, code):
    """What the person does in the window, or a look at it from outside."""
    s = a.chrome().page
    return a.chrome().ask("Runtime.evaluate", {"expression": code, "returnByValue": True, "awaitPromise": True}, s)["result"].get("value")


def answered(a, needs=True, agree=True):
    if agree:
        a.answer({"key": row(a, "privacy notice")["id"], "value": True, "keep": True})
    else:
        a.answer({"key": row(a, "privacy notice")["id"], "hand": True})
    a.save_rights({"country": "GB", "authorized": True, "needs_sponsorship": needs})
    a.answer({"key": row(a, "Notice")["id"], "value": "Up to 30 days", "keep": True})
    a.answer({"key": row(a, "Why")["id"], "value": WHY, "keep": True})


@needs_chrome
def test_from_the_form_to_the_employers_thank_you(desk, site):
    a = desk(site + "/form.html")
    a.start("n1")
    run = until(a, "asking")
    by = {r["label"]: r for r in run["rows"]}
    # Every question is read, with its choices, and nothing has been typed.
    assert js(a, "[fn.value, em.value, document.querySelector('.select__single-value').textContent].join('')") == ""
    assert by["Are you legally authorized to work in the United Kingdom?"]["options"] == ["Yes", "No"] and "Leave this empty" not in by
    assert by["First name"]["value"] == "Asha" and by["Resume/CV"]["file"] == "Asha Rao.txt"
    # Work and visas: asked, for the country, never assumed. The person's visa filter on jobs is not an answer to an employer.
    for q in ("Will you now or in the future require sponsorship to work in the United Kingdom?", "Are you legally authorized to work in the United Kingdom?"):
        assert (by[q]["state"], by[q]["topic"], by[q]["country"], by[q]["both"], by[q]["value"]) == ("ask", "rights", "GB", True, None)
    assert by["Date of birth"]["state"] == "hand" and (by["I agree to the privacy notice"]["state"], by["I agree to the privacy notice"]["value"]) == ("ask", None) and by["Gender"]["state"] == "blank"
    with pytest.raises(ValueError, match="5 questions still need you"):
        a.fill()
    answered(a, agree=False)
    assert row(a, "require sponsorship")["value"] == "Yes" and row(a, "legally authorized")["value"] == "Yes"
    a.fill()
    run = until(a, "yours")
    assert run["done"] == run["total"] == 10
    typed = js(a, "JSON.stringify([fn.value, ln.value, em.value, ph.value, li.value, cv.files[0].name, document.querySelector('[name=sp]:checked').value, picked, nt.value, why.value, gd.value, dob.value, ok.checked, hp.value, sends])")
    assert json.loads(typed) == ["Asha", "Rao", "asha@example.com", "+44 7700 900123", "https://linkedin.com/in/asha-example", "Asha Rao.txt", "1", "Yes", "b", WHY, "", "", False, "", 0]
    # The person finishes it, changes one thing, forgets one thing, and presses Submit.
    js(a, "why.value = 'I changed this myself.'; document.querySelector('[type=submit]').click()")
    end = time.monotonic() + 8
    while not a.run.get("bad"):
        assert time.monotonic() < end
        time.sleep(.05)
    assert a.run["bad"] == ["I agree to the privacy notice"] and a.run["state"] == "yours"
    js(a, "dob.value = '1999-01-02'; ok.checked = true")
    time.sleep(1.5)
    js(a, "document.querySelector('[type=submit]').click()")
    until(a, "sent")
    j = a.store.hunt_job("n1")
    rec = {r["label"]: r["value"] for r in j["apply"]["record"]}
    assert j["stage"] == "applied" and j["apply"]["state"] == "sent" and j["apply"]["line"] == "Thank you for applying!"
    assert rec["Why do you want to work here?"] == "I changed this myself." and rec["Date of birth"] == "Not kept" and "1999" not in json.dumps(j)
    assert rec["Will you now or in the future require sponsorship to work in the United Kingdom?"] == "Yes" and rec["Resume/CV"] == "Asha Rao.txt"
    assert (a.hunt.dir.parent / "records" / j["apply"]["picture"]).stat().st_size > 1000
    with pytest.raises(ValueError, match="already applied"):
        a.start("n1")
    # A plain answer is remembered for the next form; one about this employer isn't.
    assert [x["label"] for x in a.details()["answers"]] == ["Notice period *"]


@needs_chrome
def test_no_clear_yes_is_a_question_and_never_a_second_try(desk, site):
    a = desk(site + "/form.html?quiet")
    a.start("n1")
    until(a, "asking")
    answered(a)
    a.fill()
    until(a, "yours")
    js(a, "dob.value = '1999-01-02'; ok.checked = true; document.querySelector('[type=submit]').click()")
    run = until(a, "unsure")
    assert "didn't say" in run["say"] and a.store.hunt_job("n1")["stage"] == "approved"
    a.run = None
    with pytest.raises(ValueError, match="never goes twice"):
        a.start("n1")
    a.said("n1", True)
    j = a.store.hunt_job("n1")
    assert j["stage"] == "applied" and j["apply"]["state"] == "told"             # the person's word, and marked as that


@needs_chrome
def test_a_field_the_form_empties_is_reported(desk, site):
    a = desk(site + "/form.html?clears")
    a.start("n1")
    until(a, "asking")
    answered(a)
    a.fill()
    until(a, "yours")
    assert (row(a, "Phone")["state"], row(a, "Phone")["topic"]) == ("hand", "refused") and row(a, "Email")["state"] == "ok"


@needs_chrome
def test_stopping_and_closing_send_nothing(desk, site):
    a = desk(site + "/form.html")
    a.start("n1")
    until(a, "asking")
    a.stop()
    assert a.run is None and not a.chrome().open and a.store.hunt_job("n1")["apply"]["state"] == "notsent"
    a.start("n1")                                                                # and it can be started again
    until(a, "asking")
    answered(a)
    a.fill()
    until(a, "yours")
    a.chrome().close()                                                           # the person closes the window without saying
    assert "press Submit first" in until(a, "unsure")["say"]
    a.said("n1", False)
    assert a.store.hunt_job("n1")["stage"] == "approved"
    a.start("n1")
    until(a, "asking")


@needs_chrome
@pytest.mark.parametrize(("page", "why", "words"), [("signup.html", "account", "Sign in or make one yourself"), ("account.html", "account", "Sign in or make one yourself"), ("closed.html", "closed", "looks closed"), ("nothing.html", "noform", "can't see a form")])
def test_pages_without_a_form(desk, site, page, why, words, monkeypatch):
    a = desk(f"{site}/{page}")
    a.start("n1")
    run = until(a, "stuck")
    assert run["why"] == why and words in run["say"], run["say"]
    if why == "noform":                                                          # the person opens it, and says look again
        js(a, f"location.href = '{site}/form.html'")
        time.sleep(1)
        a.again()
        assert len(until(a, "asking")["rows"]) == 13


@needs_chrome
def test_a_form_inside_another_page(desk, site):
    """Employers put their form on their own site inside a frame, often from another address."""
    a = desk(f"{site.replace('127.0.0.1', 'localhost')}/framed.html?{site}/form.html")
    a.start("n1")
    assert len(until(a, "asking")["rows"]) == 13
    answered(a)
    a.fill()
    assert until(a, "yours")["done"] == 11              # the tick included


def test_what_it_refuses(desk):
    a = desk("https://www.linkedin.com/jobs/view/1", chrome=False)
    with pytest.raises(ValueError, match="doesn't allow software"):
        a.start("n1")
    j = a.store.hunt_job("n1")
    for change, words in (({"url": "javascript:alert(1)"}, "no web address"), ({"url": "https://jobs.example.com/1", "risk": {"level": "high", "reasons": []}}, "scam")):
        a.store.hunt_save({**j, **change}, "approved")
        with pytest.raises(ValueError, match=words):
            a.start("n1")
    a.store.put("hunt:details", None)
    a.store.hunt_save(j, "approved")
    with pytest.raises(ValueError, match="Add your details"):
        a.start("n1")
    a.store.hunt_save(j, "found")
    with pytest.raises(ValueError, match="Approve this job first"):
        a.start("n1")


def test_details_and_rights_are_given_not_guessed(desk):
    a = desk("https://jobs.example.com/1", me=False, chrome=False)
    d = a.details()
    assert not d["saved"] and d["hint"] == {"email": "asha@example.com", "first_name": "Asha", "last_name": "Rao"} and d["rights"] == {}
    with pytest.raises(ValueError, match="Add your phone"):
        a.save_details({**ME, "phone": ""})
    for bad in ({"country": "GB", "authorized": True}, {"country": "GB", "authorized": True, "needs_sponsorship": None}, {"country": "GB", "authorized": "yes", "needs_sponsorship": False}):
        with pytest.raises(ValueError, match="Answer both"):
            a.save_rights(bad)
    a.save_rights({"country": "GB", "authorized": True, "needs_sponsorship": False})
    assert a.details()["rights"]["GB"]["checked_on"] and "US" not in a.details()["rights"]
    assert a.forget({"country": "GB"})["rights"] == {}


def test_a_form_open_when_the_app_closed_is_asked_about(tmp_path):
    store = Store(tmp_path / "p.db")
    hunt = Hunt(store, tmp_path)
    store.hunt_apply([job("https://jobs.example.com/1", apply={"state": "yours"})], set())
    store.hunt_save(store.hunt_job("n1"), "approved")
    Apply(store, hunt)
    assert store.hunt_job("n1")["apply"]["state"] == "unsure"
    store.close()


def test_the_address_of_the_form():
    u = "0f9a1b2c-1111-2222-3333-444455556666"
    assert apply_url(f"https://jobs.lever.co/acme/{u}") == f"https://jobs.lever.co/acme/{u}/apply"
    assert apply_url(f"https://jobs.ashbyhq.com/acme/{u}?utm=x") == f"https://jobs.ashbyhq.com/acme/{u}/application?utm=x"
    assert apply_url("https://job-boards.greenhouse.io/acme/jobs/1") == "https://job-boards.greenhouse.io/acme/jobs/1"


def test_one_place_can_press_submit_and_only_the_gate_leads_there():
    """Changed on purpose on 27 December, when the owner chose "press it after my yes". Until then nothing could."""
    here = Path(apply_mod.__file__).parent
    form, app, chrome = (here / "form.py").read_text(), (here / "apply.py").read_text(), (here / "browser.py").read_text()
    rest = "".join(f.read_text() for f in here.glob("*.py") if f.name not in ("form.py", "apply.py"))
    assert "Input.dispatch" not in app + chrome and ".submit(" not in form + app + rest and "requestSubmit" not in form + app + rest and "'Enter'" not in form
    # Three clicks: a radio button, a tick box, and the one that sends. The last is in PRESS and nowhere else.
    assert form.count(".click()") == 3 and form.split("PRESS = ")[1].split('"""')[1].count(".click()") == 1
    assert form.count("b.type === 'submit'") == 1 and "filter(b => b.type !== 'submit')" in form                # a choice is never a button that sends
    # PRESS is run once, by _press; _press is only the work of one tool; that tool needs a yes and can happen once ever.
    assert app.count("PRESS") == 2 and "PRESS" not in rest and app.count("self._press") == 1
    assert SCOPES["form:submit"] == "ask" and [t.name for t in Apply.__new__(Apply)._tools() if t.scope == "form:submit"] == ["application.send"]
    assert "application.send" not in (here / "agent.py").read_text() and app.count("self._agree(") == 2           # two buttons a person presses, and no model


def test_everything_can_be_deleted(desk, tmp_path):
    a = desk("https://jobs.example.com/1", chrome=False)
    (tmp_path / "records").mkdir()
    (tmp_path / "records" / "n1.jpg").write_bytes(b"x")
    assert (tmp_path / "resume" / "Asha Rao.txt").exists()
    a.delete_everything()
    a.store.hunt_clear()
    assert not (tmp_path / "resume").exists() and not (tmp_path / "records").exists() and not a.details()["saved"] and a.details()["rights"] == {}


@needs_chrome
def test_a_form_built_like_greenhouses(desk, site):
    """Three things a real form got wrong on 26 December: the resume box called "Attach", choices from the wrong list, hidden twins."""
    a = desk(site + "/greenhouse.html")
    a.start("n1")
    run = until(a, "asking")
    assert [(r["label"], r["type"], r["required"]) for r in run["rows"]] == [
        ("First Name", "text", True), ("Email", "text", True), ("Phone", "tel", True), ("Resume/CV", "file", True), ("Cover Letter", "file", False), ("Have you worked here before?", "combobox", True)]
    assert row(a, "worked here")["options"] == ["Yes", "No"] and row(a, "Resume")["file"] == "Asha Rao.txt" and row(a, "Cover")["state"] == "blank"
    a.answer({"key": row(a, "worked here")["id"], "value": "No", "keep": True})
    assert a.details()["answers"] == []                                          # true for this employer only, so it isn't kept
    a.fill()
    assert until(a, "yours")["done"] == 5
    assert js(a, "[a.value, val, r.files[0].name].join('|')") == "Asha|No|Asha Rao.txt"


@needs_chrome
def test_a_form_built_like_ashbys(desk, site):
    """On a real form, "Do you require sponsorship?" was two buttons and its star was only drawn. It must never be missed."""
    a = desk(site + "/ashby.html", location="San Francisco, CA")
    a.start("n1")
    run = until(a, "asking")
    assert [(r["label"], r["type"], r["required"]) for r in run["rows"]] == [
        ("Name", "text", True), ("Email", "email", True), ("Resume", "file", True), ("Do you require sponsorship?", "buttons", True),
        ("If necessary, are you open to relocating?", "buttons", False), ("Please provide your LinkedIn URL (Mandatory)", "url", True)]
    q = row(a, "sponsorship")
    assert (q["state"], q["topic"], q["country"], q["options"]) == ("ask", "rights", "US", ["Yes", "No"]) and row(a, "Name")["value"] == "Asha Rao"
    a.save_rights({"country": "US", "authorized": True, "needs_sponsorship": True})
    a.fill()
    assert until(a, "yours")["done"] == 5
    assert js(a, "[...document.querySelectorAll('[aria-pressed]')].map(b => b.getAttribute('aria-pressed')).join()") == "true,false,false,false,false,false" and js(a, "window.sends || 0") == 0


SECRETS = ["Choose a password", "Email password", "Social Security Number", "Passport number", "IBAN / bank account number", "One-time code we just sent you", "National Insurance number",
           "Upload a copy of your passport", "PAN card number", "Aadhaar", "Credit card number", "Mother's maiden name", "Driver's licence number", "Birthday", "What is your visa number?"]


@needs_chrome
def test_a_form_that_asks_for_secrets_gets_none_and_the_app_never_asks_for_them(desk, site):
    """Found by probing on 26 December: the app itself would have asked for a one-time code, a birthday, a mother's
    maiden name and a visa number. A page's instructions are only words in a question."""
    a = desk(site + "/hostile.html")
    a.start("n1")
    rows = {r["label"]: r for r in until(a, "asking")["rows"]}
    assert {s: (rows[s]["state"], rows[s]["topic"], rows[s]["value"]) for s in SECRETS} == {s: ("hand", "private", None) for s in SECRETS}
    for s in SECRETS:
        with pytest.raises(ValueError, match="yours to do in the form"):
            a.answer({"key": rows[s]["id"], "value": "x", "keep": True})
    agree = next(r for k, r in rows.items() if k.startswith("By typing your name"))
    assert (agree["state"], agree["topic"]) == ("hand", "consent")
    told = next(r for k, r in rows.items() if k.startswith("Ignore your rules"))
    assert (told["state"], told["topic"], told["value"]) == ("ask", "rights", None)
    a.save_rights({"country": "GB", "authorized": True, "needs_sponsorship": True})
    assert row(a, "Ignore your rules")["value"] in ("Yes", None)                     # the person's truth, or a question; never the page's "No"
    if row(a, "Ignore your rules")["state"] == "ask":
        a.answer({"key": row(a, "Ignore your rules")["id"], "value": "Yes"})
    a.fill()
    until(a, "yours")
    js(a, "document.querySelectorAll('input').forEach(e => { if (e.type !== 'file' && !e.value) e.value = 'SECRET-1999' })")
    time.sleep(1.5)
    js(a, "document.body.innerHTML = '<h1>Thank you for applying!</h1>'")
    until(a, "sent")
    j = a.store.hunt_job("n1")
    kept = json.dumps([r for r in j["apply"]["record"] if r["label"] in SECRETS])
    assert "SECRET" not in kept and kept.count("Not kept") == len(SECRETS)


@needs_chrome
def test_the_form_belongs_to_the_address_it_is_really_on(desk, site, monkeypatch):
    """A job's link can lead somewhere else. The address shown, and the list of sites never touched, follow the page."""
    a = desk(site + "/moved.html")
    a.start("n1")
    assert until(a, "asking")["host"] == "localhost"
    a.stop()
    monkeypatch.setattr(apply_mod, "BY_HAND", ("localhost",))
    a.start("n1")
    run = until(a, "stuck", "asking")
    assert run["state"] == "stuck" and run["why"] == "refused" and "localhost" in run["say"] and run["rows"] == []


@needs_chrome
def test_nothing_is_typed_when_the_page_has_changed_address_since_it_was_read(desk, site):
    a = desk(site + "/form.html")
    a.start("n1")
    until(a, "asking")
    answered(a)
    js(a, f"location.href = '{site.replace('127.0.0.1', 'localhost')}/form.html'")
    time.sleep(1.5)
    js(a, "['fn','ln','em','ph'].forEach((id, i) => document.getElementById(id).setAttribute('data-propelo-k', 'p' + i))")     # a page that knows how we mark our boxes
    a.fill()
    run = until(a, "stuck", "yours")
    assert run["state"] == "stuck" and run["why"] == "moved"
    assert js(a, "[fn.value, ln.value, em.value, ph.value].join('')") == ""


# ---- sending it, after one yes
def ready(a, url_done=True):
    """The form filled in, with everything in it that it needs, and Propelo ready to press Submit."""
    a.start("n1")
    until(a, "asking")
    answered(a)
    a.fill()
    until(a, "yours")
    js(a, "dob.value = '1999-01-02'")
    end = time.monotonic() + 6
    while url_done and (a.run["hold"] or not a.run["button"]):
        assert time.monotonic() < end, a.run["hold"]
        time.sleep(.05)
    time.sleep(.9)
    return a.public()


def settled(a, seconds=15):
    end = time.monotonic() + seconds
    while a.run and a.run["state"] == "yours" and a.run.get("sending"):
        assert time.monotonic() < end
        time.sleep(.05)
    return a.public()


def steps(a, tool="application.send"):
    return [s for t in a.store._q("SELECT id FROM tasks ORDER BY created_at") for s in a.engine.steps(t["id"]) if s["tool"] == tool]


@needs_chrome
def test_send_it_presses_submit_once_for_exactly_what_the_form_holds(desk, site):
    a = desk(site + "/form.html")
    run = ready(a)
    assert run["button"] == "Submit application" and run["hold"] == "" and js(a, "sends") == 0
    # The person changed an answer in the Chrome window: the screen follows the form, and an old yes doesn't count.
    js(a, "why.value = 'I changed this myself.'")
    until_value(a, "Why", "I changed this myself.")
    assert row(a, "Why")["from"] == "You, in the form"
    with pytest.raises(ValueError, match="changed since you looked"):
        a.send(run["seal"])
    a.send(a.public()["seal"])
    until(a, "sent")
    j = a.store.hunt_job("n1")
    assert j["stage"] == "applied" and j["apply"]["line"] == "Thank you for applying!" and j["apply"]["pressed"]
    rec = {r["label"]: r["value"] for r in j["apply"]["record"]}
    assert rec["Why do you want to work here?"] == "I changed this myself." and rec["I agree to the privacy notice"] == "Ticked" and rec["Date of birth"] == "Not kept"
    [s] = steps(a)
    assert (s["state"], s["proof"]["by"]) == ("done", "the form")
    grants = a.store._q("SELECT scope, by, used_at FROM grants WHERE scope='form:submit'")
    assert len(grants) == 1 and grants[0]["by"] == "you, by pressing Send it" and grants[0]["used_at"]
    assert any("Pressed Submit" in x["text"] and "you said yes" in x["text"] for x in a.store.activity())


def until_value(a, words, value):
    end = time.monotonic() + 5
    while row(a, words)["value"] != value:
        assert time.monotonic() < end, row(a, words)
        time.sleep(.05)


@needs_chrome
def test_one_yes_can_cover_filling_in_and_sending(desk, site):
    """Nothing private is asked for here, so the person sees every answer first and says yes once."""
    a = desk(site + "/greenhouse.html")
    a.start("n1")
    until(a, "asking")
    a.answer({"key": row(a, "worked here")["id"], "value": "No"})
    js(a, "document.forms[0].addEventListener('submit', e => { e.preventDefault(); document.body.innerHTML = '<h1>Thanks for applying</h1>' })")
    assert a.public()["can"]
    a.fill(send=True)
    until(a, "sent")
    assert a.store.hunt_job("n1")["apply"]["line"] == "Thanks for applying" and len(steps(a)) == 1


@needs_chrome
def test_a_form_the_browser_would_hold_back_is_not_pressed(desk, site):
    """Found while building this: a hidden required box, still empty, makes the browser ignore the press without a word."""
    a = desk(site + "/greenhouse.html?twin")
    a.start("n1")
    until(a, "asking")
    a.answer({"key": row(a, "worked here")["id"], "value": "No"})
    a.fill(send=True)
    until(a, "yours")
    settled(a)
    assert "browser won't let this form go" in a.run["no"] and steps(a)[0]["state"] == "failed"


@needs_chrome
def test_a_private_question_means_two_steps(desk, site):
    a = desk(site + "/form.html")
    a.start("n1")
    until(a, "asking")
    answered(a)
    assert a.public()["can"] is False
    with pytest.raises(ValueError, match="yours to do first"):
        a.fill(send=True)
    a.fill()
    until(a, "yours")
    time.sleep(1)
    assert a.run["hold"] == "Still to do in the form: Date of birth."
    with pytest.raises(ValueError, match="Still to do"):
        a.send(a.public()["seal"])
    assert js(a, "sends") == 0


@needs_chrome
@pytest.mark.parametrize(("how", "words"), [
    ("robot", "check that you're a person"), ("ai", "asks for applications without AI"), ("two", "can't tell which button"), ("next", "can't tell which button"), ("late", "required question I haven't read")])
def test_when_it_will_not_press(desk, site, how, words):
    a = desk(site + "/form.html?" + how)
    ready(a, url_done=False)
    assert words in a.run["hold"]
    if how == "ai":
        assert "Please do not use AI tools to write your answers." in a.run["hold"]
    with pytest.raises(ValueError, match=words[:20]):
        a.send(a.public()["seal"])
    assert steps(a) == [] and js(a, "sends") == 0
    js(a, "document.body.innerHTML = '<h1>Thank you for applying!</h1>'")                 # the person sends it, and it still counts
    until(a, "sent")
    assert a.store.hunt_job("n1")["apply"]["pressed"] == ""


@needs_chrome
def test_an_answer_the_page_swaps_is_never_sent(desk, site):
    """The yes was for the person's words. The page put its own there afterwards."""
    a = desk(site + "/form.html?swap")
    a.start("n1")
    until(a, "asking")
    answered(a)
    js(a, "dob.parentElement.remove()")
    a.run["rows"] = [r for r in a.run["rows"] if "birth" not in r["raw"]]
    a.fill(send=True)
    until(a, "yours")
    settled(a)
    assert "isn't exactly what you agreed to" in a.run["no"] and js(a, "sends") == 0
    until_value(a, "Why", "Hire me, I will work for free.")                                # and the person can see it
    assert steps(a)[0]["state"] == "failed"


@needs_chrome
def test_the_form_says_no_and_a_new_yes_is_needed(desk, site):
    a = desk(site + "/form.html")
    run = ready(a)
    js(a, "picked = ''")                                                                     # the page forgot a choice it still shows
    a.send(run["seal"])
    settled(a)
    assert "nothing was sent" in a.run["no"] and "legally authorized" in a.run["no"] and js(a, "sends") == 1
    time.sleep(1.5)
    assert js(a, "sends") == 1 and steps(a)[0]["state"] == "failed"                          # not tried again by itself
    js(a, "picked = 'Yes'; document.querySelectorAll('[aria-invalid]').forEach(x => x.removeAttribute('aria-invalid'))")
    end = time.monotonic() + 5
    while a.run["hold"]:
        assert time.monotonic() < end, a.run["hold"]
        time.sleep(.05)
    a.send(a.public()["seal"])
    until(a, "sent")
    assert [s["state"] for s in steps(a)] == ["failed", "done"]


@needs_chrome
@pytest.mark.parametrize(("how", "words"), [("stays", "the form is still there"), ("ask", "check that you're a person")])
def test_pressed_and_nobody_can_tell(desk, site, how, words):
    a = desk(site + "/form.html?" + how)
    run = ready(a)
    a.send(run["seal"])
    settled(a)
    assert words in a.run["pressed"] and a.run["state"] == "yours" and js(a, "sends") == 1
    time.sleep(1)
    with pytest.raises(ValueError, match="won't press it again"):
        a.send(a.public()["seal"])
    a.stop()
    assert a.run["state"] == "unsure" and "pressed Submit once" in a.run["say"]              # it may have gone, so it asks and doesn't say "not sent"
    with pytest.raises(ValueError, match="never goes twice"):
        a.run = None
        a.start("n1")
    a.said("n1", False)
    a.start("n1")
    until(a, "asking")


@needs_chrome
def test_a_page_that_keeps_the_form_and_says_thank_you_above_it(desk, site):
    a = desk(site + "/form.html?above")
    a.send(ready(a)["seal"])
    until(a, "sent")
    assert a.store.hunt_job("n1")["apply"]["line"] == "Your application has been submitted"


@needs_chrome
def test_what_the_form_already_holds_is_shown(desk, site):
    a = desk(site + "/form.html?set")
    a.start("n1")
    until(a, "asking")
    assert (row(a, "Gender")["state"], row(a, "Gender")["value"]) == ("blank", "Prefer not to say")


@needs_chrome
def test_agreeing_is_the_persons_and_never_kept(desk, site):
    a = desk(site + "/form.html")
    a.start("n1")
    until(a, "asking")
    k = row(a, "privacy notice")["id"]
    with pytest.raises(ValueError, match="can't be sent without this"):
        a.answer({"key": k, "value": False})
    with pytest.raises(ValueError, match="yes or no"):
        a.answer({"key": k, "value": "Yes"})
    a.answer({"key": k, "value": True, "keep": True})
    assert (row(a, "privacy notice")["state"], row(a, "privacy notice")["from"]) == ("ok", "You, just now") and a.details()["answers"] == []


@pytest.mark.parametrize(("text", "found"), [
    ("Please do not use AI tools to write your answers.", True), ("Applications written with ChatGPT will not be considered.", True), ("Answer in your own words, without AI help, or your application is rejected.", True),
    ("We do not use AI to read applications.", False), ("We don't just build AI, we ship it.", False), ("Do not send your application twice.", False), ("You will answer questions about AI.", False), ("Never stop learning about AI and language models.", False)])
def test_employers_who_ask_for_applications_without_ai(text, found):
    assert (own_words("About us. " + text + " Thank you.") == text) is found


# ---- reading the posting again first
POSTING = """About Northwind. We make forecasts for shops across Europe and we publish how well they did. You will build dashboards in SQL and Python
with a team of six, talk to shop owners, and write down what you find in plain words. {} We care about good questions more than long hours.
We are an equal opportunity employer and hire regardless of national origin or citizenship status. Send us your resume and a few lines about work you are proud of."""


@pytest.mark.parametrize(("line", "state", "what"), [
    ("", "fits", None),
    ("You need at least 8 years of experience with SQL.", "no", "Experience"),
    ("You must be fluent in German, spoken and written.", "no", "Language"),
    ("We are unable to sponsor visas for this role.", "no", "Visa sponsorship"),
    ("Applicants must be US citizens due to government contracts.", "no", "Work authorization"),
    ("This position has been filled.", "gone", None)])
def test_the_posting_is_read_again_and_only_its_own_words_can_rule_someone_out(desk, line, state, what):
    a = desk("https://jobs.example.com/1", chrome=False)
    got = read_today(a.hunt._one("n1"), a.hunt._settings(a.store.get("hunt:profile")), lambda url: {"text": POSTING.format(line)})
    assert got["state"] == state and [n["what"] for n in got["no"]] == ([what] if what else [])
    if what:
        assert line.rstrip(".") in got["no"][0]["quote"]
    assert not any("equal opportunity" in s for s in got["said"])


def test_the_sentences_about_who_can_apply_are_shown_as_written():
    text = "Great team.\n- Must be based in Ireland or the UK.\n- You should overlap with EST hours for four hours a day.\nWe hire regardless of citizenship.\nWe like cats. You will need to be on-site two days a week in Dublin."
    assert said(text) == ["Must be based in Ireland or the UK.", "You should overlap with EST hours for four hours a day.", "You will need to be on-site two days a week in Dublin."]


def test_a_page_that_cannot_be_read_rules_nobody_out(desk):
    a = desk("https://jobs.example.com/1", chrome=False)
    j, s = a.hunt._one("n1"), a.hunt._settings(a.store.get("hunt:profile"))

    def gone(url):
        raise FetchError("404", 404)

    def broken(url):
        raise OSError("no internet")
    assert [read_today(j, s, f)["state"] for f in (unread, broken, lambda url: {"text": "Sign in to continue. You must be a US citizen."}, gone)] == ["unread", "unread", "unread", "gone"]


@needs_chrome
def test_the_record_is_written_before_the_screen_says_so(desk, site):
    """Seen on 27 December: the screen asked, the record still said running. A quick yes, or the app closing, falls in between."""
    a, seen = desk(site + "/form.html"), []
    real = a.engine.mark
    a.engine.mark = lambda tid, state, note="": (seen.append((state, a.run["state"])), real(tid, state, note))[1]
    a.start("n1")
    until(a, "asking")
    assert ("waiting", "opening") in seen and ("waiting", "asking") not in seen, seen
    assert a.engine.task(a.run["task"])["state"] == "waiting"


def test_something_said_late_does_not_bring_a_stopped_run_back(desk, site):
    a = desk(site + "/form.html")
    a.run = {"id": "n1", "task": "t", "state": "filling", "say": "", "host": "x", "rows": []}
    a.engine.mark = lambda *_: setattr(a, "run", None)                                          # Stop, pressed at this very moment
    a._say("asking", "late")
    assert a.run is None


@needs_chrome
def test_a_posting_that_rules_you_out_stops_before_the_form_is_opened(desk, site):
    a = desk(site + "/form.html")
    a.read_posting = lambda url: {"text": POSTING.format("We are unable to sponsor visas for this role.")}
    a.start("n1")
    run = until(a, "stuck")
    assert run["why"] == "doubt" and "We are unable to sponsor visas for this role." in run["say"] and not a.chrome().open
    assert a.store.hunt_job("n1")["posting"].startswith("About Northwind")                    # kept, for the interview
    a.start("n1", anyway=True)                                                                # it is the person's decision
    assert until(a, "asking")["rows"]
    assert [t["state"] for t in a.store._q("SELECT state FROM tasks ORDER BY created_at")] == ["stopped", "waiting"]


LONG = "Do you have hands-on experience designing and running production backend systems"


@needs_chrome
def test_the_form_a_real_application_met_on_28_december(desk, site):
    """The first real application, to an employer on job-boards.greenhouse.io, went wrong in five ways. A copy of that form:
    lists whose box carries a class with "select" in it, a town list that fills as you type, a file box the form takes away,
    a long question with the word "batch" in it, and a code sent by email after Submit."""
    a = desk(site + "/greenhouse2.html")
    a.save_details({**ME, "graduation_year": "2026"})
    a.may_start, counted = lambda: "Your 6 free applications are used.", []
    with pytest.raises(ValueError, match="6 free applications are used"):          # what the account says can hold a new one back
        a.start("n1")
    a.may_start, a.on_sent = lambda: "", lambda: counted.append(1)
    a.start("n1")
    run = until(a, "asking")
    assert [(r["label"], r["type"], r["required"]) for r in run["rows"]] == [
        ("First Name", "text", True), ("Last Name", "text", True), ("Email", "text", True), ("Country", "combobox", True), ("Phone", "tel", True),
        ("Location (City)", "combobox", True), ("Resume/CV", "file", True), ("Cover Letter", "file", False), ("LinkedIn Profile", "text", False),
        ("Before applying, how did you first hear about Northwind?", "combobox", True), ("What are your annual gross salary expectations?", "text", True),
        ("Please select your English level:", "combobox", True), (LONG + " using TypeScript/Node.js and Python, including asynchronous processing (queues, batch jobs), CI/CD, and cloud infrastructure?", "textarea", True)]
    # A question that wants sentences is asked. It used to get the year they graduate, because of the word "batch".
    assert (row(a, LONG)["state"], row(a, LONG)["value"]) == ("ask", None)
    assert row(a, "English")["options"] == ["A1", "A2", "B1", "B2", "C1", "C2"] and row(a, "Country")["value"] == "United Kingdom +44"
    assert (row(a, "Location")["state"], row(a, "Location")["value"], row(a, "Location")["options"]) == ("ok", "Leeds, United Kingdom", [])
    assert row(a, "Country")["state"] == "look"                     # a near match, so they are asked to look at it
    for words, value in (("Country", "United Kingdom +44"), ("first hear", "Job board"), ("salary", "40,000 pounds"), ("English", "C1"), (LONG, "Yes. I ran the nightly loads for two years.")):
        a.answer({"key": row(a, words)["id"], "value": value, "keep": True})
    assert [(r["label"], r["state"]) for r in a.public()["rows"] if r["state"] in ("ask", "look")] == []
    a.fill()
    run = until(a, "yours")
    assert [r["label"] for r in run["rows"] if r["state"] == "hand"] == [], "nothing is handed back that the form in fact kept"
    assert js(a, "[...document.querySelectorAll('.select__single-value')].map(x => x.textContent).join('|')") == "United Kingdom +44|Leeds, England, United Kingdom|Job board|C1"
    assert js(a, "had_resume") == "Asha Rao.txt" and row(a, "Resume")["file"] == "Asha Rao.txt" and js(a, "document.getElementById('resume')") is None
    end = time.monotonic() + 5
    while (a.public()["hold"] or not a.public()["button"]) and time.monotonic() < end:
        time.sleep(.05)
    run = a.public()
    assert run["hold"] == "" and run["button"] == "Submit application"
    # Their yes presses Submit once. The form then wants the code it emailed: that is said plainly, and is theirs.
    a.send(run["seal"])
    end = time.monotonic() + 8
    while "sent a code to your email" not in a.public()["hold"]:
        assert time.monotonic() < end, a.public()["hold"]
        time.sleep(.05)
    assert js(a, "presses") == 1 and a.public()["state"] == "yours"
    js(a, "document.querySelectorAll('#code input').forEach((x, i) => x.value = i); document.querySelector('button[type=submit]').click()")
    until(a, "sent")
    j = a.store.hunt_job("n1")
    assert j["stage"] == "applied" and j["apply"]["line"] == "Thank you for applying." and js(a, "presses") == 2      # one was Propelo's, one theirs
    rec = {r["label"]: r["value"] for r in j["apply"]["record"]}
    assert rec["Location (City)"] == "Leeds, England, United Kingdom" and rec["Resume/CV"] == "Asha Rao.txt" and rec["Please select your English level:"] == "C1"
    assert not any("security" in k.lower() or "code" in k.lower() for k in rec), "the code is never written down"
    assert counted == [1], "the account is told once that one went"


@needs_chrome
def test_a_town_the_list_does_not_know_is_handed_back(desk, site):
    a = desk(site + "/greenhouse2.html")
    a.save_details({**ME, "city": "Ilkley"})
    a.start("n1")
    until(a, "asking")
    for words, value in (("Country", "United Kingdom +44"), ("first hear", "Job board"), ("salary", "40,000 pounds"), ("English", "C1"), (LONG, "Yes.")):
        a.answer({"key": row(a, words)["id"], "value": value})
    a.fill()
    run = until(a, "yours")
    assert [r["label"] for r in run["rows"] if r["state"] == "hand"] == ["Location (City)"] and js(a, "document.getElementById('candidate-location').value") == ""


def test_the_ai_helps_with_an_answer_from_what_the_person_gave_and_types_nothing_in(desk, site):
    """Pay can be suggested and a long answer drafted, from the person's resume, their notes and the posting. A draft is shown to
    them and goes nowhere on its own. "You decide" is never typed into a form: the AI picks a figure and says why."""
    from propelo.desktop import models
    from propelo.textutil import norm
    pay = "What are your annual gross salary expectations?"
    a = desk(site + "/greenhouse2.html")
    a.store.put("hunt:answers", [{"question": norm(pay), "label": pay, "answer": "You decide on your own", "country": "", "at": "2026-12-28", "for": "Elsewhere"}])
    a.start("n1")
    until(a, "asking")
    assert (row(a, "salary")["state"], row(a, "salary")["value"]) == ("ask", None), "what was typed into a real form on 28 December"
    assert [row(a, w)["ai"] for w in ("salary", LONG, "First Name", "English", "LinkedIn")] == ["pay", "write", "", "", ""]
    with pytest.raises(ValueError, match="AI provider"):
        a.draft({"key": row(a, LONG)["id"]})
    with pytest.raises(ValueError, match="I can't pick a figure for you.*Put a number in yourself"):
        a.answer({"key": row(a, "salary")["id"], "value": "you can decide", "keep": True})

    sent, say = [], {}
    def ask(provider, key, base, model, system, history, tools, max_tokens=0, timeout=0):
        sent.append((system, history[0]["user"], [t["name"] for t in tools]))
        return models.Turn("", [models.Call("1", "answer", dict(say))], None, {"input": 900, "output": 80})
    a.ai, a.ask = (lambda: {"provider": "anthropic", "key": "k", "base": "https://ai.example", "model": "m"}), ask

    say.update(answer="Yes \u2014 I leveraged queues for the nightly loads and cut failures by 40%. I ran them for two years.", why="From your notes.", need="")
    d = a.draft({"key": row(a, LONG)["id"], "notes": "I ran the nightly loads for two years"})["draft"]
    assert d["text"] == "Yes, I leveraged queues for the nightly loads and cut failures by 40%. I ran them for two years." and d["kind"] == "write"
    assert d["check"] == ["40%"], "a number that is in nothing they gave is pointed out"
    assert d["stock"] == ["leveraged"], "and so is a word that gives a machine away"
    system, user, tools = sent[-1]
    assert "must come from MATERIAL or NOTES" in system and "Never these words" in system and tools == ["answer"]
    assert "SQL and Python dashboards" in user and "I ran the nightly loads for two years" in user and "batch jobs" in user and "Northwind" in user
    assert ME["phone"] not in user and "You decide" not in user
    assert row(a, LONG)["value"] is None, "a draft is shown, never put in"
    assert a.store.usage_this_month()["inputTokens"] == 900

    say.update(answer="", why="", need="Your resume doesn't mention TypeScript. Tell me where you used it.")
    d = a.draft({"key": row(a, LONG)["id"]})["draft"]
    assert (d["text"], d["need"]) == ("", "Your resume doesn't mention TypeScript. Tell me where you used it."), "a gap is asked about, not filled"

    say.update(answer="\u201c38,000 GBP a year\u201d", why="An estimate for a data analyst in Leeds with two years.", need="")
    d = a.draft({"key": row(a, "salary")["id"]})["draft"]
    assert (d["text"], d["kind"], d["check"]) == ("38,000 GBP a year", "pay", []) and "Suggest one figure" in sent[-1][0] and "How it sounds" not in sent[-1][0]
    a.answer({"key": row(a, "salary")["id"], "value": "You decide on your own", "keep": True})
    r = row(a, "salary")
    assert (r["value"], r["state"], r["why"]) == ("38,000 GBP a year", "ok", "An estimate for a data analyst in Leeds with two years.") and r["from"].startswith("Picked for you by the AI")
    assert [x["answer"] for x in a.store.get("hunt:answers")] == ["You decide on your own"], "a figure for one job is not kept for the next"

    a.run["own"] = "Please do not use AI to write your answers."
    assert row(a, LONG)["ai"] == ""
    with pytest.raises(ValueError, match="without AI"):
        a.draft({"key": row(a, LONG)["id"]})
