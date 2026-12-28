"""Resolve application-form fields to answers, with a confidence for each.

An answer is given by the person, or it is a question for the person. Nothing
here turns a missing answer into a "no".

Work permission, sponsorship and visas are answered only from what the person
checked for that country (`[work_rights.US]` in the profile), or from an answer
to that exact question they checked (`checked` in the package). An unclear
question, an unclear country or an unclear list of choices goes to the person.
Diversity questions use only what they chose; consent is always theirs to give.

Confidence levels
  high      copied from the profile or package (your words), or checked by you
  medium    derived: years of a skill from the brain, a fuzzy option match,
            a reworded question matched to a package answer. You look before it is sent
  escalate  needs you: sensitive data, essays nobody wrote yet, unclear legal questions
  skip      optional field with no good answer; left blank
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import brain as brain_mod
from .. import countries
from ..textutil import norm

HIGH, MEDIUM, ESCALATE, SKIP = "high", "medium", "escalate", "skip"

_DECLINE = re.compile(r"decline|prefer not|don.?t wish|do not wish|not to (say|disclose|answer|self)|rather not|i don.?t want", re.I)
_YES = re.compile(r"^(yes|y|true|i do|i am|i will|i have|i can|agree|i agree)\b", re.I)
_NO = re.compile(r"^(no|n|false|i don.?t|i do not|i am not|i will not|i won.?t|i cannot|i can.?t)\b", re.I)
_NEVER_AUTOFILL = re.compile(
    r"aadha?a?r|\bpan\b|passport|social security|\bssn\b|national insurance|\bnin\b|\bni (number|no)\b|\bpps(n| number)?\b|\bbsn\b|national id|tax id|tax(payer)? (identification|file) number|"
    r"bank (account|details)|account (number|no)\b|\biban\b|\bifsc\b|sort code|routing number|credit card|debit card|card number|\bcvv\b|"
    r"date of birth|\bdob\b|birth ?da(y|te)|place of birth|when were you born|"
    r"pass(word|code|phrase)|\botp\b|one[- ]?time (pass|code|pin)|(verification|security|authentication|access|confirmation) (code|question|pin)|code (we|you were) (just )?sent|mother.?s maiden|"
    r"driv(er|ing).{0,3} licen[cs]e (number|no)|driver.?s licen|(visa|permit|brp|sevis|alien|uscis|receipt) (registration )?(number|no)\b|share code|\ba-number\b",
    re.I,
)
# Typing a name can be a signature. Like a tick box, that is the person's to give.
_SIGN = re.compile(r"\b(by|when) (typing|entering|providing|signing)\b.{0,80}\b(agree|certify|acknowledge|consent|confirm|bound|accept)|e-?signature|electronic(ally)? sign|\bsignature\b|arbitration", re.I)
# Questions only the person can answer about themselves. Never matched by similar wording.
_RIGHTS = re.compile(r"sponsor|\bvisas?\b|immigration|work(ing)? (permit|authori[sz]ation|eligibility)|citizen|permanent residen|green card|\bh-?1b\b|\bopt\b(?![- ]?(in|out))|"
                     r"(authori[sz]ed|eligible|entitled|permitted|allowed|right|legally).{0,40}\bwork\b", re.I)
_DIVERSITY = re.compile(r"\bgender\b|\bsex\b|pronoun|\brac(e|ial)\b|ethnic|veteran|disabilit|sexual orientation|transgender|hispanic|latin[oax]\b|\bcaste\b|religio", re.I)
_CONSENT = re.compile(r"consent|privacy|data (processing|protection)|acknowledg|\bi (agree|accept|confirm|understand|certify|declare|authori[sz]e)\b|terms (and|of|&)", re.I)

_NEGATED = re.compile(r"\b(not|don.?t|won.?t|no longer|never)\b", re.I)
_PERMITTED = re.compile(r"(authori[sz]ed|eligible|entitled|permitted|allowed|right|legally).{0,40}\bwork\b", re.I)
_NEEDS = re.compile(r"\b(require|need)\b.{0,80}\bsponsor", re.I)


@dataclass
class Field:
    key: str
    label: str
    type: str = "text"  # text email tel url number textarea select radio checkbox file date
    required: bool = False
    options: list[str] = field(default_factory=list)
    name: str = ""


@dataclass
class Resolution:
    field: Field
    value: object
    confidence: str
    source: str
    reason: str = ""

    def to_dict(self) -> dict:
        return {"label": self.field.label, "type": self.field.type, "required": self.field.required,
                "value": self.value, "confidence": self.confidence, "source": self.source, "reason": self.reason}


@dataclass
class Context:
    profile: dict
    brain: dict = field(default_factory=dict)
    # {"resume": path, "cover_note": str, "answers": {question: answer}, "checked": [{question, answer, checked_on, country}]}
    # `answers` were written for this job. `checked` are the ones the person read and confirmed.
    package: dict = field(default_factory=dict)
    job: dict = field(default_factory=dict)

    @classmethod
    def load(cls, profile_path, brain_path=None, package: dict | None = None, job: dict | None = None) -> "Context":
        profile = tomllib.loads(Path(profile_path).read_text(encoding="utf-8"))
        b = brain_mod.load(brain_path) if brain_path and Path(brain_path).exists() else {}
        return cls(profile, b, package or {}, job or {})

    def p(self, dotted: str, default=None):
        cur = self.profile
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur


# ------------------------------------------------------------------ option matching

def _ranges(option: str) -> tuple[float, float] | None:
    o = option.lower()
    if re.search(r"immediate|right away|currently serving|(?<!\d)0 ?days", o):
        return (0, 0)
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", o)]
    if not nums:
        return None
    if re.search(r"less than|under|below|up to|<|or less|or fewer", o):
        return (0, nums[0] - (0 if re.search(r"up to|or less|or fewer", o) else 1e-9))
    if re.search(r"\+|more than|over|above|or more|>", o):
        return (nums[0] + (1e-9 if re.search(r"more than|over|above|>", o) else 0), float("inf"))
    if len(nums) >= 2:
        return (nums[0], nums[1])
    return (nums[0], nums[0])


def match_option(value, options: list[str]) -> tuple[str | None, str]:
    """Pick the option that says the same thing as `value`. Returns (option, confidence)."""
    if not options:
        return None, ESCALATE
    opts = [o for o in options if o and not re.fullmatch(r"(select|choose|please select|--+).*", o.strip(), re.I)]
    if isinstance(value, bool):
        rx = _YES if value else _NO
        hit = next((o for o in opts if rx.search(o.strip())), None)
        return (hit, HIGH) if hit else (None, ESCALATE)
    if value == "__decline__":
        hit = next((o for o in opts if _DECLINE.search(o)), None)
        return (hit, HIGH) if hit else (None, ESCALATE)
    if isinstance(value, (int, float)):
        for o in opts:
            r = _ranges(o)
            if r and r[0] <= value <= r[1]:
                return o, MEDIUM
        return None, ESCALATE
    v = norm(str(value))
    for o in opts:
        if norm(o) == v:
            return o, HIGH
    for o in opts:
        no = norm(o)
        if no and (no.startswith(v) or v.startswith(no)):
            return o, MEDIUM
    for o in opts:
        no = norm(o)
        if no and (v in no or no in v):
            return o, MEDIUM
    return None, ESCALATE


# ------------------------------------------------------------------ the rules

def _country(label: str, ctx: Context) -> str:
    """The one country a question is about: the one it names, else the one the job is in. "" when that isn't clear."""
    found = countries.named(label) or countries.resolve(str(ctx.job.get("location") or ""))
    return next(iter(found)) if len(found) == 1 else ""


