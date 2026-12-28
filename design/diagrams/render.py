"""Makes the pictures in the README: `python design/diagrams/render.py`. Needs the [browser] extra.

Edit diagrams.html, run this, and look at every picture before you commit it. Numbers in it were measured: change a number and
its date together.
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs" / "assets"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 1200}, device_scale_factor=2, color_scheme="light")
    page.goto((HERE / "diagrams.html").as_uri())
    page.evaluate("document.fonts.ready")
    page.add_style_tag(content="html, body { background: transparent !important }")
    for board in page.query_selector_all(".board"):
        over = board.evaluate("b => [...b.querySelectorAll('.box, .home, .step, .half, .cell')].filter(e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1).map(e => e.innerText.slice(0, 30))")
        assert not over, f"text doesn't fit: {over}"
        board.screenshot(path=OUT / f"diagram-{board.get_attribute('id')}.png", omit_background=True)
    browser.close()
