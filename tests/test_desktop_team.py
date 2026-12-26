"""The ten bots: every feature has an owner and an honest state, every button does real work, and nothing is sent."""

import re
import base64
import json
from datetime import date, timedelta

import pytest
from test_desktop_hunt import FEED, PROFILE, Feed, feed_server, find, h  # noqa: F401 - fixtures

from propelo.desktop import team as t

RESUME = b"""Priya Example
Summary
Data analyst with two years of experience.
Experience
Data Analyst, Northwind, Jan 2024 - Dec 2025
Cut the weekly reporting time by 40% with SQL and Python scripts for the sales team.
Built Tableau dashboards that 25 managers open every Monday morning.
"""
POSTING = ("We need a data analyst with strong SQL and Python skills and 2+ years of experience. You will build Tableau dashboards. "
           "Power BI is required for this role. Experience with Airflow is a plus. " * 2)


@pytest.fixture()
def crew(h):  # noqa: F811
    h.save_profile(PROFILE)
    h.save_resume("cv.txt", base64.b64encode(RESUME).decode())
    find(h)
    h.move("a-analyst", "approved")
    return t.Team(h.store, h, read_posting=lambda url: {"text": POSTING})


def test_all_56_features_have_one_owner_and_an_honest_state():
    assert [f[0] for f in t.FEATURES] == list(range(1, 57)) and {f[2] for f in t.FEATURES} == set(t.IDS) and len(t.BOTS) == 10
    for n, name, _, state, note in t.FEATURES:
        assert state in {"now", "part", "next", "later", "change"}, name
        assert note or state in {"now", "later"}, f"{n} {name}: say what is missing, when it comes or why it is different"
        assert "—" not in name + note and "guarantee" not in (name + note).lower()
    for bot in t.IDS:
        assert t.TASKS[bot], f"{bot} can do nothing"
        for task, _, _ in t.TASKS[bot]:
            assert task.startswith("go:") or hasattr(t.Team, "_" + task)


def test_a_bot_can_be_renamed_and_the_activity_uses_the_new_name(crew):
    crew.rename("scout", "  Arjun  ")
    assert crew.names()["scout"] == "Arjun" and any(a["who"] == "Arjun" and a["kind"] == "find" for a in crew.activity())
    with pytest.raises(ValueError, match="already"):
        crew.rename("coach", "arjun")
    crew.rename("scout", "")
    assert crew.names()["scout"] == "Scout"
    with pytest.raises(ValueError):
        crew.rename("nobody", "X")


def test_gatekeeper_and_guide_count_the_days_and_show_the_source(crew):
    with pytest.raises(ValueError, match="Gatekeeper your visa first"):
        crew.do("guide", "dates", {})
    end = date.today() + timedelta(days=100)
    r = crew.do("gatekeeper", "visa", {"status": "uk-graduate", "permitEnd": end.isoformat()})
    assert r["headline"] == "100 days left on your Graduate visa" and any(re.match(r"GOV\.UK\b", x["label"]) for x in r["links"]) and "not legal advice" in r["foot"]
    assert "in 100 days" in json.dumps(crew.do("guide", "dates", {})["rows"])
    for bad in ({"status": "nope"}, {}, {"status": "uk-graduate", "permitEnd": "soon"}):
        with pytest.raises(ValueError):
            crew.do("gatekeeper", "visa", bad)
    assert crew.store.get("hunt:visa")["permitEnd"] == end.isoformat()      # a bad answer never replaces a good one


def test_links_are_opened_by_number_only_and_only_from_the_last_answer(crew):
    crew.do("gatekeeper", "visa", {"status": "uk-graduate"})
    assert crew.open_link(0) and crew.hunt.opened[-1].startswith("https://www.gov.uk/")
    for n in (-1, 99, "0", None, "https://evil.example"):
        with pytest.raises(ValueError):
            crew.open_link(n)


