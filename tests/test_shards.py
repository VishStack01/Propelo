"""Every career page every scan: who reads what, what happens to jobs that leave, and the files for each country."""

import gzip
import json
import time
import urllib.error
from collections import Counter
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from propelo import discover, scan, shards
from propelo.models import Job
from propelo.sources import ashby, http, lever, smartrecruiters, workday

NOW = datetime.now(timezone.utc)
quiet = lambda *_: None  # noqa: E731


def ago(hours):
    return (NOW - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def job(company, title, place, n=1, text="Build dashboards in SQL. 2+ years of experience.", mode="onsite", **raw):
    return Job(company=company, title=title, url=f"https://x.test/{company}/{title}/{n}".replace(" ", "-"), source="Greenhouse", location=place,
               work_mode=mode, description=text, posted_at=ago(5), raw=raw)


@pytest.fixture()
def world(tmp_path, monkeypatch):
    """Pages that list what the test says, or fail the way it says."""
    pages: dict[str, object] = {}

    def scout(token, name=None, known=None):
        got = pages[token]
        if isinstance(got, Exception):
            raise got
        return [j() for j in got]
    for ats in shards.SPREAD:
        monkeypatch.setitem(scan.SCOUTS, ats, scout)
    monkeypatch.setattr(scan, "ONSITE_WORLD", True)
    feed = tmp_path / "feed"
    feed.mkdir()

    def boards(**more):
        (feed / "boards.json").write_text(json.dumps({"companies": {n: {"status": "mapped", "category": "deep", **e} for n, e in more.items()}}))

    def go(n=3, skip=()):
        parts = tmp_path / f"parts{len(list(tmp_path.iterdir()))}"
        for i in range(n):
            if i not in skip:
                shards.read(feed, i, n, parts / f"part-{i}", minutes=1, log=quiet)
        return shards.merge(feed, parts, log=quiet, aggregators=False)
    return SimpleNamespace(pages=pages, feed=feed, boards=boards, go=go,
                           companies=lambda: json.loads((feed / "boards.json").read_text())["companies"],
                           rows=lambda f: list(shards._lines(feed / f)))


def test_every_page_has_exactly_one_runner_and_slow_systems_have_one_for_all():
    at = {ats: {shards.slot(ats, f"company{i}", 12) for i in range(2000)} for ats in shards.SPREAD}
    assert all(len(v) == shards.SPREAD[a] and v <= set(range(12)) for a, v in at.items())
    assert len(at["workday"]) == len(at["workable"]) == 1 and at["workday"] != at["workable"]     # they answer "too many requests"
    assert len(set().union(*at.values())) == 12 and shards.slot("greenhouse", "ACME", 12) == shards.slot("greenhouse", "acme", 12)
    assert all(0 <= shards.slot(a, "acme", 2) < 2 for a in shards.SPREAD)
    spread = Counter(shards.slot("greenhouse", f"c{i}", 12) for i in range(4000))
    assert max(spread.values()) < 1.2 * min(spread.values())


def test_a_filled_job_goes_at_once_and_a_page_that_fails_keeps_its_jobs_for_72_hours(world):
    a, b, c = (lambda t, n: (lambda: job("x", t, "London, UK", n)))("Data Analyst", 1), lambda: job("x", "Nurse", "London, UK", 2), lambda: job("x", "Data Engineer", "Austin, TX", 3)
    world.pages.update(acme=[a, b], busy=[c], lost=[lambda: job("x", "Teacher", "Dublin, Ireland", 4)])
    world.boards(Acme={"ats": "greenhouse", "token": "acme"}, Busy={"ats": "lever", "token": "busy"}, Lost={"ats": "ashby", "token": "lost"})
    first = world.go()
    assert first["openings"] == 4 and first["boardsRead"] == 3 and first["trimmed"] == 0
    world.pages.update(acme=[a], busy=http.FetchError("https://x: HTTP Error 429: Too Many Requests", 429), lost=http.FetchError("https://x: HTTP Error 404: Not Found", 404))
    second = world.go()
    assert sorted(r["title"] for r in world.rows("state/all.jsonl.gz")) == ["Data Analyst", "Data Engineer"]
    assert second["closed"] == 2 and second["boardsGone"] == 1 and second["keptRoles"] == 1 and world.companies()["Lost"]["stale"]
    rows = world.rows("state/all.jsonl.gz")
    for r in rows:
        r["lastSeen"] = ago(73)
    shards._write(world.feed / "state" / "all.jsonl.gz", rows)
    third = world.go()
    assert [r["title"] for r in world.rows("state/all.jsonl.gz")] == ["Data Analyst"] and third["tooOld"] == 1


def test_a_runner_that_never_came_back_loses_nothing(world):
    names = {f"C{i}": {"ats": "greenhouse", "token": f"c{i}"} for i in range(40)}
    world.pages.update({f"c{i}": [lambda i=i: job("x", "Data Analyst", "Leeds, UK", i)] for i in range(40)})
    world.boards(**names)
    assert world.go(4)["openings"] == 40
    after = world.go(4, skip=(1,))
    assert after["openings"] == 40 and after["keptRoles"] > 0
    with pytest.raises(SystemExit):
        world.go(4, skip=(0, 1, 2, 3))


def test_there_is_no_limit_and_each_country_has_a_file(world, monkeypatch):
    monkeypatch.setattr(scan, "FEED_MAX", 5)                          # only the file for older apps is cut
    world.pages["big"] = ([lambda i=i: job("x", f"Nurse {i}", "Austin, TX", i) for i in range(20)] + [lambda: job("x", "Cook", "London, UK; Paris, France", 50)]
                          + [lambda: job("x", "Writer", "Remote, worldwide", 51, "Work from anywhere in the world.", "remote"), lambda: job("x", "Teacher", "Hanoi, Vietnam", 52)])
    world.boards(Big={"ats": "greenhouse", "token": "big"})
    s = world.go()
    assert s["openings"] == 23 and s["trimmed"] == 18 and len(world.rows("india.jsonl.gz")) == 5
    assert {k: v["jobs"] for k, v in s["files"].items()} == {"jobs-us.jsonl.gz": 20, "jobs-gb.jsonl.gz": 1, "jobs-fr.jsonl.gz": 1, "jobs-remote.jsonl.gz": 1, "jobs-other.jsonl.gz": 1}
    assert "text" not in world.rows("jobs-us.jsonl.gz")[0] and world.rows("state/all.jsonl.gz")[0]["text"]
    assert s["files"]["jobs-us.jsonl.gz"]["bytes"] == (world.feed / "jobs-us.jsonl.gz").stat().st_size


def test_the_same_opening_listed_twice_is_one_job_and_two_cities_are_two(world):
    world.pages["acme"] = [lambda: job("x", "Data Analyst", "London, UK", 1), lambda: job("x", "Data Analyst", "London,  UK", 2), lambda: job("x", "Data Analyst", "Leeds, UK", 3)]
    world.boards(Acme={"ats": "greenhouse", "token": "acme"})
    assert world.go()["openings"] == 2


def test_a_page_that_was_only_busy_is_not_looked_up_again(world):
    world.pages.update(a=http.FetchError("https://x: HTTP Error 429: Too Many Requests", 429), b=http.FetchError("https://x: HTTP Error 404: Not Found", 404))
    world.boards(A={"ats": "workday", "token": "a"}, B={"ats": "lever", "token": "b"})
    world.go()
    assert "stale" not in world.companies()["A"] and world.companies()["B"]["stale"]


def test_a_board_name_with_a_space_is_written_once(monkeypatch):
    asked = []
    monkeypatch.setattr(ashby, "get_json", lambda url, **k: asked.append(url) or {"jobs": []})
    for token in ("marathon fusion", "marathon%20fusion"):
        ashby.fetch(token)
    assert len(set(asked)) == 1 and "/marathon%20fusion?" in asked[0]


def test_an_empty_page_is_read_twice_a_day_and_the_rest_every_time():
    assert shards.due({}, NOW) and shards.due({"roles": 3, "scannedAt": ago(0.1)}, NOW)
    assert not shards.due({"roles": 0, "scannedAt": ago(3)}, NOW) and shards.due({"roles": 0, "scannedAt": ago(13)}, NOW)


def test_the_first_time_it_starts_from_the_old_scans_files(world):
    world.boards(Acme={"ats": "greenhouse", "token": "acme", "scannedAt": ago(2), "roles": 1})
    old = {"id": "a", "company": "Acme", "title": "Data Analyst", "url": "https://x.test/old", "source": "Greenhouse", "location": "London", "countries": ["GB"], "geo": "abroad",
           "workMode": "hybrid", "postedAt": ago(50), "facts": {"loc": "abroad", "legit": {"tier": "high"}, "reposts": {"count": 0}}, "summary": "s", "via": "careers"}
    shards._write(world.feed / "india.jsonl.gz", [old])
    shards._write(world.feed / "full.jsonl.gz", [{"id": "a", "text": "the whole text"}])
    world.pages["acme"] = TimeoutError("slow")
    assert world.go()["openings"] == 1 and world.rows("state/all.jsonl.gz")[0]["text"] == "the whole text"


def test_a_description_is_asked_for_once(world, monkeypatch):
    """SmartRecruiters needs a request for each description. 400 a scan, always the same first 400, left 16,034 of 16,434 jobs without one."""
    asked = []
    monkeypatch.setattr(smartrecruiters, "get_json", lambda url, **k: asked.append(url) or {"jobAd": {"sections": {"jobDescription": {"text": "We sponsor visas: visa sponsorship is available."}}}})
    lists = []
    plain = scan.SCOUTS["smartrecruiters"]
    monkeypatch.setitem(scan.SCOUTS, "smartrecruiters", lambda token, name=None: lists.append(token) or plain(token))
    world.pages["sr"] = [lambda i=i: job("x", f"Nurse {i}", "London, UK", i, "", needs_detail=True, detail_url=f"https://api.test/{i}") for i in range(5)]
    world.boards(Sr={"ats": "smartrecruiters", "token": "sr"})
    assert world.go()["noText"] == 0 and sorted(set(asked)) == sorted(asked) and len(asked) == 5      # once every page's list was read
    assert lists == ["sr"]                                                                            # and without asking for the list again
    world.pages["sr"] = world.pages["sr"][:3]
    s = world.go()
    assert len(asked) == 5 and s["noText"] == 0 and s["visa"]["offers"] == 3
    assert len(world.rows("state/details.jsonl.gz")) == 3                                             # closed jobs' descriptions are forgotten


def test_workday_details_are_remembered(monkeypatch):
    asked = []
    monkeypatch.setattr(workday, "listings", lambda t: [{"title": "Data Analyst", "externalPath": "/job/1", "locationsText": "2 Locations"}])
    monkeypatch.setattr(workday, "get_json", lambda url, **k: asked.append(url) or {"jobPostingInfo": {"jobDescription": "<p>SQL</p>", "location": "Leeds, UK", "startDate": "2027-01-01", "junk": 1}})
    known = shards.Memory()
    one, two = (workday.fetch("acme/wd1/site", "Acme", known=known)[0] for _ in range(2))
    assert len(asked) == 1 and one.description == two.description == "SQL" and two.location == "Leeds, UK" and "junk" not in json.dumps(known)
    assert workday.fetch("acme/wd1/site", "Acme")[0].description == "SQL" and len(asked) == 2          # without a memory, as before


def test_employers_on_one_system_share_its_pace(monkeypatch):
    assert http.group_of("acme.wd5.myworkdayjobs.com") == ("wd5.myworkdayjobs.com", 2.0) and http.group_of("acme.teamtailor.com") == ("teamtailor.com", 0.25)
    assert all(http.group_of(h) == ("", 0.0) for h in ("boards-api.greenhouse.io", "teamtailor.com", "acme.nottteamtailor.com", "teamtailor.com.evil.test"))
    calls, answers = [], [429, 200]

    def urlopen(req, timeout=0):
        calls.append(req.full_url)
        if answers.pop(0) == 429:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
        return _Body()
    monkeypatch.setattr(http.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    monkeypatch.setattr(http, "_slow", {})
    http.get_json("https://acme.wd5.myworkdayjobs.com/a")
    assert len(calls) == 2 and list(http._slow) == ["wd5.myworkdayjobs.com"] and http._slow["wd5.myworkdayjobs.com"] <= http.GROUP_SLOWEST


class _Body:
    def read(self):
        return b"{}"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_a_slow_system_cannot_hold_a_runner_past_its_time(monkeypatch, tmp_path):
    """The first trial: 96 readers queued behind Workable's pause of 15 seconds each, and no runner came back within its hour."""
    for d in ("_locks", "_last"):
        monkeypatch.setattr(http, d, {})
    monkeypatch.setattr(http, "_slow", {"apply.workable.com": 15.0})
    monkeypatch.setattr(http.urllib.request, "urlopen", lambda req, timeout=0: (_ for _ in ()).throw(urllib.error.HTTPError(req.full_url, 429, "busy", {"Retry-After": "0"}, None)))
    listing = tmp_path / "c.csv"
    listing.write_text("name,category,city,website,slugs,ats,token\n" + "".join(f"C{i},deep,,,,workable,c{i}\n" for i in range(60)))
    monkeypatch.setattr(discover, "PROBE_INTERVAL", 0.01)
    t, stop = time.monotonic(), http.stop_at
    real = discover.run.__globals__["http"].stop_at
    monkeypatch.setattr(discover, "_deadline", [float("inf")])
    out = discover.run(listing, tmp_path / "b.json", workers=30, max_minutes=-0.49, log=quiet, mine=lambda c: True)     # 29 seconds ago: stop_at is now + 0.6 s
    assert time.monotonic() - t < 5 and stop is real and stop == [float("inf")]
    assert all(e["status"] == "pending" or e.get("retryDays") == 0.5 for e in out["companies"].values())


def test_only_the_runner_that_may_read_workable_guesses():
    assert {shards.slot_of(f"Acme {i}", {"category": "ai-native"}, 12) for i in range(300)} == {shards.slot("workable", "x", 12)}
    assert len({shards.slot_of(f"Acme {i}", {"category": "sponsor"}, 12) for i in range(300)}) == 12


def test_too_busy_is_not_taken_for_no_such_board(monkeypatch):
    c = {"name": "Acme", "category": "deep", "ats": "greenhouse", "token": "acme", "slugs": []}
    for status, days in ((429, 0.5), (503, 0.5), (404, 21)):
        monkeypatch.setattr(discover.http, "get_json", lambda url, s=status, **k: (_ for _ in ()).throw(http.FetchError("no", s)))
        got = discover.discover_one(c)
        assert got["status"] == "unmapped" and got["retryDays"] == days


def test_a_board_on_levers_european_servers_is_found_and_read(monkeypatch):
    item = {"text": "Data Analyst", "categories": {"location": "Berlin, Germany"}, "hostedUrl": "https://jobs.eu.lever.co/acme/1"}

    def get(url, **k):
        if "api.eu.lever.co" not in url:
            raise http.FetchError("no", 404)
        return [item]
    monkeypatch.setattr(discover.http, "get_json", get)
    monkeypatch.setattr(lever, "get_json", get)
    monkeypatch.setattr(scan, "ONSITE_WORLD", True)
    got = discover.discover_one({"name": "Acme", "category": "deep", "ats": "lever", "token": "acme", "slugs": []})
    assert got["status"] == "mapped" and got["token"] == "eu:acme" and lever.fetch("eu:acme")[0].company == "acme"


def test_what_a_runner_found_reaches_the_list_and_one_board_has_one_name(world, tmp_path):
    world.boards(Acme={"ats": "greenhouse", "token": "acme"})
    world.pages["acme"] = [lambda: job("x", "Data Analyst", "London, UK")]
    part = tmp_path / "p" / "part-0"
    shards.read(world.feed, 0, 1, part, minutes=1, log=quiet)
    (part / "found.json").write_text(json.dumps({"New Co": {"status": "mapped", "ats": "lever", "token": "newco", "category": "deep"},
                                                 "Acme Inc": {"status": "mapped", "ats": "greenhouse", "token": "ACME", "category": "deep"}}))
    s = shards.merge(world.feed, tmp_path / "p", log=quiet, aggregators=False)
    c = world.companies()
    assert s["boards"] == 2 and c["New Co"]["status"] == "mapped" and c["Acme Inc"]["status"] == "unmapped" and c["Acme Inc"]["sameAs"] == "Acme"


def test_pay_found_by_any_runner_is_kept(world):
    with gzip.open(world.feed / "greenhouse-pay.json.gz", "wt") as f:
        json.dump({"acme:1": "$1", "other:2": "$2"}, f)
    world.pages["acme"] = [lambda: job("x", "Data Analyst", "London, UK")]
    world.boards(Acme={"ats": "greenhouse", "token": "acme"})
    world.go()
    assert scan._load_pay_cache(world.feed / "greenhouse-pay.json.gz") == {"other:2": "$2"}           # acme:1 isn't listed any more
