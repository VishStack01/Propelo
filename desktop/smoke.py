"""Start the built desktop app for real and measure it. Used by the `desktop` workflow on every platform.

    python desktop/smoke.py <path to the app's program> [--out report.json]

It proves five things and fails if any is false:
  1. the app starts, starts its runtime, and its window reaches the runtime (the app writes a report when it has);
  2. a chat streams from a provider, through the runtime and the shell, into the window (the provider is a stand-in
     on this machine, so no account or cost is involved);
  3. it starts within the start-up budget once the system has seen it (the second start), and the very first
     start, which the system slows down by checking a new program, stays under a hard limit;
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

STARTUP_MS = 8000        # a start on a shared build machine once the system has seen the app; the target on a user's computer is under 3 s
FIRST_START_MS = 30000   # the very first start: measured at 2.3 to 11.3 s on build machines, so this only catches a start that has gone badly wrong
IDLE_MB = 400
IDLE_CPU = 5.0           # percent of one core, summed over the app's processes, while nothing is happening
LEFTOVER_WAIT_S = 6
READY_WAIT_S = 150       # how long the check waits for the app at all; start-up is judged against STARTUP_MS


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


def describe_propelo() -> list[str]:
    """Every Propelo process with its age and CPU time, for a report on a start that didn't finish."""
    out = []
    for p in psutil.process_iter(["name", "create_time", "status"]):
        name = (p.info["name"] or "")
        if name.lower().startswith("propelo"):
            try:
                cpu = sum(p.cpu_times()[:2])
            except psutil.Error:
                cpu = -1
            out.append(f"{name} pid {p.pid} {p.info['status']} age {time.time() - (p.info['create_time'] or 0):.0f}s cpu {cpu:.1f}s")
    return out


def runtimes() -> list[int]:
    out = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower().startswith("propelo-runtime"):
            out.append(p.pid)
    return out


def press(*steps) -> bool | None:
    """Press real keys through the system, as a keyboard would: (key, down). None when this machine doesn't allow it."""
    if sys.platform == "darwin":
        import ctypes
        cg = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        cg.CGPreflightPostEventAccess.restype = ctypes.c_bool
        if not cg.CGPreflightPostEventAccess():
            return None
        cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
        cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
        cg.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        codes, held = {"wake": 55, "c": 8}, False
        for key, down in steps:
            held = down if key == "wake" else held
            e = cg.CGEventCreateKeyboardEvent(None, codes[key], down)
            cg.CGEventSetFlags(e, 0x100000 if held else 0)
            cg.CGEventPost(0, e)
            time.sleep(0.08)
        return True
    if sys.platform == "win32":
        import ctypes
        for key, down in steps:
            ctypes.windll.user32.keybd_event({"wake": 0x11, "c": 0x43}[key], 0, 0 if down else 2, 0)
            time.sleep(0.08)
        return True
    return None


def wake_check(marker: Path) -> dict:
    """The wake key with C is a shortcut and must do nothing. The wake key alone must open the helper, drawn."""
    woke, drawn = Path(str(marker) + ".woke"), Path(str(marker) + ".helper")
    if press(("wake", True), ("c", True), ("c", False), ("wake", False)) is None:
        return {"wakeKey": "not tested: this machine doesn't let a program press keys"}
    time.sleep(1.0)
    quiet = not woke.exists()
    press(("wake", True), ("wake", False))
    t = time.time()
    while time.time() - t < 15 and not drawn.exists():
        time.sleep(0.1)
    return {"wakeKey": {"a_shortcut_does_not_wake": quiet, "a_tap_wakes": woke.exists(), "helper_drawn": drawn.exists(), "helperMs": round((time.time() - t) * 1000)}}


def point(x: int, y: int) -> bool | None:
    """Move the real pointer, the way a hand would: a few steps, so the system tells everybody. None when that isn't allowed."""
    for dx in (-6, -3, 0):
        if sys.platform == "darwin":
            import ctypes

            class At(ctypes.Structure):
                _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]
            cg = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
            cg.CGPreflightPostEventAccess.restype = ctypes.c_bool
            if not cg.CGPreflightPostEventAccess():
                return None
            cg.CGEventCreateMouseEvent.restype = ctypes.c_void_p
            cg.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, At, ctypes.c_uint32]
            cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
            cg.CGEventPost(0, cg.CGEventCreateMouseEvent(None, 5, At(x + dx, y), 0))
        elif sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.SetCursorPos(x + dx, y)
        else:
            return None
        time.sleep(0.05)
    return True