def _rights(f: Field, ctx: Context):
    """Work permission and sponsorship, from what the person checked for this country. Everything unclear is theirs."""
    L = f.label
    code = _country(L, ctx)
    where = countries.name_of(code) if code else ""
    ask = lambda why: (None, ESCALATE, why)
    if not code:
        return ask("about work or visas, and the country isn't clear")
    mine = (ctx.p("work_rights") or {}).get(code) or {}
    may, needs = mine.get("authorized"), mine.get("needs_sponsorship")
    if not mine.get("checked_on") or not isinstance(may, bool) or not isinstance(needs, bool):
        return ask(f"you haven't checked your answers about work and visas for {where} yet")
    without = re.search(r"\bwithout\b.{0,60}\b(sponsor|visa)", L, re.I)
    if re.search(r"current (location|country)|where you (live|are)|\bremain\b", L, re.I) and not countries.named(L):
        return ask("about where you are now, which may not be where the job is")
    if _NEGATED.search(L) or re.search(r"\bany employer\b|citizen|permanent residen|green card", L, re.I):
        return ask("about work or visas, and worded so that only you can answer it")
    if _PERMITTED.search(L) and without:
        value = may and not needs
    elif _NEEDS.search(L) and not _PERMITTED.search(_NEEDS.sub("", L)) and not without:
        if needs and re.search(r"\b(currently|now|at this time|today)\b", L, re.I) and not re.search(r"future|later", L, re.I):
            return ask("it asks about today only, and what you checked covers now and later")
        value = needs
    elif _PERMITTED.search(L) and not re.search(r"sponsor|\bvisas?\b", L, re.I):
        value = may
    else:
        return ask("about work or visas, and worded so that only you can answer it")
    source = f"what you checked for {where} on {mine['checked_on']}"
    if f.type == "combobox":       # its choices can't be read before it is opened, so the person looks at what was picked
        return ("Yes" if value else "No", MEDIUM, source)
    if f.type not in ("select", "radio") or sum(bool(_YES.search(o.strip())) for o in f.options) != 1 or sum(bool(_NO.search(o.strip())) for o in f.options) != 1:
        return ask("about work or visas, and not a plain yes or no")
    return (value, HIGH, source)


