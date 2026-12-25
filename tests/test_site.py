"""The public job board build and the tags it shows."""

import gzip
import json
import re
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

from propelo import site, tags
from propelo.cli import main


def rec(i, title, company, posted_days=1, loc="remote-worldwide", text="We use Python and React. 0-1 years.", closed=""):
    posted = (datetime.now(timezone.utc) - timedelta(days=posted_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    facts = {"expMin": 0.0, "fresherOk": True, "loc": loc, "locQuote": "Remote", "salaryLow": 10.0, "salaryHigh": 14.0,
             "salaryQuote": "₹10-14 LPA", "closedQuote": closed}
    return {"id": f"job-{i}", "company": company, "title": title, "url": f"https://jobs.example.com/{i}", "source": "Greenhouse",
            "location": "Remote", "workMode": "remote", "postedAt": posted, "salary": "", "summary": text[:100], "via": "careers",
            "facts": facts, "tags": tags.tag(title, text, facts)}, {"id": f"job-{i}", "text": text}


def write_feed(d, n=250):
    d.mkdir(parents=True, exist_ok=True)
    rows = [rec(i, f"AI Engineer {i}", f"Co {i % 30}") for i in range(n)]
    rows.append(rec(n, "Old Role", "Co Old", posted_days=90))
    rows.append(rec(n + 1, "Closed Role", "Co Closed", closed="This position has been filled."))
    with gzip.open(d / "india.jsonl.gz", "wt") as f, gzip.open(d / "full.jsonl.gz", "wt") as g:
        for r, t in rows:
            f.write(json.dumps(r) + "\n")
            g.write(json.dumps(t) + "\n")
    (d / "summary.json").write_text(json.dumps({"generatedAt": "2026-10-12T10:00:00Z", "boards": 306, "companies": 1396, "remoteBoards": {"a": 1}}))


def test_site_build(tmp_path):
    write_feed(tmp_path / "feed")
    demo = tmp_path / "demo.html"
    demo.write_text("<html>demo</html>")
    meta = site.build(tmp_path / "feed", tmp_path / "site", demo=demo, base_url="https://example.github.io/propelo/", log=lambda *_: None)
    out = tmp_path / "site"
    assert meta["jobs"] == 250  # the 90-day-old and the closed listing are left out
    data = json.loads((out / "data" / "jobs.json").read_text())
    j = data["jobs"][0]
    assert {"id", "t", "c", "w", "lv", "sk", "u"} <= j.keys() and j["w"] == "ww" and j["lv"] == "Fresher" and "Python" in j["sk"]
    one = json.loads((out / "data" / "jobs" / f"{j['id']}.json").read_text())
    assert one["text"].startswith("We use Python") and one["facts"][0]["k"] == "Experience"
    p1 = json.loads((out / "api" / "jobs.json").read_text())
    assert p1["meta"]["total"] == 250 and p1["meta"]["last_page"] == 3 and len(p1["data"]) == 100
    assert p1["links"]["next"] == "https://example.github.io/propelo/api/jobs/page-2.json" and p1["links"]["prev"] is None
    assert p1["data"][0]["description"] and p1["data"][0]["url"].startswith("https://")
    assert len(json.loads((out / "api" / "jobs" / "page-3.json").read_text())["data"]) == 50
    rss = ET.fromstring((out / "feed.xml").read_text())
    assert len(rss.findall("./channel/item")) == 100
    assert (out / "index.html").read_text().startswith("<!doctype html>") and (out / "jobs.html").exists()
    assert (out / "demo" / "index.html").exists() and (out / ".nojekyll").exists()
    companies = json.loads((out / "data" / "companies.json").read_text())
    assert sum(c["jobs"] for c in companies) == 250


def test_site_with_website(tmp_path):
    write_feed(tmp_path / "feed", n=3)
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<!doctype html>home")
    (web / "assets" / "site.css").write_text("body{}")
    site.build(tmp_path / "feed", tmp_path / "s", website=web, log=lambda *_: None)
    out = tmp_path / "s"
    assert (out / "index.html").read_text() == "<!doctype html>home" and (out / "assets" / "site.css").exists()
    assert "feed.xml" in (out / "jobs.html").read_text()


def test_site_cli(tmp_path):
    write_feed(tmp_path / "feed", n=3)
    main(["site", "--feed", str(tmp_path / "feed"), "--out", str(tmp_path / "s"), "--demo", str(tmp_path / "missing.html")])
    assert json.loads((tmp_path / "s" / "data" / "jobs.json").read_text())["meta"]["jobs"] == 3


def test_tags():
    t = tags.tag("Junior AI Engineer", "Python, FastAPI and LLMs with RAG. Visa sponsorship is available.", {"expMin": 0})
    assert t["level"] == "Fresher" and t["categories"] == ["AI & ML"] and t["skills"][:2] == ["Python", "FastAPI"]
    assert t["perks"] == ["Visa sponsorship"]
    assert tags.tag("Backend Engineer", "We do not offer visa sponsorship.", {"expMin": 3})["perks"] == []
    assert tags.tag("Software Engineer Intern", "", {})["level"] == "Internship"
    assert tags.tag("Staff Engineer", "", {"senior": True, "expMin": 8})["level"] == "Senior"
    assert tags.tag("Data Analyst", "Contract role. Employment type: Contract", {"expMin": 2})["type"] == "Contract"


def test_site_stats_for_the_home_page(tmp_path):
    feed = tmp_path / "feed"
    write_feed(feed, n=10)
    s = json.loads((feed / "summary.json").read_text())
    s.update({"openings": 1000, "relisted": 12, "byAts": {"Workday": 500, "Greenhouse": 200, "Lever": 100, "Ashby": 100, "Workable": 60, "Recruitee": 40}})
    (feed / "summary.json").write_text(json.dumps(s))
    site.build(feed, tmp_path / "out", log=lambda *a: None)
    st = json.loads((tmp_path / "out" / "data" / "stats.json").read_text())
    # The roles the board lists and the companies they're at, so the home page and the board agree.
    assert st["openings"] == 10 and st["companies"] == 10 and st["tracked"] == 1396 and st["boards"] == 306 and st["relisted"] == 12
    assert [b["label"] for b in st["byAts"]] == ["Workday career sites", "Greenhouse job boards", "Lever job boards", "Ashby job boards", "Workable and 1 more"]
    assert abs(sum(b["share"] for b in st["byAts"]) - 1) < 0.01


def test_site_numbers_are_stamped_into_every_page_and_old_links_redirect(tmp_path):
    feed, web = tmp_path / "feed", tmp_path / "web"
    write_feed(feed, n=1200)
    web.mkdir()
    (web / "index.html").write_text('<html><head><title>x</title><meta name="propelo-app" content="https://app.example.org"></head><body>'
                                    '<b data-stat="openings">32,776</b> roles at <b data-stat="companies">4,678</b> companies, '
                                    '<span data-stat="date">31 October 2026</span><b data-stat="unknown">7</b></body></html>', encoding="utf-8")
    (web / "docs.html").write_text('<p>Reads <span data-stat="boards">1,800</span> boards.</p>', encoding="utf-8")
    site.build(feed, tmp_path / "out", website=web, log=lambda *a: None)
    out = tmp_path / "out"
    home = (out / "index.html").read_text(encoding="utf-8")
    assert '<b data-stat="openings">1,200</b>' in home and '<b data-stat="companies">30</b>' in home
    assert '<span data-stat="date">12 October 2026</span>' in home and '<b data-stat="unknown">7</b>' in home
    assert '<span data-stat="boards">306</span>' in (out / "docs.html").read_text(encoding="utf-8")
    assert "location.replace(\"check.html\"" in (out / "scam.html").read_text(encoding="utf-8")
    terms = (out / "terms.html").read_text(encoding="utf-8")
    assert 'url=https://app.example.org/terms' in terms and 'name="robots" content="noindex"' in terms
    assert "./#pricing" in (out / "pricing.html").read_text(encoding="utf-8")


def test_a_changed_style_or_script_gets_a_new_address(tmp_path):
    """Browsers keep these files for hours. With one address for ever, a returning visitor got a new page with old styles."""
    write_feed(tmp_path / "feed", n=5)
    web = Path(__file__).resolve().parents[1] / "website"
    copy = tmp_path / "web"
    shutil.copytree(web, copy)
    seen = []
    for n in range(2):
        out = tmp_path / f"out{n}"
        site.build(tmp_path / "feed", out, website=copy, base_url="https://propelo.org/", log=lambda *_: None)
        found = {}
        for page in out.glob("*.html"):
            for ref in re.findall(r'(?:href|src)="([^"]*assets/[^"]+\.(?:css|js)[^"]*)"', page.read_text(encoding="utf-8")):
                name, _, mark = ref.partition("?v=")
                assert re.fullmatch(r"[0-9a-f]{10}", mark), (page.name, ref)
                assert found.setdefault(name.split("assets/")[1], mark) == mark      # the same file, the same address
                assert (out / "assets" / name.split("assets/")[1]).is_file()
        seen.append(found)
        with (copy / "assets/home.css").open("a") as f:
            f.write("/* changed */")
    assert {"home.css", "frame.css", "home.js", "sky.js", "site.css", "site.js"} <= set(seen[0])
    assert {k for k in seen[0] if seen[0][k] != seen[1][k]} == {"home.css"}          # only what changed moves
