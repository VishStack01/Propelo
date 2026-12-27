"""The engine every task runs on. The model may suggest a step; this file decides whether it happens, writes down that
it is about to, does it once, and keeps the proof.

Five things, and nothing else, cross between the layers:

  Task   something a person wants done. States: running, waiting (for the person), done, stopped, failed, unsure.
  Step   one use of one tool inside a task. It is written to the disk before it starts and again when it ends.
         States: ready, waiting (for a yes), doing, done, failed, unsure, refused, dropped (the task ended first).
  Tool   what can be done: the scope it touches, whether it may be repeated, and how its result is checked.
  Grant  a person's yes. It covers one scope, one place and exactly the arguments they were shown, for one task, once.
  Proof  why we believe a step worked: True, False, or None when nobody can tell. None is never treated as True.

A step that was under way when the app died is repeated only if its tool says that is harmless. Otherwise its tool may
look at the world and settle it, and if it can't, the person is asked. The rules are in docs/agent/contracts.md.
"""

from __future__ import annotations

import hashlib
import json
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from .store import Store, now

# What a tool can touch. "allow" needs no question, "ask" needs a grant.
SCOPES = {
    "jobs:read": "allow", "jobs:write": "allow", "jobs:decide": "ask", "details:read": "allow",
    "web:open": "ask", "web:read": "allow", "form:type": "ask", "form:submit": "ask",
    "model:ask": "ask", "message:draft": "allow", "message:send": "ask", "skill:read": "allow",
}
# Nothing can grant these: not a setting, not a skill, not a model, not a person in a hurry.
NEVER = {"account:create", "captcha:solve", "secret:read", "message:send-as-linkedin", "site:forbidden"}
OVER = ("done", "stopped", "failed")


class Refused(PermissionError):
    """The gate said no. The text is for the person."""


class NeedsYou(PermissionError):
    """The gate needs a person's yes first."""

    def __init__(self, step: dict, text: str):
        super().__init__(text)
        self.step = step


class NotDone(RuntimeError):
    """Raised by a tool that is certain nothing happened, so the step can be called failed and not unsure."""


@dataclass(frozen=True)
class Proof:
    ok: bool | None
    by: str = ""             # who or what says so: "the employer's page", "read back from the form", "you"
    words: str = ""

    def doc(self) -> dict:
        return {"ok": self.ok, "by": self.by, "words": self.words[:500]}


@dataclass(frozen=True)
class Tool:
    name: str
    does: str                                           # one plain sentence, shown to the person and to a model
    scope: str
    run: Callable[[dict, dict], dict | None]            # (task, args) -> result that can be written down
    args: dict[str, type] = field(default_factory=dict)
    target: Callable[[dict], str] = lambda a: ""        # the place it touches: a website, a file
    repeat: bool = False                                # may it be done again without harm?
    check: Callable[[dict, dict, dict], Proof] | None = None
    settle: Callable[[dict, dict], Proof] | None = None     # after a crash: did it happen?
    key: Callable[[dict], str] | None = None            # an effect that may exist once ever, whatever the task


