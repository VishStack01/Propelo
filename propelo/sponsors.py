"""Visa sponsorship: what the posting says, and (UK) whether the employer can sponsor at all.

Three independent facts, each with its evidence:

- `sponsorship(text)`: the posting's own words. "offers" when it says it sponsors visas, "no" when it
  says it can't, "" when it says nothing (shown as "unclear", never guessed).
- `UkRegister`: the Home Office register of licensed sponsors (Skilled Worker route), a public CSV
  published daily at https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers.
  An employer missing from it cannot sponsor a Skilled Worker visa today, whatever the posting says.
- `uk_salary_line(text)`: an annual salary in pounds stated in the posting, against the Skilled
  Worker floors (general and new entrant). The floors only; the occupation's own going rate also
  applies and is not checked here.
- `ie_salary_line(text)` and `nl_salary_line(text)`: the same for Ireland's employment permits
  (Critical Skills and General, with the lower figures for recent graduates) and the Netherlands'
  highly skilled migrant permit (30 and over, under 30, and the reduced criterion).
"""

from __future__ import annotations

import csv
import io
import re
import urllib.request
from pathlib import Path

from .textutil import quote_around

# ---------------------------------------------------------------- what the posting says

_NO = re.compile(
    r"\b(?:not|no|unable to|cannot|can't|won't|will not|do not|does not|don't|doesn't|are not able to|is not able to)\s+"
    r"(?:currently\s+|be able to\s+)?(?:provide|offer|support|sponsor|consider)?\s*(?:candidates who require\s+)?(?:any\s+)?"
    r"(?:visa|work permit|employment|immigration|h-?1b)?\s*sponsor(?:ship|ing)?\b"
    r"|\bwithout (?:the need for |requiring |needing )?(?:current or future |now or in the future )?(?:visa |employer |immigration )?sponsorship\b"
    r"|\bsponsorship (?:is |will )?not (?:be )?(?:available|offered|provided|possible)\b"
    r"|\bno (?:visa |immigration )?sponsorship\b|\bunable to sponsor\b",
    re.I)

_OFFERS = re.compile(
    r"\b(?:visa|work permit|immigration|skilled worker(?: visa)?|h-?1b|tier 2) sponsorship (?:is |can be |will be )?"
    r"(?:available|offered|provided|possible|supported)\b"
    r"|\bwe (?:can|will|are able to|do|happily|offer to|are happy to|are open to) (?:provide |offer |support )?(?:visa |work permit |skilled worker )?sponsor(?:ship)?\b"
    r"|\b(?:we )?(?:offer|provide|support) (?:visa|work permit|skilled worker visa|h-?1b|immigration) sponsorship\b"
    r"|\bsponsorship (?:is )?available\b|\bopen to sponsoring\b|\bvisa sponsorship (?:and|&) relocation\b"
    r"|\brelocation (?:and|&) visa (?:sponsorship|support)\b|\bwill sponsor (?:a |the |your )?(?:visa|work permit)\b",
    re.I)


# The same in the words of Australia, Germany and Italy, and for postings written in German, Italian, French, Spanish or Dutch.
# A visa's name alone is no offer ("applicants on a 482 visa may apply"), so each needs a word of giving beside it.
_ROUTE = (r"(?:(?:subclass|visa|sc)\s*(?:482|186|494)(?:\s*visa)?|(?:482|186|494)\s*(?:tss\s*)?visa|skills in demand(?:\s*\(?(?:sid|subclass 482|482)\)?)?(?:\s*visa)?|"
          r"(?:eu |germany'?s? )?blue card|blaue karte(?: eu)?|carta blu(?: ue)?|nulla osta|critical skills (?:employment )?permit|highly skilled migrant(?: visa| permit)?|kennismigrant\w*)")
