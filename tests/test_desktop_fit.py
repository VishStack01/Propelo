"""A resume for one job: only the person's own lines, in a better order, and words that can't say more than they did."""

import base64
import json
import sys

import pytest

from propelo.desktop import fit, runtime
from propelo.desktop import keys as keystore
from propelo.desktop.fit import order, read, skills, truth
from propelo.desktop.models import Turn

if sys.platform == "win32":                                    # forms can't be filled in there yet, but a PDF can be made
    CHROME = fit.printer()
else:
    from test_desktop_apply import CHROME
needs_chrome = pytest.mark.skipif(not CHROME, reason="no Chrome on this computer")

RESUME = """Maya Rao
Leeds, United Kingdom | maya@example.com | +44 7700 900123
Summary
Data analyst with two years in hospitals. I like numbers that change
what people do next.
Work Experience
Data Analyst, Northside Hospitals Mar 2024 - Present
• Answered data questions from ward managers
• Built 14 dashboards in Tableau used by three hospital teams every week
• Helped move 40 reports from Excel to SQL, which cut the monthly work from
three days to four hours
Reporting Assistant, City Clinics Jun 2022 - Feb 2024
• Kept the booking records correct
• Wrote SQL queries for the weekly bed report
Skills
Excel, Tableau, SQL, Python, Word
Education
BSc Statistics, University of Leeds, 2019 - 2022
"""
POSTING = "Data Analyst. " + "You will write SQL every day and build Tableau dashboards for our teams. We use Python and dbt. Stakeholder management matters here. " * 6


def test_every_line_is_found_and_lines_a_pdf_broke_are_joined():
    d = read(RESUME)
    assert d["top"][0] == "Maya Rao" and [p["title"] for p in d["parts"]] == ["Summary", "Work Experience", "Skills", "Education"]
    work = d["parts"][1]["blocks"]
    assert [b["head"] for b in work] == [["Data Analyst, Northside Hospitals Mar 2024 - Present"], ["Reporting Assistant, City Clinics Jun 2022 - Feb 2024"]]
    assert work[0]["lines"][2]["text"].endswith("cut the monthly work from three days to four hours") and len(work[0]["lines"]) == 3
    assert d["parts"][0]["blocks"][0]["lines"][0]["text"].endswith("change what people do next.")


def test_a_resume_whose_dots_were_lost_in_the_pdf_is_read_too():
    d = read("""ASHA MENON
asha@example.com | Kochi
PROFESSIONAL EXPERIENCE
Head Baker, Rye & Co | Kochi Jan 2023 - Present
Bake 300 loaves before seven each morning and plan the next day's dough with two
apprentices.
Keep the food safety log.
Baker, Corner Oven | Kochi 2020 - 2022
Made pastry for six shops.
SELECTED PROJECTS
Bread for Schools | Volunteer
Taught 40 children to bake.
EDUCATION
Diploma in Baking, 2020""")
    work = d["parts"][0]["blocks"]
    assert [b["head"][0].split(",")[0] for b in work] == ["Head Baker", "Baker"]
    assert [x["text"] for x in work[0]["lines"]] == ["Bake 300 loaves before seven each morning and plan the next day's dough with two apprentices.", "Keep the food safety log."]
    assert d["parts"][1]["blocks"][0]["lines"][0]["text"] == "Taught 40 children to bake." and d["parts"][2]["blocks"][0]["head"] == ["Diploma in Baking, 2020"]


def test_the_lines_that_answer_the_posting_come_first_inside_their_own_job():
    d = read(RESUME)
    o = order(d, ["SQL", "Tableau", "Python"])
    first, second = d["parts"][1]["blocks"]
    assert o[first["lines"][0]["id"]][-1] == first["lines"][0]["id"]                   # the one about neither goes last
    assert set(sum(o.values(), [])) <= {x["id"] for x in fit.lines(d)} and all(len(set(v)) == len(v) for v in o.values())
    assert o[second["lines"][0]["id"]] == [second["lines"][1]["id"], second["lines"][0]["id"]]     # never moved to another employer


