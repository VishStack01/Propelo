"""Chats, settings and token counts, in one SQLite file in the app's data folder on this computer."""

from __future__ import annotations

import json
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
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
VERSION = 1


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._c = sqlite3.connect(self.path, check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        self._c.execute("PRAGMA foreign_keys=ON")
        self._c.execute("PRAGMA journal_mode=WAL")
        self._c.executescript(SCHEMA)
        self._c.execute(f"PRAGMA user_version={VERSION}")
        # A reply that was still being written when the app last closed can never finish: say so instead of spinning.
        self._c.execute("UPDATE messages SET status='stopped', error='The app closed before this reply finished.' WHERE status='streaming'")
        self._c.commit()

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            cur = self._c.execute(sql, args)
            rows = [dict(r) for r in cur.fetchall()]
            self._c.commit()
            return rows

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
        if q.strip():
            like = "%" + q.strip().replace("%", r"\%").replace("_", r"\_") + "%"
            return self._q("SELECT DISTINCT c.* FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id "
                           r"WHERE c.title LIKE ? ESCAPE '\' OR m.content LIKE ? ESCAPE '\' ORDER BY c.updated_at DESC LIMIT 200", (like, like))
        return self._q("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 500")

    def conversation(self, cid: str) -> dict | None:
        r = self._q("SELECT * FROM conversations WHERE id=?", (cid,))
        if not r:
            return None
        return {**r[0], "messages": self._q("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at, rowid", (cid,))}

    def rename(self, cid: str, title: str) -> None:
        self._q("UPDATE conversations SET title=? WHERE id=?", (title[:120], cid))

    def delete_conversation(self, cid: str) -> None:
        self._q("DELETE FROM conversations WHERE id=?", (cid,))

    def add_message(self, cid: str, role: str, content: str = "", status: str = "done", provider: str = "", model: str = "") -> dict:
        mid, t = uuid.uuid4().hex, now()
        self._q("INSERT INTO messages(id, conversation_id, role, content, status, provider, model, created_at) VALUES(?,?,?,?,?,?,?,?)",
                (mid, cid, role, content, status, provider, model, t))
        self._q("UPDATE conversations SET updated_at=? WHERE id=?", (t, cid))
        return {"id": mid, "conversation_id": cid, "role": role, "content": content, "status": status, "provider": provider, "model": model, "created_at": t}

    def delete_messages(self, ids: list[str]) -> None:
        for mid in ids:
            self._q("DELETE FROM messages WHERE id=?", (mid,))

    def finish_message(self, mid: str, content: str, status: str, error: str = "", input_tokens: int = 0, output_tokens: int = 0) -> None:
        self._q("UPDATE messages SET content=?, status=?, error=?, input_tokens=?, output_tokens=? WHERE id=?",
                (content, status, error[:500], int(input_tokens or 0), int(output_tokens or 0), mid))

    def usage_this_month(self) -> dict:
        start = datetime.now(UTC).strftime("%Y-%m-01")
        r = self._q("SELECT COALESCE(SUM(input_tokens),0) i, COALESCE(SUM(output_tokens),0) o, COUNT(*) n FROM messages WHERE role='assistant' AND created_at>=?", (start,))[0]
        by = self._q("SELECT provider, model, SUM(input_tokens) i, SUM(output_tokens) o FROM messages WHERE role='assistant' AND created_at>=? AND provider<>'' GROUP BY provider, model ORDER BY (SUM(input_tokens)+SUM(output_tokens)) DESC", (start,))
        return {"since": start, "inputTokens": r["i"], "outputTokens": r["o"], "replies": r["n"],
                "byModel": [{"provider": b["provider"], "model": b["model"], "inputTokens": b["i"] or 0, "outputTokens": b["o"] or 0} for b in by]}

    def export_all(self) -> dict:
        return {"exported_at": now(), "conversations": [self.conversation(c["id"]) for c in self.conversations()]}

    def delete_everything(self) -> None:
        with self._lock:
            self._c.executescript("DELETE FROM messages; DELETE FROM conversations; DELETE FROM settings;")
            self._c.commit()
            self._c.execute("VACUUM")

    def close(self) -> None:
        with self._lock:
            self._c.close()
