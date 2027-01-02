"""Read every career page in one go, split between several runners, and put the parts together.

    propelo read-pages  --feed feed --shard 3/12 --part part      one runner's share: look for boards, read them
    propelo merge-pages --feed feed --parts parts                 all shares into the published list

Who reads what. Every page belongs to one runner, decided by its hiring system and name, so two runners never read the
same page. SPREAD says how many runners may read one hiring system at the same time. Systems whose public job feeds are
made for this get a few. Workday and Workable answer "too many requests" when they are read fast, so each has exactly one
runner that keeps to their pace: more runners would only be a way around their limit. Their pages take turns, and a page
that isn't reached keeps its jobs until the next scan.

When a job leaves the list:
- its page was read and the job isn't on it any more: at once;
- its page no longer exists (404 or 410): at once;
- its page couldn't be read (busy, down, not reached): the job stays until nobody has seen it for KEEP_HOURS.
"""

from __future__ import annotations

import gzip
import json
import re
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import company_names, scan, signals
from .models import iso
from .sources import http

SHARDS = 12
SPREAD = {"greenhouse": 4, "smartrecruiters": 4, "ashby": 3, "lever": 2, "workday": 1, "workable": 1, "teamtailor": 2, "icims": 2, "recruitee": 2,
          "pinpoint": 1, "personio": 1, "breezy": 1, "amazon": 1}
WORKERS = {"workday": 10, "teamtailor": 8, "icims": 8, "recruitee": 8}   # the rest: 5. The pace is set per host in sources/http.py
KEEP_HOURS = 72
EMPTY_HOURS = 12            # a page that listed nothing for us is looked at twice a day, the others every scan
NEW_DETAILS = 0             # descriptions that need a request each wait until every page's list is read, then the time left goes to them
MORE_DETAILS = 400          # a page, in that second round
GONE = re.compile(r"HTTP Error (?:404|410)\b")
BUSY = re.compile(r"HTTP Error (?:429|5\d\d)\b")
# Countries with a file of their own. Everything else is in "other".
OWN_FILE = ("US", "GB", "IE", "NL", "DE", "CA", "AU", "NZ", "IT", "FR", "ES", "PT", "BE", "CH", "AT", "SE", "DK", "NO", "FI", "PL", "SG", "JP", "AE", "IN")
ANYWHERE = {"remote-worldwide", "remote-open", "remote-india", "remote-unclear"}


def _start(ats: str) -> int:
    at = 0
    for name, wide in SPREAD.items():
        if name == ats:
            return at
        at += wide
    return at


def slot(ats: str, token: str, shards: int) -> int:
    """The runner (0, 1, …) that reads this page."""
    h = zlib.crc32(str(token).lower().encode())
    return (_start(ats) + h % min(SPREAD.get(ats, 1), shards)) % shards


def slot_of(name: str, e: dict, shards: int) -> int:
    """An employer whose hiring system isn't known yet is tried on all of them, Workable too, so the one runner that may
    read Workable looks these up. Names from the sponsor registers are only tried on three fast systems: any runner can."""
    if e.get("ats") in SPREAD and e.get("token"):
        return slot(e["ats"], e["token"], shards)
    return zlib.crc32(name.encode()) % shards if e.get("category") == "sponsor" else slot("workable", "", shards)


def _hours(stamp: str | None, now: datetime) -> float:
    try:
        return (now - datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))).total_seconds() / 3600
    except (ValueError, TypeError):
        return float("inf")


def due(entry: dict, now: datetime) -> bool:
    return entry.get("roles") != 0 or _hours(entry.get("scannedAt"), now) >= EMPTY_HOURS


class Memory(dict):
    """The descriptions already read for one page. Only the ones still asked for are kept."""

    def __init__(self, *a):
        super().__init__(*a)
        self.used: set[str] = set()

    def __contains__(self, k):
        self.used.add(k)
        return super().__contains__(k)

    def get(self, k, default=None):
        self.used.add(k)
        return super().get(k, default)

    def __setitem__(self, k, v):
        self.used.add(k)
        super().__setitem__(k, v)


def _lines(path: Path):
    if not path.exists():
        return
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for x in f:
                if x.strip():
                    yield json.loads(x)
    except (OSError, EOFError, ValueError):
        return


def _write(path: Path, rows) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":"), default=str) + "\n")
            n += 1
    return n


