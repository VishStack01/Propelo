"""One application driven from start to finish in a process of its own, which can be made to die at the Nth write to its file.
Used by test_desktop_engine.py. Run it twice: once to die, once to carry on as a person would."""

import base64
import json
import os
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from propelo.desktop.apply import Apply  # noqa: E402
from propelo.desktop.browser import Chrome  # noqa: E402
from propelo.desktop.hunt import Hunt  # noqa: E402
from propelo.desktop.store import Store  # noqa: E402

ME = {"first_name": "Asha", "last_name": "Rao", "email": "asha@example.com", "phone": "+44 7700 900123", "city": "Leeds"}


DIE = [0]


def die():
    """End this program at once, the way a crash or a power cut does: no goodbye, no tidying up. It never returns. On a
    Mac a thread other than the first can run a little longer after the process is told to die, long enough to send one
    more message to Chrome. Three Mac runs on 28 December 2026 had the application go out in the case that is killed just
    before Submit is pressed (AG-28). So the thread that asks for the kill stops here and does nothing more."""
    os.kill(os.getpid(), signal.SIGKILL)
    while True:
        time.sleep(60)


def main(folder: str, url: str, program: str, die_at: int, truth: str) -> None:
    here, writes, DIE[0] = Path(folder), [0], die_at
    armed = [False]
    real = Store._q

    def counted(self, sql, args=()):
        out = real(self, sql, args)
        if armed[0] and not sql.lstrip().upper().startswith("SELECT"):
            writes[0] += 1
            if writes[0] == die_at:
                die()       # no goodbye, no tidying up
        return out
    Store._q = counted
    store = Store(here / "p.db")
    hunt = Hunt(store, here)
    fresh = not store.hunt_jobs()
    if fresh:
        store.put("hunt:profile", {"roles": ["data analyst"], "years": 2, "home": "GB", "countries": ["GB"], "remote": False, "needsVisa": True})
        store.hunt_apply([{"id": "n1", "title": "Data Analyst", "company": "Northwind", "location": "London, United Kingdom", "url": url, "checks": [], "risk": {"level": "ok", "reasons": []}, "skills": []}], set())
        hunt.move("n1", "approved")
        hunt.save_resume("cv.txt", base64.b64encode(b"Asha Rao asha@example.com analyst with SQL and Python").decode())
    a = Apply(store, hunt, Chrome(here / "chrome", program, ("--headless=new", "--no-sandbox", "--disable-background-networking")))
    a.patience = 2
    a.read_posting = lambda url: {"text": "We want to hear from analysts who care about numbers. " * 12}
    if fresh:
        a.save_details(ME)
        a.save_rights({"country": "GB", "authorized": True, "needs_sponsorship": True})
    armed[0] = True
    found = store.hunt_job("n1")
    first = {"stage": found["stage"], "apply": (found.get("apply") or {}).get("state", "")}
    if first["apply"] == "unsure":                         # the person looks in their email and says what is true
        a.said("n1", truth == "yes")
    if store.hunt_job("n1")["stage"] == "approved":
        drive(a)
    j = store.hunt_job("n1")
    steps = [(s["tool"], s["state"], s["tries"]) for t in store._q("SELECT id FROM tasks ORDER BY created_at") for s in a.engine.steps(t["id"])]
    print(json.dumps({"writes": writes[0], "found": first, "stage": j["stage"], "apply": j["apply"]["state"], "steps": steps, "tasks": [t["state"] for t in store._q("SELECT state FROM tasks ORDER BY created_at")],
                      "repeatable": sorted(n for n, t in a.engine.tools.items() if t.repeat), "logs": sum("page said" in x["text"] for x in store.activity())}))
    a.close()
    store.close()


def drive(a) -> None:
    def until(*states):
        end = time.monotonic() + 40
        while a.run["state"] not in states:
            assert time.monotonic() < end, a.run["say"]
            time.sleep(.03)
    a.start("n1")
    until("asking")
    for words, value in (("Notice", "Up to 30 days"), ("Why", "I like the numbers."), ("privacy", True)):
        a.answer({"key": next(r["id"] for r in a.public()["rows"] if words in r["label"]), "value": value})
    a.fill()
    until("yours")
    time.sleep(.3)
    if os.environ.get("PRESSES") == "propelo":             # the person says "Send it" and Propelo presses
        a.chrome().ask("Runtime.evaluate", {"expression": "dob.value = '1999-01-02'"}, a.chrome().page)
        end = time.monotonic() + 20
        while a.run["hold"] or not a.run["button"]:
            assert time.monotonic() < end, a.run["hold"]
            time.sleep(.03)
        if DIE[0] in (-3, -4):                             # the button is pressed (or is about to be), and nothing is written down yet
            run = a.chrome().run

            def pressed(place, js, arg=None, **k):
                if k.get("once") and DIE[0] == -3:
                    die()
                out = run(place, js, arg, **k)
                if k.get("once"):
                    time.sleep(1)
                    die()
                return out
            a.chrome().run = pressed
        a.send(a.public()["seal"])
        return until("sent", "unsure")
    if DIE[0] == -1:                                       # the form is filled in and the person is still reading it
        die()
    if DIE[0] == -2:                                       # Propelo's next look is held back, so a fast computer can't see the answer first
        wait = a._stop.wait
        a._stop.wait = lambda s: wait(60)
        time.sleep(1.5)
    a.chrome().ask("Runtime.evaluate", {"expression": "dob.value = '1999-01-02'; ok.checked = true; document.querySelector('[type=submit]').click()"}, a.chrome().page)
    if DIE[0] == -2:                                       # they pressed Submit, and Propelo hasn't looked yet
        time.sleep(1)                                      # long enough for the application to leave
        die()
    until("sent", "unsure")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
