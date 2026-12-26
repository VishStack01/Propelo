"""Use the packaged runtime the way the window does, on today's real jobs: find, approve, and ask the bots.

    python desktop/audit/probe_hunt.py <path to propelo-runtime>

It downloads the real job file and reads one real posting, so it needs the internet. Run by the `desktop` workflow
on every system. It applies to nothing and sends nothing.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

TOKEN = "p" * 40
RESUME = "Sam Example\nData analyst.\nCut the weekly reporting time by 40% with SQL and Python scripts for the sales team.\n"


def main() -> int:
    env = {k: v for k, v in os.environ.items() if not k.startswith("SSL_CERT")}
    p = subprocess.Popen([sys.argv[1], "--data-dir", tempfile.mkdtemp(), "--ephemeral-keys"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                         env={**env, "PROPELO_DESKTOP_TOKEN": TOKEN})
    try:
        port = json.loads(p.stdout.readline().split(" ", 1)[1])["port"]

        def call(method, path, body=None):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Authorization": f"Bearer {TOKEN}"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                return json.loads(e.read())
        call("PUT", "/v1/hunt/resume", {"name": "cv.txt", "data": base64.b64encode(RESUME.encode()).decode()})
        call("PUT", "/v1/hunt/profile", {"roles": ["data analyst", "data engineer"], "years": 3, "home": "GB", "countries": ["GB"], "remote": True, "needsVisa": True})
        t = time.time()
        call("POST", "/v1/hunt/find")
        while (run := call("GET", "/v1/hunt")["run"])["state"] == "running" and time.time() - t < 300:
            time.sleep(0.5)
        print(f"find: {run['state']} in {time.time() - t:.1f} s. {run['text']}")
        jobs = call("GET", "/v1/hunt/jobs?stage=found")["jobs"]
        assert run["state"] == "completed" and jobs, run
        read = 0
        for j in jobs[:6]:
            call("POST", "/v1/hunt/move", {"id": j["id"], "to": "approved"})
            got = call("POST", "/v1/team/do", {"bot": "tailor", "task": "compare", "given": {"job": j["id"]}})
            full = "headline" in got and not got.get("note")
            read += full
            print(f"tailor: {'whole posting read' if full else 'posting not read'}: {got.get('headline') or got.get('error')}")
        for bot, task, given in (("gatekeeper", "visa", {"status": "uk-graduate", "permitEnd": "2027-06-01"}), ("guide", "dates", {}), ("builder", "resume", {}),
                                 ("researcher", "employers", {}), ("networker", "people", {"job": jobs[0]["id"]}), ("networker", "cost", {"job": jobs[0]["id"]}),
                                 ("tracker", "due", {}), ("coach", "drill", {}), ("analyst", "offer", {"country": "GB", "pay": 35000})):
            got = call("POST", "/v1/team/do", {"bot": bot, "task": task, "given": given})
            print(f"{bot}/{task}: {got.get('headline') or 'FAILED ' + str(got)}")
            assert "headline" in got, got
        assert read, "not one of six real postings could be read"
        return 0
    finally:
        p.stdin.close()
        p.wait(10)


if __name__ == "__main__":
    sys.exit(main())
