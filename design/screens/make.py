"""Takes the pictures of the app that the website and the README show: real screens, with made-up people and employers.

Run it after a change to the app's window:  PYTHONPATH=tests python -m pytest -q design/screens/make.py
Needs the [browser] extra, Pillow and the built window (npm ci, npm run build in desktop/ui). Look at every picture first.
"""

import io
import json
from pathlib import Path

import pytest
from PIL import Image
from test_desktop_agent_ui import model  # noqa: F401 - a fixture
from test_desktop_apply import CHROME, job, js, site, unread  # noqa: F401 - site is a fixture
from test_desktop_hunt import Feed, feed_server, role  # noqa: F401 - a fixture
from test_desktop_hunt_ui import nav, win  # noqa: F401 - win is a fixture
from test_desktop_talk_ui import SEND, card, leave, mode, notch, talk, until  # noqa: F401 - talk is a fixture

from propelo.desktop.browser import Chrome

OUT = Path(__file__).resolve().parents[2] / "website" / "assets" / "home"
LOOKS = [("", "light"), ("-dark", "dark")]
VIEW = {"viewport": {"width": 1100, "height": 720}, "device_scale_factor": 1.5, "reduced_motion": "reduce"}
ME = {"first_name": "Maya", "last_name": "Rao", "email": "maya@example.com", "phone": "+44 7700 900123", "city": "Leeds", "linkedin": "linkedin.com/in/maya-example"}
WHY = "Your forecasts decide how many beds a hospital opens. I want my dashboards to be used like that."
UK = lambda name: {"uk": True, "ukRegister": {"listed": True, "name": name}}  # noqa: E731
OFFER = "We can sponsor a Skilled Worker visa for this role."
ROWS = [
    role("1-fernhill", "Fernhill Analytics", "Data Analyst", "Leeds, United Kingdom", skills=["SQL", "Tableau", "Python"], posted=1, visa=UK("Fernhill Analytics Ltd"),
         summary=f"Fernhill helps hospitals plan their beds and staff with better forecasts. You will build dashboards in SQL and Tableau with a team of six. {OFFER}"),
    role("2-marlowe", "Marlowe Health", "Product Data Analyst", "London, United Kingdom", skills=["SQL", "Python", "Looker"], visa=UK("Marlowe Health Ltd"), summary="Work with the product team on how patients book and keep appointments."),
    role("3-tidewater", "Tidewater Energy", "Data Analyst, Grid Planning", "Bristol, United Kingdom", skills=["SQL", "Python"], visa=UK("Tidewater Energy plc"), summary="Forecast demand on the regional grid."),
    role("4-bramble", "Bramble Retail", "Marketing Data Analyst", "London, United Kingdom", skills=["SQL", "Tableau"], visa=UK("Bramble Retail Ltd"), summary="Measure what our campaigns bring in."),
    role("5-oakpath", "Oakpath", "Junior Data Analyst", "Edinburgh, United Kingdom", skills=["SQL", "Tableau"], visa=UK("Oakpath Ltd"), summary="Reports for schools and councils."),
    role("6-scam", "Quickcash", "Data Analyst", "London, United Kingdom", visa=UK("Quickcash"), summary="Pay a refundable registration fee of 50 pounds before your interview."),
]
FERN = {"company": "Fernhill Analytics", "location": "Leeds, United Kingdom", "source": "Greenhouse", "readOn": "2026-12-27T06:00:00Z", "skills": ["SQL", "Tableau", "Python"],
        "visa": {"status": "offers", "quote": OFFER, "ukRegister": {"listed": True, "name": "Fernhill Analytics Ltd"}}}
