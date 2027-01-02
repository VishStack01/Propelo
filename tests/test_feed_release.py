"""The job feed's files are replaced without a moment in which the scan's state is gone (1 January 2027)."""

import importlib.util
import json
import re
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("feed_release", ROOT / "scripts" / "feed_release.py")
fr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fr)


class Release:
    """GitHub's side: files by name, and calls that can be told to fail."""

    def __init__(self, files=None):
        self.files, self.ids, self.n, self.fail, self.seen = {}, {}, 0, lambda what, name: False, []
        for k, v in (files or {}).items():
            self._add(k, v)

    def _add(self, name, data):
        self.n += 1
        self.files[name], self.ids[name] = data, self.n

    def by_id(self, i):
        return next((n for n, x in self.ids.items() if x == int(i)), None)

    def run(self, cmd, stdout=None, stderr=None):
        a = cmd[1:]
        ok = lambda data=b"": (stdout.write(data), SimpleNamespace(returncode=0, stdout=b"", stderr=b""))[1] if hasattr(stdout, "write") else SimpleNamespace(returncode=0, stdout=data, stderr=b"")
        bad = lambda why: SimpleNamespace(returncode=1, stdout=b"", stderr=why.encode())
        what = "upload" if a[:2] == ["release", "upload"] else "rename" if "PATCH" in a else "delete" if "DELETE" in a else "read"
        if what == "upload":
            p = Path(a[3])
            name = p.name
        elif what in ("rename", "delete"):
            name = self.by_id(re.search(r"assets/(\d+)", " ".join(a)).group(1))
        else:
            name = ""
        self.seen.append((what, name))
        if self.fail(what, name):
            return bad("HTTP 500 (https://api.github.com/…)")
        if what == "upload":
            self._add(name, p.read_bytes())
            return ok()
        if what == "delete":
            self.files.pop(name), self.ids.pop(name)
            return ok()
        if what == "rename":
            new = a[-1].split("=", 1)[1]
            assert new not in self.files, f"{new} is already there"
            self.files[new], self.ids[new] = self.files.pop(name), self.ids.pop(name)
            return ok()
        if "tags/" in a[-1]:
            return ok(b'{"id": 1}')
        if "/releases/1/assets" in a[-1]:
            return ok(json.dumps([{"name": k, "id": self.ids[k], "size": len(v)} for k, v in self.files.items()]).encode())
        return ok(self.files[self.by_id(a[-1].rsplit("/", 1)[1])])


def gh(rel):
    return fr.GitHub("o/r", run=rel.run, sleep=lambda s: None)


def feed(folder, pages, mark="new"):
    d = folder / "feed"
    d.mkdir(parents=True)
    (d / "boards.json").write_text(json.dumps({"mark": mark, "companies": {f"c{i}": {"status": "mapped"} for i in range(pages)}}))
    (d / "summary.json").write_text(json.dumps({"boards": pages, "mark": mark}))
    (d / "india.jsonl.gz").write_bytes(mark.encode())
    (d / "us-sponsors.csv").write_text("not this scan's to replace")
    return d


def state(folder, pages, mark="old"):
    d = feed(folder, pages, mark)
    with tarfile.open(folder / "s.tar.gz", "w:gz") as t:
        t.add(d, arcname="feed")
    return (folder / "s.tar.gz").read_bytes()


def before(tmp_path):
    s = state(tmp_path / "old", 100)
    return Release({"feed-state.tar.gz": s, "summary.json": b'{"boards": 100, "mark": "old"}', "india.jsonl.gz": b"old", "us-sponsors.csv": b"weekly"})


def test_a_good_scan_replaces_every_file_and_keeps_the_state_before_it(tmp_path):
    rel = before(tmp_path)
    old = rel.files["feed-state.tar.gz"]
    fr.publish(gh(rel), feed(tmp_path / "new", 120))
    assert rel.files["india.jsonl.gz"] == b"new" and rel.files["feed-state-before.tar.gz"] == old != rel.files["feed-state.tar.gz"]
    assert rel.files["us-sponsors.csv"] == b"weekly" and not [n for n in rel.files if n.startswith("next-")]
    assert [n for w, n in rel.seen if w == "upload"][-1] == "next-summary.json"
    fr.publish(gh(rel), feed(tmp_path / "again", 121))         # and once more, with a state before it already there
    assert fr.restore(gh(rel), tmp_path / "back") == 121


