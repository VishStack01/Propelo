"""Saves the logos the home page shows into website/assets/logos/: `python scripts/source_logos.py`. Needs Pillow.

Each file is the icon the company itself publishes on its own website. Nothing is redrawn: the largest one found is saved as a
PNG at most 160 px wide. Run it again when a company changes its logo, and look at every picture before you commit it.
"""
import io
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from propelo.logos import http_get  # noqa: E402

# The name used in website/index.html -> the company's own website.
SOURCES = {"greenhouse": "greenhouse.com", "lever": "lever.co", "ashby": "ashbyhq.com", "teamtailor": "teamtailor.com",
           "smart": "smartrecruiters.com", "workable": "workable.com", "remotive": "remotive.com", "remoteok": "remoteok.com",
           "himalayas": "himalayas.app", "wwr": "weworkremotely.com", "jobicy": "jobicy.com"}

OUT = ROOT / "website" / "assets" / "logos"


def candidates(domain: str):
    yield f"https://www.google.com/s2/favicons?domain={domain}&sz=256"
    for host in (domain, "www." + domain):
        yield f"https://{host}/apple-touch-icon.png"
        status, _, body = http_get(f"https://{host}/")
        for tag in re.findall(r"<link[^>]+>", body[:400_000].decode("utf-8", "ignore")) if status == 200 else []:
            href = re.search(r'href=["\']([^"\']+)', tag)
            if href and re.search(r'rel=["\'][^"\']*(apple-touch-icon|icon)', tag) and not href.group(1).startswith("data:"):
                h = href.group(1)
                yield h if h.startswith("http") else "https:" + h if h.startswith("//") else f"https://{host}/" + h.lstrip("/")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for key, domain in SOURCES.items():
        best = None
        for url in dict.fromkeys(candidates(domain)):
            status, _, body = http_get(url)
            try:
                im = Image.open(io.BytesIO(body)).convert("RGBA") if status == 200 else None
            except Exception:  # noqa: BLE001 - not a picture we can read
                im = None
            if im and im.width == im.height and (best is None or im.width > best[0].width):
                best = (im, url)
        if not best:
            print(f"{key}: nothing found")
            continue
        im, url = best
        im.thumbnail((160, 160), Image.LANCZOS)
        im.save(OUT / f"{key}.png", optimize=True)
        print(f"{key}: {im.width} px from {url}")


if __name__ == "__main__":
    main()
