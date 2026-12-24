"""The front page of the repository: its links and pictures exist, and its diagrams say what the code says."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_links_and_pictures_exist():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for t in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text):
        if t.startswith("#"):
            assert re.search(rf"^#+ {t[1:].replace('-', ' ')}$", text, re.M | re.I), t
        else:
            assert t.startswith(("http://", "https://", "mailto:")) or (ROOT / t.split("#")[0]).exists(), t
    assert "app.propelo.org" not in text and "\u2014" not in text


def test_the_diagrams_match_their_source_and_the_scan_schedule():
    html = (ROOT / "design/diagrams/diagrams.html").read_text(encoding="utf-8")
    boards = re.findall(r'class="board" id="([\w-]+)"', html)
    assert len(boards) == 3
    for b in boards:
        assert (ROOT / f"docs/assets/diagram-{b}.png").is_file(), b
        assert f"docs/assets/diagram-{b}.png" in (ROOT / "README.md").read_text(encoding="utf-8"), b
    assert "Hourly scan" in html and re.search(r'cron: "\d+ \* \* \* \*"', (ROOT / ".github/workflows/scan.yml").read_text(encoding="utf-8"))
    for src in re.findall(r'src="([^"]+)"', html):
        assert (ROOT / "design/diagrams" / src).resolve().is_file(), src
