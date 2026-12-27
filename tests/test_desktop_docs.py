"""The desktop docs stay honest: a requirement marked Done names a test that exists, every runtime address is
written down, the versions agree, and nothing is called Verified without saying where the evidence is."""

import json
import re
from pathlib import Path

from desktop_window import built

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "desktop"


def _rows(text: str) -> list[list[str]]:
    return [[c.strip() for c in line.strip().strip("|").split("|")] for line in text.splitlines()
            if line.startswith("| DSK-")]


def test_every_done_requirement_names_a_test_that_exists():
    req = (DOCS / "requirements.md").read_text(encoding="utf-8")
    tests = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_desktop_*.py"))
    smoke = (ROOT / "desktop" / "smoke.py").read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "desktop.yml").read_text(encoding="utf-8")
    rows = _rows(req)
    ids = [r[0] for r in rows]
    assert len(ids) == len(set(ids)) and len(ids) >= 40, "requirement ids must be unique"
    for r in rows:
        assert r[-1] in {"Done", "Planned", "Blocked"}, r[0]
        if r[-1] != "Done":
            continue
        proof = r[-2]
        if proof.startswith("test_"):
            assert f"def {proof}(" in tests, f"{r[0]} names a test that doesn't exist: {proof}"
        elif proof.startswith("smoke:"):
            key = proof.removeprefix("smoke:").strip().split(" ")[0]
            assert key in smoke or "shortcut" in key, f"{r[0]} names a build check that doesn't exist: {key}"
        else:
            assert "workflow" in proof and "tauri build" in workflow, f"{r[0]} is Done without a test"


def test_every_runtime_address_is_in_the_requirements():
    src = (ROOT / "propelo" / "desktop" / "runtime.py").read_text(encoding="utf-8")
    req = (DOCS / "requirements.md").read_text(encoding="utf-8")
    fixed = set(re.findall(r'\("(GET|POST|PUT|PATCH|DELETE)", "(/v1/[a-z/]+)"\)', src))
    assert len(fixed) >= 10
    for method, path in fixed:
        assert f"`{method} {path}`" in req, f"{method} {path} isn't in docs/desktop/requirements.md"
    for needle in ("`PUT /v1/providers/{id}`", "`POST /v1/providers/{id}/check`", "`DELETE /v1/providers/{id}/key`", "`GET /v1/conversations/{id}`",
                   "`PATCH /v1/conversations/{id}`", "`DELETE /v1/conversations/{id}`", "`POST /v1/conversations/{id}/messages`", "`POST /v1/messages/{id}/cancel`"):
        assert needle in req, needle


def test_the_job_hunts_addresses_and_features_match_the_documents():
    from propelo.desktop import team
    req, plan = (DOCS / "requirements.md").read_text(encoding="utf-8"), (DOCS / "job-hunt-plan.md").read_text(encoding="utf-8")
    src = "".join((ROOT / "propelo" / "desktop" / f).read_text(encoding="utf-8") for f in ("hunt.py", "team.py"))
    found = set(re.findall(r'\("(GET|POST|PUT|DELETE)", "(/v1/[a-z/]+)"\)', src))
    assert len(found) >= 14
    for method, path in found:
        assert f"`{method} {path}`" in req, f"{method} {path} isn't in docs/desktop/requirements.md"
    names, words = {b[0]: b[1] for b in team.BOTS}, {"now": "Works now", "part": "Partly works", "next": "Coming", "later": "Later", "change": "Done differently"}
    for n, f, bot, state, note in team.FEATURES:
        assert f"| {n} | {f} | {names[bot]} | {words[state]} | {note} |" in plan, f"feature {n} differs between the app and the plan"


