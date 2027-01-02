"""The job hunt inside Propelo Desktop: profile, finding jobs, Stop, decisions, the activity list and the secure
connection a packaged Mac app needs. The job file is a small made-up one served from this computer."""

import base64
import gzip
import json
import threading
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from propelo.desktop import hunt, net
from propelo.desktop.store import Store


def _at(days):
    return (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def role(rid, company, title, location, mode="hybrid", skills=(), visa=None, posted=2, summary="A clear description.", **facts):
    return {"id": rid, "company": company, "title": title, "url": f"https://jobs.example.com/{rid}", "source": "Greenhouse", "location": location,
            "workMode": mode, "countries": ["GB"], "postedAt": _at(posted), "salary": "", "summary": summary,
            "facts": {"loc": "abroad", "visa": visa or {}, **facts}, "tags": {"skills": list(skills), "type": "Full-time"}}


UK = {"uk": True, "ukRegister": {"listed": True, "name": "Northwind Ltd"}}
FEED = [
    role("a-analyst", "Northwind", "Data Analyst", "London, United Kingdom", skills=["SQL", "Python"], visa=UK),
    role("b-analyst", "Tailspin", "Data Analyst", "Leeds, United Kingdom", skills=["SQL", "Tableau", "Python"], visa={"uk": True, "ukRegister": {"listed": True, "name": "Tailspin"}}),
    role("c-nosponsor", "Contoso", "Data Analyst", "London, United Kingdom", visa={"uk": True, "ukRegister": {"listed": False}}),
    role("d-nurse", "Fabrikam", "Staff Nurse", "London, United Kingdom", visa=UK),
    role("e-old", "Litware", "Data Analyst", "London, United Kingdom", visa=UK, posted=90),
    role("f-scam", "Quickcash", "Data Analyst", "London, United Kingdom", visa=UK, summary="Pay a refundable registration fee of 50 pounds before your interview."),
]
PROFILE = {"roles": ["data analyst"], "years": 2, "home": "IN", "countries": ["GB"], "remote": True, "needsVisa": True}


def make_pdf(text: str) -> bytes:
    """One page with one line on it, with a correct index, so a real PDF reader opens it."""
    draw = f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode()
    parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
             b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 300]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(draw), draw), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = b"%PDF-1.4\n", []
    for i, x in enumerate(parts, 1):
        at.append(len(out))
        out += b"%d 0 obj%s\nendobj\n" % (i, x)
    index = b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"xref\n0 6\n0000000000 65535 f \n" + index + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(out)


class Feed(BaseHTTPRequestHandler):
    rows, files, generated, slow, hits, broken = FEED, {}, "2026-12-24T08:00:00Z", 0.0, [], False

    def log_message(self, *a):
        pass

    def do_GET(self):
        Feed.hits.append(self.path)
        if self.path.endswith("summary.json"):
            data = json.dumps({"generatedAt": Feed.generated, "companies": 3, "openings": len(Feed.rows), "files": {n: {"jobs": len(r), "bytes": 1} for n, r in Feed.files.items()}}).encode()
        else:
            rows = Feed.files.get(self.path.rsplit("/", 1)[1], Feed.rows)
            data = b"not a job file" if Feed.broken else gzip.compress("\n".join(json.dumps(r) for r in rows).encode())
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        for i in range(0, len(data), 64):
            try:
                self.wfile.write(data[i:i + 64])
            except OSError:
                return
            if Feed.slow and not self.path.endswith("summary.json"):
                time.sleep(Feed.slow)


@pytest.fixture()
def feed_server():
    Feed.rows, Feed.files, Feed.generated, Feed.slow, Feed.hits, Feed.broken = list(FEED), {}, "2026-12-24T08:00:00Z", 0.0, [], False
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Feed)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture()
def h(tmp_path, feed_server):
    opened = []
    store = Store(tmp_path / "a.db")
    x = hunt.Hunt(store, tmp_path, feed_server, opener=lambda u: opened.append(u) or True)
    x.opened = opened
    yield x
    x.stop()
    x.wait(5)
    store.close()


def find(h):
    h.find()
    h.wait(20)
    return h.state()["run"]


def ids(h, stage="found"):
    return [j["id"] for j in h.jobs(stage)]