def read(feed: str | Path, shard: int, shards: int, part: str | Path, minutes: float = 30, log=print, workers: dict | None = None) -> dict:
    """One runner's share. Writes its roles, what happened to each page, and the descriptions it read into `part`."""
    feed, part = Path(feed), Path(part)
    part.mkdir(parents=True, exist_ok=True)
    started, end = datetime.now(timezone.utc), time.monotonic() + minutes * 60
    http.stop_at[0] = end + 20
    companies = json.loads((feed / "boards.json").read_text(encoding="utf-8")).get("companies", {})
    mine = {n: e for n, e in companies.items() if e.get("status") == "mapped" and slot_of(n, e, shards) == shard}
    todo = sorted((n for n, e in mine.items() if due(e, started)), key=lambda n: -_hours(mine[n].get("scannedAt"), started))
    board = lambda n: f"{mine[n].get('ats')}:{mine[n].get('token')}"  # noqa: E731
    wanted = {board(n) for n in todo}
    memory: dict[str, Memory] = {b: Memory() for b in wanted}
    for d in _lines(feed / "state" / "details.jsonl.gz"):
        if d["b"] in memory:
            dict.__setitem__(memory[d["b"]], d["k"], d["v"])
    pay = scan._load_pay_cache(feed / "greenhouse-pay.json.gz")
    pay["_seen"], pay_budget = set(), [200]
    got: dict[str, list[dict]] = {}
    status: dict[str, str] = {}
    errors: list[str] = []
    busy: set[str] = set()
    short: list[str] = []                 # pages with descriptions still to read
    held: dict[str, list] = {}

    def one(n: str, cap: int) -> None:
        if time.monotonic() > end:
            status.setdefault(n, "late")
            return
        left = [cap]
        recs, err = scan.scan_board(mine[n].get("as") or n, mine[n], left, pay, pay_budget, details=memory[board(n)], held=held)
        if err and time.monotonic() > end:
            status.setdefault(n, "late")
            return
        if err:
            if status.get(n) != "read":   # a second look that fails doesn't undo the first
                status[n] = "gone" if GONE.search(err) else "failed"
                if BUSY.search(err):
                    busy.add(n)
                errors.append(err)
            return
        got[n], status[n] = recs, "read"
        if mine[n]["ats"] == "smartrecruiters" and any(not r.get("text") for r in recs):
            short.append(n)
        else:
            held.pop(mine[n]["token"], None)

    def sweep(names: list[str], cap: int) -> None:
        by: dict[str, list[str]] = {}
        for n in names:
            by.setdefault(mine[n]["ats"], []).append(n)
        pools = [(ThreadPoolExecutor(max_workers=(workers or WORKERS).get(ats, 5)), ns) for ats, ns in by.items()]
        futs = [(n, pool.submit(one, n, cap)) for pool, ns in pools for n in ns]
        for n, f in futs:
            try:
                f.result(timeout=max(0.01, end + 60 - time.monotonic()))
            except Exception as e:  # noqa: BLE001 - a page that hangs is late; one that breaks is a failure; neither stops the rest
                if status.get(n) != "read":
                    status[n] = "late" if isinstance(e, TimeoutError) else "failed"
        for pool, _ in pools:
            pool.shutdown(wait=False, cancel_futures=True)
    log(f"Runner {shard + 1} of {shards}: {len(todo)} career pages to read ({len(mine) - len(todo)} empty ones were read today)")
    sweep(todo, NEW_DETAILS)
    again, short = list(short), []
    if again and time.monotonic() < end:
        log(f"  Lists read after {(time.monotonic() - end) / 60 + minutes:.0f} minutes; {len(again)} pages have descriptions still to read")
        sweep(again, MORE_DETAILS)
    roles = []
    for n, recs in list(got.items()):
        for r in recs:
            r["board"], r["lastSeen"] = board(n), iso(started)
            roles.append(r)
    http.stop_at[0] = float("inf")
    lists = scan.Lists(feed)
    scan.enrich(roles, lists)
    _write(part / "roles.jsonl.gz", roles)
    _write(part / "details.jsonl.gz", ({"b": board(n), "k": k, "v": v} for n in got for k, v in dict.items(memory[board(n)]) if k in memory[board(n)].used))
    touched = {}
    for n in todo:
        e = dict(mine[n])
        if status.get(n) == "read":
            e.pop("stale", None)
            e.update(scannedAt=iso(started), roles=len(got[n]))
        elif status.get(n) == "gone" or (status.get(n) == "failed" and n not in busy):
            e["stale"] = True             # looked up again; a page that was only busy is simply read next time
        touched[n] = e
    with gzip.open(part / "pay.json.gz", "wt", encoding="utf-8") as f:
        seen = pay.pop("_seen")
        json.dump({k: v for k, v in pay.items() if k in seen}, f)
    count = {k: sum(1 for v in status.values() if v == k) for k in ("read", "gone", "failed", "late")}
    systems: dict[str, dict] = {}
    for n in todo:
        k = systems.setdefault(mine[n]["ats"], {})
        k[status.get(n, "late")] = k.get(status.get(n, "late"), 0) + 1
    report = {"systems": systems, "shard": shard, "pages": len(mine), "due": len(todo), **count, "roles": len(roles), "noText": sum(1 for r in roles if not r.get("text")),
              "minutes": round((datetime.now(timezone.utc) - started).total_seconds() / 60, 1), "errors": errors}
    (part / "part.json").write_text(json.dumps({"report": report, "status": status, "companies": touched}, ensure_ascii=False), encoding="utf-8")
    log(f"  {count['read']} read, {count['gone']} gone, {count['failed']} failed, {count['late']} not reached; {len(roles)} roles, "
        f"{report['noText']} without a description, in {report['minutes']} minutes")
    for ats, k in sorted(systems.items()):
        log(f"    {ats}: " + ", ".join(f"{v} {w}" for w, v in sorted(k.items())))
    for e in errors[:15]:
        log(f"  ! {e}")
    return report


