"""The window's pages, ready to serve. They are built from desktop/ui with Node, so the tests build them when they are
missing or older than their source. On the build machines a missing build is a failure, never a skip."""

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "desktop" / "ui"
DIST = SRC / "dist"


def built() -> str:
    page = DIST / "index.html"
    parts = [p for d in ("src", "public") for p in (SRC / d).rglob("*") if p.is_file()] + [SRC / "index.html", SRC / "package.json", SRC / "vite.config.ts"]
    if page.exists() and page.stat().st_mtime >= max(p.stat().st_mtime for p in parts):
        return str(DIST)
    if os.environ.get("CI") and page.exists():
        return str(DIST)                                  # a fresh checkout gives every file the time of the checkout
    npm = shutil.which("npm")
    if not npm or not (SRC / "node_modules").is_dir():
        why = "the window isn't built: run `npm ci` and `npm run build` in desktop/ui"
        pytest.fail(why) if os.environ.get("CI") else pytest.skip(why)
    subprocess.run([npm, "run", "build"], cwd=SRC, check=True, capture_output=True, text=True)
    return str(DIST)


def until(page, js: str, seconds: float = 15):
    """Wait until something is true in the window. Playwright's own wait_for_function needs eval, which the window's
    security policy refuses, and the tests keep that policy."""
    end = time.monotonic() + seconds
    while not page.evaluate(js):
        assert time.monotonic() < end, f"never became true: {js}"
        page.wait_for_timeout(40)


def still(page, seconds: float = 8):
    """Wait until nothing on the screen is still arriving: every animation that has an end has ended. A check made while
    a notice fades in measures colours that nobody is shown for more than a moment, and on a slow machine a fixed wait
    lands in the middle of it (main, 31 December 2026: contrast 4.35 on a notice that passes once it has arrived)."""
    page.wait_for_timeout(120)          # long enough for what was just pressed to have started moving
    until(page, "document.getAnimations().every(a => a.playState !== 'running' || a.effect.getComputedTiming().iterations === Infinity)", seconds)
