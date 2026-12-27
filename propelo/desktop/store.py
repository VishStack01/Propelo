"""Chats, jobs, settings and token counts, in one SQLite file in the app's data folder on this computer."""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL, content TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'done', error TEXT NOT NULL DEFAULT '',
  provider TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '', input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS messages_conv ON messages(conversation_id, created_at);
CREATE TABLE IF NOT EXISTS usage(month TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER NOT NULL DEFAULT 0,
  output_tokens INTEGER NOT NULL DEFAULT 0, replies INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(month, provider, model));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS hunt_jobs(id TEXT PRIMARY KEY, stage TEXT NOT NULL, doc TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS hunt_activity(n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL,
  text TEXT NOT NULL, job_id TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, kind TEXT NOT NULL, goal TEXT NOT NULL, about TEXT NOT NULL DEFAULT '', state TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '', data TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS steps(id TEXT PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, n INTEGER NOT NULL, tool TEXT NOT NULL, args TEXT NOT NULL,
  seal TEXT NOT NULL, key TEXT NOT NULL DEFAULT '', state TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0, result TEXT NOT NULL, proof TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL, UNIQUE(task, n));
CREATE INDEX IF NOT EXISTS steps_key ON steps(key) WHERE key<>'';
CREATE TABLE IF NOT EXISTS grants(id TEXT PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, scope TEXT NOT NULL, target TEXT NOT NULL, seal TEXT NOT NULL,
  by TEXT NOT NULL, at TEXT NOT NULL, used_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS gate(n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, task TEXT NOT NULL, step TEXT NOT NULL, tool TEXT NOT NULL, scope TEXT NOT NULL,
  target TEXT NOT NULL, decision TEXT NOT NULL, why TEXT NOT NULL);
"""
# 2: usage is kept on its own, so deleting a chat can't bring a used-up monthly limit back. 3: jobs and what was done about them.
# 4: tasks, their steps, what the person allowed and what the gate answered.
VERSION = 4
MAX_ACTIVITY = 1000


class NewerData(RuntimeError):
    """The file was written by a later version of the app. Opening it could lose what that version added."""


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class Store:
    def __init__(self, path: str | Path):
        self.path, self.damaged_copy = str(path), ""
        self._lock, self._deep = threading.RLock(), 0
        if self.path != ":memory:":
            p = Path(self.path)
            p.parent.mkdir(parents=True, exist_ok=True)
            if os.name == "posix":   # chats are this person's own: no other account on the computer may read them
                try:
                    p.parent.chmod(0o700)
                    p.touch(mode=0o600)
                    p.chmod(0o600)
                except OSError:
                    pass
        try:
            self._open()
        except sqlite3.OperationalError:   # locked, full or read-only: nothing is wrong with the file itself
            raise
        except sqlite3.DatabaseError:
            if self.path == ":memory:":
                raise
            self._set_aside()
            self._open()

    def _open(self) -> None:
        c = sqlite3.connect(self.path, check_same_thread=False)
        try:
            c.row_factory = sqlite3.Row
            found = c.execute("PRAGMA user_version").fetchone()[0]
            if found > VERSION:
                raise NewerData(f"These chats were saved by a newer version of Propelo (data version {found}, this app reads up to {VERSION}).")
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA secure_delete=ON")   # deleted text is overwritten, not just unlinked
            c.executescript(SCHEMA)
            if found == 1:
                c.execute("INSERT OR IGNORE INTO usage(month, provider, model, input_tokens, output_tokens, replies) "
                          "SELECT substr(created_at, 1, 7), provider, model, SUM(input_tokens), SUM(output_tokens), COUNT(*) FROM messages "
                          "WHERE role='assistant' AND provider<>'' GROUP BY 1, 2, 3")
            c.execute(f"PRAGMA user_version={VERSION}")
            # A reply that was still being written when the app last closed can never finish: say so instead of spinning.
            c.execute("UPDATE messages SET status='stopped', error='The app closed before this reply finished.' WHERE status='streaming'")
            c.commit()
        except BaseException:
            c.close()
            raise
        c.create_function("fold", 1, lambda t: (t or "").casefold(), deterministic=True)
        self._c = c

    def _set_aside(self) -> None:
        """The file can't be read. Keep it, under another name, and start a new one, so the app still opens."""
        p = Path(self.path)
        keep = p.with_name(f"{p.stem}.damaged-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}{p.suffix}")
        p.replace(keep)
        for end in ("-wal", "-shm"):
            q = Path(self.path + end)
            if q.exists():
                q.replace(str(keep) + end)
        self.damaged_copy = str(keep)

    def _wipe_log(self) -> None:
        """SQLite keeps recent changes in a second file. After a deletion, fold it in and empty it, so the text is really gone."""
        with self._lock:
            self._c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            cur = self._c.execute(sql, args)
            rows = [dict(r) for r in cur.fetchall()]
            if not self._deep:
                self._c.commit()
            return rows

    @contextlib.contextmanager
    def together(self):
        """Everything inside is written, or none of it, even if the app dies half way."""
        with self._lock:
            self._deep += 1
            try:
                yield
            except BaseException:
                self._deep -= 1
                if not self._deep:
                    self._c.rollback()
                raise
            self._deep -= 1
            if not self._deep:
                self._c.commit()

    # settings
    def get(self, key: str, default=None):
        r = self._q("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(r[0]["value"]) if r else default

    def put(self, key: str, value) -> None:
        self._q("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    # conversations
    def new_conversation(self, title: str = "") -> dict:
        cid, t = uuid.uuid4().hex, now()
        self._q("INSERT INTO conversations(id, title, created_at, updated_at) VALUES(?, ?, ?, ?)", (cid, title, t, t))
        return {"id": cid, "title": title, "created_at": t, "updated_at": t}

    def conversations(self, q: str = "") -> list[dict]:
        q = q.strip()
        if not q:
            return self._q("SELECT * FROM conversations ORDER BY updated_at DESC")
        if q.isascii():
            like = "%" + q.replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_") + "%"
            where, args = r"c.title LIKE ? ESCAPE '\' OR m.content LIKE ? ESCAPE '\'", (like, like)
        else:   # SQLite's LIKE only knows that A and a are the same letter in English
            where, args = "instr(fold(c.title), ?) OR instr(fold(m.content), ?)", (q.casefold(), q.casefold())
        return self._q(f"SELECT DISTINCT c.* FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id WHERE {where} ORDER BY c.updated_at DESC", args)

    def conversation(self, cid: str) -> dict | None:
        r = self._q("SELECT * FROM conversations WHERE id=?", (cid,))
        if not r:
            return None
        return {**r[0], "messages": self._q("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at, rowid", (cid,))}

    def rename(self, cid: str, title: str) -> None:
        self._q("UPDATE conversations SET title=? WHERE id=?", (title[:120], cid))

    def delete_conversation(self, cid: str) -> None:
        self._q("DELETE FROM conversations WHERE id=?", (cid,))
        self._wipe_log()

    def add_message(self, cid: str, role: str, content: str = "", status: str = "done", provider: str = "", model: str = "") -> dict:
        mid, t = uuid.uuid4().hex, now()
        self._q("INSERT INTO messages(id, conversation_id, role, content, status, provider, model, created_at) VALUES(?,?,?,?,?,?,?,?)",
                (mid, cid, role, content, status, provider, model, t))
        self._q("UPDATE conversations SET updated_at=? WHERE id=?", (t, cid))
        return {"id": mid, "conversation_id": cid, "role": role, "content": content, "status": status, "provider": provider, "model": model, "created_at": t}

    def delete_messages(self, ids: list[str]) -> None:
        for mid in ids:
            self._q("DELETE FROM messages WHERE id=?", (mid,))

    def save_partial(self, mid: str, content: str) -> None:
        self._q("UPDATE messages SET content=? WHERE id=? AND status='streaming'", (content, mid))

    def finish_message(self, mid: str, content: str, status: str, error: str = "", input_tokens: int = 0, output_tokens: int = 0,
                       provider: str = "", model: str = "") -> None:
        self._q("UPDATE messages SET content=?, status=?, error=?, input_tokens=?, output_tokens=? WHERE id=?",
                (content, status, error[:500], int(input_tokens or 0), int(output_tokens or 0), mid))
        if provider:
            self.count_usage(provider, model, input_tokens, output_tokens)

    def count_usage(self, provider: str, model: str, input_tokens: int, output_tokens: int) -> None:
        self._q("INSERT INTO usage(month, provider, model, input_tokens, output_tokens, replies) VALUES(?,?,?,?,?,1) ON CONFLICT(month, provider, model) DO UPDATE SET "
                "input_tokens=input_tokens+excluded.input_tokens, output_tokens=output_tokens+excluded.output_tokens, replies=replies+1", (now()[:7], provider, model, int(input_tokens or 0), int(output_tokens or 0)))

    def usage_this_month(self) -> dict:
        month = now()[:7]
        by = self._q("SELECT provider, model, input_tokens i, output_tokens o, replies n FROM usage WHERE month=? ORDER BY input_tokens+output_tokens DESC", (month,))
        return {"since": month + "-01", "inputTokens": sum(b["i"] for b in by), "outputTokens": sum(b["o"] for b in by), "replies": sum(b["n"] for b in by),
                "byModel": [{"provider": b["provider"], "model": b["model"], "inputTokens": b["i"], "outputTokens": b["o"]} for b in by]}

    # the job hunt
    def hunt_jobs(self, stage: str | None = None) -> list[dict]:
        rows = self._q("SELECT id, stage, doc FROM hunt_jobs" + (" WHERE stage=? ORDER BY updated_at DESC, rowid" if stage else " ORDER BY rowid"), (stage,) if stage else ())
        return [{**json.loads(r["doc"]), "id": r["id"], "stage": r["stage"]} for r in rows]

    def hunt_job(self, jid: str) -> dict | None:
        r = self._q("SELECT id, stage, doc FROM hunt_jobs WHERE id=?", (jid,))
        return {**json.loads(r[0]["doc"]), "id": r[0]["id"], "stage": r[0]["stage"]} if r else None

    def hunt_save(self, doc: dict, stage: str) -> None:
        self._q("UPDATE hunt_jobs SET stage=?, doc=?, updated_at=? WHERE id=?", (stage, json.dumps({**doc, "stage": stage}), now(), doc["id"]))
        doc["stage"] = stage

    def hunt_apply(self, added: list[dict], gone: set[str]) -> None:
        """One search's result, all of it or none. A job decided on while the search ran is left alone."""
        t = now()
        with self._lock, self._c:
            self._c.executemany("DELETE FROM hunt_jobs WHERE id=? AND stage='found'", [(i,) for i in gone])
            self._c.executemany("INSERT OR IGNORE INTO hunt_jobs(id, stage, doc, updated_at) VALUES(?, 'found', ?, ?)", [(d["id"], json.dumps(d), t) for d in added])

    def log(self, kind: str, state: str, text: str, job_id: str = "") -> None:
        self._q("INSERT INTO hunt_activity(at, kind, state, text, job_id) VALUES(?,?,?,?,?)", (now(), kind, state, text[:500], job_id))
        self._q("DELETE FROM hunt_activity WHERE n <= (SELECT MAX(n) FROM hunt_activity) - ?", (MAX_ACTIVITY,))

    def activity(self) -> list[dict]:
        return self._q("SELECT at, kind, state, text, job_id FROM hunt_activity ORDER BY n DESC")

    def hunt_clear(self) -> None:
        with self._lock, self._c:
            self._c.execute("DELETE FROM hunt_jobs")
            self._c.execute("DELETE FROM hunt_activity")
            self._c.execute("DELETE FROM tasks")                 # its steps and grants go with it
            self._c.execute("DELETE FROM gate")
            self._c.execute("DELETE FROM settings WHERE key LIKE 'hunt:%' OR key LIKE 'team:%'")
        self._wipe_log()

    def export_all(self) -> dict:
        resume = self.get("hunt:resume")
        return {"exported_at": now(), "conversations": [self.conversation(c["id"]) for c in self.conversations()],
                "lookingFor": self.get("hunt:profile"), "visa": self.get("hunt:visa"), "resume": resume, "details": self.get("hunt:details"), "workRights": self.get("hunt:rights"), "savedAnswers": self.get("hunt:answers"), "alwaysWants": self.get("agent:wishes"), "addedSkills": self.get("skills:added"), "equalOpportunity": self.get("hunt:eeo"), "emailAccount": self.get("mail:account"), "emails": self.get("mail:box"), "jobs": self.hunt_jobs(), "activity": self.activity(),
                **{t: self._q(f"SELECT * FROM {t} ORDER BY rowid") for t in ("tasks", "steps", "grants", "gate")}}

    def delete_everything(self) -> None:
        with self._lock:
            self._c.executescript("DELETE FROM messages; DELETE FROM conversations; DELETE FROM settings; DELETE FROM usage; DELETE FROM hunt_jobs; DELETE FROM hunt_activity; DELETE FROM tasks; DELETE FROM gate;")
            self._c.commit()
            self._c.execute("VACUUM")
        self._wipe_log()

    def close(self) -> None:
        with self._lock:
            self._c.close()
