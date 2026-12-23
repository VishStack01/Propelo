"""Build every Propelo icon file from the owner's artwork (design/app-icon/source/Group_1920.svg).

    python3 design/app-icon/build_icons.py            # writes the icon files into the product
    python3 design/app-icon/build_icons.py --check     # exits 1 if any icon file is missing or the wrong size
    python3 design/app-icon/build_icons.py --preview out.png   # one sheet to look at, nothing else written

Needs Pillow and Playwright's Chromium (`pip install pillow`, `pip install -e ".[browser]"`).

The source is a 737 x 763 tile with a soft shadow, drawn in Figma: a purple command-key symbol (vector) top
left and a line drawing of a person with a magnifying glass (a 1254 px picture with a clear background) that
runs off the bottom-right corner. Phones, browsers and stores add their own corners and shadow, so the files
are rebuilt from the two parts on a plain white square:

  full     the owner's composition on a 1024 px square, edge to edge (iPhone, home-screen icon)
  rounded  `full` with rounded corners and a hairline edge so a white tile shows on a white page
           (browser tab, web app icon, extension)
  safe     the same two parts pulled 13% towards the bottom-right corner so a round Android mask
           cuts neither the symbol nor the face
"""
import base64
import io
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().parent / "source" / "Group_1920.svg"
WHITE, EDGE = "#FFFFFF", (21, 21, 21, 38)      # the hairline is ink at 15%
SIZE, SS = 1024, 2                              # master size, and how much larger it is drawn before shrinking
CORNER = 0.225                                  # corner radius of the rounded files, as a share of the width

# Where the two parts sit on the 1024 square. Taken from the source: the picture is 88.8% of the tile's
# face and its cut edges meet the right and bottom edges; the symbol's margins are 12% of the face.
ART = dict(x=132, y=134, size=909)              # the 1254 px picture, drawn 909 px wide
SYMBOL = dict(x=124, y=120, size=137)           # the command-key symbol's box
SAFE_SCALE = 0.87                               # `safe`: both parts scaled about the bottom-right corner


def parts():
    svg = SOURCE.read_text(encoding="utf-8")
    picture = re.search(r'xlink:href="(data:image/png;base64,[A-Za-z0-9+/=]+)"', svg).group(1)
    path = re.search(r'<path d="([^"]+)" fill="(#[0-9A-Fa-f]{6})"', svg)
    return picture, path.group(1), path.group(2)


def master_svg(layout: str, background: bool = True) -> str:
    picture, d, fill = parts()
    k = SYMBOL["size"] / 91.5                    # the symbol is 91.5 units wide in the source, from (109.25, 104.25)
    body = (f'<image href="{picture}" x="{ART["x"]}" y="{ART["y"]}" width="{ART["size"]}" height="{ART["size"]}"/>'
            f'<path transform="translate({SYMBOL["x"]} {SYMBOL["y"]}) scale({k:.5f}) translate(-109.25 -104.25)" d="{d}" fill="{fill}"/>')
    if layout == "safe":
        body = f'<g transform="translate({SIZE} {SIZE}) scale({SAFE_SCALE}) translate(-{SIZE} -{SIZE})">{body}</g>'
    bg = f'<rect width="{SIZE}" height="{SIZE}" fill="{WHITE}"/>' if background else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}" viewBox="0 0 {SIZE} {SIZE}">{bg}{body}</svg>'


def render(svgs: dict) -> dict:
    """Draw each SVG in Chromium at SS times its size and return Pillow images."""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": SIZE, "height": SIZE}, device_scale_factor=SS)
        for name, svg in svgs.items():
            page.set_content(f'<!doctype html><style>html,body{{margin:0;background:transparent}}svg{{display:block}}</style>{svg}')
            page.wait_for_timeout(150)
            out[name] = Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA")
        browser.close()
    return out


def shrink(im: Image.Image, size: int) -> Image.Image:
    """Shrink, then at small sizes darken the in-between tones so thin ink lines do not fade to grey."""
    out = im.resize((size, size), Image.LANCZOS)
    gamma = 1.0 if size > 64 else 1.25 if size > 32 else 1.6
    if gamma == 1.0:
        return out
    curve = [round(255 * (v / 255) ** gamma) for v in range(256)]
    r, g, b, a = out.split()
    return Image.merge("RGBA", (r.point(curve), g.point(curve), b.point(curve), a))


