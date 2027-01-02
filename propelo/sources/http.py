"""Polite, thread-safe fetching: a minimum gap between requests to each host,
bounded retries with backoff, and fast failure on "not found"."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

USER_AGENT = "propelo/0.2 (+https://github.com/VishStack01/Propelo; job-search scout)"
MIN_INTERVAL = 1.0  # seconds between requests to the same host; discovery lowers it
# Shared job-board APIs that serve thousands of employers from one host and are built for it: two requests a
# second is still gentle, and it halves the time the scan spends waiting its turn as the board list grows.
HOST_INTERVAL = {"boards-api.greenhouse.io": 0.5, "api.lever.co": 0.5, "api.ashbyhq.com": 0.5, "api.smartrecruiters.com": 0.5}

# Hiring systems that give every employer an address of its own ("acme.teamtailor.com") still answer from the same
# servers. All their addresses share one pace, and one "too many requests" slows them all. Without this a scan asked
# sixteen Workday employers at once and most answered 429 (2 January 2027). Four requests a second were too many as well.
GROUP_INTERVAL = {"myworkdayjobs.com": 2.0, "teamtailor.com": 0.25, "recruitee.com": 0.25, "icims.com": 0.5,
                  "jobs.personio.de": 0.5, "pinpointhq.com": 0.5, "breezy.hr": 0.5}
GROUP_SLOWEST = 8.0   # seconds: the longest pause between two requests to one group after a 429

stop_at = [float("inf")]   # time.monotonic() after which nothing more is asked: a run that is out of time must not wait its turn

_locks: dict[str, threading.Lock] = {}
_last: dict[str, float] = {}
_slow: dict[str, float] = {}  # per-host interval raised after a 429
_guard = threading.Lock()


class FetchError(RuntimeError):
    def __init__(self, msg: str, status: int | None = None):
        super().__init__(msg)
        self.status = status


class OutOfTime(FetchError):
    """Not asked at all. Carries 429 so nobody takes it for "no such page"."""

    def __init__(self, url: str):
        super().__init__(f"{url}: out of time", 429)


def group_of(host: str) -> tuple[str, float]:
    """The servers behind an employer's own address and the seconds between two requests to them: ("wd5.myworkdayjobs.com", 2.0),
    ("teamtailor.com", 0.25), or ("", 0.0) when the address has servers of its own."""
    labels = host.split(".")
    for name, pace in GROUP_INTERVAL.items():
        own = name.split(".")
        if len(labels) > len(own) and labels[-len(own):] == own:
            # Workday: each wdN is a data centre of its own
            return (".".join(labels[-3:]) if name == "myworkdayjobs.com" else name), pace
    return "", 0.0


def _wait_turn(host: str, interval: float) -> None:
    with _guard:
        lock = _locks.setdefault(host, threading.Lock())
    left = stop_at[0] - time.monotonic()
    if left <= 0 or not lock.acquire(timeout=-1 if left == float("inf") else left):
        raise OutOfTime(host)
    try:
        wait = _last.get(host, 0) + max(interval, _slow.get(host, 0.0)) - time.monotonic()
        if wait > 0:
            if time.monotonic() + wait > stop_at[0]:
                raise OutOfTime(host)
            time.sleep(wait)
        _last[host] = time.monotonic()
    finally:
        lock.release()


def get_bytes(url: str, timeout: float = 20.0, retries: int = 2, interval: float | None = None,
              accept: str = "application/json", data: bytes | None = None, headers: dict | None = None) -> bytes:
    host = urlparse(url).netloc
    group, pace = group_of(host)
    slow = group or host       # what a 429 slows down
    delay = 1.5
    last: Exception | None = None
    status = None
    for attempt in range(retries + 1):
        _wait_turn(host, min(MIN_INTERVAL, HOST_INTERVAL.get(host, MIN_INTERVAL)) if interval is None else interval)
        if group:
            _wait_turn(group, pace)
        req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, "Accept": accept,
                                                               **({"Content-Type": "application/json"} if data else {}), **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
            if slow in _slow:  # recover speed gradually after a 429
                with _guard:
                    _slow[slow] = _slow.get(slow, 0.0) * 0.85
                    if _slow[slow] < 0.5:
                        _slow.pop(slow, None)
            return body
        except urllib.error.HTTPError as e:
            last, status = e, e.code
            if e.code in (400, 401, 403, 404, 410, 422):
                break  # wrong board name or not allowed: retrying won't help
            if e.code == 429:  # too fast for this host: slow down for the rest of the run
                with _guard:
                    _slow[slow] = min(max(_slow.get(slow, 0.0) * 2, 1.0 if group else 2.0), GROUP_SLOWEST if group else 15.0)
                ra = (e.headers.get("Retry-After") if e.headers else None) or ""
                if attempt < retries:
                    time.sleep(min(float(ra), 30.0) if ra.strip().isdigit() else _slow.get(slow, 2.0))
                continue
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = e
        if attempt < retries:
            time.sleep(delay)
            delay *= 2
    raise FetchError(f"{url}: {last}", status)


def get_json(url: str, timeout: float = 20.0, retries: int = 2, min_interval: float | None = None, headers: dict | None = None):
    raw = get_bytes(url, timeout, retries, min_interval, headers=headers)
    try:
        return json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise FetchError(f"{url}: not JSON ({e})")


def get_text(url: str, timeout: float = 20.0, retries: int = 2, min_interval: float | None = None) -> str:
    return get_bytes(url, timeout, retries, min_interval, accept="*/*").decode("utf-8", "replace")


def post_json(url: str, body: dict, timeout: float = 20.0, retries: int = 2, min_interval: float | None = None):
    raw = get_bytes(url, timeout, retries, min_interval, data=json.dumps(body).encode("utf-8"))
    try:
        return json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise FetchError(f"{url}: not JSON ({e})")