_OFFERS_MORE = re.compile(
    rf"\b{_ROUTE} (?:sponsorship|nomination) (?:is |can be |may be |will be )?(?:available|offered|provided|possible|considered|on offer)\b"
    rf"|\b(?:we (?:can |will |do |also )?(?:offer|provide|sponsor|support|arrange)|(?:offer|provid|sponsor|support|arrang)ing) (?:you with |an? |the |your |for an? )?{_ROUTE}\b"
    rf"|\b(?:sponsorship|support|assistance|help) (?:for|with|in obtaining|to obtain|to get|through) (?:an? |the |your )?{_ROUTE}\b"
    r"|\bemployer[- ]sponsored visa (?:is )?(?:available|offered|provided)\b"
    r"|\b(?:unterst(?:ü|ue)tz\w+|hilfe|hilf\w*) (?:\w+ ){0,3}(?:bei|beim|mit) (?:\w+ ){0,3}(?:visum|visa|blauen? karte|arbeitserlaubnis|aufenthaltstitel)\w*"
    r"|\bvisa[- ]?sponsoring (?:ist |wird )?(?:m(?:ö|oe)glich|angeboten|verf(?:ü|ue)gbar)\b"
    r"|\bsponsorizzazione (?:del |di un )?visto (?:disponibile|possibile|offerta)\b|\b(?:supporto|assistenza) (?:\w+ ){0,3}(?:per|con) (?:\w+ ){0,3}(?:visto|nulla osta|carta blu|permesso di soggiorno)\b"
    r"|\b(?:prise en charge|accompagnement) (?:\w+ ){0,3}(?:du|de votre|pour le|pour votre) visa\b"
    r"|\b(?:patrocinio|apoyo|ayuda) (?:\w+ ){0,2}(?:de|con|para) (?:\w+ ){0,2}visado\b"
    r"|\bvisumsponsoring (?:is )?(?:mogelijk|beschikbaar)\b",
    re.I)
_NO_MORE = re.compile(
    rf"\b{_ROUTE} (?:sponsorship|nomination) (?:is |will )?(?:not|un)\s?(?:be )?(?:available|offered|provided|possible|considered)\b"
    r"|\b(?:kein|keine|ohne) (?:visa|visum)\w*[- ]?(?:sponsoring|sponsorship|unterst(?:ü|ue)tzung)\b"
    r"|\bnon (?:offriamo|(?:è|e') (?:possibile|prevista)|possiamo offrire) (?:\w+ ){0,2}(?:sponsorizzazione|sponsorship)\b"
    r"|\b(?:must|need to|should) (?:already )?(?:have|hold|possess) (?:the |an |existing |current |full |valid |unrestricted |permanent )*(?:right to work|work(?:ing)? rights|work authori[sz]ation)[^.]{0,40}"
    r"\b(?:sponsorship (?:is )?not|no sponsorship|without sponsorship)\b"
    r"|\b(?:must be (?:an? )?|only |restricted to |open only to )(?:australian|new zealand|nz)(?: (?:or|and|/) (?:australian|new zealand|nz))? (?:citizens?|permanent residents?)(?: (?:or|and) permanent residents?)?(?: only)?\b",
    re.I)


# Roles a person on a student or work visa can't take whatever the sponsorship line says.
_CITIZENS = re.compile(
    r"\b(?:u\.?s\.? citizenship (?:is )?required|must be (?:a |an )?(?:u\.?s\.?|united states|american|british|uk|canadian|australian) citizens?\b"
    r"|(?:u\.?s\.?|united states) citizens? only|citizens? (?:or|and) (?:lawful )?permanent residents? only"
    r"|(?:active|current|secret|top[- ]secret|ts/sci|dod|government) (?:security )?clearance(?: (?:is )?(?:required|needed))?"
    r"|(?:obtain|hold|maintain|possess) (?:and maintain )?(?:a |an )?(?:u\.?s\.? )?(?:government |federal |dod )?security clearance"
    r"|(?:sc|dv) clearance|itar[- ](?:restricted|controlled|regulated)|u\.?s\.? persons? (?:only|as defined))\b", re.I)

# US student work permission. OPT and CPT in capitals only, so "opt in" and "opt for" never match.
_OPT_NO = re.compile(
    r"\b(?:not|no|unable to|cannot|can't|do not|does not|don't) (?:accept|consider|hire|support|eligible for|sponsor)[^.]{0,40}?\b(?-i:OPT|CPT)\b"
    r"|\b(?-i:OPT|CPT)(?:/(?-i:OPT|CPT))? (?:candidates |students )?(?:are |is )?not (?:accepted|eligible|considered|supported)"
    r"|\bno (?-i:OPT|CPT)\b", re.I)
_OPT_YES = re.compile(
    r"\b(?:(?-i:STEM[- ]OPT|OPT|CPT)(?:[/, ]+(?:and |or )?(?-i:STEM[- ]OPT|OPT|CPT))*) (?:candidates |students |holders )?(?:are )?(?:welcome|accepted|eligible|considered|encouraged|ok|okay)"
    r"|\b(?:accept|welcome|consider|open to|hire|hiring|support)s? (?:candidates |students )?(?:on |with )?(?-i:F-?1 )?(?-i:STEM[- ]OPT|OPT|CPT)\b"
    r"|\beligible for (?-i:STEM[- ]OPT|OPT|CPT)\b", re.I)