def test_whatever_call_fails_the_next_scan_still_finds_its_state(tmp_path):
    """GitHub refuses one kind of call for one file for good, at every step in turn."""
    names = ["feed-state.tar.gz", "next-feed-state.tar.gz", "feed-state-before.tar.gz", "next-india.jsonl.gz", "india.jsonl.gz", "summary.json", "next-summary.json"]
    hit = 0
    for i, (what, name) in enumerate((w, n) for w in ("upload", "rename", "delete") for n in names):
        rel = before(tmp_path / f"a{i}")
        rel._add("feed-state-before.tar.gz", state(tmp_path / f"b{i}", 90))
        rel.fail = lambda w, n: (w, n) == (what, name)
        try:
            fr.publish(gh(rel), feed(tmp_path / f"n{i}", 120))
        except fr.Problem:
            hit += 1
        rel.fail = lambda w, n: False
        assert fr.restore(gh(rel), tmp_path / f"r{i}") >= 90, (what, name)
    assert hit >= 8


def test_an_error_that_passes_is_tried_again(tmp_path):
    rel, left = before(tmp_path), [2]

    def twice(what, name):
        left[0] -= 1 if what == "delete" and left[0] > 0 else 0
        return what == "delete" and left[0] > 0
    rel.fail = twice
    fr.publish(gh(rel), feed(tmp_path / "new", 120))
    assert rel.files["india.jsonl.gz"] == b"new"


def test_a_damaged_state_gives_way_to_the_one_before_and_never_to_nothing(tmp_path):
    rel = before(tmp_path)
    rel.files["feed-state-before.tar.gz"], rel.ids["feed-state-before.tar.gz"] = rel.files["feed-state.tar.gz"], 77
    rel.files["feed-state.tar.gz"] = rel.files["feed-state.tar.gz"][:200]
    assert fr.restore(gh(rel), tmp_path / "x") == 100 and (tmp_path / "x" / "us-sponsors.csv").read_bytes() == b"weekly"
    del rel.files["feed-state-before.tar.gz"], rel.files["feed-state.tar.gz"]
    with pytest.raises(fr.Problem, match="stops here"):
        fr.restore(gh(rel), tmp_path / "y")
    assert fr.restore(gh(rel), tmp_path / "y", start_over=True) == 0
    assert fr.restore(gh(Release()), tmp_path / "z") == 0        # a new fork has nothing to lose


def test_a_scan_that_lost_most_career_pages_is_not_published(tmp_path):
    rel = before(tmp_path)
    was = dict(rel.files)
    with pytest.raises(fr.Problem, match="Something was lost"):
        fr.publish(gh(rel), feed(tmp_path / "new", 40))
    assert rel.files == was
    fr.publish(gh(rel), tmp_path / "new" / "feed", start_over=True)
    assert rel.files["india.jsonl.gz"] == b"new"


def test_the_workflows_use_it_and_publish_nothing_after_a_failed_restore():
    scan = (ROOT / ".github/workflows/scan.yml").read_text(encoding="utf-8")
    both = scan + (ROOT / ".github/workflows/registers.yml").read_text(encoding="utf-8")
    assert "--clobber" not in both and "feed_release.py restore" in scan and "feed_release.py publish" in scan and "feed_release.py put" in both
    after = scan[scan.index("Publish the feed"):scan.index("Start the next scan")]
    assert all("steps.merge.outcome == 'success' && github.ref == 'refs/heads/main'" in x for x in after.splitlines() if "if: always()" in x)
    assert "needs.prepare.result == 'success'" in scan          # the restore is in the first job


def test_the_saved_state_leaves_out_what_every_scan_writes_again(tmp_path):
    d = feed(tmp_path, 5)
    (d / "state").mkdir()
    for n in ("state/all.jsonl.gz", "state/details.jsonl.gz", "jobs-us.jsonl.gz", "full.jsonl.gz", "history.json.gz"):
        (d / n).write_bytes(b"x")
    rel = Release()
    fr.publish(gh(rel), d)
    (tmp_path / "s.tar.gz").write_bytes(rel.files["feed-state.tar.gz"])
    with tarfile.open(tmp_path / "s.tar.gz") as t:
        names = set(t.getnames())
    assert {"feed/state/all.jsonl.gz", "feed/state/details.jsonl.gz", "feed/history.json.gz", "feed/boards.json"} <= names
    assert not names & {"feed/jobs-us.jsonl.gz", "feed/full.jsonl.gz", "feed/india.jsonl.gz"} and "jobs-us.jsonl.gz" in rel.files
