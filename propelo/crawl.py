"""Find career pages nobody has listed yet, in Common Crawl's public index of the web.

    propelo crawl-boards --boards feed/boards.json --deep feed/deep-companies.csv --out feed/crawl-companies.csv

Common Crawl (commoncrawl.org) publishes a list of the addresses it has seen, free and without an account. An address
like https://jobs.lever.co/acme/123 says that "acme" has a board on Lever. This reads only addresses from that list: no
career page is visited here. `propelo discover` then looks at each new board once, as it does for every other, and
keeps the ones with roles we list. Run weekly (registers.yml): the index changes about once a month.

It asks one question at a time with a pause between them, and stops when its time is up. The next run starts further on.
"""

from __future__ import annotations

import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from .sources import http, workday

INDEX = "https://index.commoncrawl.org"
PAUSE = 1.5
PART = "pageSize=1"      # the smallest parts: on 2 January 2027 the usual size often ended in "504 Gateway Time-out"
GIVE_UP = 6              # unanswered parts in a row before the next hiring system
# (hiring system, what to ask the index for)
ASK = [("ashby", "jobs.ashbyhq.com/*"), ("lever", "jobs.lever.co/*"), ("lever", "jobs.eu.lever.co/*"), ("greenhouse", "job-boards.greenhouse.io/*"),
       ("greenhouse", "boards.greenhouse.io/*"), ("workable", "apply.workable.com/*"), ("smartrecruiters", "careers.smartrecruiters.com/*"), ("smartrecruiters", "jobs.smartrecruiters.com/*"),
       ("recruitee", "*.recruitee.com"), ("personio", "*.jobs.personio.de"), ("teamtailor", "*.teamtailor.com"), ("pinpoint", "*.pinpointhq.com"), ("breezy", "*.breezy.hr"),
       ("workday", "*.myworkdayjobs.com")]
HOSTS = {"recruitee": ".recruitee.com", "personio": ".jobs.personio.de", "teamtailor": ".teamtailor.com", "pinpoint": ".pinpointhq.com", "breezy": ".breezy.hr"}
NOT_A_COMPANY = {"", "www", "api", "app", "apps", "embed", "static", "assets", "cdn", "help", "support", "docs", "status", "blog", "jobs", "job", "careers", "career", "j", "robots.txt",
                 "favicon.ico", "sitemap.xml", "search", "login", "oauth", "users", "internal", "demo", "test", "sandbox", "get", "go", "info", "mail", "developer", "developers", "app-assets",
                 "feedback", "updates", "learn", "academy", "marketplace", "partners", "signin", "signup", "_next", "public", "images", "sr-jobs", "oneclick-ui"}
_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ &+'-]{0,79}\Z")


def board_of(ats: str, url: str) -> str | None:
    """The board an address belongs to, or None when it isn't a company's page."""
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if ats == "workday":
        token = workday.token_from_url(url)
        return token if token and token.split("/")[2].lower() not in ("wday", "robots.txt", "favicon.ico") else None
    if ats in HOSTS:
        name = host.removesuffix(HOSTS[ats])
        ok = host.endswith(HOSTS[ats]) and "." not in name
    else:
        parts = [unquote(p) for p in u.path.split("/") if p]
        name, ok = (parts[0] if parts else ""), True
        if ats == "greenhouse" and name == "embed":                # /embed/job_board?for=acme
            name = (parse_qs(u.query).get("for") or [""])[0]
    name = name.strip()
    if not ok or name.lower() in NOT_A_COMPANY or not _OK.match(name) or re.fullmatch(r"[\d.-]+|[0-9a-f]{24,}", name):
        return None
    return ("eu:" if host == "jobs.eu.lever.co" else "") + (name if ats in ("ashby", "smartrecruiters") else name.lower())


def pretty(token: str) -> str:
    """A readable name for a board that doesn't say its own: "acme-health" gives "Acme Health"."""
    name = re.sub(r"[-_.+]+", " ", token.removeprefix("eu:").split("/")[0]).strip()
    return name if re.search(r"[A-Z]", name) else " ".join(w.capitalize() for w in name.split())