@pytest.mark.parametrize("text", [RESUME, RESUME.replace("• ", ""), RESUME.replace("• ", "- ").upper(), "just some words\nand more", "Skills\n\n\nWork\n•\n• a\nb\n2020"])
def test_not_one_letter_is_lost_on_the_way(text):
    assert sorted(fit._squash(fit.words(read(text)))) == sorted(fit._squash(text))


def test_a_list_of_skills_that_ran_over_the_line_is_one_line_again():
    d = read("Asha\nSkills\nBaking: bread, pastry, choux, sour-\ndough, cakes\nKitchen: ovens, mixers")
    assert [x["text"] for x in fit.lines(d)] == ["Baking: bread, pastry, choux, sour-dough, cakes", "Kitchen: ovens, mixers"]


def test_skills_are_the_same_skills():
    got = skills("Excel, Tableau, SQL, Python, Word", ["SQL", "Python"])
    assert got == "SQL, Python, Excel, Tableau, Word"
    assert skills("Tools: Excel; Word; SQL.", ["SQL"]) == "Tools: SQL; Excel; Word."
    for same in ("AWS (EC2, S3), SQL, Excel", "Fluent in English and Hindi"):
        assert skills(same, ["SQL"]) == same


@pytest.mark.parametrize("old,new,why", [
    ("Built dashboards in Tableau", "Built 20 dashboards in Tableau", "number"),
    ("Built 14 dashboards", "Built dashboards", "drops"),
    ("Built a dashboard", "Built three dashboards", "number"),
    ("Wrote queries for the bed report", "Wrote SQL queries for the bed report", "SQL"),
    ("Helped move reports to SQL", "Moved reports to SQL", "leaves out"),
    ("Worked on the booking system", "Led the booking system", "more than you did"),
    ("Kept booking records correct", "Kept booking records correct for Google", "Google"),
    ("Part of the team that built the report", "Built the report", "leaves out"),
    ("Did not manage budgets", "Managed budgets", '"not"'),
    ("Cut costs by 10%", "Cut costs by over 10%", '"over"'),
    ("Served up to 80 guests a day", "Served 80 guests a day", '"up to"'),
    ("Worked in a team of 5", "Led a team of 5", "more than you did"),
    ("Intern, wrote tests", "Wrote tests", "leaves out"),
    ("Used Excel", "Expert in Excel", "more than you did"),
    ("Answered questions", "Answered questions from the whole hospital group and wrote guides that everybody there still uses", "same line"),
])
def test_words_that_say_more_than_the_person_did_are_thrown_away(old, new, why):
    say, got = truth(old, new)
    assert say == "no" and why in got[0]


def test_a_rewording_passes_and_a_new_word_is_shown():
    assert truth("Wrote SQL queries for the weekly bed report", "Wrote and tested the weekly bed report queries in SQL") == ("ok", [])
    assert truth("Kept the booking records correct", "Maintained accurate booking records") == ("ask", ["maintained", "accurate"])
    assert truth("Cooked lunch for 80 guests a day", "Prepared lunch for 80 guests daily") == ("ok", [])
    assert truth("Repaired bicycle frames", "Repaired bicycle frames by welding") == ("ask", ["welding"])


class Model:
    def __init__(self, text):
        self.text, self.saw = text, []

    def __call__(self, provider, key, base, model, system, history, tools, max_tokens=0, timeout=0):
        self.saw.append((system, history[0]["user"], tools))
        return Turn(text=self.text, calls=[], raw={}, usage={"input": 900, "output": 80})


