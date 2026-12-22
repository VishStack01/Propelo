"""The app icon is the owner's artwork (design/app-icon/source), built into every size by
design/app-icon/build_icons.py. These tests read the committed files: right size, right kind of
transparency for where each one is used, and the same picture in all of them."""
import json
import re
import struct
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "propelo" / "cloud" / "static" / "app" / "icons"
PURPLE = (0x5D, 0x00, 0xFF)          # the command-key symbol in the owner's file


def _png(path: Path):
    """(width, height, has_alpha, pixel(x, y) -> (r, g, b, a)) with no imaging library."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    w, h, depth, kind = struct.unpack(">IIBB", data[16:26])
    assert depth == 8 and kind in (2, 6), (path, depth, kind)
    n, i, idat = (4 if kind == 6 else 3), 8, b""
    while i < len(data):
        size, tag = struct.unpack(">I", data[i:i + 4])[0], data[i + 4:i + 8]
        if tag == b"IDAT":
            idat += data[i + 8:i + 8 + size]
        i += 12 + size
    raw, rows, prev = zlib.decompress(idat), [], bytearray(w * n)
    for y in range(h):
        f, line = raw[y * (w * n + 1)], bytearray(raw[y * (w * n + 1) + 1:(y + 1) * (w * n + 1)])
        for x in range(w * n):
            a = line[x - n] if x >= n else 0
            b, c = prev[x], (prev[x - n] if x >= n else 0)
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line

    def px(x, y):
        v = tuple(rows[y][x * n:x * n + n])
        return v if n == 4 else v + (255,)
    return w, h, kind == 6, px


def _has(px, w, h, colour, box, tol=60):
    """Is there a pixel close to `colour` inside box (fractions of the image)?"""
    x0, y0, x1, y1 = (int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))
    step = max(1, w // 96)
    return any(px(x, y)[3] > 200 and all(abs(px(x, y)[k] - colour[k]) <= tol for k in range(3))
               for y in range(y0, y1, step) for x in range(x0, x1, step))


FILES = {  # path: (size, kind)   kind: "rounded" clear corners, "square" no transparency, "art" clear background
    "propelo/cloud/static/app/icons/icon-192.png": (192, "rounded"), "propelo/cloud/static/app/icons/icon-512.png": (512, "rounded"),
    "propelo/cloud/static/app/icons/maskable-512.png": (512, "square"), "propelo/cloud/static/app/icons/android-foreground-432.png": (432, "square"),
    "propelo/cloud/static/app/icons/apple-touch-icon.png": (180, "square"), "propelo/cloud/static/app/icons/favicon-64.png": (64, "rounded"),
    "website/assets/favicon.png": (64, "rounded"),
    "extension/icons/icon-16.png": (16, "rounded"), "extension/icons/icon-32.png": (32, "rounded"),
    "extension/icons/icon-48.png": (48, "rounded"), "extension/icons/icon-128.png": (128, "rounded"),
    "mobile/assets/icon-only.png": (1024, "square"), "mobile/assets/icon-foreground.png": (1024, "art"),
    "mobile/ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png": (1024, "square"),
    "mobile/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png": (192, "rounded"),
    "mobile/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher_round.png": (192, "rounded"),
    "mobile/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher_foreground.png": (192, "art"),
}


@pytest.mark.parametrize("rel", sorted(FILES))
def test_each_icon_file_is_the_owners_picture_at_the_right_size(rel):
    size, kind = FILES[rel]
    w, h, alpha, px = _png(ROOT / rel)
    assert (w, h) == (size, size), rel
    if kind == "square":
        assert not alpha, f"{rel} must have no transparency (stores and iOS refuse it)"
        assert px(1, 1)[:3] == (255, 255, 255) and px(w // 8, h // 2)[:3] == (255, 255, 255), rel
    else:
        assert alpha and px(0, 0)[3] == 0, f"{rel} should be clear outside its shape"
    if size >= 48:                                    # below that the picture is a few pixels; the size check is all there is
        left = (0.05, 0.05, 0.60, 0.55)
        assert _has(px, w, h, PURPLE, left), f"{rel}: no purple command-key symbol in the upper left"
        assert _has(px, w, h, (0, 0, 0), (0.55, 0.60, 0.98, 0.98), tol=40), f"{rel}: no ink drawing in the lower right"
        assert not _has(px, w, h, (0xFF, 0x85, 0xBA), (0.0, 0.0, 1.0, 1.0), tol=12), f"{rel} still has the old pink tile"


def test_a_round_android_mask_cuts_neither_the_symbol_nor_the_face():
    w, h, _, px = _png(WEB / "maskable-512.png")
    cx, r = w / 2, 0.40 * w                           # the safe zone: the middle 80%
    purple = [(x, y) for y in range(0, h, 2) for x in range(0, w, 2)
              if all(abs(px(x, y)[k] - PURPLE[k]) <= 40 for k in range(3))]
    assert purple, "no symbol found"
    assert max(((x - cx) ** 2 + (y - cx) ** 2) ** 0.5 for x, y in purple) <= r, "the symbol reaches outside the safe zone"


def test_the_pages_and_manifests_point_at_files_that_exist():
    manifest = json.loads((ROOT / "propelo/cloud/static/app/manifest.webmanifest").read_text())
    for icon in manifest["icons"]:
        assert (WEB / icon["src"].rsplit("/", 1)[1]).is_file(), icon
    ext = json.loads((ROOT / "extension/manifest.json").read_text())
    for rel in ext["icons"].values():
        assert (ROOT / "extension" / rel).is_file(), rel
    for page in ("index.html", "docs.html", "check.html", "sponsor-check.html"):
        html = (ROOT / "website" / page).read_text()
        assert '<link rel="icon" href="assets/favicon.png" type="image/png">' in html, page
    assert not (ROOT / "website/assets/favicon.svg").exists()
    for page in (ROOT / "propelo/cloud/static").glob("*.html"):
        assert 'type="image/svg+xml">' not in "".join(re.findall(r'<link rel="icon"[^>]*>', page.read_text())), page.name


def test_the_app_serves_the_icon():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from propelo.cloud.app import create_app
    c = TestClient(create_app())
    r = c.get("/favicon.ico")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content == (WEB / "favicon-64.png").read_bytes()
    assert c.get("/icons/maskable-512.png").content == (WEB / "maskable-512.png").read_bytes()
    assert c.get("/apple-touch-icon.png").content == (WEB / "apple-touch-icon.png").read_bytes()