def found(feed: str | Path, before: dict, part: str | Path) -> None:
    """Add what this runner's look for new boards changed (`before` is boards.json as it was) to its part."""
    now = json.loads((Path(feed) / "boards.json").read_text(encoding="utf-8"))["companies"]
    changed = {n: e for n, e in now.items() if e != before.get(n) and e.get("status") != "pending"}
    (Path(part) / "found.json").write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- the parts together

def files_for(r: dict) -> list[str]:
    """The published files a role is in: one for each of its countries, and "remote" when it can be done from anywhere
    (or the posting doesn't say from where)."""
    where = r.get("countries") or []
    out = {("jobs-" + c.lower()) if c in OWN_FILE else "jobs-other" for c in where}
    if r.get("workMode") == "remote" and (not where or (r.get("facts") or {}).get("loc") in ANYWHERE):
        out.add("jobs-remote")
    return sorted(out or {"jobs-other"})


def country_files(feed: Path, roles: list[dict]) -> dict:
    """jobs-us.jsonl.gz, jobs-gb.jsonl.gz, … : every role, no limit. Returns what summary.json says about them."""
    for old in feed.glob("jobs-*.jsonl.gz"):
        old.unlink()
    split: dict[str, list[dict]] = {}
    for r in roles:
        for f in files_for(r):
            split.setdefault(f, []).append(r)
    about = {}
    for name in sorted(split):
        path = feed / f"{name}.jsonl.gz"
        n = _write(path, ({k: v for k, v in r.items() if k != "text"} for r in split[name]))
        about[path.name] = {"jobs": n, "bytes": path.stat().st_size}
    return about


def _before(feed: Path) -> list[dict]:
    """The last scan's roles with their text. The first time, from the two files the old scan wrote."""
    rows = list(_lines(feed / "state" / "all.jsonl.gz"))
    if rows:
        return rows
    texts = {d["id"]: d.get("text", "") for d in _lines(feed / "full.jsonl.gz")}
    return [{**r, "text": texts.get(r["id"], r.get("summary", ""))} for r in _lines(feed / "india.jsonl.gz")]


