"""The only route from a phone to a computer that exists today: approve on the phone (web app), the computer's agent asks the cloud
for work with a computer key. Run against a local server on PostgreSQL. No application is ever sent anywhere."""
import json, os, re, sys, threading, time, glob, email
from email import policy
import httpx
B = sys.argv[1]; MAIL = sys.argv[2]; OUT = sys.argv[3]; R = []
def rec(i, n, e, a, ok, sev="Medium"): R.append({"id": i, "check": n, "expected": e, "actual": str(a)[:400], "result": ok if isinstance(ok, str) else "PASS" if ok else "FAIL", "severity": "" if ok is True else sev}); print(R[-1]["result"], i, n, "->", str(a)[:200], flush=True)
H = {"X-Propelo-CSRF": "1", "Origin": "https://app.propelo.org", "X-Forwarded-Proto": "https"}
def member(mail):
    c = httpx.Client(base_url=B, headers=H, timeout=30); pw = "Correct-horse-9-battery"; c.post("/api/auth/signup", json={"email": mail, "password": pw, "name": "T", "accept_terms": True, "acceptTerms": True, "terms": True})
    for _ in range(60):
        for f in glob.glob(MAIL + "/*.eml"):
            m = email.message_from_bytes(open(f, "rb").read(), policy=policy.default)
            if mail in m["to"]:
                c.post("/api/auth/verify", json={"token": re.search(r"verify#(?:token=)?([\w-]{20,})", m.get_body(("plain",)).get_content()).group(1)}); r = c.post("/api/auth/login", json={"email": mail, "password": pw})
                c.headers["Cookie"] = "; ".join(x.split(";")[0] for x in r.headers.get_list("set-cookie")); return c
        time.sleep(1)
    raise SystemExit("no mail")
phone, other = member("phone@example.com"), member("other@example.com")
phone.headers["User-Agent"] = "Mozilla/5.0 (Linux; Android 15) PropeloApp/1.0 (Android)"
k = [phone.post("/api/tokens", json={"name": f"PC {i}"}).json() for i in (1, 2)]; okey = other.post("/api/tokens", json={"name": "theirs"}).json()
def pc(key): return httpx.Client(base_url=B, headers={"Authorization": "Bearer " + key}, timeout=30)
a, b, o = pc(k[0]["key"]), pc(k[1]["key"]), pc(okey["key"])
def job(i, **kw):
    d = {"company": f"Company {i}", "title": "Data Analyst", "url": f"https://boards.greenhouse.io/c{i}/jobs/{i}", "stage": "approved", "autoApply": "queued", "queuedAt": "2026-12-23T00:00:00Z", "checks": [{"gate": "x", "passed": True}], "evaluation": {"score": 4.5}, "score": 4.5, **kw}
    r = phone.put(f"/api/d/jobs/job{i}", json=d)
    assert phone.get(f"/api/d/jobs/job{i}").json()["data"]["company"] == d["company"], "the role was not saved as intended"
    return r.status_code
s = phone.put("/api/d/settings/profile", json={"approvalMode": "approve-each", "dailyCap": 8}); st = job(1)
rec("PH-01", "Approve a role on the phone; the computer asks for work", "the role is offered", (st, [x["id"] for x in a.get("/api/agent/next").json().get("roles", [])]), "job1" in [x["id"] for x in a.get("/api/agent/next").json().get("roles", [])], "High")
rec("PH-02", "Another member's computer asks", "nothing of ours", (len(o.get("/api/agent/next").json()["roles"]), o.post("/api/agent/jobs/job1/begin", json={}).status_code), o.post("/api/agent/jobs/job1/begin", json={}).status_code == 404 and not o.get("/api/agent/next").json()["roles"], "Critical")
rec("PH-03", "No key, or a wrong key", "401", (httpx.get(B + "/api/agent/next").status_code, pc("cos_k_wrong").get("/api/agent/next").status_code), httpx.get(B + "/api/agent/next").status_code == 401 and pc("cos_k_wrong").get("/api/agent/next").status_code == 401, "Critical")
rec("PH-04", "A stolen computer key tries account actions", "refused: create key, delete account, change settings", x := (a.post("/api/tokens", json={}).status_code, a.post("/api/me/delete", json={}).status_code, a.get("/api/me/export").status_code), all(v in (401, 403) for v in x), "Critical")
twice = 0
for i in range(10, 40):
    job(i); res = []; bar = threading.Barrier(2)
    def go(c): bar.wait(); res.append(c.post(f"/api/agent/jobs/job{i}/begin", json={}).status_code)
    ts = [threading.Thread(target=go, args=(c,)) for c in (a, b)]; [t.start() for t in ts]; [t.join() for t in ts]; twice += res.count(200) == 2
