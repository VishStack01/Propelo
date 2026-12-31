import json
import tomllib
from pathlib import Path

import pytest

from propelo.apply.answers import ESCALATE, HIGH, MEDIUM, SKIP, Context, Field, match_option, ready_to_submit, resolve

ROOT = Path(__file__).parents[1]
PROFILE = tomllib.loads((ROOT / "config" / "profile.example.toml").read_text())
BRAIN = json.loads((ROOT / "brain" / "brain.example.json").read_text())


def ctx(**kw):
    return Context(PROFILE, BRAIN, kw.get("package", {}), kw.get("job", {"location": "Bengaluru", "region": "south-india"}))


def r(label, type="text", required=True, options=None, **kw):
    return resolve(Field("k", label, type, required, options or []), ctx(**kw))


def test_identity_fields():
    assert r("First Name").value == "Asha"
    assert r("Email").value == "asha@example.com"
    assert r("LinkedIn Profile").value.endswith("asha-example")
    assert r("Current location").value == "Bengaluru, Karnataka, India"


def test_eeo_declines():
    res = r("Gender", "select", options=["Select...", "Male", "Female", "Decline to self-identify"])
    assert res.value == "Decline to self-identify" and res.confidence == HIGH


YN = ["Yes", "No"]
NEED = "Will you now or in the future require visa sponsorship?"


def rights(**by_country):
    """The example person, with these answers about work and visas checked and nothing else."""
    p = json.loads(json.dumps(PROFILE, default=str))
    p.pop("work_rights", None)
    p["work_rights"] = by_country
    return p


def ask(profile, label, type="radio", options=YN, required=True, location="Austin, TX", **package):
    return resolve(Field("k", label, type, required, options or []), Context(profile, BRAIN, package, {"location": location}))


US = {"authorized": True, "needs_sponsorship": True, "checked_on": "2026-12-26"}   # a graduate on OPT
GB = {"authorized": True, "needs_sponsorship": False, "checked_on": "2026-12-26"}


def test_a_missing_answer_is_never_no():
    """The audit of 26 December: with nothing saved, "do you need sponsorship" went out as No, marked certain."""
    for profile in ({}, {"terms": {}}, {"terms": {"needs_sponsorship": False, "work_authorization": ["India"]}}, rights()):
        for label in (NEED, "Do you require sponsorship?", "Are you legally authorized to work in the United States?",
                      "Are you authorized to work in the US without sponsorship?", "What is your visa status?", "Are you a US citizen or permanent resident?"):
            for required in (True, False):
                got = ask(profile, label, required=required)
                assert (got.confidence, got.value) == (ESCALATE, None), (label, required, got)


def test_the_answer_belongs_to_the_country_and_must_be_checked():
    p = rights(US=US, GB=GB)
    assert ask(p, NEED).value == "Yes" and ask(p, NEED, location="London, UK").value == "No"
    assert ask(p, "Will you require sponsorship to work in the United Kingdom?").value == "No"      # the question's country wins
    assert ask(p, NEED, location="Dublin, Ireland").confidence == ESCALATE                          # nothing saved for Ireland
    assert ask(p, NEED, location="Remote").confidence == ESCALATE and ask(p, NEED, location="London, UK or New York, NY").confidence == ESCALATE
    unchecked = {k: v for k, v in US.items() if k != "checked_on"}
    assert ask(rights(US=unchecked), NEED).confidence == ESCALATE
    assert ask(rights(US={**US, "needs_sponsorship": "yes"}), NEED).confidence == ESCALATE           # only a plain yes or no counts


def test_needing_sponsorship_and_working_without_it_are_opposites():
    p = rights(US=US, GB=GB)
    for label in ("Are you authorized to work in the US without sponsorship?", "Can you legally work in the United States without visa sponsorship now or in the future?"):
        assert ask(p, label).value == "No", label
    assert ask(p, "Are you eligible to work in the UK without sponsorship?").value == "Yes"
    assert ask(p, "Are you legally authorized to work in the United States?").value == "Yes"


