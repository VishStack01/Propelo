"""The architecture drawings are made by a program, say only what was measured, and are what the README and website show."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHEETS = ["architecture.svg", "architecture-layers.svg"]


def test_the_drawings_are_what_the_program_draws():
    before = {n: (ROOT / "website/assets" / n).read_text(encoding="utf-8") for n in SHEETS}
    try:
        subprocess.run([sys.executable, str(ROOT / "design/architecture/draw.py")], check=True)
        for n in SHEETS:
            assert (ROOT / "website/assets" / n).read_text(encoding="utf-8") == before[n], f"{n} is out of date: run python design/architecture/draw.py"
    finally:
        for n, text in before.items():
            (ROOT / "website/assets" / n).write_text(text, encoding="utf-8")


@pytest.mark.parametrize("name", SHEETS)
def test_the_drawings_are_black_and_white_and_load_nothing(name):
    svg = (ROOT / "website/assets" / name).read_text(encoding="utf-8")
    for colour in set(re.findall(r"#[0-9a-fA-F]{6}\b", svg)):
        assert colour[1:3] == colour[3:5] == colour[5:7], colour
    assert "<style" not in svg and "<script" not in svg and "href" not in svg and "—" not in svg
    assert "<title" in svg and "<desc" in svg


def test_every_code_on_the_sheet_is_in_a_table():
    sys.path.insert(0, str(ROOT / "design/architecture"))
    try:
        import draw
    finally:
        sys.path.pop(0)
    known = {code for _, rows in draw.TABLES for code, _, _ in rows}
    svg = (ROOT / "website/assets/architecture.svg").read_text(encoding="utf-8")
    used = set(re.findall(r"\b([A-Z][1-9])\b", " ".join(re.findall(r">([^<]+)</text>", svg))))
    assert used == known, used ^ known
    assert re.search(r'cron: "\d+ \* \* \* \*"', (ROOT / ".github/workflows/scan.yml").read_text(encoding="utf-8")), "the scan is no longer hourly"


def test_readme_links_and_pictures_exist():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = re.findall(r"\]\(([^)#\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text)
    for t in targets:
        assert t.startswith(("http://", "https://", "mailto:")) or (ROOT / t).exists(), t
    assert "app.propelo.org" not in text and "—" not in text
