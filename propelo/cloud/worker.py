"""The background worker: a durable task queue in the database.

Tasks are claimed with a lease (`FOR UPDATE SKIP LOCKED` on PostgreSQL, a
single-writer transaction on SQLite), retried with exponential backoff, and
deduplicated while queued or running. Several workers can run at once.

Scheduled work:
  ingest       every INGEST_EVERY_MINUTES (15): read the scan into the shared inventory, then
               queue matches by plan: Ultra every ingest, Pro hourly, Free daily
  billing_cancel  cancel a subscription that a paid plan change replaced
  autosend     every 15 minutes: recruiter emails from connected Gmail accounts (see autosend.py)
  match_user   one account's filters against the inventory (also queued when settings change)
  alerts       hourly: queue the opt-in job alert digests that are due (see alerts.py)
  send_email   verification, reset and notice emails, with retries; also sent by their own lane, so a
               long ingest never holds up a sign-in link
  cleanup      daily: expired sessions and links, old tasks, rate-limit windows, long-closed roles
"""

from __future__ import annotations

import json
import logging
import os
import socket
import threading
import time
from datetime import timedelta

from . import autosend, concierge, guarantee, partners, plans, repo
from . import mailer as mail
from .config import Config
from .db import Database, now_iso
from .ingest import IngestError, ingest
from .mailer import Mailer
from . import alerts
from .matching import match_user

log = logging.getLogger("propelo.worker")
# Set by SIGUSR1 from the all-in-one server when it queues a task, and by SIGTERM.
WAKE = threading.Event()
MAIL_WAKE = threading.Event()  # the same signal, for the email lane
BURST_SECONDS = 30  # after a wake, look often for a while: the task may still be committing