def rounded(im: Image.Image, size: int) -> Image.Image:
    """Rounded corners with clear outside, and a hairline just inside the edge."""
    big = 4 * size
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(CORNER * big), fill=255)
    line = Image.new("L", (big, big), 0)
    w = max(4, round(big / 128))                 # about 1/128 of the width, never thinner than one pixel when shrunk
    ImageDraw.Draw(line).rounded_rectangle((w // 2, w // 2, big - 1 - w // 2, big - 1 - w // 2), radius=int(CORNER * big) - w // 2, outline=255, width=w)
    tile = shrink(im, size)
    edge = Image.new("RGBA", (size, size), EDGE[:3] + (0,))
    edge.putalpha(line.resize((size, size), Image.LANCZOS).point(lambda v: v * EDGE[3] // 255))
    tile = Image.alpha_composite(tile, edge)
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask.resize((size, size), Image.LANCZOS)))
    return tile


def circle(im: Image.Image, size: int) -> Image.Image:
    big = 4 * size
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    tile = shrink(im, size)
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask.resize((size, size), Image.LANCZOS)))
    return tile


def flat(im: Image.Image) -> Image.Image:
    """No transparency at all (the App Store refuses an icon with an alpha channel)."""
    return Image.alpha_composite(Image.new("RGBA", im.size, WHITE), im).convert("RGB")


ANDROID = {"ldpi": 36, "mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def targets(m: dict) -> dict:
    """{path relative to the repository: image}."""
    web, ext, mob = "propelo/cloud/static/app/icons/", "extension/icons/", "mobile/"
    out = {
        web + "icon-192.png": rounded(m["full"], 192), web + "icon-512.png": rounded(m["full"], 512),
        web + "maskable-512.png": flat(shrink(m["safe"], 512)), web + "android-foreground-432.png": flat(shrink(m["safe"], 432)),
        web + "apple-touch-icon.png": flat(shrink(m["full"], 180)), web + "favicon-64.png": rounded(m["full"], 64),
        "website/assets/favicon.png": rounded(m["full"], 64),
        mob + "assets/icon-only.png": flat(m_full_1024 := shrink(m["full"], 1024)),
        mob + "assets/icon-foreground.png": shrink(m["safe-art"], 1024),
        mob + "assets/icon-background.png": Image.new("RGB", (1024, 1024), WHITE),
        mob + "ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png": flat(m_full_1024),
    }
    for n in (16, 32, 48, 128):
        out[ext + f"icon-{n}.png"] = rounded(m["full"], n)
    for density, n in ANDROID.items():
        res = mob + f"android/app/src/main/res/mipmap-{density}/"
        out[res + "ic_launcher.png"] = rounded(m["full"], n)
        out[res + "ic_launcher_round.png"] = circle(m["safe"], n)
        out[res + "ic_launcher_foreground.png"] = shrink(m["safe-art"], n)
        out[res + "ic_launcher_background.png"] = Image.new("RGB", (n, n), WHITE)
    return out


def masters() -> dict:
    return render({"full": master_svg("full"), "safe": master_svg("safe"), "safe-art": master_svg("safe", background=False)})


def preview(m: dict, path: str) -> None:
    pad, big = 40, 300
    sheet = Image.new("RGB", (2 * (pad + 3 * (big + pad)) , 2 * pad + big + 150), "#EFECE5")
    ImageDraw.Draw(sheet).rectangle((sheet.width // 2, 0, sheet.width, sheet.height), fill="#1B1A18")
    for half in (0, 1):
        x0 = half * sheet.width // 2 + pad
        for i, tile in enumerate((rounded(m["full"], big), circle(m["safe"], big), rounded(m["safe"], big))):
            sheet.paste(tile, (x0 + i * (big + pad), pad), tile)
        x = x0
        for n in (128, 96, 64, 48, 32, 16):
            tile = rounded(m["full"], n)
            sheet.paste(tile, (x, pad + big + 150 - n - 10), tile)
            x += n + 24
    sheet.save(path)


if __name__ == "__main__":
    if "--check" in sys.argv:
        from PIL import Image as I
        sizes = {"icon-192.png": 192, "icon-512.png": 512, "maskable-512.png": 512, "apple-touch-icon.png": 180, "favicon-64.png": 64}
        bad = [n for n, s in sizes.items() if not (ROOT / "propelo/cloud/static/app/icons" / n).is_file() or I.open(ROOT / "propelo/cloud/static/app/icons" / n).size != (s, s)]
        sys.exit(f"wrong or missing: {bad}" if bad else 0)
    m = masters()
    if "--preview" in sys.argv:
        preview(m, sys.argv[sys.argv.index("--preview") + 1])
        sys.exit(0)
    for rel, im in targets(m).items():
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, optimize=True)
        print(f"{rel}  {im.size[0]} x {im.size[1]}  {p.stat().st_size:,} bytes")