_EVERIFY = re.compile(r"\bE-?Verify\b")


def student_work(text: str) -> dict:
    """What a US posting says about F-1 students: {"opt": "yes"|"no", "optQuote"} and {"eVerify": True} when the
    employer says it uses E-Verify (the STEM OPT extension is only possible at E-Verify employers)."""
    text = text or ""
    out: dict = {}
    m = _OPT_NO.search(text)
    if m:
        out.update(opt="no", optQuote=quote_around(text, *m.span()))
    else:
        m = _OPT_YES.search(text)
        if m:
            out.update(opt="yes", optQuote=quote_around(text, *m.span()))
    if _EVERIFY.search(text):
        out["eVerify"] = True
    return out


def sponsorship(text: str) -> dict:
    """{"status": "offers"|"no", "quote"} from the posting's own words, or {} when it says nothing.
    A clear "no" wins over a hopeful line elsewhere: being wrong in that direction costs an applicant
    a wasted application, being wrong the other way costs them a visa."""
    text = text or ""
    m = _NO.search(text) or _NO_MORE.search(text)
    if m:
        return {"status": "no", "quote": quote_around(text, *m.span())}
    m = _CITIZENS.search(text)
    if m:
        return {"status": "no", "why": "citizens", "quote": quote_around(text, *m.span())}
    m = _OFFERS.search(text) or _OFFERS_MORE.search(text)
    if m:
        return {"status": "offers", "quote": quote_around(text, *m.span())}
    return {}


# ---------------------------------------------------------------- UK register of licensed sponsors

REGISTER_PAGE = "https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers"
_CSV_LINK = re.compile(r'href="(https://assets\.publishing\.service\.gov\.uk/[^"]+\.csv)"', re.I)

_SUFFIX = re.compile(
    r"\b(?:ltd|limited|plc|llp|llc|inc|incorporated|corp|corporation|co|company|group|holdings?|uk|u\.k\.|"
    r"gb|international|intl|the|and|services|technologies|technology|t/a|trading as)\b", re.I)


def name_key(name: str) -> str:
    """Company name without legal suffixes, punctuation or 'the', for matching a careers-page name
    ("Monzo") to a register name ("Monzo Bank Ltd" stays distinct from "Monzo"; see `match`)."""
    s = re.sub(r"\([^)]*\)", " ", (name or "").lower()).replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = _SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


class Register:
    """Employers on a government sponsor list, keyed by `name_key`."""

    def __init__(self) -> None:
        self.by_key: dict[str, dict] = {}
        self.by_first: dict[str, list[str]] = {}

    def add(self, name: str, **more) -> None:
        k = self.key(name)
        if k and k not in self.by_key:
            self.by_key[k] = {"name": name, **more}
            self.by_first.setdefault(k.split()[0], []).append(k)

    @staticmethod
    def key(name: str) -> str:
        return name_key(name)

    def __len__(self) -> int:
        return len(self.by_key)

    def match(self, company: str) -> dict | None:
        """The register entry for an employer, or None. Exact match on the cleaned name first; then a
        register name that is the company's name plus extra words ("Wise" -> "Wise Payments"), only when
        exactly one register entry starts that way, so a common word never matches a stranger."""
        k = self.key(company)
        if not k:
            return None
        if k in self.by_key:
            return {**self.by_key[k], "match": "exact"}
        if len(k) < 4:
            return None
        starts = [x for x in self.by_first.get(k.split()[0], []) if x.startswith(k + " ")]
        if len(starts) == 1:
            return {**self.by_key[starts[0]], "match": "prefix"}
        return None


class UkRegister(Register):
    """Skilled Worker sponsors from the Home Office CSV."""

    def __init__(self, rows: list[dict] | None = None):
        super().__init__()
        for r in rows or []:
            route = (r.get("Route") or "").strip()
            if route and "skilled worker" not in route.lower():
                continue
            name = (r.get("Organisation Name") or "").strip()
            self.add(name, town=(r.get("Town/City") or "").strip(), rating=(r.get("Type & Rating") or "").strip())

    @classmethod
    def from_csv(cls, path: str | Path) -> "UkRegister":
        p = Path(path)
        if not p.exists():
            return cls()
        text = p.read_bytes().decode("utf-8-sig", errors="replace")
        return cls(list(csv.DictReader(io.StringIO(text))))


