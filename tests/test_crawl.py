"""New employers from Common Crawl's index: which board an address belongs to, and only boards nobody had."""

import json

import pytest

from propelo import crawl, discover
from propelo.sources import http


@pytest.mark.parametrize("ats, url, want", [
    ("lever", "https://jobs.lever.co/Acme/1f2e-33/apply", "acme"), ("lever", "https://jobs.eu.lever.co/acme", "eu:acme"), ("ashby", "https://jobs.ashbyhq.com/Acme%20Health/123", "Acme Health"),
    ("greenhouse", "https://boards.greenhouse.io/embed/job_board?for=acme&b=1", "acme"), ("greenhouse", "https://job-boards.greenhouse.io/acme/jobs/1", "acme"),
    ("workable", "https://apply.workable.com/acme-ltd/j/ABC/", "acme-ltd"), ("workable", "https://apply.workable.com/api/v1/x", None), ("teamtailor", "https://acme.teamtailor.com/jobs", "acme"),
    ("teamtailor", "https://www.teamtailor.com/en", None), ("recruitee", "https://a.b.recruitee.com/", None), ("workday", "https://acme.wd3.myworkdayjobs.com/en-US/Careers/job/1", "acme/wd3/Careers"),
    ("workday", "https://acme.wd3.myworkdayjobs.com/robots.txt", None), ("lever", "https://jobs.lever.co/robots.txt", None), ("smartrecruiters", "https://careers.smartrecruiters.com/AcmeCorp", "AcmeCorp"),
    ("lever", "https://jobs.lever.co/", None), ("breezy", "https://acme.breezy.hr/p/1", "acme")])
def test_the_board_an_address_belongs_to(ats, url, want):
    assert crawl.board_of(ats, url) == want


def test_only_boards_nobody_had_reach_the_list_and_earlier_finds_stay(tmp_path):
    asked = []

    def get(url):
        asked.append(url)
        if url.endswith("collinfo.json"):
            return json.dumps([{"id": "CC-MAIN-2026-50", "cdx-api": "https://index.commoncrawl.org/CC-MAIN-2026-50-index"}])
        if "jobs.lever.co" in url and "eu." not in url:
            return '{"pages": 2}' if "showNumPages" in url else "\n".join(json.dumps({"url": f"https://jobs.lever.co/{c}/1"}) for c in ("known", "listed", "fresh", "fresh")) + "\nnot json"
        if "recruitee" in url:
            if "showNumPages" in url:
                return '{"pages": 9}'
            if "page=4" in url:                  # one part answers, the others time out
                return '{"url": "https://acme.recruitee.com/o/1"}'
            raise http.FetchError("busy", 504)
        return '{"pages": 0}'
    boards, deep, out = tmp_path / "boards.json", tmp_path / "deep.csv", tmp_path / "crawl.csv"
    boards.write_text(json.dumps({"companies": {"Known": {"ats": "lever", "token": "Known", "status": "mapped"}}}))
    deep.write_text("name,ats,token\nListed,lever,listed\n")
    rows = crawl.run(boards, deep, out, minutes=1, log=lambda *_: None, get=get)
    assert [r["name"] for r in rows] in (["lever:fresh"], ["lever:fresh", "recruitee:acme"]) and sum("page=" in u and "lever" in u for u in asked) == 2
    again = crawl.run(boards, deep, out, minutes=1, log=lambda *_: None, get=lambda u: get(u) if "collinfo" in u else '{"pages": 0}')
    assert [r["name"] for r in again] == [r["name"] for r in rows] and discover.load_companies(out)[0]["token"] == "fresh"


def test_a_part_that_times_out_is_passed_over(monkeypatch):
    monkeypatch.setattr(crawl, "ASK", [("recruitee", "*.recruitee.com")])
    asked = []

    def get(url):
        asked.append(url)
        if "collinfo" in url:
            return '[{"id": "X"}]'
        if "showNumPages" in url:
            return '{"pages": 5}'
        if "page=2" in url:
            raise http.FetchError("504", 504)
        return json.dumps({"url": f"https://c{url[-1]}.recruitee.com/"})
    assert sorted(t for _, t in crawl.look(1, get=get, log=lambda *_: None, week=0)) == ["c0", "c1", "c3", "c4"]


def test_a_found_board_gets_a_readable_name(monkeypatch):
    monkeypatch.setattr(discover, "probe", lambda ats, slug: {"locations": ["Bengaluru, India"], "titles": ["Data Analyst"], "board_name": "ACME Health Ltd" if slug == "named" else ""})
    row = {"name": "lever:x", "category": "deep", "ats": "lever", "slugs": [], "source": "Common Crawl"}
    assert discover.discover_one({**row, "token": "acme-health"})["as"] == "Acme Health" and discover.discover_one({**row, "token": "named"})["as"] == "ACME Health Ltd"
    assert "as" not in discover.discover_one({**row, "token": "acme", "source": "ats-scrapers (MIT)"})
