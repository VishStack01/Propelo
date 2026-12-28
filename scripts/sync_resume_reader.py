"""Copy the dashboard's resume reader into the desktop app, so there is one reader and not two.

It is written in dashboard/app.html, between `function localImport` and `function mergeImport`. A test compares them.
Run after editing it: python3 scripts/sync_resume_reader.py
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TO = ROOT / "desktop" / "ui" / "src" / "lib" / "resume-read.js"


def reader() -> str:
    s = (ROOT / "dashboard" / "app.html").read_text(encoding="utf-8")
    part = s[s.index("function localImport(text){"):s.index("function mergeImport(out){")].rstrip()
    return ("/* Made by scripts/sync_resume_reader.py from dashboard/app.html. Change it there. Rules only, no AI: it copies lines\n"
            "   from the resume and never rewords or adds one. */\nconst arr = v => (Array.isArray(v) ? v : []);\n" + part + "\nexport { localImport };\n")


if __name__ == "__main__":
    TO.write_text(reader(), encoding="utf-8")
    print(f"{TO.relative_to(ROOT)}: {len(reader().splitlines())} lines")
