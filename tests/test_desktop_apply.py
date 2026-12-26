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
from propelo.desktop.apply import Apply, apply_url
from propelo.desktop.hunt import Hunt
from propelo.desktop.store import Store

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


def answered(a, needs=True):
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
    assert by["Date of birth"]["state"] == "hand" and by["I agree to the privacy notice"]["state"] == "hand" and by["Gender"]["state"] == "blank"
    with pytest.raises(ValueError, match="4 questions still need you"):
        a.fill()
    answered(a)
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
    assert run["why"] == why and words in run["say"]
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
    assert until(a, "yours")["done"] == 10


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


def test_nothing_in_the_app_can_press_submit():
    """The promise on the website. If a way to submit is ever added, this has to be changed on purpose."""
    here = Path(apply_mod.__file__).parent
    form, eng = (here / "form.py").read_text(), (here / "apply.py").read_text() + (here / "browser.py").read_text()
    assert "Input.dispatch" not in eng and ".submit(" not in form + eng and "requestSubmit" not in form + eng
    assert "'Enter'" not in form and form.count(".click()") == 1 and "if (!e.checked) e.click()" in form      # a radio button
    assert form.count("b.type === 'submit'") == 1 and "filter(b => b.type !== 'submit')" in form                # never a button that sends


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