def test_one_version_everywhere_and_the_page_can_reach_only_the_shell():
    from propelo.desktop import VERSION
    conf = json.loads((ROOT / "desktop" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    cargo = (ROOT / "desktop" / "src-tauri" / "Cargo.toml").read_text(encoding="utf-8")
    assert conf["version"] == VERSION and f'version = "{VERSION}"' in cargo
    csp = conf["app"]["security"]["csp"]
    assert "script-src 'self'" in csp and "unsafe" not in csp and "http://127.0.0.1" not in csp and "https:" not in csp
    caps = json.loads((ROOT / "desktop" / "src-tauri" / "capabilities" / "default.json").read_text(encoding="utf-8"))
    assert caps["permissions"] == ["core:default", "core:window:allow-start-dragging"]     # no file, shell, http or clipboard plugin
    lib = (ROOT / "desktop" / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    commands = re.search(r"generate_handler!\[([^\]]+)\]", lib).group(1).replace(" ", "").split(",")
    assert sorted(commands) == ["app_info", "fit_notch", "fit_quick", "hide_quick", "mic_start", "mic_stop", "notch_keys", "notch_open", "notch_shape", "open_main", "rt", "rt_stream", "save_text", "set_notch", "set_talk", "set_wake", "ui_ready"]
    dist = Path(built())
    # The wake key is noticed without a keyboard hook, so Propelo never sees what is typed and needs no permission for it.
    wake = (ROOT / "desktop" / "src-tauri" / "src" / "wake.rs").read_text(encoding="utf-8")
    assert not re.search(r"SetWindowsHook|CGEventTap|addGlobalMonitor|RegisterRawInput|IOHID", wake + lib)
    page = (dist / "index.html").read_text(encoding="utf-8")
    assert re.findall(r"<script[^>]* src=\"([^\"]+)\"", page) and len(re.findall(r"<script", page)) == 1
    assert all((dist / f).is_file() for f in re.findall(r'(?:src|href)="\./([^"]+)"', page))
    assert "onclick=" not in page and "style=" not in page and "http" not in page
    # Nothing in the window is fetched from anywhere else: every address in it is a name (an SVG namespace), text, or a link React prints with an error.
    css = "".join(p.read_text(encoding="utf-8") for p in dist.glob("*.css"))
    assert not re.search(r"url\([\"']?(?:https?:|//)|@import", css)
    js = "".join(p.read_text(encoding="utf-8") for p in dist.glob("*.js"))
    hosts = set(re.findall(r"https?://([a-z0-9.-]+)", js))
    assert hosts <= {"www.w3.org", "react.dev", "radix-ui.com", "gsap.com", "greensock.com", "127.0.0.1"}, hosts
    from propelo.desktop.runtime import DEV_CSP
    assert DEV_CSP == csp.replace("connect-src ipc: http://ipc.localhost", "connect-src 'self'")       # the tests refuse what the app refuses


def test_nothing_is_called_verified_without_evidence():
    text = (DOCS / "compatibility.md").read_text(encoding="utf-8")
    table = text[text.index("| System |"):].split("\n\n", 1)[0]      # the systems table only; later tables are notes
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in table.splitlines()
            if line.startswith("| ") and not line.startswith("| System") and not line.startswith("|---")]
    assert len(rows) >= 6
    for r in rows:
        assert r[-2] in {"Verified", "Not verified"}, r[0]
        if r[-2] == "Verified":
            assert re.search(r"github\.com/.+/actions/runs/\d+|Run by hand .+ \d{4}", r[-1]), f"{r[0]} is Verified without evidence"
            assert r[1] == "Yes" and r[2] == "Yes" and r[6] == "Yes", r[0]
    for name in ("job-hunt-plan.md", "research.md", "adr-0001-desktop-framework.md", "requirements.md", "install.md", "privacy-security.md", "troubleshooting.md", "release-checklist.md"):
        assert f"({name})" in (DOCS / "README.md").read_text(encoding="utf-8"), name
    for f in DOCS.glob("*.md"):
        assert "—" not in f.read_text(encoding="utf-8"), f"{f.name}: no em dashes"