def test_builder_says_what_to_fix_and_never_gives_a_score(crew):
    r = crew.do("builder", "resume", {})
    assert r["rows"][0]["mark"] == "fix" and any(x["mark"] == "ok" for x in r["rows"]) and "score" not in json.dumps(r).lower()


def test_researcher_lists_only_employers_with_a_record(crew):
    text = json.dumps(crew.do("researcher", "employers", {}))
    assert "Tailspin" in text and "Northwind" in text and "Contoso" not in text and "Fabrikam" not in text


def test_tailor_reads_the_whole_posting_and_admits_when_it_could_not(crew):
    r = crew.do("tailor", "compare", {"job": "a-analyst"})
    rows = {x["title"]: x["text"] for x in r["rows"]}
    assert "SQL" in rows["In your resume"] and "Power BI" in rows["Asked for, not in your resume"] and "Airflow" in rows["Nice to have, not in your resume"]
    assert crew.store.hunt_job("a-analyst")["posting"].startswith("We need a data analyst")      # kept for the interview

    def gone(url):
        raise OSError("404")
    crew.hunt.move("b-analyst", "approved")
    crew.read_posting = gone
    r = crew.do("tailor", "compare", {"job": "b-analyst"})                  # the skills the scan noted, and it says so
    assert r["headline"] == "Your resume shows 3 of the 3 main skills in this job" and "couldn't be read" in r["note"]
    crew.hunt.move("f-scam", "approved")                                     # nothing noted either: no answer, never a guess
    with pytest.raises(ValueError, match="couldn't read that posting"):
        crew.do("tailor", "compare", {"job": "f-scam"})


def test_networker_drafts_and_sends_nothing(crew):
    r = crew.do("networker", "people", {"job": "a-analyst", "me": "Priya Example", "school": "University of Leeds"})
    assert any("University of Leeds alumni" in x["label"] for x in r["links"]) and "Priya" in r["copy"][0]["text"] and len(r["copy"][0]["text"]) <= 300
    assert crew.hunt.opened == [] and "Nothing was sent" in crew.activity()[0]["text"]
    with pytest.raises(ValueError, match="visa first"):
        crew.do("networker", "cost", {"job": "a-analyst"})
    crew.do("gatekeeper", "visa", {"status": "uk-student"})
    r = crew.do("networker", "cost", {"job": "a-analyst"})
    assert "£525" in r["copy"][0]["text"] and re.search(r"https://www\.gov\.uk/[a-z-]+", r["copy"][0]["text"])


def test_tracker_asks_for_two_follow_ups_and_then_stops(crew):
    crew.hunt.move("a-analyst", "applied")
    assert crew.do("tracker", "due", {})["headline"] == "Nothing to follow up today"
    j = crew.store.hunt_job("a-analyst")
    j["appliedAt"] = (date.today() - timedelta(days=30)).isoformat() + "T00:00:00+00:00"
    crew.store.hunt_save(j, "applied")
    r = crew.do("tracker", "due", {})
    assert r["headline"] == "2 to follow up now"
    r = crew.do("tracker", "sent", r["rows"][0]["act"]["given"])
    r = crew.do("tracker", "sent", r["rows"][0]["act"]["given"])
    assert r["headline"] == "Nothing to follow up today" and r["rows"] == []


def test_coach_asks_about_real_resume_lines_and_catches_a_different_number(crew):
    q = crew.do("coach", "drill", {})["questions"]
    assert "40%" in q[0]["text"]
    r = crew.do("coach", "answer", {"n": 0, "answer": "I cut it by 60% I think."})
    assert "Your resume says 40%; you said 60%." in r["rows"][0]["text"]
    with pytest.raises(ValueError):
        crew.do("coach", "answer", {"n": 0, "answer": " "})
    assert "60%" not in json.dumps(crew.activity())                          # answers are not written down