def test_jobs_are_found_checked_and_put_in_a_useful_order(h):
    h.save_profile(PROFILE)
    run = find(h)
    assert run["state"] == "completed" and run["read"] == len(FEED) and run["added"] == 3, run
    # Not the nurse (another job), the unlicensed employer (can't sponsor) or the 90-day-old posting.
    assert set(ids(h)) == {"a-analyst", "b-analyst", "f-scam"}
    h.save_resume("cv.txt", base64.b64encode(b"Data analyst. SQL and Tableau dashboards, Python scripts. " * 3).decode())
    first = h.jobs("found")[0]
    assert first["id"] == "b-analyst" and first["have"] == ["SQL", "Tableau", "Python"] and first["lack"] == []
    assert any(c["gate"] == "Visa sponsorship" and "register" in c["value"] for c in first["checks"])
    scam = next(j for j in h.jobs("found") if j["id"] == "f-scam")
    assert scam["risk"]["level"] == "high" and "fee" in scam["risk"]["reasons"][0]["quote"].lower()
    assert ids(h)[-1] == "f-scam"                                   # a likely scam is never on top


def test_nothing_runs_without_a_job_title_and_bad_answers_are_refused(h):
    with pytest.raises(ValueError, match="job title"):
        h.find()
    for bad in ({"roles": []}, {"roles": ["x"], "countries": ["ZZ"]}, {"roles": ["x"], "home": "??"}, {"roles": ["x"], "years": 99},
                {"roles": ["x"], "home": "IN", "countries": [], "remote": False}):
        with pytest.raises(ValueError):
            h.save_profile({**PROFILE, **bad})
    assert h.state()["profile"] is None


def test_finding_again_adds_only_new_jobs_and_keeps_every_decision(h):
    h.save_profile(PROFILE)
    find(h)
    h.move("a-analyst", "approved")
    h.move("f-scam", "skipped")
    Feed.rows = [r for r in FEED if r["id"] != "b-analyst"] + [role("g-new", "Adatum", "Data Analyst", "Bristol, United Kingdom", visa=UK)]
    Feed.generated = "2026-12-24T09:00:00Z"
    h.max_age = 0
    run = find(h)
    assert run["added"] == 1 and run["removed"] == 1                # b-analyst is no longer listed
    assert ids(h) == ["g-new"] and ids(h, "approved") == ["a-analyst"] and ids(h, "skipped") == ["f-scam"]


def test_the_job_file_is_downloaded_once_while_it_is_fresh(h):
    h.save_profile(PROFILE)
    find(h)
    find(h)
    assert sum(p.endswith(".gz") for p in Feed.hits) == 1


def test_only_the_files_for_the_chosen_countries_are_downloaded(h):
    """A scan with a file for each country: the person's countries, and for remote jobs the remote file and their own country's."""
    gb, us = role("both", "Acme", "Data Analyst", "London, UK"), role("us", "Acme", "Data Analyst", "Austin, TX")
    far = role("far", "Globex", "Data Analyst", "Remote, worldwide", mode="remote", scope="worldwide", scopeEligible=True)
    Feed.files = {"jobs-gb.jsonl.gz": [gb], "jobs-us.jsonl.gz": [gb, us], "jobs-remote.jsonl.gz": [far], "jobs-other.jsonl.gz": [], "jobs-de.jsonl.gz": [role("de", "Acme", "Data Analyst", "Berlin")]}
    p = {"roles": ["Data Analyst"], "years": 1, "home": "IN", "countries": ["GB"], "remote": False, "needsVisa": False}
    h.save_profile(p)
    assert find(h)["read"] == 1 and sorted(f.name for f in h.downloaded()) == ["jobs-gb.jsonl.gz"]
    Feed.hits.clear()
    h.save_profile({**p, "countries": ["GB", "US", "BR"], "remote": True})
    run = find(h)
    assert run["state"] == "completed" and run["read"] == 3                       # the job in two files counts once
    assert sorted(x.rsplit("/", 1)[1] for x in Feed.hits) == ["jobs-other.jsonl.gz", "jobs-remote.jsonl.gz", "jobs-us.jsonl.gz"]   # what it had is used again
    h.save_profile(p)
    find(h)
    assert [f.name for f in h.downloaded()] == ["jobs-gb.jsonl.gz"] and len(list(h.records())) == 1


def test_changing_what_you_look_for_takes_back_only_undecided_jobs(h):
    h.save_profile(PROFILE)
    find(h)
    h.move("a-analyst", "approved")
    h.save_profile({**PROFILE, "roles": ["staff nurse"]})
    find(h)
    assert ids(h) == ["d-nurse"] and ids(h, "approved") == ["a-analyst"]