def seal(args) -> str:
    """A short fingerprint of exactly what was shown."""
    return hashlib.sha256(json.dumps(args, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:32]


class Engine:
    def __init__(self, store: Store):
        self.store, self.tools = store, {}
        self._lock = threading.RLock()

    def add(self, *tools: Tool) -> None:
        for t in tools:
            if t.scope not in SCOPES and t.scope not in NEVER:
                raise ValueError(f"{t.name} names a scope that doesn't exist: {t.scope}")
            if t.name in self.tools:
                raise ValueError(f"There are two tools called {t.name}.")
            self.tools[t.name] = t

    # ---- tasks
    def begin(self, kind: str, goal: str, about: str = "", data: dict | None = None) -> dict:
        tid, t = uuid.uuid4().hex, now()
        self.store._q("INSERT INTO tasks(id, kind, goal, about, state, note, data, created_at, updated_at) VALUES(?,?,?,?,'running','',?,?,?)", (tid, kind, goal[:300], about, json.dumps(data or {}), t, t))
        return self.task(tid)

    def task(self, tid: str) -> dict | None:
        r = self.store._q("SELECT * FROM tasks WHERE id=?", (tid,))
        return {**r[0], "data": json.loads(r[0]["data"])} if r else None

    def mark(self, tid: str, state: str, note: str = "") -> None:
        """A task that is over stays over."""
        if state not in ("running", "waiting", "unsure", *OVER):
            raise ValueError(f"No such state: {state}")
        with self.store.together():
            self.store._q(f"UPDATE tasks SET state=?, note=?, updated_at=? WHERE id=? AND state NOT IN ({','.join('?' * len(OVER))})", (state, note[:300], now(), tid, *OVER))
            if state in OVER:           # what hadn't started never will
                self.store._q("UPDATE steps SET state='dropped', at=? WHERE task=? AND state IN ('ready','waiting')", (now(), tid))

    def steps(self, tid: str) -> list[dict]:
        return [self._step(r) for r in self.store._q("SELECT * FROM steps WHERE task=? ORDER BY n", (tid,))]

    @staticmethod
    def _step(r: dict) -> dict:
        return {**r, "args": json.loads(r["args"]), "result": json.loads(r["result"]), "proof": json.loads(r["proof"])}

    def _one(self, sid: str) -> dict:
        return self._step(self.store._q("SELECT * FROM steps WHERE id=?", (sid,))[0])

    def taken(self, key: str) -> dict | None:
        """The step that already did, or may have done, something that can only happen once."""
        r = self.store._q("SELECT * FROM steps WHERE key=? AND state IN ('doing','unsure','done') ORDER BY at DESC LIMIT 1", (key,)) if key else []
        return self._step(r[0]) if r else None

    # ---- the gate
    def _valid(self, tool: Tool, args: dict) -> None:
        if not isinstance(args, dict) or set(args) != set(tool.args):
            raise Refused(f"{tool.name} was asked for with the wrong details.")
        for k, kind in tool.args.items():
            if not isinstance(args[k], kind) or isinstance(args[k], bool) and kind is not bool:
                raise Refused(f"{tool.name} was asked for with the wrong details.")

    def decide(self, task: dict, step_id: str, tool: Tool, args: dict) -> tuple[str, str]:
        """allow, ask or refuse, and why. Every answer is written down, also the refusals."""
        where, grant = tool.target(args), None
        if tool.scope in NEVER:
            got = ("refuse", "Propelo never does this.")
        elif task["state"] in OVER:
            got = ("refuse", "This task is over.")
        elif tool.key and self.taken(tool.key(args)):
            got = ("refuse", "This was done before, or may have been. It never happens twice.")
        elif SCOPES[tool.scope] == "allow":
            got = ("allow", "No question needed.")
        else:
            grant = self.store._q("SELECT id FROM grants WHERE task=? AND scope=? AND target=? AND seal=? AND used_at=''", (task["id"], tool.scope, where, seal(args)))
            got = ("allow", "You said yes.") if grant else ("ask", "Needs your yes.")
        self.store._q("INSERT INTO gate(at, task, step, tool, scope, target, decision, why) VALUES(?,?,?,?,?,?,?,?)", (now(), task["id"], step_id, tool.name, tool.scope, where[:300], *got))
        if grant and got[0] == "allow":
            self.store._q("UPDATE grants SET used_at=? WHERE id=?", (now(), grant[0]["id"]))
        return got

    def refuse(self, tid: str, name: str, why: str) -> None:
        """Written down when a layer above the gate already said no, so the record holds every attempt."""
        t = self.tools.get(name)
        self.store._q("INSERT INTO gate(at, task, step, tool, scope, target, decision, why) VALUES(?,?,'',?,?,'','refuse',?)", (now(), tid, name[:60], t.scope if t else "", why))

    def grant(self, tid: str, name: str, args: dict, by: str) -> None:
        """A person's yes to exactly this. `by` is who said it: only code that runs on a press of a button may call this."""
        tool = self.tools[name]
        self._valid(tool, args)
        if tool.scope in NEVER:
            raise Refused("Propelo never does this.")
        self.store._q("INSERT INTO grants(id, task, scope, target, seal, by, at, used_at) VALUES(?,?,?,?,?,?,?,'')", (uuid.uuid4().hex, tid, tool.scope, tool.target(args), seal(args), by, now()))

    # ---- doing one step
    def do(self, tid: str, name: str, args: dict | None = None) -> dict:
        """Ask the gate, write down that it starts, do it, check it, write down how it ended. Returns the finished step."""
        args = args or {}
        tool, task = self.tools.get(name), self.task(tid)
        if not tool or not task:
            raise Refused("There is no such tool." if task else "There is no such task.")
        self._valid(tool, args)
        with self._lock, self.store.together():
            old = self.store._q("SELECT * FROM steps WHERE task=? AND tool=? AND seal=? AND state IN ('ready','waiting') ORDER BY n LIMIT 1", (tid, name, seal(args)))
            if old:
                sid = old[0]["id"]
            else:
                sid, n = uuid.uuid4().hex, self.store._q("SELECT COALESCE(MAX(n), 0) + 1 AS n FROM steps WHERE task=?", (tid,))[0]["n"]
                self.store._q("INSERT INTO steps(id, task, n, tool, args, seal, key, state, tries, result, proof, note, at) VALUES(?,?,?,?,?,?,?,'ready',0,'{}','{}','',?)",
                              (sid, tid, n, name, json.dumps(args), seal(args), tool.key(args) if tool.key else "", now()))
            say, why = self.decide(task, sid, tool, args)
            state = {"allow": "doing", "ask": "waiting", "refuse": "refused"}[say]
            self.store._q("UPDATE steps SET state=?, tries=tries+?, note=?, at=? WHERE id=?", (state, say == "allow", "" if say == "allow" else why, now(), sid))
        if say == "ask":
            raise NeedsYou(self._one(sid), why)
        if say == "refuse":
            raise Refused(why)
        return self._run(task, tool, args, sid)

    def _run(self, task: dict, tool: Tool, args: dict, sid: str) -> dict:
        try:
            result = tool.run(task, args) or {}
            proof = tool.check(task, args, result) if tool.check else Proof(None, "", "Nobody checked.")
        except NotDone as e:
            self._end(sid, "failed", {}, Proof(False, tool.name, str(e)), str(e))
            raise
        except BaseException as e:
            # It broke in the middle. If it may be repeated that is a plain failure; if not, nobody knows, and we say so.
            self._end(sid, "failed" if tool.repeat else "unsure", {}, Proof(False if tool.repeat else None, tool.name, str(e)), str(e))
            raise
        self._end(sid, {True: "done", False: "failed", None: "unsure"}[proof.ok], result, proof)
        return self._one(sid)

    def _end(self, sid: str, state: str, result: dict, proof: Proof, note: str = "") -> None:
        self.store._q("UPDATE steps SET state=?, result=?, proof=?, note=?, at=? WHERE id=? AND state='doing'", (state, json.dumps(result), json.dumps(proof.doc()), note[:300], now(), sid))

    def settle(self, sid: str, proof: Proof) -> None:
        """What nobody knew is known now: the person said, or the world was looked at."""
        self.store._q("UPDATE steps SET state=?, proof=?, at=? WHERE id=? AND state IN ('unsure','done')", ({True: "done", False: "failed", None: "unsure"}[proof.ok], json.dumps(proof.doc()), now(), sid))

    # ---- after a crash
    def recover(self, kind: str) -> list[dict]:
        """The tasks that were open when the app died, each step under way put in its true state. Nothing is done here."""
        out = []
        for r in self.store._q(f"SELECT id FROM tasks WHERE kind=? AND state NOT IN ({','.join('?' * len(OVER))}) ORDER BY created_at", (kind, *OVER)):
            task = self.task(r["id"])
            for s in self.steps(task["id"]):
                if s["state"] != "doing":
                    continue
                tool = self.tools.get(s["tool"])
                if tool and tool.repeat:
                    self.store._q("UPDATE steps SET state='ready', note='The app closed during this. It is safe to do again.' WHERE id=?", (s["id"],))
                    continue
                proof = tool.settle(task, s["args"]) if tool and tool.settle else Proof(None, "", "The app closed during this.")
                self._end(s["id"], {True: "done", False: "failed", None: "unsure"}[proof.ok], {}, proof, proof.words)
            out.append({**task, "steps": self.steps(task["id"])})
        return out

    def seen(self, tid: str) -> list[dict]:
        """What the gate was asked, and what it answered."""
        return self.store._q("SELECT at, tool, scope, target, decision, why FROM gate WHERE task=? ORDER BY n", (tid,))