def test_analyst_checks_pay_against_each_countrys_minimum(crew):
    say = lambda c, p: crew.do("analyst", "offer", {"country": c, "pay": p})["headline"]  # noqa: E731
    assert "below" in say("GB", 30000) and "new entrant" in say("GB", 35000) and "general" in say("GB", 45000)
    assert "below" in say("IE", 30000) and "meets" in say("IE", 40000) and "below" in say("NL", 3000) and "meets" in say("NL", 6000)
    for bad in ({"country": "US", "pay": 1000}, {"country": "GB", "pay": "lots"}, {"country": "GB"}):
        with pytest.raises(ValueError):
            crew.do("analyst", "offer", bad)


def test_a_bot_does_only_its_own_tasks(crew):
    for bot, task in (("scout", "visa"), ("nobody", "visa"), ("coach", "claims"), ("scout", "go:jobs"), ("gatekeeper", "clock")):
        with pytest.raises(ValueError, match="can't do that"):
            crew.do(bot, task, {})


def test_today_lists_what_is_waiting_and_is_empty_when_nothing_is(crew):
    who = lambda: [i["id"].split(":")[0] + ":" + i["id"].split(":")[1] for i in crew.today()["items"]]  # noqa: E731
    assert who() == ["scout:found", "tailor:apply", "gatekeeper:tell"]
    crew.hunt.open("a-analyst")
    first = crew.today()["items"][0]
    assert first["title"] == "Did you apply to Northwind?" and first["acts"][0]["arg"] == {"id": "a-analyst", "to": "applied"}
    crew.hunt.move("a-analyst", "applied")
    for i in ("b-analyst", "f-scam"):
        crew.hunt.move(i, "skipped")
    crew.do("gatekeeper", "visa", {"status": "uk-graduate", "permitEnd": (date.today() + timedelta(days=400)).isoformat()})
    t2 = crew.today()
    assert t2["items"] == [] and t2["visa"]["days"] == 400
    crew.do("gatekeeper", "visa", {"status": "uk-graduate", "permitEnd": (date.today() + timedelta(days=5)).isoformat()})
    assert crew.today()["items"][0]["bot"] == "gatekeeper"                    # a visa about to end comes before everything


def test_the_analyst_counts_only_what_happened(tmp_path):
    from propelo.desktop.hunt import Hunt
    from propelo.desktop.store import Store
    from propelo.desktop.team import Team
    s = Store(tmp_path / "c.db")
    t = Team(s, Hunt(s, tmp_path))
    assert t.do("analyst", "progress", {})["headline"] == "Nothing sent yet"
    day = lambda n: f"2026-11-{n:02d}T09:00:00+00:00"  # noqa: E731
    base = {"title": "Dev", "location": "", "url": "https://x.example/1", "checks": [], "risk": {"level": "ok", "reasons": []}, "skills": []}
    rows = [("a", "applied", {"apply": {"state": "sent", "how": "filled"}, "appliedAt": day(1)}), ("b", "interview", {"apply": {"state": "told", "how": "filled"}, "appliedAt": day(1), "timeline": [{"at": day(20), "event": "interview"}]}),
            ("c", "approved", {"apply": {"state": "unsure", "how": "filled"}}), ("d", "approved", {"apply": {"state": "notsent", "how": "filled"}}), ("e", "applied", {"appliedAt": day(2)}), ("f", "approved", {})]
    s.hunt_apply([{**base, "id": i, "company": i, **more} for i, _, more in rows], set())
    for i, stage, _ in rows:
        s.hunt_save(s.hunt_job(i), stage)
    got = t.do("analyst", "progress", {})
    assert got["headline"] == "3 applications sent" and [r["title"] for r in got["rows"]] == ["Filled in by Propelo", "Done by hand"]
    assert got["rows"][0]["text"] == "2 sent. 1 confirmed by the employer's page, 1 on your word. 1 led to an interview within 30 days. 1 not confirmed either way. 1 started and not sent."
    assert got["rows"][1]["text"] == "1 sent. 0 confirmed by the employer's page, 1 on your word. 0 led to an interview within 30 days." and "not proof" in got["foot"]
    s.close()