def test_stop_ends_the_search_and_changes_nothing(h):
    h.save_profile(PROFILE)
    Feed.slow = 0.2
    h.find()
    time.sleep(0.4)
    assert h.state()["run"]["state"] == "running"
    with pytest.raises(ValueError, match="already"):
        h.find()
    t = time.monotonic()
    assert h.stop() is True
    h.wait(5)
    assert time.monotonic() - t < 2 and h.state()["run"]["state"] == "stopped" and h.jobs("found") == []
    assert h.store.activity()[0]["state"] == "stopped"


def test_a_broken_or_missing_job_file_is_reported_and_loses_nothing(h):
    h.save_profile(PROFILE)
    find(h)
    before = ids(h)
    h.max_age, Feed.broken, Feed.generated = 0, True, "2026-12-24T10:00:00Z"
    run = find(h)
    assert run["state"] == "failed" and "Nothing was changed" in run["text"] and ids(h) == before
    Feed.broken = False                                             # the bad download isn't kept and read again
    assert find(h)["state"] == "completed"
    h.max_age, h.feed_base = 0, "http://127.0.0.1:9"
    run = find(h)
    assert run["state"] == "failed" and "internet" in run["text"] and ids(h) == before


def test_applied_is_only_ever_what_the_person_said(h):
    h.save_profile(PROFILE)
    find(h)
    with pytest.raises(ValueError):
        h.move("a-analyst", "applied")                              # not from "found": it was never approved
    h.move("a-analyst", "approved")
    assert h.open("a-analyst") is True and h.opened == ["https://jobs.example.com/a-analyst"]
    j = h.jobs("approved")[0]
    assert j["openedAt"] and not j.get("appliedAt")                 # opening the page is not applying
    h.move("a-analyst", "applied")
    assert h.jobs("applied")[0]["appliedAt"] and "You said you applied" in h.store.activity()[0]["text"]
    h.move("a-analyst", "interview")
    with pytest.raises(ValueError):
        h.move("a-analyst", "nonsense")
    with pytest.raises(ValueError):
        h.move("missing", "approved")


def test_only_web_addresses_are_ever_opened(h):
    Feed.rows = [{**FEED[0], "url": "file:///etc/passwd"}]
    h.save_profile(PROFILE)
    find(h)
    for j in h.jobs("found"):
        h.move(j["id"], "approved")
        with pytest.raises(ValueError):
            h.open(j["id"])
    assert h.opened == []


def test_resume_is_read_from_pdf_or_text_and_only_its_text_is_kept(h):
    pdf = make_pdf("Priya Example, data analyst with SQL, Python and Tableau at Northwind.")
    r = h.save_resume("cv.pdf", base64.b64encode(pdf).decode())
    assert r["name"] == "cv.pdf" and r["words"] >= 9 and "SQL" in r["skills"]
    assert "Priya" not in json.dumps(h.state())                     # the window gets a summary, not the text
    for name, data in (("cv.docx", b"PK"), ("cv.pdf", b"nope"), ("cv.txt", b"   ")):
        with pytest.raises(ValueError):
            h.save_resume(name, base64.b64encode(data).decode())
    assert h.state()["resume"]["name"] == "cv.pdf"                  # a failed upload keeps the good one
    h.delete_resume()
    assert h.state()["resume"] is None


def test_the_hunt_survives_a_restart_is_exported_and_is_deleted_with_everything_else(tmp_path, feed_server):
    s = Store(tmp_path / "a.db")
    x = hunt.Hunt(s, tmp_path, feed_server, opener=lambda u: True)
    x.save_profile(PROFILE)
    find(x)
    x.move("a-analyst", "approved")
    s.close()
    s = Store(tmp_path / "a.db")
    x = hunt.Hunt(s, tmp_path, feed_server, opener=lambda u: True)
    assert ids(x, "approved") == ["a-analyst"] and x.state()["run"]["state"] == "completed"
    assert any(j["id"] == "a-analyst" for j in s.export_all()["jobs"]) and s.export_all()["activity"]
    x.delete_everything()
    s.delete_everything()
    assert x.jobs("approved") == [] and s.activity() == [] and x.state()["profile"] is None
    assert not list((tmp_path / "jobs").glob("*"))
    s.close()