PROFILE = {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": True, "needsVisa": True}
RESUME = "Maya Rao\nmaya@example.com\nData analyst with two years in SQL, Tableau and Python. Built 14 dashboards used by three hospital teams every week."


def keep(page, name, clip=None):
    page.wait_for_timeout(700)
    im = Image.open(io.BytesIO(page.screenshot(clip=clip))).convert("RGB")
    im.save(OUT / f"{name}.webp", quality=88, method=6)
    print(name, im.size)


@pytest.mark.parametrize("end,look", LOOKS)
def test_jobs(win, monkeypatch, end, look):  # noqa: F811
    monkeypatch.setattr(Feed, "rows", ROWS)
    monkeypatch.setattr(Feed, "generated", "2026-12-27T15:26:00Z")
    import base64
    h = win.rt.hunt
    h.save_profile(PROFILE)
    h.save_resume("maya-rao-resume.txt", base64.b64encode(RESUME.encode()).decode())
    h.find()
    h.wait(20)
    first = {**h.store.hunt_job("1-fernhill"), "visa": FERN["visa"]}       # a real scan reads this from the posting
    h.store._q("UPDATE hunt_jobs SET doc=? WHERE id=?", (json.dumps(first), "1-fernhill"))
    page = win.start(color_scheme=look, **VIEW)
    nav(page, "Jobs")
    page.locator("main button", has_text="Fernhill").first.click()
    page.mouse.move(700, 5)
    keep(page, f"jobs{end}")


@pytest.mark.parametrize("end,look", LOOKS)
def test_applications(win, tmp_path, site, end, look):  # noqa: F811
    a, h = win.rt.apply, win.rt.hunt
    a._chrome, a.patience, a.read_posting = Chrome(tmp_path / "chrome", CHROME, ("--headless=new", "--no-sandbox", "--disable-background-networking")), 2, unread
    s = a.store
    s.put("hunt:profile", PROFILE)
    (tmp_path / "maya-rao-resume.txt").write_text(RESUME)
    s.hunt_apply([job(site + "/form.html", **FERN), job(site + "/form.html", "n2", company="Marlowe Health", title="Product Data Analyst"), job(site + "/x", "n3", company="Tidewater Energy", title="Data Analyst, Grid Planning")], set())
    for n in ("n1", "n2", "n3"):
        h.move(n, "approved")
    h.move("n3", "applied")
    a.save_details(ME)
    page = win.start(color_scheme=look, **VIEW)
    nav(page, "Applications")
    page.click("[data-job=n1]")
    page.wait_for_selector("text=Forms ask for your resume as a file")
    page.set_input_files("[data-slot=tray] input[type=file]", str(tmp_path / "maya-rao-resume.txt"))
    tray = page.locator("[data-slot=tray]")
    tray.locator("button:enabled", has_text="Start the application").click()
    page.wait_for_selector("text=May you work in the United Kingdom today?", timeout=30_000)
    tray.locator("button", has_text="Yes").click()
    tray.locator("text=Question 2 of 2").wait_for()
    tray.locator("button", has_text="Yes").click()
    tray.locator("button", has_text="Up to 30 days").click()
    tray.locator("textarea").wait_for()
    page.fill("[data-slot=tray] textarea", WHY)
    tray.locator("button[aria-label='Send this answer']").click()
    tray.locator("button", has_text="I agree, tick it").click()
    tray.locator("button", has_text="Fill in the form").click()
    page.wait_for_selector("text=It's filled in", timeout=30_000)
    js(a, "dob.value = '1999-01-02'; ok.checked = true; document.querySelectorAll('[aria-invalid]').forEach(x => x.removeAttribute('aria-invalid'))")
    tray.locator("button", has_text="Send it to Fernhill").wait_for()
    page.mouse.move(700, 5)
    keep(page, f"send{end}")
    tray.locator("button", has_text="Send it to Fernhill").click()
    page.wait_for_selector("text=Fernhill Analytics has your application.", timeout=15_000)
    page.mouse.move(700, 5)
    keep(page, f"sent{end}")
    a.close()


@pytest.mark.parametrize("end,look", LOOKS)
def test_ask(win, model, end, look):  # noqa: F811
    s = win.rt.store
    s.put("hunt:profile", PROFILE)
    s.hunt_apply([job("https://jobs.example.com/n1", **FERN), job("https://jobs.example.com/t1", "t1", company="Marlowe Health")], set())
    s.put("provider:ollama", {"baseUrl": model.at, "model": "Your AI model", "checkedAt": "2026-12-27"})
    page = win.start(color_scheme=look, **VIEW)
    nav(page, "Ask")
    page.wait_for_selector("text=Which of my jobs say they sponsor visas?")
    model.says[:] = [[("plan.make", {"steps": [{"tool": "jobs.look", "why": "Read what the posting says about visas"}, {"tool": "jobs.decide", "why": "Approve it, if you say yes"}]})],
                     [("jobs.look", {"job": "n1"})], [("jobs.decide", {"job": "n1", "to": "approved"})]]
    page.fill("textarea", "Does Fernhill sponsor visas? If so, approve that job")
    page.keyboard.press("Enter")
    page.wait_for_selector("text=Approve Data Analyst at Fernhill Analytics?")
    page.mouse.move(700, 5)
    keep(page, f"ask{end}")


def test_notch(talk, monkeypatch):  # noqa: F811
    page = notch(talk, None, device_scale_factor=3)
    page.wait_for_timeout(300)
    leave(page)
    card(talk, monkeypatch, {**SEND, "text": "Data Analyst at Fernhill Analytics"})
    page.wait_for_selector("text=Data Analyst at Fernhill Analytics")
    until(page, "document.querySelector('[data-notch]').dataset.notch === 'card'")
    page.wait_for_timeout(700)
    b = page.locator("[data-notch]").bounding_box()
    page.evaluate("document.body.style.background = 'transparent'; document.documentElement.style.background = 'transparent'")
    raw = page.screenshot(omit_background=True, clip={"x": b["x"], "y": b["y"], "width": b["width"], "height": b["height"]})
    Image.open(io.BytesIO(raw)).save(OUT / "notch.webp", quality=92, method=6)