def test_unclear_work_and_visa_questions_always_ask():
    p = rights(US=US)
    for label in ("I do not require sponsorship to work in the US", "Do you currently require visa sponsorship?", "Which visa do you hold?",
                  "Are you authorized to work in the US and will you require sponsorship?", "Are you authorized to work in the US for any employer?",
                  "Are you a US citizen?"):
        assert ask(p, label).confidence == ESCALATE, label
    assert ask(p, NEED, options=["Yes, now", "Yes, in the future", "No"]).confidence == ESCALATE    # two kinds of yes
    assert ask(p, NEED, "textarea", None).confidence == ESCALATE
    assert ask(p, NEED, "checkbox", None).confidence == ESCALATE
    assert ask(p, NEED, "combobox", None).confidence == MEDIUM and ask(p, NEED, "combobox", None).value == "Yes"


def test_questions_about_where_you_are_now():
    """From a real form: the job is in the US and the person may be anywhere."""
    q = "Will you now or in the future require sponsorship for a visa to remain in your current location?*"
    assert ask(rights(US=US), q).confidence == ESCALATE
    got = ask({"identity": {"country": "India"}}, "What is your current country of residence?*", "select", ["Germany +49", "India +91", "Indonesia"])
    assert got.value == "India +91" and got.confidence == MEDIUM


def test_only_your_own_checked_answer_settles_a_question_about_you():
    q = "Which visa do you hold?"
    p = rights(US=US)
    assert ask(p, q, "text", None, answers={q: "F-1 OPT"}).confidence == ESCALATE                    # written for the job, not checked by you
    done = [{"question": q, "country": "US", "answer": "F-1 OPT", "checked_on": "2026-12-26"}]
    got = ask(p, q, "text", None, checked=done)
    assert got.value == "F-1 OPT" and got.confidence == HIGH
    assert ask(p, q, "text", None, location="London, UK", checked=done).confidence == ESCALATE       # another country
    assert ask(p, "Which visa do you hold now?", "text", None, checked=done).confidence == ESCALATE  # nearly the same isn't the same


def test_diversity_and_consent_are_yours():
    options = ["Woman", "Man", "Prefer not to say"]
    assert ask({}, "Gender", "select", options).confidence == ESCALATE                                # you never chose, so it asks
    assert ask({}, "Gender", "select", options, required=False).confidence == SKIP                    # optional: left blank
    assert ask({"eeo": {"gender": "decline"}}, "Gender", "select", options).value == "Prefer not to say"
    assert ask({"eeo": {"gender": "Woman"}}, "What is your sexual orientation?", "text", None).confidence == ESCALATE
    yes = {"policy": {"auto_acknowledge_privacy_notice": True}}
    assert ask(yes, "I agree to the privacy policy", "checkbox", None).confidence == ESCALATE
    assert ask(yes, "I certify that everything above is true", "select", YN).confidence == ESCALATE


def test_nothing_saved_is_a_question_not_an_answer():
    for label in ("Do you have any active backlogs?", "Are you open to an internship?", "Are you willing to relocate?", "Are you currently employed?",
                  "Can you work US hours?", "Year of graduation", "12th percentage", "Where are you located?"):
        assert ask({}, label).confidence == ESCALATE and ask({}, label, "text", None).confidence == ESCALATE, label
    assert ask({"terms": {"languages": ["English"]}}, "Which programming language do you know best?", "text", None).confidence == ESCALATE


def test_numeric_option_ranges():
    assert match_option(30, ["Immediately", "15 days or less", "16-30 days", "More than 30 days"])[0] == "16-30 days"
    assert r("Notice period", "select", options=["Immediate", "Up to 30 days", "31-60 days"]).value == "Up to 30 days"
    assert r("Years of experience with Python", "select", options=["Less than 1 year", "1-3 years", "3+ years"]).value == "1-3 years"