def test_the_app_uses_the_macs_own_certificates_when_it_carries_none(tmp_path, monkeypatch):
    pem = tmp_path / "cert.pem"
    pem.write_text("x")
    env = {}
    assert net.use_system_certificates(env, platform="darwin", frozen=True, system=str(pem)) == str(pem) and env["SSL_CERT_FILE"] == str(pem)
    env = {"SSL_CERT_FILE": "/mine.pem"}
    net.use_system_certificates(env, platform="darwin", frozen=True, system=str(pem))
    assert env["SSL_CERT_FILE"] == "/mine.pem"                      # a choice already made is kept
    for kw in ({"platform": "win32", "frozen": True}, {"platform": "darwin", "frozen": False}):
        env = {}
        net.use_system_certificates(env, system=str(pem), **kw)
        assert env == {}


def test_the_windows_requests_need_the_token_and_refusals_are_in_plain_words(tmp_path, feed_server):
    from propelo.desktop import keys as keystore
    from propelo.desktop import runtime
    opened = []
    srv, rt = runtime.serve(str(tmp_path), "t" * 40, keys=keystore.MemoryKeys(), announce=False, feed_base=feed_server, opener=lambda u: opened.append(u) or True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def call(method, path, body=None, token="t" * 40):
        req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}", method=method, headers={"Authorization": f"Bearer {token}"},
                                     data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    try:
        assert call("GET", "/v1/hunt", token="x" * 40)[0] == 401
        assert call("POST", "/v1/hunt/find") == (400, {"error": "Tell Propelo which job title to look for first."})
        assert call("PUT", "/v1/hunt/profile", PROFILE)[0] == 200 and call("POST", "/v1/hunt/find")[0] == 200
        rt.hunt.wait(20)
        assert len(call("GET", "/v1/hunt/jobs?stage=found")[1]["jobs"]) == 3
        assert call("POST", "/v1/hunt/move", {"id": "a-analyst", "to": "approved"})[1]["job"]["stage"] == "approved"
        assert call("POST", "/v1/hunt/open", {"id": "a-analyst"})[0] == 200 and opened
        big = base64.b64encode(b"word " * 900_000).decode()          # 4.5 MB: larger than a chat message may be, fine for a resume
        assert call("PUT", "/v1/hunt/resume", {"name": "cv.txt", "data": big})[0] == 200
        assert "larger than 5 MB" in call("PUT", "/v1/hunt/resume", {"name": "cv.txt", "data": base64.b64encode(b"word " * 1_100_000).decode()})[1]["error"]
        assert call("GET", "/v1/team/activity")[1]["activity"] and call("GET", "/v1/hunt/nothing")[0] == 404
        assert call("POST", "/v1/hunt/stop")[1] == {"ok": False}
        assert call("DELETE", "/v1/data")[0] == 200 and call("GET", "/v1/hunt")[1]["profile"] is None
    finally:
        srv.shutdown()
        rt.store.close()


def test_what_a_posting_says_is_kept_apart_from_public_records():
    """A register says an employer may sponsor. Only the posting says it will, and E-Verify says neither."""
    says = hunt.sponsoring({"visa": {"status": "offers", "quote": "We sponsor visas", "ukRegister": {"listed": True, "name": "Acme Ltd"}}, "readOn": "2026-12-26T06:00:00Z"})
    assert (says["says"], says["quote"], says["readOn"][:10], says["records"]) == ("Says it sponsors visas", "We sponsor visas", "2026-12-26", ["On the UK register of licensed sponsors, as Acme Ltd"])
    record = hunt.sponsoring({"visa": {"usLca": {"n": 1200}, "eVerify": True}, "readOn": "2026-12-26T06:00:00Z"})
    assert record["says"] == record["quote"] == record["readOn"] == "" and "1,200 certified" in record["records"][0]
    assert not hunt.offers({"visa": {"usLca": {"n": 1200}}}) and not hunt.can_sponsor({"visa": {"eVerify": True}}) and hunt.sponsoring({"visa": {"eVerify": True}})["records"] == []
    assert hunt.sponsoring({})["records"] == []


def test_postings_that_say_they_sponsor_come_first(tmp_path):
    s = Store(tmp_path / "a.db")
    h = hunt.Hunt(s, tmp_path)
    s.put("hunt:profile", PROFILE)
    row = lambda i, visa: {"id": i, "title": "Data Analyst", "company": i, "location": "London", "url": "https://x.example/" + i, "checks": [], "risk": {"level": "ok", "reasons": []}, "skills": [], "visa": visa}  # noqa: E731
    s.hunt_apply([row("silent", {}), row("record", UK), row("says", {"status": "offers", "quote": "We sponsor"}), row("everify", {"eVerify": True})], set())
    assert [j["id"] for j in h.jobs("found")][:2] == ["says", "record"]
    s.close()