class Worker:
    def __init__(self, cfg: Config, db: Database, mailer: Mailer | None = None, worker_id: str | None = None, quiet: bool = False):
        """quiet: the all-in-one server wakes this worker for new tasks, so while idle it sleeps for
        cfg.worker_idle_seconds instead of asking the database every few seconds. A database that scales to zero
        when unused (Neon's free plan) can then pause between hourly scans, even if the web app is kept awake."""
        self.cfg, self.db, self.quiet = cfg, db, quiet
        self.mailer = mailer or Mailer(cfg.smtp_url, cfg.mail_from, cfg.support_email)
        self.id = worker_id or f"{socket.gethostname()}:{os.getpid()}"

    # ------------------------------------------------------------ scheduling
    def _due(self, c, key: str, every: timedelta) -> bool:
        row = c.one("SELECT value FROM feed_state WHERE key = ?", (key,))
        if row and row["value"] > now_iso():
            return False
        c.execute("INSERT INTO feed_state(key, value, updated_at) VALUES (?, ?, ?) "
                  "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                  (key, now_iso(every), now_iso()))
        return True

    def schedule(self) -> None:
        with self.db.tx() as c:
            # The scan publishes hourly; a quiet worker looks once an hour so the database can rest in between.
            every = max(self.cfg.ingest_every_minutes, 60) if self.quiet else self.cfg.ingest_every_minutes
            if self._due(c, "next_ingest_at", timedelta(minutes=every)):
                repo.enqueue(c, "ingest", dedupe_key="ingest", max_attempts=3)
            if self._due(c, "next_cleanup_at", timedelta(hours=24)):
                repo.enqueue(c, "cleanup", dedupe_key="cleanup", max_attempts=2)
            if self._due(c, "next_alerts_at", timedelta(hours=1)):
                repo.enqueue(c, "alerts", dedupe_key="alerts", max_attempts=2)
            if self.cfg.gmail_enabled and self._due(c, "next_autosend_at", timedelta(minutes=15)):
                repo.enqueue(c, "autosend", dedupe_key="autosend", max_attempts=1)

    # ------------------------------------------------------------ queue
    def claim(self, kind: str | None = None) -> dict | None:
        """The next due task; with `kind`, only of that kind."""
        now = now_iso()
        only, extra = ("kind = ? AND ", (kind,)) if kind else ("", ())
        with self.db.tx() as c:
            return c.one(
                "UPDATE tasks SET status = 'running', locked_by = ?, locked_until = ?, attempts = attempts + 1, updated_at = ? "
                f"WHERE id = (SELECT id FROM tasks WHERE {only}((status = 'queued' AND run_after <= ?) OR (status = 'running' AND locked_until < ?)) "
                "ORDER BY run_after LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING *",
                (self.id, now_iso(timedelta(minutes=self.cfg.worker_lease_minutes)), now, *extra, now, now))

    def finish(self, task: dict, error: str | None = None) -> None:
        now = now_iso()
        scrub = task["kind"] == "send_email"  # the payload holds a sign-in link: don't keep it
        with self.db.tx() as c:
            if error is None:
                c.execute("UPDATE tasks SET status = 'done', finished_at = ?, updated_at = ?, locked_until = NULL, last_error = NULL"
                          + (", payload = '{}'" if scrub else "") + " WHERE id = ? AND locked_by = ?", (now, now, task["id"], self.id))
            elif task["attempts"] >= task["max_attempts"]:
                c.execute("UPDATE tasks SET status = 'failed', finished_at = ?, updated_at = ?, locked_until = NULL, last_error = ?"
                          + (", payload = '{}'" if scrub else "") + " WHERE id = ? AND locked_by = ?", (now, now, error[:500], task["id"], self.id))
            else:
                backoff = timedelta(minutes=min(2 ** task["attempts"], 60))
                c.execute("UPDATE tasks SET status = 'queued', run_after = ?, updated_at = ?, locked_until = NULL, locked_by = NULL, last_error = ? "
                          "WHERE id = ? AND locked_by = ?", (now_iso(backoff), now, error[:500], task["id"], self.id))

    def run(self, task: dict) -> None:
        payload = json.loads(task["payload"] or "{}")
        try:
            if task["kind"] == "ingest":
                res = ingest(self.db, self.cfg.feed_url, log=log.info)
                if res["status"] == "ingested":
                    self.queue_matches()
            elif task["kind"] == "match_user":
                if task["user_id"]:
                    match_user(self.db, task["user_id"], log=log.info)
            elif task["kind"] == "send_email":
                self.mailer.send(payload["to"], payload["subject"], payload["text"])
            elif task["kind"] == "cleanup":
                cleanup(self.db)
            elif task["kind"] == "autosend":
                log.info("autosend %s", autosend.run(self.db, self.cfg, log=log.info))
            elif task["kind"] == "billing_cancel":
                cancel_superseded(self.cfg, payload)
            elif task["kind"] == "alerts":
                with self.db.tx() as c:
                    flag_unreported(c)
                    paused = concierge.pause_lapsed(c)
                    moved = guarantee.refresh(c, self.cfg) if self.cfg.guarantee_enabled else []
                    for to, kind, event in moved:
                        repo.enqueue(c, "send_email", dict(zip(("subject", "text"), mail.guarantee(self.cfg.public_url, kind, event)), to=to), max_attempts=6)
                    for n in plans.notices(c):
                        price = plans.plan_info(self.cfg, n["plan"])["priceUsd"] if n["kind"] == "renews" else ""
                        repo.enqueue(c, "send_email", dict(zip(("subject", "text"), mail.plan_notice(self.cfg.public_url, n["kind"], n["plan"], n["end"], price)),
                                                           to=n["email"]), max_attempts=6)
                    for pid, what in partners.reminders(c):
                        pt = partners.get(c, pid)
                        for to in partners.admin_emails(c, pid):
                            repo.enqueue(c, "send_email", dict(zip(("subject", "text"), mail.business(self.cfg.public_url, what, pt["name"])), to=to), max_attempts=6)
                if paused:
                    log.info("concierge: paused %d cases whose plan ended", paused)
                alerts.send_due(self.db, self.cfg.public_url, log=log.info)
            else:
                raise ValueError(f"unknown task kind {task['kind']}")
        except IngestError as e:
            log.warning("ingest held back: %s", e)
            self.finish(task, str(e))
            return
        except Exception as e:  # noqa: BLE001 - every failure is recorded on the task and retried
            log.exception("task %s (%s) failed", task["id"], task["kind"])
            self.finish(task, f"{type(e).__name__}: {e}")
            return
        self.finish(task)

    def queue_matches(self) -> int:
        """After each ingest, match each account at its plan's pace: Ultra every ingest (15 minutes),
        Pro hourly, Free daily. Saving new filters still queues a match straight away for everyone."""
        n = 0
        with self.db.tx() as c:
            users = c.all("SELECT u.id, u.is_admin, m.last_match_at, m.last_feed_at FROM users u LEFT JOIN match_state m ON m.user_id = u.id "
                          "WHERE u.email_verified_at IS NOT NULL AND u.disabled_at IS NULL")
            for u in users:
                every = plans.plan_info(self.cfg, plans.plan_of(c, u))["matchEveryMinutes"]
                # A little slack so an ingest that lands a minute early doesn't skip a cycle.
                since = now_iso(timedelta(minutes=-(every - min(5, every // 4))))
                if u["last_feed_at"] and u["last_match_at"] and u["last_match_at"] > since:
                    continue
                n += repo.enqueue(c, "match_user", user_id=u["id"], dedupe_key=f"match:{u['id']}", max_attempts=3)
        return n

    def tick(self) -> bool:
        self.schedule()
        task = self.claim()
        if not task:
            return False
        self.run(task)
        return True

    def drain(self, limit: int = 1000) -> int:
        """Run every due task now (tests and one-off maintenance)."""
        n = 0
        while n < limit and self.tick():
            n += 1
        return n

    def mail_forever(self, stop: threading.Event) -> None:
        """The email lane: only sends email, beside the main loop. Loading the job feed takes from half a minute to
        a few minutes, and someone waiting for a sign-in link must not wait for that."""
        burst_until = time.monotonic() + BURST_SECONDS
        while not stop.is_set():
            try:
                task = self.claim("send_email")
                if task:
                    self.run(task)
                    continue
            except Exception:  # noqa: BLE001 - a database blip must not end the lane
                log.exception("email lane failed")
            if not self.quiet:
                stop.wait(self.cfg.worker_poll_seconds)
            elif time.monotonic() < burst_until:
                stop.wait(1)
            elif MAIL_WAKE.wait(self.cfg.worker_idle_seconds):
                MAIL_WAKE.clear()
                burst_until = time.monotonic() + BURST_SECONDS

    def run_forever(self, stop: threading.Event | None = None) -> None:
        stop = stop or threading.Event()
        log.info("worker %s started", self.id)
        burst_until = 0.0
        while not stop.is_set():
            try:
                busy = self.tick()
            except Exception:  # noqa: BLE001 - a database blip must not kill the worker
                log.exception("worker tick failed")
                busy = False
            if busy:
                continue
            if not self.quiet or time.monotonic() < burst_until:
                stop.wait(self.cfg.worker_poll_seconds)
                continue
            if WAKE.wait(self.cfg.worker_idle_seconds):
                WAKE.clear()
                burst_until = time.monotonic() + BURST_SECONDS


def cancel_superseded(cfg: Config, payload: dict) -> None:
    """A plan change was paid for: stop the old subscription now so nobody pays twice."""
    provider, sub_id = payload.get("provider"), str(payload.get("sub_id") or "")
    if not sub_id:
        return
    client = plans.Razorpay(cfg) if provider == "razorpay" else plans.Dodo(cfg) if provider == "dodo" else None
    if client is None:
        return
    try:
        client.cancel(sub_id, at_cycle_end=False)
    except plans.BillingError as e:
        if " 400" in str(e) or " 404" in str(e):  # already cancelled or gone
            log.info("billing_cancel %s: %s", provider, e)
            return
        raise


def flag_unreported(c, minutes: int = 30) -> int:
    """A computer that began an application and never reported back (it slept, crashed or lost its connection)
    may or may not have sent it. Nobody retries it, so the person has to be told; otherwise it just looks approved forever."""
    n = 0
    for a in c.all("SELECT user_id, job_id FROM applications WHERE state = 'submitting' AND updated_at < ?", (now_iso(timedelta(minutes=-minutes)),)):
        d = (repo.get_doc(c, a["user_id"], "jobs", a["job_id"]) or {}).get("data")
        if not d or d.get("needsYou") or d.get("appliedAt") or d.get("stage") in ("skipped", "withdrawn", "archived", "rejected"):
            continue
        repo.update_doc(c, a["user_id"], "jobs", a["job_id"], {
            "needsYou": "Your computer started this application but never reported back. Check the site or your email before trying again.",
            "needsYouAt": now_iso(), "autoApply": "done", "timeline": repo.append_timeline(d, "Auto-apply: started, then no report from the computer")})
        n += 1
    return n


def cleanup(db: Database) -> dict:
    now = now_iso()
    with db.tx() as c:
        out = {
            "sessions": c.execute("DELETE FROM sessions WHERE expires_at < ? OR (revoked_at IS NOT NULL AND revoked_at < ?)", (now_iso(timedelta(days=-7)), now_iso(timedelta(days=-7)))).rowcount,
            "links": c.execute("DELETE FROM one_time_tokens WHERE expires_at < ? OR used_at IS NOT NULL", (now,)).rowcount,
            "rate": c.execute("DELETE FROM rate_limits WHERE window_start < ?", (now_iso(timedelta(days=-1))[:19] + "Z",)).rowcount,
            "tasks": c.execute("DELETE FROM tasks WHERE (status = 'done' AND finished_at < ?) OR (status = 'failed' AND finished_at < ?)",
                               (now_iso(timedelta(days=-14)), now_iso(timedelta(days=-30)))).rowcount,
            # A closed role is kept a week, in case its board lists it again; members' copies live in their own documents.
            "jobs": c.execute("DELETE FROM jobs WHERE active = 0 AND closed_at < ?", (now_iso(timedelta(days=-7)),)).rowcount,
            "audit": c.execute("DELETE FROM audit_events WHERE at < ?", (now_iso(timedelta(days=-365)),)).rowcount,
        }
    log.info("cleanup %s", out)
    return out


def main(cfg: Config | None = None) -> None:
    cfg = cfg or Config.from_env()
    from .app import _init_error_reporting
    _init_error_reporting(cfg)
    logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":%(message)r}')
    db = Database(cfg.database_url, cfg.db_pool_min, cfg.db_pool_max)
    if db.pending_migrations():
        db.close()
        raise SystemExit("Database migrations are pending. Run `propelo cloud migrate` first.")
    quiet = os.environ.get("PROPELO_WORKER_WAKE") == "signal"
    w = Worker(cfg, db, quiet=quiet)
    stop = threading.Event()
    try:
        import signal
        signal.signal(signal.SIGTERM, lambda *_: (stop.set(), WAKE.set(), MAIL_WAKE.set()))
        if quiet:
            signal.signal(signal.SIGUSR1, lambda *_: (WAKE.set(), MAIL_WAKE.set()))
    except (ValueError, OSError, AttributeError):
        pass
    lane = threading.Thread(target=w.mail_forever, args=(stop,), name="email-lane", daemon=True)
    lane.start()
    try:
        w.run_forever(stop)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        MAIL_WAKE.set()
        lane.join(5)  # let an email that is being sent finish
        db.close()