def _checked(f: Field, ctx: Context):
    """An answer to this very question that the person confirmed, for this country if they said which."""
    q = norm(f.label)
    for c in ctx.package.get("checked") or []:
        if c.get("checked_on") and q and norm(str(c.get("question") or "")) == q and c.get("answer") not in (None, ""):
            if _RIGHTS.search(f.label) and (not c.get("country") or c["country"] != _country(f.label, ctx)):
                continue
            return (c["answer"], HIGH, f"you checked this on {c['checked_on']}")
    return None


def _flag(ctx: Context, key: str, value, conf: str = HIGH):
    """A yes or no from the profile, only when the profile has one."""
    return (None, ESCALATE, f"profile {key} is empty") if ctx.p(key) is None else (value, conf, f"profile {key}")


def _years_total(ctx: Context) -> float | None:
    months = ctx.p("work.total_experience_months")
    return None if months is None else round(months / 12, 1)


def _essay(f: Field) -> bool:
    """A question that wants sentences: a large box with more than a few words above it, or a long question in any box."""
    words = len(f.label.split())
    return words > 18 or (f.type == "textarea" and words > 6)


def _rule_based(f: Field, ctx: Context):
    """Return (value, confidence, source) or None if no rule applies."""
    L = f.label.lower()

    if _NEVER_AUTOFILL.search(L):
        return (None, ESCALATE, "sensitive: you enter this yourself")
    if _SIGN.search(f.label):
        return (None, ESCALATE, "a signature or an agreement: yours to give")

    if _RIGHTS.search(f.label):
        return _rights(f, ctx)

    if _DIVERSITY.search(f.label):
        key = next((k for k, rx in (("race", r"\brac(e|ial)\b|ethnic|hispanic|latin"), ("veteran", "veteran"), ("disability", "disabilit"),
                                    ("gender", r"^\W*(your |what is your )?(gender|sex)( identity)?\W*$")) if re.search(rx, L)), "other")
        v = ctx.p(f"eeo.{key}")
        if v in (None, "") or (key == "race" and v != "decline" and not re.search(r"\brace\b", L)):
            return (None, ESCALATE, "a question about you that is yours to answer or leave")
        return ("__decline__" if v == "decline" else v, HIGH, f"profile eeo.{key}")

    if _CONSENT.search(f.label) and f.type in ("checkbox", "select", "radio", "combobox"):
        return (None, ESCALATE, "agreeing to something is yours to do")

    if f.type == "file":
        if re.search(r"resume|cv|curriculum", L):
            r = ctx.package.get("resume")
            return (r, HIGH, "package resume") if r else (None, ESCALATE, "no tailored resume in the package")
        if re.search(r"cover", L):
            c = ctx.package.get("cover_letter_file")
            return (c, HIGH, "package cover letter") if c else None
        return None

    # A question to be answered in sentences is never a fact from the profile. On 28 December 2026 a real form asked about
    # "asynchronous processing (queues, batch jobs)" in a large box and got a graduation year, because of the word "batch".
    if _essay(f):
        note = ctx.package.get("cover_note") if re.search(r"cover (letter|note)|additional information|anything else", L) else None
        return (note, HIGH, "package cover note") if note else None

    if re.search(r"(12th|class ?12|xii|higher secondary)", L):
        return (ctx.p("education.class12"), HIGH, "profile education.class12")
    if re.search(r"(10th|class ?10|\bx\b|secondary school|sslc)", L):
        return (ctx.p("education.class10"), HIGH, "profile education.class10")

    simple = [] if f.type == "checkbox" else [
        (r"^\W*(current |home )?country\W*$|country of residence|country (do )?you (currently )?(live|reside)", "identity.country"),
        (r"^\W*(home |street |postal |mailing |current |residential )*address( \(?line 1\)?| 1)?\W*$", "identity.address"),
        (r"^\W*(post ?code|postal code|zip( ?code)?|zip ?/ ?postal code|zip or postal code|pin ?code)\W*$", "identity.postcode"),
        (r"^\W*(state|province|county|region|state ?/ ?province|state or province|state ?/ ?region)\W*$", "identity.state"),
        (r"\bfirst name\b|\bgiven name\b", "identity.first_name"),
        (r"\blast name\b|\bsurname\b|\bfamily name\b", "identity.last_name"),
        (r"^\s*(full |legal |your )?name\s*\*?\s*$|\bfull name\b", "identity.full_name"),
        (r"e-?mail", "identity.email"),
        (r"phone|mobile|contact number|whatsapp", "identity.phone"),
        (r"linkedin", "identity.linkedin"),
        (r"github", "identity.github"),
        (r"portfolio|personal (site|website)|^website|website url", "identity.portfolio"),
        (r"current (company|employer|organi[sz]ation)", "work.current_company"),
        (r"current (job )?(title|designation|role)", "work.current_title"),
        (r"college|university|institution|school name", "education.college"),
        (r"degree|highest (level of )?education|qualification", "education.degree"),
        (r"branch|major|field of study|specialization|stream", "education.branch"),
        (r"cgpa|\bgpa\b|aggregate|percentage|marks", "education.cgpa"),
        (r"how did you (hear|find|learn)|where did you (hear|find)|^source\b", "answers.how_heard"),
        (r"earliest (start|joining)|when can you (start|join)|availability to start|start date", "work.earliest_start"),
    ]
    for rx, key in simple:
        if re.search(rx, L):
            v = ctx.p(key)
            return (v, HIGH, f"profile {key}") if v not in (None, "") else (None, ESCALATE, f"profile {key} is empty")

    if re.search(r"graduat|year of passing|passing year|\bbatch\b(?! (jobs?|process|size|scripts?|files?)\b)", L):
        return (ctx.p("education.graduation_year"), HIGH, "profile education.graduation_year")
    if re.search(r"backlog", L):
        return _flag(ctx, "education.backlogs", bool(ctx.p("education.backlogs")))

    if re.search(r"(current|present|city|where).*(locat|based|live|reside)|^\s*(current )?(location|city)\b", L):
        parts = [ctx.p("identity.city"), ctx.p("identity.state"), ctx.p("identity.country")]
        return (", ".join(p for p in parts if p), HIGH, "profile identity.city/state/country")

    if re.search(r"(current|present).*(ctc|salary|compensation|pay)", L):
        v = ctx.p("work.current_ctc_lpa")
        return (f"{v} LPA" if f.type not in ("number",) else v, HIGH, "profile work.current_ctc_lpa") if v is not None else (None, ESCALATE, "current CTC not in profile")
    if re.search(r"expected.*(ctc|salary|compensation|pay)|salary expectation|desired (salary|compensation)", L):
        v = ctx.p("work.expected_ctc_lpa")
        return (f"{v} LPA" if f.type not in ("number",) else v, HIGH, "profile work.expected_ctc_lpa") if v is not None else (None, ESCALATE, "expected CTC not in profile")
    if re.search(r"notice period", L):
        v = ctx.p("work.notice_days")
        if v is None:
            return (None, ESCALATE, "notice period not in profile")
        return (v if f.type in ("select", "radio", "number") else f"{v} days", HIGH, "profile work.notice_days")

    if re.search(r"relocat", L):
        return _flag(ctx, "terms.relocate_within", bool(ctx.p("terms.relocate_within")), MEDIUM)
    if re.search(r"(us|est|pst|pacific|eastern|overlap|night|shift).*(hours|time ?zone|shift)|work in .* time ?zone", L):
        v = ctx.p("terms.us_hours")
        if v == "partly":
            return (None, ESCALATE, "profile says 'partly' for US hours; you decide per role")
        return _flag(ctx, "terms.us_hours", v == "yes")
    if re.search(r"internship", L) and re.search(r"open|willing|ok|interested", L):
        return _flag(ctx, "terms.open_to_internships", bool(ctx.p("terms.open_to_internships")))
    if re.search(r"language", L) and not re.search(r"programming|coding|script", L):
        return (", ".join(ctx.p("terms.languages", [])), HIGH, "profile terms.languages")

    m = re.search(r"(?:years?|how long)\b[^?]*?\b(?:with|in|using|of) ((?!experience\b)[a-z0-9+#./-]+(?: [a-z0-9+#./-]+){0,2})\s*\??\s*\*?$", L) \
        or re.search(r"years? of (?:professional |relevant |work |hands[- ]on |total )?experience", L)
    if m:
        skill = (m.group(1) or "").strip(" ?*.") if m.lastindex else ""
        if re.fullmatch(r"(professional |relevant |work |total )?experience|the (industry|field)|industry", skill):
            skill = ""
        if skill:
            yrs = brain_mod.skill_years(ctx.brain, skill) if ctx.brain else None
            if yrs is None:
                return (None, ESCALATE, f"no '{skill}' entry with years in your brain")
            return (yrs if f.type in ("number", "select", "radio") else f"{yrs:g}", MEDIUM, f"brain skill '{skill}'")
        yrs = _years_total(ctx)
        if yrs is None:
            return (None, ESCALATE, "total experience not in profile")
        return (yrs if f.type in ("number", "select", "radio") else f"{yrs:g}", HIGH, "profile work.total_experience_months")

    if re.search(r"currently employed|are you (currently )?working", L):
        return _flag(ctx, "work.status", ctx.p("work.status") == "working")

    if re.search(r"cover (letter|note)|additional information|anything else", L) and f.type in ("textarea", "text"):
        note = ctx.package.get("cover_note")
        if note:
            return (note, HIGH, "package cover note")
    return None