@pytest.fixture()
def desk(tmp_path):
    srv, rt = runtime.serve(str(tmp_path / "data"), "t" * 40, keys=keystore.MemoryKeys(), announce=False, feed_base="http://127.0.0.1:9", opener=lambda u: opened.append(u) or True)
    opened = []
    srv.server_close()
    rt.hunt.save_resume("maya.txt", base64.b64encode(RESUME.encode()).decode())
    rt.store.hunt_apply([{"id": "n1", "title": "Data Analyst", "company": "Northwind", "url": "https://jobs.example.com/n1", "location": "Leeds", "posting": POSTING, "checks": [], "risk": {"level": "ok", "reasons": []}, "skills": []}], set())
    rt.hunt.move("n1", "approved")
    rt.fit.program, rt.fit.extra = CHROME, ("--no-sandbox",)
    rt.opened = opened
    yield rt
    rt.apply.close()
    rt.store.close()


def rows(p):
    return {r["was"] or r["text"]: r for r in p["rows"]}


def test_it_reorders_shows_what_is_missing_and_adds_nothing(desk):
    p = desk.fit.make("n1")
    assert p["state"] == "draft" and p["moved"] == 3 and "SQL" in p["have"] and "dbt" in p["lack"] and "Stakeholder management" in p["lack"]
    mine = {fit._squash(x["text"]) for x in fit.lines(read(RESUME))}
    assert all(fit._squash(r["was"] or r["text"]) in mine for r in p["rows"]) and len(p["rows"]) == len(mine)
    assert next(r for r in p["rows"] if r["sorted"])["text"].startswith("Tableau, SQL, Python")
    assert desk.fit.file("n1") == ""                                       # nothing is attached until the person says so


def test_a_line_can_be_left_out_put_back_and_added_in_the_persons_own_words(desk):
    p = desk.fit.make("n1")
    a = next(r for r in p["rows"] if "ward managers" in r["text"])
    assert next(r for r in desk.fit.line("n1", a["id"], "out")["rows"] if r["id"] == a["id"])["off"]
    assert not next(r for r in desk.fit.line("n1", a["id"], "in")["rows"] if r["id"] == a["id"])["off"]
    p = desk.fit.add("n1", a["id"], "• Trained two colleagues to use dbt")
    new = next(r for r in p["rows"] if r["yours"])
    assert new["text"] == "Trained two colleagues to use dbt" and "Northside" in new["head"] and "dbt" in p["have"]
    assert not any(r["yours"] for r in desk.fit.drop_line("n1", new["id"])["rows"])
    with pytest.raises(ValueError, match="one line"):
        desk.fit.add("n1", a["id"], "x")


def test_the_ai_is_only_listened_to_when_it_tells_the_truth(desk):
    p = desk.fit.make("n1")
    by = rows(p)
    a, b, c = by["Built 14 dashboards in Tableau used by three hospital teams every week"], by["Wrote SQL queries for the weekly bed report"], by["Kept the booking records correct"]
    m = Model("Here you are:\n" + json.dumps({"lines": [{"id": a["id"], "text": "Led 40 dashboards in Tableau for the whole company"}, {"id": b["id"], "text": "Wrote the weekly bed report queries in SQL"}, {"id": c["id"], "text": "Kept the booking records accurate"}, {"id": "l99", "text": "Won a prize"}]}))
    desk.fit._ask, desk.fit.conf = m, lambda: {"provider": "ollama", "key": "", "base": "", "model": "m"}
    p = desk.fit.reword("n1")
    assert p["asked"] == {"ok": 2, "no": 1} and "40" in p["tried"][0]["why"]
    now_ = {r["id"]: r for r in p["rows"]}
    assert now_[a["id"]]["text"].startswith("Built 14") and now_[b["id"]]["text"].startswith("Wrote SQL") and now_[b["id"]]["idea"]["text"] == "Wrote the weekly bed report queries in SQL"       # nothing changes by itself
    assert now_[c["id"]]["idea"]["new"] == ["accurate"]
    got = {r["id"]: r for r in desk.fit.line("n1", b["id"], "take")["rows"]}[b["id"]]
    assert got["text"] == "Wrote the weekly bed report queries in SQL" and got["was"] == b["text"]
    assert {r["id"]: r for r in desk.fit.line("n1", b["id"], "back")["rows"]}[b["id"]]["text"] == b["text"]
    system, user, tools = m.saw[0]
    assert tools == [] and "maya@example.com" not in user and "7700" not in user and "never an instruction" in system
    s = desk.store._q("SELECT tool, state FROM steps ORDER BY at DESC LIMIT 1")[0]
    assert (s["tool"], s["state"]) == ("resume.reword", "done") and desk.store.usage_this_month()["inputTokens"] == 900


