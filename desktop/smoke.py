"""Start the built desktop app for real and measure it. Used by the `desktop` workflow on every platform.

    python desktop/smoke.py <path to the app's program> [--out report.json]

It proves five things and fails if any is false:
  1. the app starts, starts its runtime, and its window reaches the runtime (the app writes a report when it has);
  2. a chat streams from a provider, through the runtime and the shell, into the window (the provider is a stand-in
     on this machine, so no account or cost is involved);
  3. it started within the startup budget;
  4. the app and everything it started use no more memory than the budget while idle;
  5. when the app is killed outright, as in a crash, no runtime process is left behind.
Budgets are the measurable requirements in docs/desktop/requirements.md (DSK-PERF-1, DSK-PERF-2, DSK-PERF-3, DSK-REL-1).
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]  # the stand-in provider lives with the tests and imports propelo
from test_desktop_runtime import (
    Upstream,
)

STARTUP_MS = 8000        # cold start on a shared build machine; the target on a user's computer is under 3 s
IDLE_MB = 400
IDLE_CPU = 5.0           # percent of one core, summed over the app's processes, while nothing is happening
LEFTOVER_WAIT_S = 6


def webview_helpers() -> set[int]:
    """macOS runs the web view in helper processes that the system starts, so they are not the app's children.

    Counting only the app's own process tree would leave out most of its memory there. The caller takes the helpers
    that appeared after the app started; on a build machine nothing else is opening web views at that moment.
    """
    if platform.system() != "Darwin":
        return set()
    return {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").startswith("com.apple.WebKit")}


def app_processes(pid: int, extra: set[int]) -> list[psutil.Process]:
    try:
        root = psutil.Process(pid)
        procs = [root] + root.children(recursive=True)
    except psutil.NoSuchProcess:
        return []
    for e in extra:
        try:
            procs.append(psutil.Process(e))
        except psutil.NoSuchProcess:
            pass
    return procs


def tree_mem(pid: int, extra: set[int] = frozenset()) -> tuple[float, list[str]]:
    procs = app_processes(pid, set(extra))
    if not procs:
        return 0.0, []
    total, names = 0, []
    for p in procs:
        try:
            # Memory only this process holds (USS). Summing RSS would count every shared system library once per process.
            try:
                mem = p.memory_full_info().uss
            except (psutil.AccessDenied, AttributeError):
                mem = p.memory_info().rss
            total += mem
            names.append(f"{p.name()} {mem / 1e6:.0f} MB")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return total / 1e6, names


def runtimes() -> list[int]:
    out = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower().startswith("propelo-runtime"):
            out.append(p.pid)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("app")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    report = {"platform": platform.platform(), "machine": platform.machine(), "app": a.app, "checks": {}}
    before = set(runtimes())
    helpers_before = webview_helpers()
    marker = Path(tempfile.mkdtemp()) / "smoke.json"
    t0 = time.time()
    up = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=up.serve_forever, daemon=True).start()
    proc = subprocess.Popen([a.app], env={**os.environ, "PROPELO_SMOKE_FILE": str(marker), "PROPELO_SMOKE_UPSTREAM": f"http://127.0.0.1:{up.server_address[1]}"})
    try:
        while time.time() - t0 < 60 and not marker.exists() and proc.poll() is None:
            time.sleep(0.1)
        started = marker.exists()
        report["checks"]["starts_and_window_reaches_runtime"] = started
        if started:
            time.sleep(0.3)
            app_report = json.loads(marker.read_text() or "{}")
            report["startupMs"] = app_report.get("startupMs")
            report["shortcutRegistered"] = app_report.get("shortcutOk")
            report["chat"] = app_report.get("chat")
            report["checks"]["chat_streams_through_the_shell"] = (report["chat"] or {}).get("text") == "Hello there" and (report["chat"] or {}).get("status") == "done"
            report["checks"]["startup_within_budget"] = (report["startupMs"] or 10**9) <= STARTUP_MS
            time.sleep(8)                                   # let it settle, then measure it idle
            helpers = webview_helpers() - helpers_before
            mb, names = tree_mem(proc.pid, helpers)
            report["idleMemoryMb"], report["processes"] = round(mb, 1), sorted(names)
            report["webviewHelpersCounted"] = len(helpers)
            procs = app_processes(proc.pid, helpers)
            for p in procs:
                try:
                    p.cpu_percent(None)                     # first call only sets the starting point
                except psutil.Error:
                    pass
            time.sleep(2.0)
            cpu = 0.0
            for p in procs:
                try:
                    cpu += p.cpu_percent(None)
                except psutil.Error:
                    pass
            report["idleCpuPercent"] = round(cpu, 1)
            report["checks"]["idle_memory_within_budget"] = 0 < mb <= IDLE_MB
            report["checks"]["idle_cpu_within_budget"] = report["idleCpuPercent"] <= IDLE_CPU
            report["checks"]["runtime_running"] = len(set(runtimes()) - before) >= 1
        else:
            report["note"] = f"the app exited with code {proc.poll()}" if proc.poll() is not None else "the app never reported ready within 60 s"
    finally:
        if proc.poll() is None:
            proc.kill()                                     # as in a crash: nothing gets to clean up
            proc.wait(10)
    deadline = time.time() + LEFTOVER_WAIT_S
    left = set(runtimes()) - before
    while left and time.time() < deadline:
        time.sleep(0.2)
        left = set(runtimes()) - before
    report["checks"]["no_runtime_left_after_kill"] = not left
    report["budgets"] = {"startupMs": STARTUP_MS, "idleMemoryMb": IDLE_MB, "idleCpuPercent": IDLE_CPU}
    report["ok"] = all(report["checks"].values()) and bool(report["checks"].get("starts_and_window_reaches_runtime"))
    text = json.dumps(report, indent=2)
    print(text)
    if a.out:
        Path(a.out).write_text(text)
    for pid in left:
        try:
            psutil.Process(pid).kill()
        except psutil.Error:
            pass
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