def _package_answer(f: Field, ctx: Context):
    answers = ctx.package.get("answers") or {}
    if not answers:
        return None
    q = norm(f.label)
    for k, v in answers.items():
        if norm(k) == q:
            return (v, HIGH, "package answer (exact question)")
    qt = set(q.split())
    best, score = None, 0.0
    for k, v in answers.items():
        kt = set(norm(k).split())
        if not kt or not qt:
            continue
        s = len(qt & kt) / len(qt | kt)
        if s > score:
            best, score = (k, v), s
    if best and score >= 0.6:
        return (best[1], MEDIUM, f"package answer for '{best[0]}' (similar question)")
    return None


def resolve(f: Field, ctx: Context) -> Resolution:
    sensitive = bool(_NEVER_AUTOFILL.search(f.label) or _SIGN.search(f.label))
    hit = (None if sensitive else _checked(f, ctx)) or _rule_based(f, ctx) or _package_answer(f, ctx)
    if hit is None:
        if f.required:
            kind = "an essay question nobody has answered yet" if f.type == "textarea" else "a question the profile doesn't cover"
            return Resolution(f, None, ESCALATE, "none", f"Required: {kind}.")
        return Resolution(f, None, SKIP, "none", "Optional and not covered; left blank.")
    value, conf, source = hit
    if conf != ESCALATE and value in (None, ""):
        conf, source = ESCALATE, f"{source} is empty"
    if conf == ESCALATE:   # a question about work or visas is never left blank quietly, even when the form lets you
        return Resolution(f, None, ESCALATE if f.required or sensitive or _RIGHTS.search(f.label) else SKIP, source, source)
    if f.type in ("select", "radio") and f.options:
        opt, oconf = match_option(value, f.options)
        if opt is None:
            return Resolution(f, None, ESCALATE if f.required or _RIGHTS.search(f.label) else SKIP, source, f"No option matches '{value}'.")
        conf = MEDIUM if MEDIUM in (conf, oconf) else conf
        return Resolution(f, opt, conf, source)
    if f.type == "checkbox":
        return Resolution(f, bool(value), conf, source)
    if value == "__decline__":
        value = "Prefer not to say"
    if isinstance(value, bool):
        value = "Yes" if value else "No"
    return Resolution(f, value, conf, source)


def resolve_all(fields: list[Field], ctx: Context) -> list[Resolution]:
    return [resolve(f, ctx) for f in fields]


def ready_to_submit(resolutions: list[Resolution]) -> tuple[bool, list[str]]:
    """Can this go out without a person looking? Only when every answer in it was given or checked by them.
    Returns (ok, what they need to look at)."""
    reasons = []
    for r in resolutions:
        if r.confidence == ESCALATE:
            reasons.append(f"'{r.field.label}': {r.reason or 'needs you'}")
        elif r.confidence == MEDIUM:
            reasons.append(f"'{r.field.label}': we worked out '{str(r.value)[:80]}' ({r.source}). Check it")
    return (not reasons, reasons)
