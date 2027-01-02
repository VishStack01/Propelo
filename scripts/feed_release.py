"""Keep the job feed on the `feed-latest` release without ever being left with nothing.

    python scripts/feed_release.py restore feed        bring back the last scan's state
    python scripts/feed_release.py publish feed        put this scan's files up
    python scripts/feed_release.py put a.csv b.csv     replace single files

On 1 January 2027 GitHub answered HTTP 500 while `gh release upload --clobber` was replacing files. That command
deletes the old file before it sends the new one, so the scan's state was gone. The next scan found none, fell back
to a copy from October 2026 without a word, and the list went from 24,911 career pages to 1,868.

So here the new file goes up first under another name, and only then takes the old one's place. The state before
this one is kept as well. A restore that finds no usable state stops the scan, and a scan that lost most of its
career pages is not published. Both can be overridden by hand (the workflow's `start_over` box).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

TAG = "feed-latest"
STATE, BEFORE, NEXT = "feed-state.tar.gz", "feed-state-before.tar.gz", "next-"
# These belong to registers.yml: a scan never puts its older copy over a newer one. sponsor-companies.csv is rebuilt each run.
NOT_OURS = {"us-sponsors.csv", "ca-sponsors.csv", "ie-sponsors.csv", "crawl-companies.csv", "sponsor-companies.csv"}
# The published lists are written from feed/state/all.jsonl.gz by every scan, so the saved state doesn't carry them twice.
MADE_AGAIN = re.compile(r"^feed/(jobs-[a-z]+\.jsonl\.gz|(india|full)\.jsonl\.gz|propelo\.pyz|careeros\.pyz)$")
KEEP_SHARE = 0.5      # a scan that knows fewer than half the career pages of the last one is not published


class Problem(Exception):
    pass


class GitHub:
    """The few calls needed, through the `gh` tool every runner has."""

    def __init__(self, repo: str, run=subprocess.run, sleep=time.sleep, tries: int = 4):
        self.repo, self._run, self._sleep, self.tries = repo, run, sleep, tries

    def call(self, *args: str, out: Path | None = None, missing_ok: bool = False):
        why = ""
        for n in range(self.tries):
            if n:
                self._sleep(10 * 2 ** (n - 1))
            if out:
                with out.open("wb") as f:
                    r = self._run(["gh", *args], stdout=f, stderr=subprocess.PIPE)
            else:
                r = self._run(["gh", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode == 0:
                return b"" if out else r.stdout
            why = (r.stderr or b"").decode("utf-8", "replace").strip()[:300]
            if "HTTP 404" in why:
                if missing_ok:
                    return None
                break
            print(f"  GitHub said no (try {n + 1} of {self.tries}): {why}", flush=True)
        raise Problem(f"gh {' '.join(args[:3])}: {why}")

    def release(self) -> int | None:
        got = self.call("api", f"repos/{self.repo}/releases/tags/{TAG}", missing_ok=True)
        return json.loads(got)["id"] if got else None

    def create(self) -> int:
        self.call("release", "create", TAG, "--repo", self.repo, "--prerelease", "--title", "Job feed (latest)",
                  "--notes", "Open roles from company career pages, replaced by every scan. See docs/feed.md.")
        return self.release()

    def assets(self, rid: int) -> dict[str, dict]:
        found: dict[str, dict] = {}
        for page in range(1, 11):
            got = json.loads(self.call("api", f"repos/{self.repo}/releases/{rid}/assets?per_page=100&page={page}"))
            found.update({a["name"]: a for a in got if a.get("state", "uploaded") == "uploaded"})
            if len(got) < 100:
                break
        return found

    def download(self, asset: dict, to: Path) -> None:
        self.call("api", "-H", "Accept: application/octet-stream", f"repos/{self.repo}/releases/assets/{asset['id']}", out=to)

    def upload(self, path: Path) -> None:
        self.call("release", "upload", TAG, str(path), "--clobber", "--repo", self.repo)

    def rename(self, asset: dict, name: str) -> None:
        self.call("api", "-X", "PATCH", f"repos/{self.repo}/releases/assets/{asset['id']}", "-f", f"name={name}")

    def delete(self, asset: dict) -> None:
        self.call("api", "-X", "DELETE", f"repos/{self.repo}/releases/assets/{asset['id']}", missing_ok=True)


def put(gh: GitHub, rid: int, files: list[Path], keep_before: bool = False) -> None:
    """Send every file under a second name, then swap each one in. A failure at any point leaves a whole copy behind."""
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            up = Path(tmp) / (NEXT + f.name)
            os.symlink(f.resolve(), up)
            gh.upload(up)
    have = gh.assets(rid)
    for f in files:
        new, old = have.get(NEXT + f.name), have.get(f.name)
        if not new or new["size"] != f.stat().st_size:
            raise Problem(f"{f.name} didn't arrive whole, so the old one stays")
        if old and keep_before and f.name == STATE:
            if have.get(BEFORE):
                gh.delete(have[BEFORE])
            gh.rename(old, BEFORE)
        elif old:
            gh.delete(old)
        gh.rename(new, f.name)


def mapped(boards: Path) -> int:
    try:
        return sum(1 for e in json.loads(boards.read_text(encoding="utf-8"))["companies"].values() if e.get("status") == "mapped")
    except (OSError, ValueError, KeyError, AttributeError):
        return 0


def unpack(archive: Path, into: Path) -> int:
    """Open a state file into `into` and say how many career pages it knows. 0 when it is damaged."""
    try:
        with tarfile.open(archive, "r:gz") as t:
            t.extractall(into, filter="data")
    except (OSError, EOFError, tarfile.TarError):
        return 0
    return mapped(into / "feed" / "boards.json")


def restore(gh: GitHub, feed: Path, start_over: bool = False) -> int:
    rid = gh.release()
    have = gh.assets(rid) if rid else {}
    for name in (STATE, NEXT + STATE, BEFORE):
        if name not in have:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp)
            gh.download(have[name], box / "state.tar.gz")
            n = unpack(box / "state.tar.gz", box)
            if not n:
                print(f"::warning::{name} can't be used; trying the next copy")
                continue
            feed.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-a", f"{box / 'feed'}/.", str(feed)], check=True)
        for csv in sorted(NOT_OURS & set(have)):
            gh.download(have[csv], feed / csv)
        print(f"Restored {name}: {n:,} career pages")
        return n
    if rid and have and not start_over:
        raise Problem("No usable state on the release. Starting from nothing would throw away the list of career pages, so this stops here. "
                      "To really begin again, run the scan by hand with start_over ticked.")
    feed.mkdir(parents=True, exist_ok=True)
    print("No state yet: this scan starts from nothing")
    return 0


def publish(gh: GitHub, feed: Path, start_over: bool = False) -> None:
    rid = gh.release() or gh.create()
    have, now = gh.assets(rid), mapped(feed / "boards.json")
    if "summary.json" in have and not start_over:
        with tempfile.TemporaryDirectory() as tmp:
            gh.download(have["summary.json"], Path(tmp) / "s.json")
            try:
                last = int(json.loads((Path(tmp) / "s.json").read_text(encoding="utf-8")).get("boards") or 0)
            except ValueError:
                last = 0
        if now < last * KEEP_SHARE:
            raise Problem(f"This scan knows {now:,} career pages and the last one knew {last:,}. Something was lost, so the published list stays as it is.")
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / STATE
        with tarfile.open(state, "w:gz", compresslevel=1) as t:
            t.add(feed, arcname="feed", filter=lambda i: None if MADE_AGAIN.search(i.name) else i)
        put(gh, rid, [state], keep_before=True)           # the state first: whatever fails later, the next scan has it
    files = sorted(f for f in feed.iterdir() if f.is_file() and f.name not in NOT_OURS and f.name != "summary.json")
    put(gh, rid, files)
    if (feed / "summary.json").exists():                   # last: readers take a new generatedAt as "the rest is ready"
        put(gh, rid, [feed / "summary.json"])
    made = {f.name for f in files}
    for name, asset in gh.assets(rid).items():
        if re.match(r"jobs-[a-z]+\.jsonl\.gz$", name) and name not in made:
            gh.delete(asset)                              # a country with no jobs left


def main(argv: list[str]) -> int:
    gh, start_over = GitHub(os.environ["GITHUB_REPOSITORY"]), os.environ.get("START_OVER") == "true"
    try:
        if argv[:1] == ["restore"]:
            restore(gh, Path(argv[1]), start_over)
        elif argv[:1] == ["publish"]:
            publish(gh, Path(argv[1]), start_over)
        elif argv[:1] == ["put"]:
            put(gh, gh.release() or gh.create(), [Path(a) for a in argv[1:]])
        else:
            print(__doc__)
            return 2
    except Problem as e:
        print(f"::error::{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