def merge(feed: str | Path, parts: str | Path, log=print, aggregators: bool = True) -> dict:
    feed, now = Path(feed), datetime.now(timezone.utc)
    boards = json.loads((feed / "boards.json").read_text(encoding="utf-8"))
    companies = boards.get("companies", {})
    status: dict[str, str] = {}
    reports, errors, roles = [], [], []
    folders = sorted(p.parent for p in Path(parts).rglob("part.json"))
    if not folders:
        raise SystemExit("No runner brought anything back, so nothing is changed.")
    for folder in folders:
        new = folder / "found.json"
        for n, e in (json.loads(new.read_text(encoding="utf-8")) if new.exists() else {}).items():
            companies[n] = e
    taken: dict[tuple, str] = {}
    for n, e in companies.items():        # the same board found under two names is read once
        if e.get("status") == "mapped":
            key = (e.get("ats"), str(e.get("token")).lower())
            if taken.setdefault(key, n) != n:
                e.update(status="unmapped", sameAs=taken[key], checkedAt=iso(now), retryDays=90)
    for folder in folders:
        p = json.loads((folder / "part.json").read_text(encoding="utf-8"))
        reports.append({k: v for k, v in p["report"].items() if k != "errors"})
        errors += p["report"]["errors"]
        for n, e in p["companies"].items():
            if companies.get(n, {}).get("status") == "mapped":
                companies[n].update({k: e[k] for k in ("scannedAt", "roles") if k in e})
                companies[n].pop("stale", None)
                if e.get("stale"):
                    companies[n]["stale"] = True
        status.update(p["status"])
        roles += _lines(folder / "roles.jsonl.gz")
    # Jobs of pages nobody read this time stay until they are KEEP_HOURS old.
    mapped = {n: e for n, e in companies.items() if e.get("status") == "mapped"}
    shown = {company_names.display(n): n for n in mapped}
    by_board = {f"{e.get('ats')}:{e.get('token')}": n for n, e in mapped.items()}
    settled = {n for n, s in status.items() if s in ("read", "gone")}
    kept = old = 0
    was: set[str] = set()                 # jobs the pages read this time listed before
    today = now.date()
    for r in _before(feed):
        if r.get("via") == "board":
            continue                      # the remote job boards are read again below
        n = by_board.get(r["board"]) if r.get("board") else shown.get(r.get("company"))
        if n is None or n in settled:
            was.add(r["url"])
            continue
        seen = r.get("lastSeen") or mapped[n].get("scannedAt") or iso(now)
        if _hours(seen, now) > KEEP_HOURS:
            old += 1
            continue
        r["lastSeen"], r["board"] = seen, f"{mapped[n]['ats']}:{mapped[n]['token']}"
        r["facts"]["daysOpen"] = scan.days_open(r.get("postedAt"), r["facts"].get("firstSeen", ""), today)
        roles.append(r)
        kept += 1
    lists = scan.Lists(feed)
    remote: dict[str, int] = {}
    if aggregators:
        extra, remote, errs = scan.remote_boards(feed, now)
        errors += errs
        for r in extra:
            r["lastSeen"] = iso(now)
        scan.enrich(extra, lists)
        roles += extra
    unique = scan.unique_roles(roles)
    lists.history.observe(unique)
    lists.history.prune()
    lists.history.save()
    _write(feed / "state" / "all.jsonl.gz", unique)
    read_boards = {f"{mapped[n]['ats']}:{mapped[n]['token']}" for n in settled if n in mapped}
    fresh: dict[str, dict] = {}
    for folder in folders:
        fresh.update({d["k"]: d for d in _lines(folder / "details.jsonl.gz")})
    for d in _lines(feed / "state" / "details.jsonl.gz"):
        if d["b"] not in read_boards and d["b"] in by_board:
            fresh.setdefault(d["k"], d)
    _write(feed / "state" / "details.jsonl.gz", fresh.values())
    pay = {k: v for k, v in scan._load_pay_cache(feed / "greenhouse-pay.json.gz").items() if "greenhouse:" + k.rsplit(":", 1)[0] not in read_boards}
    for folder in folders:
        pay.update(scan._load_pay_cache(folder / "pay.json.gz"))
    with gzip.open(feed / "greenhouse-pay.json.gz", "wt", encoding="utf-8") as f:
        json.dump(pay, f)
    files = country_files(feed, unique)
    # Apps installed before the country files, and the website, read one file that stays small enough for them.
    smaller, trimmed = scan.cap_feed(unique)
    scan.write_feed(feed, smaller)
    summary = scan.summarise(feed, companies, unique, lists, errors, boards=len(mapped), trimmed=trimmed, remote=remote,
                             files=files, runners=reports, lateBoards=sum(1 for s in status.values() if s == "late"),
                             boardsRead=sum(1 for s in status.values() if s == "read"), boardsGone=sum(1 for s in status.values() if s == "gone"),
                             boardsKept=len(mapped) - len(settled & set(mapped)), keptRoles=kept, tooOld=old, closed=len(was - {r["url"] for r in roles}),
                             noText=sum(1 for r in unique if not r.get("text")))
    (feed / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (feed / "boards.json").write_text(json.dumps(boards, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"Feed: {len(unique)} open roles from {len(mapped)} career pages and {len(remote)} remote job boards. {summary['boardsRead']} pages read by "
        f"{len(folders)} runners, {summary['boardsGone']} gone, {summary['closed']} filled or closed jobs taken off, {summary['boardsKept']} not read this time (their {kept} roles stay; {old} roles unseen "
        f"for {KEEP_HOURS} hours were removed). {len(errors)} errors.")
    for e in errors[:40]:
        log(f"  ! {e}")
    return summary