def screen_width() -> int:
    if sys.platform == "win32":
        import ctypes
        return ctypes.windll.user32.GetSystemMetrics(0)
    import ctypes
    cg = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
    cg.CGDisplayPixelsWide.restype = ctypes.c_size_t
    return cg.CGDisplayPixelsWide(cg.CGMainDisplayID())


def photograph(name: str, wide: int) -> str:
    """The top of the real screen, small, printed into the log so that a person can look at what the machine drew."""
    try:
        import base64
        import io

        from PIL import Image, ImageGrab
        if sys.platform == "darwin":
            f = Path(tempfile.mkdtemp()) / "s.png"
            subprocess.run(["screencapture", "-x", str(f)], check=True, timeout=20)
            shot = Image.open(f)
        else:
            shot = ImageGrab.grab()
        shot = shot.convert("RGB")
        scale = shot.width / wide
        shot = shot.crop((int((wide / 2 - 330) * scale), 0, int((wide / 2 + 330) * scale), int(330 * scale))).resize((660, 330))
        b = io.BytesIO()
        shot.save(b, "JPEG", quality=72)
        shot.save(f"notch-{name}.jpg", quality=85)
        print(f"PHOTO {name} {base64.b64encode(b.getvalue()).decode()}")
        return "taken"
    except Exception as e:  # noqa: BLE001 - only a picture; the checks don't depend on it
        return f"not taken: {e}"[:200]


