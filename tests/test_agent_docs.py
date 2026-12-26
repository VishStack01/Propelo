"""The agent's progress register stays honest: no status without its evidence, and no stage ahead of the one before it."""

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "agent"
STATUSES = {"BUILT", "FUNCTIONAL", "PRODUCTION-READY", "NOT TESTED", "FAILED", "BLOCKED", "NOT BUILT"}


def _rows():
    with (DOCS / "feature-matrix.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_a_status_is_earned():
    tests = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py"))
    rows = _rows()
    assert len({r["Id"] for r in rows}) == len(rows) >= 20
    for r in rows:
        assert r["Status"] in STATUSES, r["Id"]
        for col in ("Positive test", "Negative test"):
            assert not r[col] or f"def {r[col]}(" in tests, f"{r['Id']} names a test that doesn't exist: {r[col]}"
        if r["Status"] in ("FUNCTIONAL", "PRODUCTION-READY"):
            assert r["Positive test"] and r["Negative test"] and r["Evidence"] and r["Result"].startswith("Passed"), r["Id"]
        if r["Status"] == "PRODUCTION-READY":
            assert re.search(r"real (person|employer|computer)", r["Evidence"]) and not r["Limits"], f"{r['Id']}: production-ready needs real-world evidence and no open limits"
        if r["Status"] == "NOT BUILT":
            assert not r["Evidence"] and not r["Where"], r["Id"]
        assert all((ROOT / w).exists() for w in re.findall(r"(?:propelo|desktop|service)/[\w./-]*", r["Where"])), r["Id"]


def test_no_stage_is_ahead_of_the_one_before_it():
    text = (DOCS / "README.md").read_text(encoding="utf-8")
    states = re.findall(r"^\| (\d+)(?:\.| to \d+) .*\| ([^|]+) \|$", text, re.M)
    assert states and states[0][0] == "1"
    open_ = False
    for n, state in states:
        assert not (open_ and state.strip() != "Not started"), f"stage {n} has started before the one before it was accepted"
        open_ = open_ or not state.strip().startswith("Accepted")
    for f in DOCS.glob("*.md"):
        assert "—" not in f.read_text(encoding="utf-8"), f.name
    issues = (DOCS / "issues.md").read_text(encoding="utf-8")
    tests = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py"))
    for name in re.findall(r"`(test_\w+)`", issues):
        assert f"def {name}(" in tests, name