def fetch_register(dest: str | Path, timeout: int = 60) -> int:
    """Download today's register CSV to `dest`. Returns the number of Skilled Worker sponsors, or
    raises OSError. Run daily; the file is public data (organisation names and towns)."""
    req = urllib.request.Request(REGISTER_PAGE, headers={"User-Agent": "careeros"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        page = r.read().decode("utf-8", errors="replace")
    m = _CSV_LINK.search(page)
    if not m:
        raise OSError("No CSV link on the register page")
    req = urllib.request.Request(m.group(1), headers={"User-Agent": "careeros"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(80 * 1024 * 1024)
    reg = UkRegister(list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace")))))
    if len(reg) < 1000:
        raise OSError(f"The register looks wrong ({len(reg)} sponsors); keeping the old file")
    Path(dest).write_bytes(raw)
    return len(reg)


# ---------------------------------------------------------------- Dutch register of recognised sponsors

NL_REGISTER_PAGE = "https://ind.nl/en/public-register-recognised-sponsors/public-register-work"
_NL_LEGAL = re.compile(r"\b(?:b\.?\s?v\.?|n\.?\s?v\.?|c\.?\s?v\.?|v\.?o\.?f\.?|stichting|holding|nederland|netherlands|europe|benelux)(?![a-z])", re.I)
_NL_ROW = re.compile(r"<tr[^>]*>\s*<t[dh][^>]*>([^<]*(?:<(?!/?t[rdh]\b)[^<]*)*)</t[dh]>\s*<t[dh][^>]*>\s*(\d{8})\s*</t[dh]>", re.I)
_NL_LINE = re.compile(r"^\s*(.{2,160}?)\s+(\d{8})\s*$")


class NlRegister(Register):
    """Employers the Dutch immigration service (IND) recognises as sponsors for work, including the highly
    skilled migrant route. Published monthly as a public list of organisation names and KVK numbers."""

    @staticmethod
    def key(name: str) -> str:
        return name_key(_NL_LEGAL.sub(" ", name or ""))

    @classmethod
    def from_csv(cls, path: str | Path) -> "NlRegister":
        reg, p = cls(), Path(path)
        if p.exists():
            for r in csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig", errors="replace"))):
                reg.add((r.get("name") or "").strip(), kvk=(r.get("kvk") or "").strip())
        return reg


def parse_nl_register(page: str) -> list[tuple[str, str]]:
    """(organisation, KVK number) pairs from the register page, whether it is a table or plain lines."""
    import html as _html
    rows = [(re.sub(r"<[^>]+>", " ", n), k) for n, k in _NL_ROW.findall(page)]
    if len(rows) < 100:
        plain = re.sub(r"<(?:br|/p|/li|/tr|/div)[^>]*>", "\n", page, flags=re.I)
        plain = re.sub(r"<[^>]+>", " ", plain)
        rows = [m.groups() for m in (_NL_LINE.match(x) for x in plain.splitlines()) if m]
    out, seen = [], set()
    for name, kvk in rows:
        name = re.sub(r"\s+", " ", _html.unescape(name)).strip()
        if name and kvk not in seen and not name.lower().startswith("organisation"):
            seen.add(kvk)
            out.append((name, kvk))
    return out


def fetch_nl_register(dest: str | Path, timeout: int = 90) -> int:
    """Download the IND register to `dest` as name,kvk. Returns the number of sponsors, or raises OSError."""
    req = urllib.request.Request(NL_REGISTER_PAGE, headers={"User-Agent": "propelo (+https://github.com/VishStack01/Propelo)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        page = r.read(40 * 1024 * 1024).decode("utf-8", errors="replace")
    rows = parse_nl_register(page)
    if len(rows) < 2000:
        raise OSError(f"The Dutch register looks wrong ({len(rows)} sponsors); keeping the old file")
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "kvk"])
        w.writerows(rows)
    return len(rows)


# ---------------------------------------------------------------- lists of employers that have sponsored (US, Canada, Ireland)

class CountRegister(Register):
    """Employers on a government list of visa approvals, with how many the list shows (see registers.py). Unlike a
    licence register, a missing name proves nothing, so only matches are ever reported."""

    @classmethod
    def from_csv(cls, path: str | Path) -> "CountRegister":
        reg, p = cls(), Path(path)
        if p.exists():
            for r in csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig", errors="replace"))):
                try:
                    n = int(r.get("n") or 0)
                except ValueError:
                    n = 0
                reg.add((r.get("name") or "").strip(), n=n)
        return reg


# (country code, key in a role's visa facts, file next to the feed)
COUNT_REGISTERS = (("US", "usLca", "us-sponsors.csv"), ("CA", "caLmia", "ca-sponsors.csv"), ("IE", "iePermits", "ie-sponsors.csv"))


def load_count_registers(feed_dir: str | Path) -> dict:
    return {key: CountRegister.from_csv(Path(feed_dir) / fname) for _, key, fname in COUNT_REGISTERS}


# ---------------------------------------------------------------- UK salary floors

# Skilled Worker minimums from 22 July 2025 (GOV.UK, "Skilled Worker visa: your job"). Check them
# yearly: they change with the immigration rules.
UK_GENERAL_FLOOR = 41_700
UK_NEW_ENTRANT_FLOOR = 33_400

_GBP = re.compile(r"£\s?(\d{2,3})(?:[,.](\d{3})|\s?(k)\b)(?:\s?(?:-|–|—|to)\s?£?\s?(\d{2,3})(?:[,.](\d{3})|\s?(k)\b))?", re.I)
_NOT_ANNUAL = re.compile(r"per (?:hour|day|month|week)|/\s?(?:hr|hour|day|month)|an hour|a day|daily rate|hourly", re.I)


def uk_salary_line(text: str) -> dict:
    """The top of the first annual £ salary in the text against the Skilled Worker floors:
    {"status": "general"|"new-entrant"|"below", "amount", "quote"}, or {} when no annual figure."""
    text = text or ""
    for m in _GBP.finditer(text):
        tail = text[m.end(): m.end() + 30]
        if _NOT_ANNUAL.search(tail):
            continue

        def val(a, b, k):
            return int(a) * 1000 if (k or b is None) else int(a + b)
        low = val(m.group(1), m.group(2), m.group(3))
        high = val(m.group(4), m.group(5), m.group(6)) if m.group(4) else low
        if not 10_000 <= high <= 1_000_000:
            continue
        status = "general" if high >= UK_GENERAL_FLOOR else "new-entrant" if high >= UK_NEW_ENTRANT_FLOOR else "below"
        return {"status": status, "amount": high, "quote": quote_around(text, *m.span())}
    return {}


# ---------------------------------------------------------------- Irish and Dutch salary floors

# Ireland's minimum annual remuneration for employment permits from 1 March 2026 (Department of Enterprise,
# "Employment Permits Minimum Annual Remuneration: outcome of the roadmap review", 2 December 2025). The graduate
# figures are for people within 12 months of a level 8 degree. Check them yearly.
IE_CSEP = 40_904            # Critical Skills Employment Permit, with a relevant degree
IE_CSEP_GRADUATE = 36_848   # Critical Skills, recent graduate
IE_GEP = 36_605             # General Employment Permit
IE_GEP_GRADUATE = 34_009    # General Employment Permit, recent Irish graduate
# The Netherlands' highly skilled migrant salary criteria for 2026, gross a month without holiday pay (IND, "Fees and
# required amounts for 2026 known"). Check them yearly.
NL_HSM_30 = 5_942
NL_HSM_UNDER_30 = 4_357
NL_HSM_REDUCED = 3_122      # the reduced criterion, for example after a Dutch degree or the orientation year

# Germany's EU Blue Card minimums for 2027, gross a year (Federal Ministry of the Interior, Federal Gazette BAnz AT 22.12.2026 B2:
# https://www.bundesanzeiger.de/pub/publication/A27XnceQ8Ml0GZYYyQ9). The lower one is for shortage occupations, people who finished
# their degree in the last three years and IT specialists without one. They change every January.
DE_BLUE_CARD = 53_100
DE_BLUE_CARD_LOWER = 48_108.60
# Italy's EU Blue Card: pay may not be below the average gross pay ISTAT reports, last stated as 36,278.51 euro a year by the region of
# Friuli Venezia Giulia (https://www.regione.fvg.it, "Carta blu UE", read 2 January 2027), nor below the job's collective agreement.
IT_BLUE_CARD = 36_278.51
# Australia, Skills in Demand visa (subclass 482), for nominations from 1 July 2026 to 30 June 2027, Australian dollars a year without super
# (Migration Regulations, F2026L00874). The market rate for the job applies as well. They change every July.
AU_CORE = 79_423
AU_SPECIALIST = 146_576

_EUR = re.compile(r"(?:€|\beur\b|\beuro?s?\b)\s?(\d{1,3}(?:[.,\s]\d{3})+|\d+)(?:[.,]-|[.,]00)?(\s?k\b)?"
                  r"(?:\s?(?:-|–|—|to|tot)\s?(?:€|eur\s?)?\s?(\d{1,3}(?:[.,\s]\d{3})+|\d+)(?:[.,]-|[.,]00)?(\s?k\b)?)?", re.I)
_MONTHLY = re.compile(r"per (?:month|maand)|/\s?(?:month|maand|mo)\b|a month|monthly|bruto per maand|p\.?m\.?\b|maandsalaris", re.I)
_NOT_PAY = re.compile(r"per (?:hour|uur|day|dag|week)|/\s?(?:hr|hour|uur|day|dag)\b|an hour|hourly|uurloon|daily rate", re.I)


# "€965 annual learning & development", "€50 monthly wellness allowance": money beside the pay, not the pay.
_EXTRA = re.compile(r"^\W*(?:(?:annual|yearly|monthly|per|a|each|year|month|gross|net|for|in|of|your|towards?)\W+){0,3}"
                    r"(?:learning|training|development|education|fitness|wellness|wellbeing|home[- ]office|equipment|travel|referral|sign(?:ing)?[- ]on|meal|food|lunch|mobility|commut\w+|"
                    r"holiday allowance|budget|allowance|stipend|voucher|credit|benefits?)\b", re.I)


def _euro(num: str, k: str | None) -> int:
    digits = re.sub(r"[.,\s]", "", num)
    return int(digits) * (1000 if k else 1)


def euro_salary(text: str) -> dict:
    """The first euro salary in the text: {"amount" (top of the range), "per": "year"|"month", "quote"}, or {}."""
    text = text or ""
    for m in _EUR.finditer(text):
        window = text[m.end(): m.end() + 40]
        if _NOT_PAY.search(window) or _EXTRA.match(text[m.end(): m.end() + 60]):
            continue
        high = _euro(m.group(3), m.group(4)) if m.group(3) else _euro(m.group(1), m.group(2))
        per = "month" if _MONTHLY.search(window) or _MONTHLY.search(text[max(0, m.start() - 30): m.start()]) else "year"
        if per == "year" and not 10_000 <= high <= 1_000_000:
            per = "month" if 800 <= high <= 25_000 else ""
        if per == "month" and not 800 <= high <= 25_000:
            continue
        if per:
            return {"amount": high, "per": per, "quote": quote_around(text, *m.span())}
    return {}


def ie_salary_line(text: str) -> dict:
    """An annual euro salary against Ireland's permit minimums: {"status", "amount", "quote"}, or {}. Status is
    "csep" (Critical Skills, if the job is on that list), "csep-graduate", "gep", "gep-graduate" or "below"."""
    sal = euro_salary(text)
    if not sal:
        return {}
    year = sal["amount"] * 12 if sal["per"] == "month" else sal["amount"]
    status = ("csep" if year >= IE_CSEP else "csep-graduate" if year >= IE_CSEP_GRADUATE else "gep" if year >= IE_GEP
              else "gep-graduate" if year >= IE_GEP_GRADUATE else "below")
    return {"status": status, "amount": year, "quote": sal["quote"]}


def nl_salary_line(text: str) -> dict:
    """A euro salary against the highly skilled migrant criteria, a month: {"status", "amount", "quote", "fromYear"}, or {}.
    Status is "30plus", "under30", "reduced" or "below". An annual figure is divided by 12, so it may include holiday pay."""
    sal = euro_salary(text)
    if not sal:
        return {}
    month = sal["amount"] if sal["per"] == "month" else round(sal["amount"] / 12)
    status = "30plus" if month >= NL_HSM_30 else "under30" if month >= NL_HSM_UNDER_30 else "reduced" if month >= NL_HSM_REDUCED else "below"
    return {"status": status, "amount": month, "quote": sal["quote"], "fromYear": sal["per"] == "year"}


def _year_euro(text: str) -> tuple[int, str]:
    sal = euro_salary(text)
    return (sal["amount"] * 12 if sal["per"] == "month" else sal["amount"], sal["quote"]) if sal else (0, "")


def de_salary_line(text: str) -> dict:
    """A euro salary against Germany's Blue Card minimums: {"status": "blue-card"|"lower"|"below", "amount" a year, "quote"}, or {}.
    "below" rules nothing out: a skilled worker's visa (section 18a or 18b) has no such minimum for most people under 45."""
    year, quote = _year_euro(text)
    return {"status": "blue-card" if year >= DE_BLUE_CARD else "lower" if year >= DE_BLUE_CARD_LOWER else "below", "amount": year, "quote": quote} if year else {}


def it_salary_line(text: str) -> dict:
    """A euro salary against Italy's Blue Card minimum: {"status": "blue-card"|"below", "amount" a year, "quote"}, or {}."""
    year, quote = _year_euro(text)
    return {"status": "blue-card" if year >= IT_BLUE_CARD else "below", "amount": year, "quote": quote} if year else {}


_AUD = re.compile(r"(?:\bAUD|\bA\$|\$)\s?(\d{2,3})(?:,(\d{3})|\s?(k)\b)(?:\.\d\d)?(?:\s?(?:-|–|—|to)\s?(?:AUD|A\$|\$)?\s?(\d{2,3})(?:,(\d{3})|\s?(k)\b))?", re.I)


def au_salary_line(text: str) -> dict:
    """An annual salary in dollars, for a role in Australia, against the Skills in Demand minimums:
    {"status": "specialist"|"core"|"below", "amount", "quote"}, or {} when no annual figure is stated."""
    text = text or ""
    for m in _AUD.finditer(text):
        if _NOT_ANNUAL.search(text[m.end(): m.end() + 30]) or not extract_pay_words(text, *m.span()):
            continue
        val = lambda a, b, k: int(a) * 1000 if (k or b is None) else int(a + b)  # noqa: E731
        high = val(m.group(4), m.group(5), m.group(6)) if m.group(4) else val(m.group(1), m.group(2), m.group(3))
        if 30_000 <= high <= 1_000_000:
            near = text[max(0, m.start() - 6): m.end() + 8]
            if re.search(r"\bUSD?\b", near) and not re.search(r"AUD|A\$", near):
                continue                                    # the range for the same role in the US
            status = "specialist" if high >= AU_SPECIALIST else "core" if high >= AU_CORE else "below"
            # A bare "$" may be US dollars, which are worth more: that can't show the pay is too low.
            if status == "below" and not re.search(r"AUD|A\$|\bsuper", text[max(0, m.start() - 40): m.end() + 60], re.I):
                return {}
            bare = not re.search(r"AUD|A\$", near)
            return {"status": status, "amount": high, "quote": quote_around(text, *m.span()), **({"bare": True} if bare else {})}
    return {}


def extract_pay_words(text: str, start: int, end: int) -> bool:
    """Is this sum the pay? "$50,000 in grants" and "a $120k budget" are not."""
    near = text[max(0, start - 60): end + 50]
    return len(text) < 60 or bool(re.search(r"salary|package|super(?:annuation)?\b|per annum|\bp\.?a\b|remuneration|\bpay\b|base\b|a year|per year|/\s?year|compensation", near, re.I))


# ---------------------------------------------------------------- one record

def visa_facts(company: str, location: str, text: str, salary_text: str = "", register: UkRegister | None = None,
               nl_register: "NlRegister | None" = None, counts: dict | None = None) -> dict:
    """Everything above for one role. Each country's checks run only for roles located there."""
    from . import countries
    out: dict = {}
    sp = sponsorship(text)
    if sp:
        out.update(sp)
    where = countries.resolve(location or "")
    if "US" in where:
        out.update(student_work(text))
    for code, key, _ in COUNT_REGISTERS:
        reg = (counts or {}).get(key)
        if code in where and reg is not None and len(reg):
            hit = reg.match(company)
            if hit:  # a match only: not being on these lists proves nothing
                out[key] = {"listed": True, "name": hit["name"], "n": hit.get("n", 0), "match": hit["match"]}
    if "NL" in where and nl_register is not None and len(nl_register):
        hit = nl_register.match(company)
        out["nlRegister"] = {"listed": bool(hit), **({"name": hit["name"], "match": hit["match"]} if hit else {})}
    if "NL" in where:
        line = nl_salary_line(salary_text) or nl_salary_line(text)
        if line:
            out["nlSalary"] = line
    if "IE" in where:
        line = ie_salary_line(salary_text) or ie_salary_line(text)
        if line:
            out["ieSalary"] = line
    for code, key, line_of in (("DE", "deSalary", de_salary_line), ("IT", "itSalary", it_salary_line), ("AU", "auSalary", au_salary_line)):
        if code in where:
            line = line_of(salary_text) or line_of(text)
            if line:
                out[key] = line
    if "GB" in where:
        out["uk"] = True
        if register is not None and len(register):
            hit = register.match(company)
            out["ukRegister"] = {"listed": bool(hit), **({"name": hit["name"], "rating": hit["rating"], "match": hit["match"]} if hit else {})}
        line = uk_salary_line(salary_text) or uk_salary_line(text)
        if line:
            out["ukSalary"] = line
    return out


def label(v: dict) -> str:
    """One line a person reads: what we know about sponsorship for this role."""
    if not v:
        return "Sponsorship: not stated"
    parts = []
    if v.get("status") == "offers":
        parts.append("Says it sponsors visas")
    elif v.get("status") == "no":
        parts.append("Says it cannot sponsor")
    else:
        parts.append("Sponsorship not stated")
    if v.get("status") == "no" and v.get("why") == "citizens":
        parts[-1] = "Citizens or cleared staff only"
    if v.get("opt"):
        parts.append("accepts OPT/CPT" if v["opt"] == "yes" else "does not take OPT/CPT")
    if v.get("eVerify"):
        parts.append("uses E-Verify")
    reg = v.get("ukRegister")
    if reg is not None:
        parts.append("on the UK sponsor register" if reg.get("listed") else "not on the UK sponsor register")
    if v.get("usLca"):
        parts.append(f"has sponsored H-1B workers ({v['usLca'].get('n', 0):,} certified applications in the latest US Department of Labor data)")
    if v.get("caLmia"):
        parts.append(f"was approved to hire foreign workers in Canada in the last year ({v['caLmia'].get('n', 0):,} positions with a positive LMIA)")
    if v.get("iePermits"):
        parts.append(f"was issued {v['iePermits'].get('n', 0):,} Irish employment permits this year")
    nl = v.get("nlRegister")
    if nl is not None:
        parts.append("a recognised sponsor in the Netherlands" if nl.get("listed") else "not on the Dutch register of recognised sponsors")
    sal = v.get("ukSalary")
    if sal:
        parts.append({"general": f"£{sal['amount']:,} meets the Skilled Worker floor",
                      "new-entrant": f"£{sal['amount']:,} meets only the lower rate for new entrants (under 26, or switching from a Student or Graduate visa)",
                      "below": f"£{sal['amount']:,} is below the Skilled Worker floors"}[sal["status"]])
    ie = v.get("ieSalary")
    if ie:
        parts.append({"csep": f"€{ie['amount']:,} a year meets the Critical Skills permit minimum, if the job is on that list",
                      "csep-graduate": f"€{ie['amount']:,} a year meets the Critical Skills minimum for recent graduates and the General permit minimum",
                      "gep": f"€{ie['amount']:,} a year meets the General Employment Permit minimum",
                      "gep-graduate": f"€{ie['amount']:,} a year meets only the General permit minimum for recent Irish graduates",
                      "below": f"€{ie['amount']:,} a year is below the Irish employment permit minimums"}[ie["status"]])
    nl = v.get("nlSalary")
    if nl:
        about = "about " if nl.get("fromYear") else ""
        parts.append({"30plus": f"{about}€{nl['amount']:,} a month meets the highly skilled migrant criterion at any age",
                      "under30": f"{about}€{nl['amount']:,} a month meets the highly skilled migrant criterion for under-30s",
                      "reduced": f"{about}€{nl['amount']:,} a month meets only the reduced criterion (for example after a Dutch degree or the orientation year)",
                      "below": f"{about}€{nl['amount']:,} a month is below the highly skilled migrant criteria"}[nl["status"]])
    de, it, au = v.get("deSalary"), v.get("itSalary"), v.get("auSalary")
    if de:
        parts.append({"blue-card": f"€{de['amount']:,} a year meets Germany's Blue Card minimum for 2027",
                      "lower": f"€{de['amount']:,} a year meets only the lower Blue Card minimum (shortage jobs, recent graduates, IT)",
                      "below": f"€{de['amount']:,} a year is below Germany's Blue Card minimums; other work visas may still fit"}[de["status"]])
    if it:
        parts.append({"blue-card": f"€{it['amount']:,} a year meets Italy's Blue Card minimum, if the job's collective agreement doesn't ask for more",
                      "below": f"€{it['amount']:,} a year is below Italy's Blue Card minimum"}[it["status"]])
    if au:
        parts.append({"specialist": f"{'$' if au.get('bare') else 'A$'}{au['amount']:,} a year meets both Australian minimums for the Skills in Demand visa (482)",
                      "core": f"{'$' if au.get('bare') else 'A$'}{au['amount']:,} a year meets the Core Skills minimum for the Skills in Demand visa (482), if the job is on that list",
                      "below": f"{'$' if au.get('bare') else 'A$'}{au['amount']:,} a year is below the minimum for the Skills in Demand visa (482)"}[au["status"]])
    return "; ".join(parts)
