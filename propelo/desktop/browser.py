"""One Chrome window that Propelo opens for application forms, kept apart from the person's own.

It is the Chrome already on the computer, started with its own folder: none of the person's tabs, history or saved
passwords are in it. Propelo talks to it through a private pipe that only this process holds. No network port is
opened, so no other program can reach it. When Propelo closes, the window closes.

This file moves pages, reads them and runs our own small scripts in them. It has no way to press Enter or to move the
mouse, on purpose. The one script that presses Submit is in form.py, and only one gated step runs it.
"""

from __future__ import annotations

import base64
import contextlib
import fcntl
import json
import os
import shutil
import signal
import sys
import threading
import time
from pathlib import Path

PLACES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
          "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
          "/Applications/Chromium.app/Contents/MacOS/Chromium"]
NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"]


class BrowserGone(Exception):
    """The window was closed, or never opened. The text is for the person."""


def find_chrome() -> str:
    for p in PLACES if sys.platform == "darwin" else []:
        if os.access(f := os.path.expanduser(p), os.X_OK):
            return f
    return next((f for n in NAMES if (f := shutil.which(n))), "")


class Chrome:
    def __init__(self, folder: str | Path, program: str = "", extra: tuple[str, ...] = ()):
        self.folder, self.program, self.extra = Path(folder), program, extra
        self._id, self._wait, self._lock = 0, {}, threading.Lock()
        self._out, self._pid, self.page, self.frames, self.worlds, self._gone = -1, 0, "", {}, {}, threading.Event()
        self._gone.set()

    @property
    def open(self) -> bool:
        return not self._gone.is_set()

    # ---- the program
    def start(self) -> None:
        if self.open:
            return
        program = self.program or find_chrome()
        if not program:
            raise BrowserGone("Propelo needs Google Chrome to fill in forms, and couldn't find it on this computer.")
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Chrome reads our requests on its handle 3 and answers on 4. Move ours out of the way of those numbers first.
        theirs_in, ours_out = os.pipe()
        ours_in, theirs_out = os.pipe()
        high = [fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 20) for fd in (theirs_in, ours_out, ours_in, theirs_out)]
        for fd in (theirs_in, ours_out, ours_in, theirs_out):
            os.close(fd)
        t_in, self._out, o_in, t_out = high
        null = os.open(os.devnull, os.O_RDWR | os.O_CLOEXEC)
        args = [program, f"--user-data-dir={self.folder}", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check",
                "--window-size=1100,900", *self.extra, "about:blank"]
        try:
            self._pid = os.posix_spawn(program, args, os.environ, file_actions=[
                (os.POSIX_SPAWN_DUP2, null, 0), (os.POSIX_SPAWN_DUP2, null, 1), (os.POSIX_SPAWN_DUP2, null, 2),
                (os.POSIX_SPAWN_DUP2, t_in, 3), (os.POSIX_SPAWN_DUP2, t_out, 4)], setpgroup=0)
        except OSError as e:
            os.close(self._out)
            os.close(o_in)
            raise BrowserGone(f"Chrome didn't start: {e.strerror}.") from e
        finally:
            for fd in (t_in, t_out, null):
                os.close(fd)
        self._gone.clear()
        self.page, self.frames, self.worlds = "", {}, {}
        threading.Thread(target=self._read, args=(o_in, self._pid), daemon=True).start()
        try:
            for _ in range(100):
                pages = [t for t in self.ask("Target.getTargets")["targetInfos"] if t["type"] == "page"]
                if pages:
                    break
                time.sleep(.05)
            self._attach(pages[0]["targetId"])
        except (BrowserGone, IndexError) as e:
            self.close()
            raise BrowserGone("Chrome didn't open. If a Propelo Chrome window is still open from before, close it and try again.") from e

    def _read(self, fd: int, pid: int) -> None:
        with contextlib.suppress(OSError, ValueError), os.fdopen(fd, "rb") as f:
            left = b""
            while got := f.read1(1 << 16):
                *whole, left = (left + got).split(b"\0")
                for raw in whole:
                    self._heard(json.loads(raw))
        self._gone.set()
        with self._lock:
            waiting, self._wait = self._wait, {}
        for w in waiting.values():
            w["done"].set()
        with contextlib.suppress(OSError):
            os.waitpid(pid, 0)

    def _heard(self, m: dict) -> None:
        if "id" in m:
            with self._lock:
                w = self._wait.pop(m["id"], None)
            if w:
                w["got"] = m
                w["done"].set()
        elif m.get("method") == "Target.attachedToTarget" and m["params"]["targetInfo"]["type"] == "iframe":
            self.frames[m["params"]["sessionId"]] = m["params"]["targetInfo"]["targetId"]   # a form from another site inside the page
        elif m.get("method") == "Target.detachedFromTarget":
            self.frames.pop(m["params"]["sessionId"], None)
            if m["params"]["sessionId"] == self.page:
                self.page = ""

    def ask(self, method: str, params: dict | None = None, session: str = "", seconds: float = 20) -> dict:
        if not self.open:
            raise BrowserGone("The Chrome window was closed.")
        with self._lock:
            self._id += 1
            n, w = self._id, {"done": threading.Event(), "got": None}
            self._wait[n] = w
            data = json.dumps({"id": n, "method": method, "params": params or {}, **({"sessionId": session} if session else {})}).encode() + b"\0"
            try:
                while data:
                    data = data[os.write(self._out, data):]
            except OSError as e:
                self._gone.set()
                raise BrowserGone("The Chrome window was closed.") from e
        if not w["done"].wait(seconds):
            raise BrowserGone("The page in Chrome stopped answering.")
        if w["got"] is None:
            raise BrowserGone("The Chrome window was closed.")
        if "error" in w["got"]:
            raise LookupError(w["got"]["error"].get("message", ""))       # a frame that went away, for example
        return w["got"]["result"]

    def _attach(self, target: str) -> None:
        self.page = self.ask("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        self.ask("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True}, self.page)
        self.ask("Page.enable", session=self.page)

    def close(self) -> None:
        if self.open:
            with contextlib.suppress(BrowserGone, LookupError):
                self.ask("Browser.close", seconds=3)
            if not self._gone.wait(4):
                with contextlib.suppress(OSError):
                    os.killpg(self._pid, signal.SIGKILL)
                self._gone.wait(4)
        if self._out >= 0:
            with contextlib.suppress(OSError):
                os.close(self._out)
            self._out = -1

    # ---- the page
    def go(self, url: str) -> None:
        self.start()
        if not self.page:                                       # the tab was closed but the window wasn't
            self.frames = {}
            self._attach(self.ask("Target.createTarget", {"url": "about:blank"})["targetId"])
        got = self.ask("Page.navigate", {"url": url}, self.page, 40)
        if got.get("errorText"):
            raise BrowserGone("That page didn't open. Check your internet connection.")

    def places(self) -> list[tuple[str, str]]:
        """Every document in the tab as (session, frame): the page itself first, then what is inside it."""
        if not self.page:
            raise BrowserGone("The tab with the form was closed.")
        out = []
        for s in (self.page, *list(self.frames)):
            try:
                tree = self.ask("Page.getFrameTree", session=s)["frameTree"]
            except LookupError:
                continue
            todo = [tree]
            while todo:
                t = todo.pop(0)
                out.append((s, t["frame"]["id"]))
                todo += t.get("childFrames", [])
        return out

    def run(self, place: tuple[str, str], js: str, arg=None, seconds: float = 20, handle: bool = False, once: bool = False):
        """Run our own function in a page, in a separate world the page's scripts can't see or change."""
        if once and place not in self.worlds:
            raise LookupError("This page was never read.")
        s, call = place[0], {"expression": f"({js})({json.dumps(arg)})", "awaitPromise": True, "returnByValue": not handle}
        try:
            got = self.ask("Runtime.evaluate", {**call, "contextId": self.worlds[place]}, s, seconds)
        except (KeyError, LookupError):                         # none yet, or the page moved on and took it along
            if once:                                            # it may have run before the page moved on, so never a second time
                raise
            self.worlds[place] = self.ask("Page.createIsolatedWorld", {"frameId": place[1], "worldName": "propelo"}, s)["executionContextId"]
            got = self.ask("Runtime.evaluate", {**call, "contextId": self.worlds[place]}, s, seconds)
        if "exceptionDetails" in got:
            raise LookupError(got["exceptionDetails"].get("exception", {}).get("description", "")[:200])
        return got["result"].get("objectId") if handle else got["result"].get("value")

    def attach_file(self, place: tuple[str, str], js: str, arg, path: str) -> None:
        self.ask("DOM.setFileInputFiles", {"files": [path], "objectId": self.run(place, js, arg, handle=True)}, place[0])

    def picture(self) -> bytes:
        return base64.b64decode(self.ask("Page.captureScreenshot", {"format": "jpeg", "quality": 70, "captureBeyondViewport": True}, self.page)["data"])

    def show(self) -> None:
        self.ask("Page.bringToFront", session=self.page)
