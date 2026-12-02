"""The one-file copy of Propelo (propelo.pyz) that the scan publishes next to the feed must start and do its work.

It is a zip, so anything that reads a data file by its place on disk breaks inside it. That broke the scan's
"Package the filter tool" step on every run (NotADirectoryError: .../propelo.pyz/propelo/data/slop_rules.json).
"""

import subprocess
import sys
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _build(tmp_path: Path) -> Path:
    app = tmp_path / "app"
    app.mkdir()
    import shutil
    shutil.copytree(ROOT / "propelo", app / "propelo", ignore=shutil.ignore_patterns("__pycache__", "desktop"))
    (app / "__main__.py").write_text("from propelo.cli import main\nmain()\n", encoding="utf-8")
    out = tmp_path / "propelo.pyz"
    zipapp.create_archive(app, out)
    return out


def _run(args, cwd, **kw):
    # -I: nothing from the working folder or the environment, so only the zip can supply `propelo`.
    return subprocess.run([sys.executable, "-I", *args], cwd=cwd, capture_output=True, text=True, timeout=120, **kw)


def test_the_one_file_copy_starts_and_reads_every_data_file(tmp_path):
    pyz = _build(tmp_path)
    r = _run([str(pyz), "--version"], tmp_path)
    assert r.returncode == 0, r.stderr[-800:]
    note = tmp_path / "note.txt"
    note.write_text("I spearheaded a robust pipeline.", encoding="utf-8")
    r = _run([str(pyz), "writing-check", str(note)], tmp_path)
    assert "spearheaded" in (r.stdout + r.stderr).lower(), r.stderr[-800:]
    probe = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "import propelo, propelo.writing, propelo.visaclock, propelo.sponsorbrief\n"
        "assert propelo.__file__.startswith(sys.argv[1]), propelo.__file__\n"
        "from propelo import scamcheck, company_names, logos, showcase, pkgdata\n"
        "assert len(scamcheck.rules()) > 5\n"
        "assert isinstance(company_names._names(), dict) and company_names._names()\n"
        "logos.known_domain('Stripe')\n"
        "assert showcase._top()\n"
        "assert 'score' in pkgdata.read_text('evaluation.example.json')\n"
        "print('ok', len(propelo.writing.RULES))\n")
    r = _run(["-c", probe, str(pyz)], tmp_path)
    assert r.returncode == 0 and r.stdout.startswith("ok"), r.stderr[-1200:]