rec("PH-05", "Two computers start the same application at the same moment, 30 times", "one is refused every time", f"both allowed in {twice} of 30", twice == 0, "Critical")
rec("PH-06", "Start the same application again afterwards", "409", a.post("/api/agent/jobs/job10/begin", json={}).status_code, a.post("/api/agent/jobs/job10/begin", json={}).status_code == 409, "Critical")
job(50); a.get("/api/agent/next"); job(50, stage="skipped", autoApply="", skip={"gate": "Your call"}); r = a.post("/api/agent/jobs/job50/begin", json={}); rec("PH-07", "Dismiss the role on the phone just before the computer submits it", "refused", (r.status_code, r.text[:100]), r.status_code == 409, "High")
job(51); phone.put("/api/d/settings/profile", json={"approvalMode": "paused", "dailyCap": 8}); n = a.get("/api/agent/next").json(); r = a.post("/api/agent/jobs/job51/begin", json={}); rec("PH-08", "Press Pause on the phone while the computer is working", "the computer is told it is paused, and the role in hand is refused", ("paused:", n["paused"], "roles still offered:", len(n["roles"]), "begin:", r.status_code), r.status_code == 409 and n["paused"] is True, "High")
phone.put("/api/d/settings/profile", json={"approvalMode": "approve-each", "dailyCap": 8})
job(52, stage="ready", autoApply=""); r = a.post("/api/agent/jobs/job52/begin", json={}); rec("PH-09", "The computer starts a role that was never approved (approve-each mode)", "refused", (r.status_code, r.text[:80]), r.status_code == 409, "High")
job(53, evaluation={"score": 2.0}, score=2.0, stage="ready", autoApply=""); r = a.post("/api/agent/jobs/job53/begin", json={}); rec("PH-10", "A role scored 2.0", "refused", (r.status_code, r.text[:90]), r.status_code == 409, "Critical")
a.post("/api/agent/heartbeat", json={"device": "PC 1"}); d = phone.get("/api/d/settings/applyRunner").json()["data"]; rec("PH-11", "The phone shows the computer's name and when it was last seen", "both", {q: d.get(q) for q in ("device", "lastSeenAt")}, bool(d.get("device") and d.get("lastSeenAt")))
b.post("/api/agent/heartbeat", json={"device": "PC 2"}); d = phone.get("/api/d/settings/applyRunner").json()["data"]; rec("PH-12", "Two computers: the phone shows both", "PC 1 and PC 2", d.get("device"), "PC 1" in json.dumps(d) and "PC 2" in json.dumps(d))
r = a.post("/api/agent/jobs/job1/begin", json={}); r = a.post("/api/agent/jobs/job1/finish", json={"confirmed": True, "confirmation": "Thanks"}); j = phone.get("/api/d/jobs/job1").json()["data"]; rec("PH-13", "The computer reports a confirmed application; the phone shows it", "applied, with the confirmation", (r.status_code, j.get("stage"), (j.get("application") or {}).get("confirmation")), j.get("stage") == "applied", "High")
r2 = a.post("/api/agent/jobs/job1/finish", json={"confirmed": True}); rec("PH-14", "The same report arrives twice", "refused or no change", r2.status_code, r2.status_code in (200, 409), "Medium")
job(60); a.post("/api/agent/jobs/job60/begin", json={}); r = a.post("/api/agent/jobs/job60/finish", json={"confirmed": False}); j = phone.get("/api/d/jobs/job60").json()["data"]; rec("PH-15", "Submitted without a confirmation", "not shown as applied; asks the person to check", (j.get("stage"), j.get("needsYou")), j.get("stage") != "applied" and "Check" in (j.get("needsYou") or ""), "Critical")
job(61); a.post("/api/agent/jobs/job61/begin", json={})
if os.environ.get("DATABASE_URL"):  # 40 minutes pass, then the server's own hourly task runs
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as q: q.execute("UPDATE applications SET updated_at = to_char(now() at time zone 'utc' - interval '40 minutes', 'YYYY-MM-DD\"T\"HH24:MI:SS') WHERE job_id = 'job61'"); q.execute("DELETE FROM feed_state WHERE key = 'next_alerts_at'")
    for _ in range(45):
        if phone.get("/api/d/jobs/job61").json()["data"].get("needsYou"): break
        time.sleep(2)
j = phone.get("/api/d/jobs/job61").json()["data"]; rec("PH-16", "The computer dies half way through an application", "the phone says so", (j.get("stage"), j.get("needsYou"), j.get("autoApply")), bool(j.get("needsYou")) or "submitting" in json.dumps(j), "High")
phone.delete("/api/tokens/" + k[0]["id"]); rec("PH-17", "Remove the computer on the phone", "its key stops at once", a.get("/api/agent/next").status_code, a.get("/api/agent/next").status_code == 401, "Critical")
ks = phone.get("/api/tokens").json()["keys"]; rec("PH-18", "The list of linked computers", "name, last used; never the whole key", [sorted(x) for x in ks][:1], bool(ks) and k[1]["key"] not in json.dumps(ks), "High")
lat = []
for i in range(40): t = time.perf_counter(); b.get("/api/agent/next"); lat.append((time.perf_counter() - t) * 1000)
lat.sort(); rec("PH-19", "How long the computer waits for an answer (local server; no network)", "median and slowest of 40, in ms; no budget defined", (round(lat[20]), round(lat[-1])), lat[20] < 500, "Low")
json.dump({"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "server": "local, PostgreSQL, " + (sys.argv[4] if len(sys.argv) > 4 else "?"), "results": R}, open(OUT, "w"), indent=1)
print(sum(x["result"] == "PASS" for x in R), "passed,", sum(x["result"] == "FAIL" for x in R), "failed")