def look(minutes: float = 40, get=None, log=print, week: int | None = None, sleep=time.sleep) -> dict[tuple[str, str], str]:
    """{(hiring system, board): an address seen} from the newest index, as far as the time goes."""
    get = get or (lambda url: http.get_text(url, timeout=90, retries=2, min_interval=PAUSE))
    end = time.monotonic() + minutes * 60
    week = datetime.now(timezone.utc).isocalendar().week if week is None else week
    newest = json.loads(get(f"{INDEX}/collinfo.json"))[0]
    api = newest.get("cdx-api") or f"{INDEX}/{newest['id']}-index"
    log(f"  Common Crawl: {newest['id']}")
    found: dict[tuple[str, str], str] = {}
    share = minutes * 60 / len(ASK)
    for i, (ats, pattern) in enumerate(ASK):
        stop = min(end, time.monotonic() + share * 2)             # a big one may take two shares; what is left over goes to the others
        before, read, pages, missed = len(found), 0, 0, 0
        try:
            pages = int(json.loads(get(f"{api}?url={quote(pattern, safe='*')}&output=json&{PART}&showNumPages=true")).get("pages") or 0)
            order = [(p + week * 7) % pages for p in range(pages)] if pages else []
            for p in order:
                if time.monotonic() > stop or missed >= GIVE_UP:
                    break
                try:
                    body = get(f"{api}?url={quote(pattern, safe='*')}&output=json&fl=url&{PART}&page={p}")
                except http.FetchError as e:
                    missed += 1
                    log(f"  ! {pattern}, part {p}: {str(e)[-60:]}")
                    continue
                read, missed = read + 1, 0
                for line in body.splitlines():
                    try:
                        url = json.loads(line)["url"]
                    except (ValueError, KeyError, TypeError):
                        continue
                    b = board_of(ats, url)
                    if b:
                        found.setdefault((ats, b), url)
        except (http.FetchError, ValueError, AttributeError) as e:  # one question without an answer doesn't stop the others
            log(f"  ! {pattern}: {str(e)[:160]}")
        log(f"  {pattern}: {read} of {pages} parts read, {len(found) - before} boards")
    return found


def new_ones(found: dict, boards: dict, deep: list[dict]) -> list[dict]:
    """Boards neither the scan nor the open inventory knows, as rows for discover."""
    have = {(e.get("ats"), str(e.get("token", "")).lower()) for e in boards.get("companies", {}).values() if e.get("token")}
    have |= {(r.get("ats"), str(r.get("token", "")).lower()) for r in deep}
    rows, seen = [], set()
    for (ats, token), _ in sorted(found.items()):
        key = (ats, token.lower())
        if key in have or key in seen or (ats, token.lower().removeprefix("eu:")) in have:
            continue
        seen.add(key)
        rows.append({"name": f"{ats}:{token}", "category": "deep", "city": "", "website": "", "slugs": "", "ats": ats, "token": token, "source": SOURCE})
    return rows


SOURCE = "Common Crawl"


def run(boards_path: str | Path, deep_path: str | Path, out: str | Path, minutes: float = 40, log=print, get=None) -> list[dict]:
    from .deep import write
    found = look(minutes, get=get, log=log)
    boards = json.loads(Path(boards_path).read_text(encoding="utf-8")) if Path(boards_path).exists() else {}
    deep = []
    if Path(deep_path).exists():
        with open(deep_path, newline="", encoding="utf-8") as f:
            deep = list(csv.DictReader(f))
    rows = new_ones(found, boards, deep)
    out = Path(out)
    if out.exists():                 # boards found in earlier weeks stay on the list: this run may not have reached them
        with out.open(newline="", encoding="utf-8") as f:
            have = {r["name"] for r in rows}
            rows += [r for r in csv.DictReader(f) if r["name"] not in have]
    if rows:
        write(rows, out)
    log(f"Common Crawl: {len(found)} boards seen, {len(rows)} on the list that nobody had.")
    return rows