def notch_check(marker: Path) -> dict:
    """Point at the notch with the real pointer: it has to open, and close again when the pointer leaves."""
    size = Path(str(marker) + ".notchsize")
    tall = lambda: json.loads(size.read_text() or "[0, 0]")[1] if size.exists() else 0        # noqa: E731

    def until(want, seconds=8):
        end = time.time() + seconds
        while time.time() < end:
            try:
                if want(tall()):
                    return True
            except ValueError:
                pass                                     # caught in the middle of being written
            time.sleep(0.05)
        return False
    wide, out = screen_width(), {}
    if point(wide // 2 + 400, 500) is None:
        return {"notchPointer": "not tested: this machine doesn't let a program move the pointer"}
    time.sleep(1.2)
    out["atRest"], photos = tall(), [photograph("rest", wide)]
    point(wide // 2, 3)
    t = time.time()
    opened = until(lambda h: h > 100)
    out["openedMs"] = round((time.time() - t) * 1000)
    time.sleep(1.0)
    out["open"] = tall()
    photos.append(photograph("open", wide))
    point(wide // 2 + 400, 500)
    closed = until(lambda h: 0 < h <= 60)
    out["photos"] = photos
    return {"notchPointer": {**out, "notch_opens_when_pointed_at": opened, "notch_closes_when_left": closed}}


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
    errlog = marker.with_name("app-stderr.txt")
    proc = subprocess.Popen([a.app], stderr=errlog.open("wb"),
                            env={**os.environ, "PROPELO_SMOKE_FILE": str(marker), "PROPELO_SMOKE_UPSTREAM": f"http://127.0.0.1:{up.server_address[1]}",
                                 "PROPELO_OWN_KEYS": "1"})          # the check talks to a stand-in provider, which a person can't set up
    try:
        while time.time() - t0 < READY_WAIT_S and not marker.exists() and proc.poll() is None:
            time.sleep(0.1)
        started = marker.exists()
        report["checks"]["starts_and_window_reaches_runtime"] = started
        if started:
            time.sleep(0.3)
            app_report = json.loads(marker.read_text() or "{}")
            report["startupMs"] = app_report.get("startupMs")
            report["runtimeReadyMs"] = app_report.get("runtimeReadyMs")
            report["afterTestChatMs"] = app_report.get("afterTestChatMs")
            report["shortcutRegistered"] = app_report.get("shortcutOk")
            report["chat"] = app_report.get("chat")
            report["checks"]["chat_streams_through_the_shell"] = (report["chat"] or {}).get("text") == "Hello there" and (report["chat"] or {}).get("status") == "done"
            report["checks"]["first_start_within_limit"] = (report["startupMs"] or 10**9) <= FIRST_START_MS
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
            looks = []                                      # five looks of two seconds: a program that is really busy is busy in most of them
            for _ in range(5):
                time.sleep(2.0)
                cpu = 0.0
                for p in procs:
                    try:
                        cpu += p.cpu_percent(None)
                    except psutil.Error:
                        pass
                looks.append(round(cpu, 1))
            report["idleCpuSamples"], report["idleCpuPercent"] = looks, sorted(looks)[2]
            report["checks"]["idle_memory_within_budget"] = 0 < mb <= IDLE_MB
            report["checks"]["idle_cpu_within_budget"] = report["idleCpuPercent"] <= IDLE_CPU
            report.update(wake_check(marker))
            if isinstance(report["wakeKey"], dict):
                report["checks"].update({k: v for k, v in report["wakeKey"].items() if isinstance(v, bool)})
            shape = Path(str(marker) + ".notch")                # the page inside the notch has asked the shell where the camera is, and drawn itself
            report["notch"] = json.loads(shape.read_text() or "{}") if shape.exists() else None
            report["checks"]["notch_drawn"] = isinstance(report["notch"], dict) and "real" in report["notch"]
            report.update(notch_check(marker))
            if isinstance(report["notchPointer"], dict):
                report["checks"].update({k: v for k, v in report["notchPointer"].items() if isinstance(v, bool)})
            report["checks"]["runtime_running"] = len(set(runtimes()) - before) >= 1
        else:
            report["note"] = f"the app exited with code {proc.poll()}" if proc.poll() is not None else f"the app never reported ready within {READY_WAIT_S} s"
            rt_marker = Path(str(marker) + ".runtime")
            report["runtimeReadyMs"] = int(rt_marker.read_text()) if rt_marker.exists() else None
            report["propeloProcesses"] = describe_propelo()
            report["appStderr"] = errlog.read_text(errors="replace")[-1500:] if errlog.exists() else ""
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
    if left:                                                # failed already; find out whether it was slow or stuck
        t_left = time.time()
        report["leftover"] = describe_propelo()
        while left and time.time() - t_left < 90:
            time.sleep(0.5)
            left = set(runtimes()) - before
        report["leftoverGoneAfterS"] = None if left else round(LEFTOVER_WAIT_S + time.time() - t_left, 1)
    if started and not report.get("leftover"):
        # A second start, for comparison: the first one includes everything the system does once for a new program
        # (unpacking, virus scanning, creating the web view's profile). Reported, not judged.
        marker2 = Path(tempfile.mkdtemp()) / "smoke.json"
        again = subprocess.Popen([a.app], env={**os.environ, "PROPELO_SMOKE_FILE": str(marker2)})
        try:
            t1 = time.time()
            while time.time() - t1 < 60 and not marker2.exists() and again.poll() is None:
                time.sleep(0.1)
            if marker2.exists():
                time.sleep(0.3)
                second = json.loads(marker2.read_text() or "{}")
                report["secondStartMs"], report["secondRuntimeReadyMs"] = second.get("startupMs"), second.get("runtimeReadyMs")
        finally:
            if again.poll() is None:
                again.kill()
                again.wait(10)
        deadline = time.time() + LEFTOVER_WAIT_S
        left = set(runtimes()) - before
        while left and time.time() < deadline:
            time.sleep(0.2)
            left = set(runtimes()) - before
        report["checks"]["no_runtime_left_after_kill"] = not left
    if started:
        report["checks"]["start_within_budget"] = (report.get("secondStartMs") or 10**9) <= STARTUP_MS
    report["budgets"] = {"startMs": STARTUP_MS, "firstStartMs": FIRST_START_MS, "idleMemoryMb": IDLE_MB, "idleCpuPercent": IDLE_CPU}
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