def test_skill_years_from_brain_is_medium():
    res = r("How many years of experience do you have with RAG?", "number")
    assert res.value == 1 and res.confidence == MEDIUM


def test_sensitive_fields_never_autofilled():
    for label in ("Aadhaar number", "Date of Birth", "PAN"):
        assert r(label).confidence == ESCALATE


def test_essays_escalate_unless_packaged():
    q = "Why do you want to work at Demo Co?"
    assert r(q, "textarea").confidence == ESCALATE
    pkg = {"answers": {"Why do you want to work at Demo Co?": "Because ..."}}
    assert r(q, "textarea", package=pkg).confidence == HIGH
    assert r("Why do you want to join Demo Co?", "textarea", package=pkg).confidence == MEDIUM


def test_optional_unknown_is_skipped():
    assert r("Favourite colour", required=False).confidence == SKIP


def test_privacy_ack_respects_policy():
    assert r("I acknowledge the privacy notice", "checkbox").confidence == ESCALATE


def test_ready_to_submit():
    c = ctx()
    fields = [Field("a", "First Name", required=True), Field("b", "Why us?", "textarea", True)]
    ok, reasons = ready_to_submit([resolve(f, c) for f in fields])
    assert not ok and "Why us?" in reasons[0]


def test_an_uncertain_answer_stops_automatic_sending():
    """Required or not: if it was worked out rather than given, a person looks first."""
    c, rag = ctx(), "How many years of experience do you have with RAG?"
    for required in (True, False):
        got = resolve(Field("a", rag, "number", required), c)
        ok, reasons = ready_to_submit([got])
        assert got.confidence == MEDIUM and not ok and "RAG" in reasons[0]
    seen = ctx(package={"checked": [{"question": rag, "answer": 1, "checked_on": "2026-12-26"}]})
    assert ready_to_submit([resolve(Field("a", rag, "number", True), seen)]) == (True, [])


def test_private_things_are_recognised_and_ordinary_questions_are_not_mistaken_for_them():
    from propelo.apply.answers import _NEVER_AUTOFILL, _SIGN
    for q in ("National Insurance Number", "PPS number", "BSN", "Tax File Number", "Sort code", "IBAN", "One-time passcode", "Verification code", "Security question", "Mother's maiden name", "Birthday", "Birth date",
              "Visa number", "BRP number", "Right to work share code", "Driving licence number", "Alien registration number"):
        assert _NEVER_AUTOFILL.search(q), q
    for q in ("Are you available for one-time travel?", "Do you need visa sponsorship?", "Security clearance level", "Experience with authentication systems", "Phone number", "How many people have you managed?",
              "Do you have a driving licence?", "What does your birthplace mean to you?", "Which codebases have you worked on?", "Account management experience", "Describe your access control work"):
        assert not _NEVER_AUTOFILL.search(q), q
    assert _SIGN.search("By typing your name you agree to be bound by the terms") and _SIGN.search("Electronic signature") and not _SIGN.search("By when can you start?")


@pytest.mark.parametrize("label, kind, answered", [
    ("Do you have hands-on experience designing and running production backend systems using TypeScript/Node.js and Python, including asynchronous processing (queues, batch jobs), CI/CD, and cloud infrastructure?", "textarea", False),
    ("Tell us about a time you moved a team from email to a shared phone line", "textarea", False),
    ("Which batch jobs have you run?", "text", False),
    ("Graduation year", "text", True), ("Batch", "text", True), ("Year of passing", "text", True)])
def test_a_question_that_wants_sentences_is_never_answered_with_a_fact(label, kind, answered):
    """28 December 2026: a real form asked about "batch jobs" in a large box, and got the year the person graduates."""
    ctx = Context({"identity": {"email": "a@example.com", "phone": "+44 7700 900123"}, "education": {"graduation_year": "2026"}}, {}, {}, {})
    got = resolve(Field("k", label, kind, True, []), ctx)
    assert (got.value == "2026") is answered and (answered or got.confidence == ESCALATE)
