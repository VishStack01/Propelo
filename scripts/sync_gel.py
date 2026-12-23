"""Write the glossy button style (scripts/gel.css) into every page family.

Each family has its own stylesheet and its own class names for "the main button" and "another button", so the
shared definition uses the words PRIMARY and NEUTRAL and this script swaps in each page's selectors.

    python3 scripts/sync_gel.py           write
    python3 scripts/sync_gel.py --check   exit 1 if any page is out of date (tests/test_gel.py runs this)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "/* gel:start (from scripts/gel.css by scripts/sync_gel.py; do not edit here) */", "/* gel:end */"

# file -> (selectors for the main button, selectors for other buttons)
TARGETS: dict[str, tuple[str, str]] = {
    "website/assets/site.css": (".btn:not(.light)", ".btn.light"),
    "propelo/site_app.html": (".btn.solid", ".btn:not(.solid)"),
    "dashboard/app.html": (".btn.solid", ".btn:not(.solid):not(.ghost)"),
    "propelo/cloud/static/auth.html": (".btn:not(.ghost):not(.prov)", ".btn.ghost,.btn.prov"),
    "propelo/cloud/static/pricing.html": (".btn:not(.light)", ".btn.light"),
    "propelo/cloud/static/business.html": (".btn:not(.ghost)", ".btn.ghost"),
    "propelo/cloud/static/partner.html": (".btn:not(.ghost)", ".btn.ghost"),
    "propelo/cloud/static/staff.html": (".btn:not(.ghost)", ".btn.ghost"),
    "propelo/cloud/static/admin.html": (".btn:not(.ghost):not(.bad)", ".btn.ghost"),
    "propelo/cloud/static/join.html": (".btn:not(.ghost)", ".btn.ghost"),
    "propelo/cloud/static/notfound.html": (".btn:not(.ghost)", ".btn.ghost"),
    "extension/popup.css": (".btn.solid", ".btn:not(.solid):not(.ghost)"),
}


def _expand(css: str, primary: str, neutral: str) -> str:
    """Swap PRIMARY and NEUTRAL for a page's selectors; a selector list times a suffix stays a valid list."""
    def sub(word: str, sels: str, text: str) -> str:
        parts = [s.strip() for s in sels.split(",")]
        return re.sub(rf"\b{word}\b([:\[][^,{{]*)?", lambda m: ",".join(p + (m.group(1) or "") for p in parts), text)
    body = re.sub(r"/\*.*?\*/\s*", "", css, flags=re.S).strip()
    return sub("NEUTRAL", neutral, sub("PRIMARY", primary, body))


def render(path: str) -> str:
    primary, neutral = TARGETS[path]
    block = f"{START}\n{_expand((ROOT / 'scripts' / 'gel.css').read_text(encoding='utf-8'), primary, neutral)}\n{END}"
    file = ROOT / path
    text = file.read_text(encoding="utf-8")
    if START in text:
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _m: block, text, count=1, flags=re.S)
    if path.endswith(".css"):
        return text.rstrip("\n") + "\n\n" + block + "\n"
    # The page's own styles, not a <style> inside a script's template (the app writes printable documents that way):
    # the last one that closes before the page's body or first script begins.
    stops = [i for i in (text.find("<body"), text.find("<script")) if i >= 0]
    at = text.rfind("</style>", 0, min(stops)) if stops else text.find("</style>")
    assert at >= 0, f"{path}: no <style> block before the page's content"
    return text[:at].rstrip("\n") + "\n" + block + "\n" + text[at:]


def main() -> int:
    check, stale = "--check" in sys.argv, []
    for path in TARGETS:
        new, file = render(path), ROOT / path
        if new != file.read_text(encoding="utf-8"):
            stale.append(path)
            if not check:
                file.write_text(new, encoding="utf-8")
    if check and stale:
        print("out of date, run python3 scripts/sync_gel.py: " + ", ".join(stale))
        return 1
    print(("would change " if check else "wrote ") + f"{len(stale)} of {len(TARGETS)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
