"""The review queue and apply kit: the phone way to work through roles. They change a role's stage and
never submit anything; the kit shows only what the person saved, never private numbers."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

APP = (Path(__file__).resolve().parent.parent / "dashboard" / "app.html").read_text()


def _fn(name: str) -> str:
    i = APP.index(f"function {name}(")
    return APP[i:APP.index("\nfunction ", i + 10)]


def test_queue_is_a_tab_on_phone_and_desktop():
    assert "'queue'" in APP[APP.index("const TABS"):APP.index("];", APP.index("const TABS"))]
    assert 'data-tab="queue"' in APP and 'id="p-queue"' in APP


def test_below_the_apply_line_needs_apply_anyway():
    q = _fn("renderQueue")
    assert "belowLine(j) ?" in q and "q-anyway" in q and "Apply anyway" in q
    assert "!belowLine(j)" in _fn("queueItems")  # fresh roles below the line aren't offered at all
    handler = APP[APP.index("act === 'q-anyway'"):APP.index("\n", APP.index("act === 'q-anyway'"))]
    assert "scoreOverride: true" in handler


def test_nothing_submits_from_the_queue():
    for name in ("renderQueue", "openKit", "queueItems"):
        body = _fn(name)
        assert "submit" not in re.sub(r"Nothing is submitted from this screen|submitted from here", "", body).lower(), name


def test_kit_never_shows_private_numbers():
    kit = _fn("openKit")
    for k in ("aadhaar", "pan", "passport", "dob", "dateOfBirth", "bank", "password"):
        assert f"a.{k}" not in kit
    assert "prefer not" in kit  # "Prefer not to say" isn't offered as an answer to copy


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_card_on_screen_never_changes_by_itself():
    """Found on an Android emulator: roles posted at the same time swapped places between redraws, so Approve could
    land on a different role from the one being read. A newer role must not push in front either."""
    line = lambda start: next(x for x in APP.splitlines() if x.startswith(start))  # noqa: E731
    code = "\n".join([line("const toDate"), line("const hoursSince"), line("const age "), line("const postedMs"), line("const byFresh"), line("const decOrder"), """
      const state = {jobs: new Map(), qLater: null}, waitingJobs = () => [], jobsArr = () => [...state.jobs.values()], belowLine = () => false, inWindow = () => true, byPriority = byFresh, wr = () => '',
        esc = String, safeUrl = () => '', obj = x => x || {}, fitPill = () => '', coLogo = () => '', metaLine = () => '', regionPill = fitPill, visaPill = fitPill, floorPill = fitPill, langPill = fitPill, payPill = fitPill, freshPill = fitPill, caughtUp = () => '';
      """, _fn("queueItems"), _fn("renderQueue"), """
      const t = new Date(Date.now() - 36e5).toISOString(), top = () => /data-act="q-approve" data-id="(\\w+)"/.exec(renderQueue())[1], seen = new Set();
      for (const i of [3, 1, 4, 2]) state.jobs.set('job' + i, {id: 'job' + i, stage: 'ready', postedAt: t, company: 'C' + i});
      for (let i = 0; i < 40000; i++) seen.add(queueItems()[0].j.id);
      const first = top(); state.jobs.set('job0', {id: 'job0', stage: 'ready', postedAt: new Date().toISOString(), company: 'New'});
      const after = top(); state.jobs.get(first).stage = 'approved'; const next = top(); state.qLater = new Set([next]); const later = top();
      console.log(JSON.stringify({seen: [...seen], first, after, next, later}));"""])
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert out == {"seen": ["job1"], "first": "job1", "after": "job1", "next": "job0", "later": "job2"}
