"""Reading a posting in full, on the day, before anything is opened: who may apply, in the employer's own words.

The hourly scan already judged the job once. Postings change, and a wrong application costs the person a day and the
employer a minute, so the whole text is read again. A rule may only say no with a sentence from this posting. The other
sentences about who can apply are shown as they are, for the person to judge.
"""

from __future__ import annotations

import re

from .. import gates, jd
from ..models import Job
from ..sources.http import FetchError
from ..textutil import norm
from .store import now

ASKED = ("Experience", "Location", "Work authorization", "Language", "Visa sponsorship")
WORDS = 60                                  # fewer than this is a menu or an empty page, not a posting
_MUST = r"(must|need to|required?|requires|requirement|only|have to|should|cannot|can't|unable to|not able to|eligible|authori[sz]ed|authori[sz]ation|open to|based in|located in|resid(e|ing|ents?))"
_WHO = re.compile(r"\b(visas?|sponsor(ship|ing|s|ed)?|right to work|work permit|authori[sz]ed to work|work authori[sz]ation|citizen(s|ship)?|permanent residents?|green card|security clearance|time ?zones?|(EST|PST|CET|GMT|UTC)\b.{0,20}(hours|overlap)|"
                  r"relocat(e|ion)|on-?site|days (a|per) week in|based in|located in|resid(e|ing|ents?) in|countr(y|ies)|nationals?)\b", re.I)
_CAN = re.compile(r"\b" + _MUST + r"\b", re.I)
_EQUAL = re.compile(r"\b(regardless|equal opportunit|without regard|discriminat|protected (class|characteristic|veteran)|affirmative action|accommodation|national origin|cookies?|privacy)\b", re.I)


def said(text: str) -> list[str]:
    """The sentences about who can apply, at most five, each as written."""
    out = []
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])|\n+", text):
        s = re.sub(r"\s+", " ", s).strip(" \t•-*·")
        if 15 < len(s) <= 400 and _WHO.search(s) and _CAN.search(s) and not _EQUAL.search(s) and s not in out:
            out.append(s)
    return out[:5]


def read_today(job: dict, settings, fetch=jd.fetch) -> dict:
    """What the posting says now. `state`: fits, no (a sentence rules this person out), gone, or unread."""
    out = {"at": now(), "state": "unread", "no": [], "said": [], "text": ""}
    try:
        text = fetch(job["url"])["text"]
    except FetchError as e:
        return {**out, "state": "gone"} if e.status in (404, 410) else out
    except Exception:  # noqa: BLE001 - a page that can't be read is only that; the application can still go on
        return out
    if len(text.split()) < WORDS:
        return out
    j = Job(company=job["company"], title=job["title"], url=job["url"], source=job.get("source", ""), location=job.get("location", ""), work_mode=job.get("workMode", ""), description=text, salary_text=job.get("salary", ""), posted_at=job.get("postedAt", ""))
    whole, checks = norm(text), gates.evaluate(j, settings).checks
    if shut := next((c for c in checks if c.gate == "Open" and not c.passed and c.quote and norm(c.quote.strip(" .…")) in whole), None):
        return {**out, "state": "gone", "said": [shut.quote], "text": text}
    no = [{"what": c.gate, "why": c.value, "quote": c.quote} for c in checks if c.gate in ASKED and not c.passed and c.quote and norm(c.quote.strip(" .…")) in whole]
    no = [n for i, n in enumerate(no) if n["quote"] not in [x["quote"] for x in no[:i]]]          # one sentence is one reason
    return {**out, "state": "no" if no else "fits", "no": no, "said": [s for s in said(text) if not any(norm(s) == norm(n["quote"]) for n in no)], "text": text}
