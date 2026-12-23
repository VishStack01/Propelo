"""The four documents a new person reads first stay true to the code.

docs/prd.md, docs/design.md, docs/architecture.md and AGENTS.md. Each keeps its sections; the prices, counts,
paths and commands they state are compared with the code; and the colours in the design system are compared with
what the pages actually render, in light and dark.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = {"prd": ROOT / "docs" / "prd.md", "design": ROOT / "docs" / "design.md",
        "architecture": ROOT / "docs" / "architecture.md", "agents": ROOT / "AGENTS.md"}
SECTIONS = {
    "prd": ["Product overview", "Problem statement", "Goal", "Target users", "Core features", "Success metrics"],
    "design": ["Brand identity", "Typography", "Components", "UI rules"],
    "architecture": ["System overview", "Tech stack", "Project structure", "Data flow", "Scalability and future considerations"],
    "agents": ["Purpose", "Before you start", "General rules", "Code guidelines", "Security & best practices", "Useful commands", "Need help?"],
}


def _text(name: str) -> str:
    return DOCS[name].read_text(encoding="utf-8")


@pytest.mark.parametrize("name", list(DOCS))
def test_each_document_has_its_sections_in_order_and_its_links_resolve(name):
    text = _text(name)
    heads = re.findall(r"^## (.+)$", text, flags=re.M)
    want = SECTIONS[name]
    assert [h for h in heads if h in want] == want, f"{name}: sections are {heads}"
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        assert (DOCS[name].parent / target).exists(), f"{name}: broken link {target}"
    assert "—" not in text, f"{name}: an em dash"


def test_the_requirements_state_the_prices_and_limits_the_code_charges():
    pytest.importorskip("fastapi")
    from propelo.cloud.config import Config
    cfg, prd = Config(), _text("prd")
    usd = lambda cents: f"${cents // 100}"  # noqa: E731
    for fact in (f"| Pro | {usd(cfg.pro_price_usd_cents)} a month, or a {cfg.pass_days}-day pass for {usd(cfg.pass_usd_cents)} |",
                 f"| Ultra | {usd(cfg.ultra_price_usd_cents)} a month, or a {cfg.pass_days}-day pass for {usd(cfg.pass_ultra_usd_cents)} |",
                 f"| Interview Guarantee | {usd(cfg.guarantee_interview_usd_cents)} once",
                 f"in {cfg.guarantee_days} days",
                 f"{cfg.free_ai_credits} AI actions a month", f"{cfg.pro_ai_credits} AI actions a month", f"{cfg.ultra_ai_credits:,} AI actions a month"):
        assert fact in prd, fact
    # Every test file the requirements cite as proof exists.
    for path in re.findall(r"`(tests/[\w./]+\.py)`", prd):
        assert (ROOT / path).exists(), path


def test_the_architecture_names_real_paths_counts_and_workflows():
    arch = _text("architecture")
    routes = (ROOT / "docs/product/generated/routes.md").read_text(encoding="utf-8")
    tables = (ROOT / "docs/product/generated/database.md").read_text(encoding="utf-8")
    n_routes = re.search(r"^(\d+) method and path pairs", routes, flags=re.M).group(1)
    n_tables = re.search(r"^(\d+) tables", tables, flags=re.M).group(1)
    assert f"{n_routes} routes" in arch and f"{n_tables} tables" in arch
    for path in set(re.findall(r"`((?:propelo|dashboard|website|extension|mobile|scripts|tests|\.github)/[\w./-]+)`", arch)):
        assert (ROOT / path).exists(), path
    block = arch.split("## Project structure", 1)[1].split("```", 2)[1]
    top = ""
    for line in block.splitlines():
        m = re.match(r"^(\s*)([\w./,@ -]+?)\s{2,}\S", line)
        if not m:
            continue
        indent, names = len(m.group(1)), [n.strip() for n in m.group(2).split(",")]
        if indent == 0:
            top = names[0] if names[0].endswith("/") else ""
            base = ROOT
        else:
            base = ROOT / top if indent == 2 else ROOT / top / "cloud"
        for n in names:
            assert (base / n).exists(), f"{n} (under {base.relative_to(ROOT) if base != ROOT else '.'})"
    line = next(ln for ln in block.splitlines() if ln.startswith(".github/workflows/"))
    for wf in re.findall(r"\b([a-z]+)\b", line.split("workflows/", 1)[1]):
        assert (ROOT / ".github/workflows" / f"{wf}.yml").exists(), wf
    sources = [p.stem for p in (ROOT / "propelo/sources").glob("*.py")
               if p.stem not in {"__init__", "http", "radar", "aggregators", "national", "yc"}]
    assert f"({len(sources)} hiring systems)" in arch


def test_every_command_in_the_agents_guide_exists_and_the_hard_rules_are_all_there():
    from propelo import cli
    agents = _text("agents")
    help_text = cli.build_parser().format_help() if hasattr(cli, "build_parser") else ""
    if not help_text:
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), pytest.raises(SystemExit):
            cli.main(["--help"])
        help_text = buf.getvalue()
    known = set(re.search(r"\{([a-z,-]+)\}", help_text).group(1).split(","))
    block = agents.split("## Useful commands", 1)[1].split("```", 2)[1]
    used = set()
    for line in block.splitlines():
        code = line.split("#", 1)[0]
        for chunk in code.split(" | "):          # "a | b" lists commands; "cloud x|y" lists the parts of one
            m = re.match(r"\s*(?:propelo\s+)?([a-z][a-z-]+)", chunk.strip())
            if code.strip().startswith("propelo") and m:
                used.add(m.group(1))
    used -= {"propelo"}
    assert used and used <= known, sorted(used - known)
    for n, phrase in enumerate(("Truth lock", "Human-sent outreach", "No credential handling", "Sensitive data", "One submit per role",
                                "Untrusted input", "Quotes for decisions", "The apply line", "Unsafe postings"), start=1):
        assert f"{n}. **{phrase}.**" in agents, phrase
    for skill in (ROOT / ".claude/skills").iterdir():
        assert f"`{skill.name}`" in agents, skill.name


# ---------------------------------------------------------------- the design system against the rendered pages

PAGES = {"website": "website/index.html", "app": "dashboard/index.html", "sign-in": "propelo/cloud/static/auth.html",
         "pricing": "propelo/cloud/static/pricing.html", "legal": "propelo/cloud/static/legal.html"}


def _design_tokens() -> dict[str, dict[str, str]]:
    """{"--page": {"light": "#FAF3E6", "dark": "#141311"}, ...} from the colour table in docs/design.md."""
    out = {}
    for line in _text("design").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not cells[1].startswith("`--"):
            continue
        names = re.findall(r"`(--[\w-]+)`", cells[1])
        light, dark = re.findall(r"#[0-9A-Fa-f]{6}", cells[2]), re.findall(r"#[0-9A-Fa-f]{6}", cells[3])
        if not light:
            continue
        if len(light) == 1 and len(names) > 1:           # one value, several names for it on different pages
            for n in names:
                out[n] = {"light": light[0], "dark": (dark or light)[0]}
        else:                                             # a value per name
            for i, n in enumerate(names):
                out[n] = {"light": light[i], "dark": (dark[i] if len(dark) == len(light) else light[i])}
    return out


@pytest.fixture(scope="module")
def browser():
    sync = pytest.importorskip("playwright.sync_api")
    try:
        pw = sync.sync_playwright().start()
        b = pw.chromium.launch()
    except Exception as e:  # noqa: BLE001 - no browser on this machine
        pytest.skip(f"Chromium isn't available: {e}")
    yield b
    b.close()
    pw.stop()


def test_the_colour_table_parses():
    t = _design_tokens()
    assert t["--page"] == {"light": "#FAF3E6", "dark": "#141311"} and t["--btn-ink"]["light"] == "#FAF3E6"
    assert {"--ink", "--muted", "--pink", "--pink-ink", "--lav", "--yellow", "--orange", "--gold", "--paper", "--panel", "--btn"} <= set(t)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_every_page_renders_the_colours_and_font_the_design_system_states(browser, scheme):
    tokens = _design_tokens()
    read = """names => { const cs = getComputedStyle(document.documentElement), o = {};
        for (const n of names) o[n] = cs.getPropertyValue(n).trim().toUpperCase();
        o.font = getComputedStyle(document.body).fontFamily; return o; }"""
    everywhere = ["--page", "--ink", "--muted", "--pink", "--btn", "--btn-ink"]
    only = {"website": ["--paper", "--pink-ink", "--lav", "--yellow", "--orange", "--gold"],
            "app": ["--panel", "--pink-ink", "--lav", "--yellow", "--orange", "--gold", "--good", "--bad"],
            "sign-in": ["--paper", "--lav", "--yellow", "--orange"]}
    for name, path in PAGES.items():
        page = browser.new_page(color_scheme=scheme, viewport={"width": 1280, "height": 900})
        try:
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())  # no network
            page.goto((ROOT / path).as_uri())
            got = page.evaluate(read, everywhere + only.get(name, []))
        finally:
            page.close()
        for token in everywhere + only.get(name, []):
            assert got[token] == tokens[token][scheme].upper(), f"{name} ({scheme}) {token}: page {got[token]}, document {tokens[token][scheme]}"
        assert got["font"].split(",")[0].strip('" ') == "Figtree", f"{name}: body font is {got['font']}"