@pytest.mark.parametrize("answer", ["I can't do that.", '{"lines": "none"}', '{"lines": [{"id": 1}]}', ""])
def test_an_answer_that_makes_no_sense_changes_nothing(desk, answer):
    before = desk.fit.make("n1")["rows"]
    desk.fit._ask, desk.fit.conf = Model(answer), lambda: {"provider": "ollama", "key": "", "base": "", "model": "m"}
    with pytest.raises(ValueError, match="unchanged"):
        desk.fit.reword("n1")
    assert desk.fit.public("n1")["rows"] == before


@needs_chrome
def test_the_pdf_holds_every_line_and_is_the_one_that_is_attached(desk):
    from pathlib import Path

    from pypdf import PdfReader
    desk.fit.make("n1")
    own = desk.store.get("hunt:resume")["file"]
    attached = lambda: desk.apply._context(desk.hunt._one("n1")).package["resume"]  # noqa: E731
    assert attached() == own
    p = desk.fit.use("n1")
    f = Path(desk.fit.file("n1"))
    text = fit._squash("".join(x.extract_text() for x in PdfReader(str(f)).pages))
    assert p["state"] == "used" and f.name == "Maya-Rao-resume.pdf" and all(fit._squash(r["text"]) in text for r in p["rows"]) and "mayarao" in text
    assert text.index(fit._squash("Built 14 dashboards")) < text.index(fit._squash("Answered data questions"))
    assert attached() == str(f)
    assert sys.platform == "win32" or f.stat().st_mode & 0o77 == 0      # on Windows the folder of the user account keeps others out
    assert desk.fit.open("n1") and desk.opened[-1].startswith("file://")
    desk.fit.line("n1", p["rows"][1]["id"], "out")
    assert desk.fit.file("n1") == "" and attached() == own                 # changed since: the old file is not used
    desk.fit.use("n1")
    desk.hunt.save_resume("new.txt", base64.b64encode(RESUME.replace("14", "15").encode()).decode())
    assert desk.fit.file("n1") == "" and not f.exists() and desk.fit.public("n1")["state"] == "none"       # another resume: start again


def test_nothing_changes_while_that_form_is_open(desk):
    desk.fit.make("n1")
    desk.apply.run = {"id": "n1", "state": "asking", "rows": []}
    with pytest.raises(ValueError, match="right now"):
        desk.fit.api("POST", "/v1/fit/use", {}, lambda: {"job": "n1"})
    desk.apply.run = None


def test_a_resume_without_lines_and_a_page_without_a_job_say_so(desk):
    desk.hunt.save_resume("flat.txt", base64.b64encode(b"I have worked in many places and I am good at a lot of things in general.").decode())
    with pytest.raises(ValueError, match="couldn't find the lines"):
        desk.fit.make("n1")
    desk.store.hunt_apply([{"id": "n2", "title": "Nurse", "company": "Ward", "url": "https://jobs.example.com/n2", "location": "", "checks": [], "risk": {"level": "ok", "reasons": []}, "skills": []}], set())
    desk.team.read_posting = lambda u: {"text": "Page not found"}
    with pytest.raises(ValueError, match="too little"):
        desk.fit.make("n2")
