"""Browser tests against a local Greenhouse-style form. Skipped if Playwright/Chromium isn't installed."""

import json
import threading
import tomllib
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from propelo.apply import runner  # noqa: E402
from propelo.apply.answers import Context  # noqa: E402
from propelo.store import Store  # noqa: E402

ROOT = Path(__file__).parents[1]
FORM = (ROOT / "tests" / "fixtures" / "form.html").resolve().as_uri()
WHY = "Why do you want to work at Demo Co?"
CHECKED = [{"question": "Notice period *", "answer": "Up to 30 days", "checked_on": "2026-12-26"}]
PROFILE = tomllib.loads((ROOT / "config" / "profile.example.toml").read_text())
BRAIN = json.loads((ROOT / "brain" / "brain.example.json").read_text())
JOB = {"company": "Demo Co", "title": "Applied AI Engineer", "url": FORM, "location": "Bengaluru", "region": "south-india"}


def _browser_ok():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _browser_ok(), reason="Chromium for Playwright isn't installed")


@pytest.fixture
def site():
    """The form on a real address, because permission to submit is given to a site by name."""
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT / "tests" / "fixtures"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/form.html"
    srv.shutdown()


ALLOWED = {**PROFILE, "policy": {"auto_submit_sites": ["127.0.0.1"]}}


@pytest.fixture
def resume(tmp_path):
    f = tmp_path / "resume.pdf"
    f.write_bytes(b"%PDF-1.4\n% test resume\n")
    return f


def test_dry_run_escalates_essay(tmp_path, resume):
    ctx = Context(PROFILE, BRAIN, {"resume": str(resume)}, JOB)
    res = runner.run(FORM, ctx, submit=True, receipts_dir=tmp_path)
    labels = {f["label"] for f in res.fields}
    assert {"First Name *", "Email *", "Notice period *"} <= labels
    assert not res.submitted
    assert any("Why do you want to work at Demo Co?" in r for r in res.needs_you)
    assert (Path(res.receipt_dir) / "filled.png").exists()
    by_label = {r["label"]: r for r in res.resolutions}
    assert by_label["Notice period *"]["value"] == "Up to 30 days"
    assert by_label["Gender"]["value"] == "Decline to self-identify"
    assert by_label["Favourite programming meme"]["confidence"] == "skip"


def test_full_submit_then_idempotent(tmp_path, resume, site):
    store = Store(tmp_path / "t.db")
    pkg = {"resume": str(resume), "answers": {WHY: "Your eval tooling is the problem I've been solving in TicketRouter."}, "checked": CHECKED}
    ctx = Context(ALLOWED, BRAIN, pkg, JOB)
    res = runner.run(site, ctx, submit=True, store=store, job_id="demo-co-applied-ai", receipts_dir=tmp_path)
    assert res.submitted and res.confirmed and res.status == "applied", (res.needs_you, res.errors, res.blockers)
    again = runner.run(site, ctx, submit=True, store=store, job_id="demo-co-applied-ai", receipts_dir=tmp_path)
    assert not again.submitted and any("already submitted" in b for b in again.blockers)


def test_you_press_submit_unless_you_allowed_the_site(tmp_path, resume, site):
    pkg = {"resume": str(resume), "answers": {WHY: "x"}, "checked": CHECKED}
    res = runner.run(site, Context(PROFILE, BRAIN, pkg, JOB), submit=True, receipts_dir=tmp_path)
    assert not res.submitted and res.needs_you == ["The form is filled in. You press Submit."]
    assert "doesn't allow" in runner.may_submit("https://uk.linkedin.com/jobs/1", {"policy": {"auto_submit_sites": ["uk.linkedin.com", "linkedin.com"]}})
    assert runner.may_submit("https://notlinkedin.com/1", {"policy": {"auto_submit_sites": ["notlinkedin.com"]}}) == ""
    assert runner.may_submit("https://jobs.example.com.evil.net/1", {"policy": {"auto_submit_sites": ["jobs.example.com"]}})


def test_an_answer_we_worked_out_is_not_sent(tmp_path, resume, site):
    pkg = {"resume": str(resume), "answers": {WHY: "x"}}                  # the notice period was matched to a range, and nobody looked
    res = runner.run(site, Context(ALLOWED, BRAIN, pkg, JOB), submit=True, receipts_dir=tmp_path)
    assert not res.submitted and [n for n in res.needs_you if "Notice period" in n and "Check it" in n]


def test_a_missing_sponsorship_answer_stops_the_form(tmp_path, resume, site):
    """The blocker from the audit of 26 December, on a real form."""
    nobody = {k: v for k, v in ALLOWED.items() if k != "work_rights"}
    pkg = {"resume": str(resume), "answers": {WHY: "x"}, "checked": CHECKED}
    res = runner.run(site, Context(nobody, BRAIN, pkg, JOB), submit=True, receipts_dir=tmp_path)
    got = next(r for r in res.resolutions if "sponsorship" in r["label"])
    assert got["value"] is None and got["confidence"] == "escalate" and not res.submitted
    assert any("haven't checked your answers about work and visas for India" in n for n in res.needs_you)


def test_captcha_blocks(tmp_path, resume):
    html = (ROOT / "tests" / "fixtures" / "form.html").read_text().replace(
        '<button type="submit">', '<div class="g-recaptcha" style="width:300px;height:80px"></div><button type="submit">')
    page = tmp_path / "captcha.html"
    page.write_text(html)
    pkg = {"resume": str(resume), "answers": {WHY: "x"}}
    res = runner.run(page.as_uri(), Context(PROFILE, BRAIN, pkg, JOB), submit=True, receipts_dir=tmp_path)
    assert "captcha" in res.blockers and not res.submitted
