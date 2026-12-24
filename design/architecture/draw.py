"""Draws Propelo's architecture: `python design/architecture/draw.py` writes both pictures into website/assets/.

The look follows the dimensional-drawing skill by Enes Ozturk (MIT, github.com/enesozturk/dimensional-drawing): black line on
white, a code for every number, one table that says what each code is. Every value here was read from the code or from the job
scan named in SOURCE. Change the value and the date together, and never put a number here that nobody measured.
Plain SVG attributes only, no style sheet or font file, so it draws the same on GitHub, on the website and in print.
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[2] / "website" / "assets"
DATE = "2026-12-24"
INK, SOFT, FAINT, FILL, FILL2, WHITE = "#111111", "#444444", "#7a7a7a", "#f3f3f3", "#e4e4e4", "#ffffff"
FONT = "Arimo, 'Helvetica Neue', Helvetica, Arial, 'Liberation Sans', sans-serif"
LIVE, REVIEW, LATER = "LIVE", "IN REVIEW", "NOT BUILT"

TABLES = [
    ("JOB LIST", [("N1", "open jobs", "120,000"), ("N2", "career pages read", "28,157"), ("N3", "employers known", "34,710"),
                  ("N4", "scan every", "60 min"), ("N5", "app reuses it for", "6 h"), ("N6", "size to download", "59 MB")]),
    ("APP", [("B1", "helpers", "10"), ("B2", "screens", "7"), ("B3", "AI providers", "5"), ("P1", "listens on", "127.0.0.1"),
             ("P2", "token", "new each launch")]),
    ("WAKE KEY", [("K1", "longest tap", "350 ms"), ("K2", "checks every", "20 ms"), ("K3", "tap to helper", "202-542 ms")]),
    ("ACCOUNT SERVICE", [("C1", "sign-in code lasts", "10 min"), ("C2", "tries per code", "5"), ("C3", "web sign-in", "30 days"),
                         ("C4", "app sign-in", "180 days"), ("D1", "database tables", "7"), ("Q1", "mail queues", "2")]),
    ("RULES", [("S1", "sent by the app", "0"), ("S2", "sent by you", "all")]),
]


class Sheet:
    def __init__(self, w: int, h: int, title: str, desc: str):
        self.w, self.h, self.o = w, h, []
        self.head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d" '
                     f'font-family="{FONT}"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc><defs>'
                     f'<marker id="a" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse" markerUnits="userSpaceOnUse"><path d="M0 1.7 10 5 0 8.3z" fill="{INK}"/></marker>'
                     f'<pattern id="h" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V6" stroke="{SOFT}" stroke-width=".7"/></pattern></defs>'
                     f'<rect width="{w}" height="{h}" fill="{WHITE}"/>')

    def add(self, s: str) -> None:
        self.o.append(s)

    def text(self, x, y, s, size=12, fill=INK, anchor="start", weight=400, space=.05, halo=False, rot=None):
        extra = f' stroke="{WHITE}" stroke-width="4" stroke-linejoin="round" paint-order="stroke"' if halo else ""
        extra += f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" letter-spacing="{size * space:.2f}"{extra}>{escape(s)}</text>')

    def rect(self, x, y, w, h, r=0, fill="none", stroke=INK, sw=1.0, dash=None):
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def line(self, pts, sw=.8, stroke=INK, dash=None, start=False, end=False):
        self.add('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f'" fill="none" stroke="{stroke}" stroke-width="{sw}"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + (' marker-start="url(#a)"' if start else "") + (' marker-end="url(#a)"' if end else "") + "/>")

    def dot(self, x, y, r=2.2):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{INK}"/>')

    def note(self, x, y, n, s=15):
        self.rect(x - s / 2, y - s / 2, s, s, 0, WHITE, INK, .9)
        self.text(x, y + s * .28, str(n), s * .75, anchor="middle", space=0)

    def dim(self, a, b, at, label, horizontal=True, size=12, off=-5):
        """A dimension: two short ticks, a line with arrows, and the code."""
        if horizontal:
            self.line([(a, at - 6), (a, at + 6)], .6)
            self.line([(b, at - 6), (b, at + 6)], .6)
            self.line([(a, at), (b, at)], .8, start=True, end=True)
            self.text((a + b) / 2, at + off, label, size, anchor="middle", halo=True)
        else:
            self.line([(at - 6, a), (at + 6, a)], .6)
            self.line([(at - 6, b), (at + 6, b)], .6)
            self.line([(at, a), (at, b)], .8, start=True, end=True)
            self.text(at + 8, (a + b) / 2 + 4, label, size, halo=True)

    def tag(self, x, y, s, size=10):
        """Says whether a part is live, in review or not built. x is its right edge."""
        w = len(s) * size * .74 + 12
        solid = s == LIVE
        self.rect(x - w, y, w, size + 7, (size + 7) / 2, INK if solid else WHITE, INK, .9, "3 2.5" if s == LATER else None)
        self.text(x - w / 2, y + size + 1.6, s, size, WHITE if solid else INK, "middle")

    def view(self, x, y, title, sub=""):
        self.text(x, y, title, 14, anchor="middle", space=.1)
        if sub:
            self.text(x, y + 17, sub, 11, SOFT, "middle")

    def write(self, name: str) -> None:
        (OUT / name).write_text(self.head + "\n".join(self.o) + "</svg>\n", encoding="utf-8")


LAYERS = [   # bottom to top: title, what it is, state
    ("EMPLOYERS' CAREER PAGES", "28,157 PAGES, READ ONLY", None),
    ("HOURLY SCAN", "RUNS ON GITHUB, EVERY 60 MINUTES", LIVE),
    ("JOB LIST, JOB BOARD, ACCOUNTS", "ACCOUNTS ARE BUILT BUT NOT OPEN YET", LIVE),
    ("YOUR DATA", "A FILE AND A KEYCHAIN ON YOUR COMPUTER", REVIEW),
    ("THE TEN HELPERS", "RUN ON YOUR COMPUTER, NO AI NEEDED", REVIEW),
    ("THE WINDOW", "SEVEN SCREENS, ONE KEY TO CALL IT", REVIEW),
    ("YOU", "YOU APPROVE. YOU PRESS SUBMIT.", None),
]


def exploded(s: Sheet, tx: float, ty: float, k: float, gap: float, label_x: float, size: float, tags: bool = True):
    """The parts as a stack of plates, seen from above and to the side."""
    a, b, c, d, W, H = .94 * k, .17 * k, -.34 * k, .47 * k, 620, 430

    def at(x, y, z):
        return tx + a * x + c * y, ty + b * x + d * y - z

    def plate(z, body):
        s.add(f'<g transform="matrix({a:.4f} {b:.4f} {c:.4f} {d:.4f} {tx:.1f} {ty - z:.1f})">{body}</g>')

    def box(x, y, w, h, r=0, fill=WHITE, sw=1.0, dash=None, stroke=INK):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" vector-effect="non-scaling-stroke"'
                + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    zs = [i * gap + (gap * .55 if i > 2 else 0) + (gap * 1.15 if i > 5 else 0) for i in range(7)]
    for x, y in ((0, 0), (W, 0), (W, H), (0, H)):
        s.line([at(x, y, zs[0]), at(x, y, zs[5])], .7, FAINT, "12 4 2 4")
    plate(zs[0], box(0, 0, W, H, 10, WHITE, 1) + "".join(box(24 + 58 * i, 24 + 56 * j, 44, 42, 3, FILL if (i * 3 + j) % 4 else FILL2, .7) for i in range(10) for j in range(7)))
    plate(zs[1], box(0, 0, W, H, 10, WHITE, 1.2) + "".join(box(26, 28 + 54 * j, 568 - (j * 83) % 210, 26, 3, "url(#h)" if j % 2 else FILL, .7) for j in range(7)))
    plate(zs[2], box(0, 0, W, H, 10, WHITE, 1.2) + box(26, 28, 330, 374, 10, FILL2) + "".join(box(48, 52 + 48 * j, 286, 28, 3, WHITE, .7) for j in range(7))
          + box(380, 28, 214, 176, 10, FILL) + box(402, 52, 170, 60, 4, WHITE, .7) + box(402, 126, 90, 20, 10, INK, .7)
          + box(380, 226, 214, 176, 10, WHITE, 1, "6 4") + box(402, 250, 170, 34, 4, WHITE, .7, "4 3"))
    # the edge of the computer, between the third and the fourth plate
    ez = (zs[2] + zs[3]) / 2
    edge = [at(-46, -40, ez), at(W + 46, -40, ez), at(W + 46, H + 46, ez), at(-46, H + 46, ez)]
    s.add('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in edge) + f'" fill="{WHITE}" fill-opacity=".72" stroke="{INK}" stroke-width="1.6" stroke-dasharray="16 5 3 5"/>')
    plate(zs[3], box(0, 0, W, H, 10, WHITE, 1.5) + box(28, 40, 350, 350, 14, FILL2) + "".join(box(28, 40 + 70 * j, 350, 70, 6, WHITE if j % 2 else FILL, .7) for j in range(5))
          + box(410, 40, 182, 164, 14, "url(#h)") + box(410, 228, 182, 162, 14, FILL))
    plate(zs[4], box(0, 0, W, H, 10, WHITE, 1.5) + "".join(box(30 + 114 * i, 50 + 178 * j, 104, 152, 22, FILL2 if (i + j) % 2 else FILL, 1)
          + f'<circle cx="{82 + 114 * i}" cy="{104 + 178 * j}" r="26" fill="{WHITE}" stroke="{INK}" vector-effect="non-scaling-stroke"/>' + box(48 + 114 * i, 150 + 178 * j, 68, 34, 16, WHITE, .8) for i in range(5) for j in range(2)))
    plate(zs[5], box(0, 0, W, H, 20, WHITE, 1.8) + box(0, 0, 132, H, 20, FILL2) + "".join(box(18, 40 + 48 * j, 96, 26, 13, INK if j == 1 else WHITE, .7) for j in range(7))
          + "".join(box(152, 30 + 78 * j, 170, 62, 10, FILL if j != 1 else FILL2, .8) for j in range(5)) + box(342, 30, 256, 374, 12, WHITE, .9)
          + box(362, 54, 170, 24, 3, FILL2, .7) + "".join(box(362, 98 + 30 * j, 214 - 26 * (j % 3), 14, 2, FILL if j != 3 else INK, .5) for j in range(7)) + box(362, 344, 116, 40, 20, INK) + box(490, 344, 86, 40, 20, WHITE))
    x, y = at(W * .6, H * .4, zs[6])       # the key: the person is not a plate
    s.line([(x, y), at(W * .6, H * .4, zs[5])], .9, INK, "12 4 2 4")
    q = k * 1.55
    s.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({q:.3f})"><rect x="-38" y="-30" width="76" height="70" rx="16" fill="{FILL2}" stroke="{INK}" stroke-width="1.6"/><rect x="-38" y="-42" width="76" height="70" rx="16" fill="{WHITE}" stroke="{INK}" stroke-width="1.8"/>'
          f'<path d="M-9 -16h18v18h-18zM-9 -16a7.500 7.500 0 1 0-7.500 7.500h7.500zM9 -16a7.500 7.500 0 1 1 7.500 7.500h-7.500zM-9 2a7.500 7.500 0 1 1-7.500-7.500h7.500zM9 2a7.500 7.500 0 1 0 7.500-7.500h-7.500z" fill="none" stroke="{INK}" stroke-width="3"/></g>')
    for i, (title, sub, state) in enumerate(LAYERS):
        px, py = at(0, H, zs[i]) if i < 6 else (x - 38 * q, y)
        s.dot(px, py)
        s.line([(px, py), (label_x + 12, py)], .8)
        s.text(label_x, py - 1, title, size, anchor="end", weight=700 if tags else 400, space=.06)
        s.text(label_x, py + size * .98, sub, size * .74, SOFT, "end")
        if state and tags:
            s.tag(label_x, py + size * 1.32, state, size * .62)
    ex, ey = edge[3]
    s.dot(ex, ey)
    s.line([(ex, ey), (label_x + 12, ey)], 1.2, dash="16 5 3 5")
    s.text(label_x, ey + size * .28, "THE EDGE OF YOUR COMPUTER", size * .8, anchor="end", space=.06)
    return at, zs


def layers() -> None:
    s = Sheet(1300, 980, "Propelo in layers", "Seven layers from bottom to top. Outside your computer: employers' career pages, an hourly scan, and the job list with the "
              "website and optional accounts. On your computer: your data, ten helpers and the window. On top, you: you approve and you press Submit.")
    s.rect(16, 16, 1268, 948, 18, sw=1.4)
    s.text(50, 66, "PROPELO, IN LAYERS", 24, space=.1)
    s.text(50, 92, "EVERYTHING ABOVE THE DASHED EDGE RUNS ON YOUR COMPUTER", 14, SOFT)
    exploded(s, 688, 664, .82, 80, 452, 19)
    s.text(50, 938, f"{DATE}  |  MEASURED FROM THE CODE AND THE DAY'S SCAN", 12, SOFT)
    s.text(1250, 938, "NOT TO SCALE  |  FULL SHEET: PRP-ARCH-001", 12, SOFT, "end")
    s.write("architecture-layers.svg")


def sheet() -> None:
    s = Sheet(1700, 1420, "Propelo, system architecture", "One drawing sheet: the parts on your computer and outside it, what passes between them, the layers, one job's path, "
              "the wake key's timing, and tables that give every measured value.")
    # ---- title block
    s.rect(20, 20, 1660, 196, 16, sw=1.3)
    s.text(44, 46, "PRODUCT  ·  ARCHITECTURE DRAWING", 11, SOFT)
    s.text(42, 96, "PROPELO", 46, space=.12)
    s.text(44, 126, "THE PARTS, WHERE EACH ONE RUNS, AND WHAT PASSES BETWEEN THEM.", 12, SOFT)
    for x in (760, 1070, 1380):
        s.line([(x, 20), (x, 144)], .9)
    s.line([(760, 82), (1680, 82)], .9)
    s.line([(20, 144), (1680, 144)], .9)
    for i, (k, v) in enumerate((("DWG NO.", "PRP-ARCH-001"), ("REV", f"A  ·  {DATE}"), ("SHEETS", "1"), ("SCALE", "NOT TO SCALE"),
                                ("UNITS", "AS WRITTEN IN THE TABLES"), ("SOURCE", "CODE AT 814D98E, SCAN 12:23 UTC"))):
        x, y = 776 + 310 * (i % 3), 42 + 62 * (i // 3)
        s.text(x, y, k, 11, SOFT)
        s.text(x, y + 22, v, 14)
    for i, (k, v) in enumerate((("N1  ·  OPEN JOBS", "120,000"), ("N2  ·  CAREER PAGES", "28,157"), ("N4  ·  SCAN EVERY", "60 min"), ("B1  ·  HELPERS", "10"),
                                ("K3  ·  TAP TO HELPER", "202-542 ms"), ("P1  ·  LISTENS ON", "127.0.0.1"), ("S1  ·  SENT BY THE APP", "0"))):
        x = 44 + 236 * i
        if i:
            s.line([(x - 16, 156), (x - 16, 206)], .9)
        s.text(x, 170, k, 11, SOFT)
        s.text(x, 198, v, 22)
    # ---- the sheet
    s.rect(20, 238, 1660, 1130, 16, sw=1.3)
    s.text(50, 284, "NOTES:", 14, weight=700)
    for i, (n, *rows) in enumerate(((1, "YOUR RESUME, ANSWERS AND APPLICATIONS", "STAY IN ONE FILE ON YOUR COMPUTER."), (2, "FINDING JOBS DOWNLOADS A PUBLIC LIST.", "IT SENDS NOTHING ABOUT YOU."),
                                    (3, "AI IS OPTIONAL AND ONLY FOR FREE CHAT:", "YOUR OWN KEY, KEPT IN THE KEYCHAIN."), (4, "YOU PRESS SUBMIT ON THE EMPLOYER'S PAGE.", "FILLING IN FORMS IS NOT BUILT YET."),
                                    (5, "AN ACCOUNT IS OPTIONAL. THE APP DOES NOT", "CONNECT TO ONE YET."), (6, "THE WAKE KEY IS CHECKED BY ITSELF.", "PROPELO NEVER SEES WHAT YOU TYPE."),
                                    (7, "N1 IS A CEILING: THE LIST KEEPS 120,000.", "41,292 MORE WERE TRIMMED THAT DAY."))):
        y = 316 + i * 46
        s.note(58, y - 4, n)
        for j, t in enumerate(rows):
            s.text(76, y + 1 + 17 * j, t, 12)
    for i, (t, d) in enumerate(((LIVE, "PEOPLE CAN USE IT TODAY"), (REVIEW, "BUILT AND TESTED, NOT RELEASED"), (LATER, "PLANNED"))):
        s.tag(50 + len(t) * 7.4 + 12, 632 + i * 24, t)
        s.text(150, 645 + i * 24, d, 12)

    # ---- plan view
    X, Y, W, H = 520, 326, 470, 396
    s.rect(X, Y, W, H, 18, WHITE, INK, 2)
    s.text(X + 20, Y + 28, "YOUR COMPUTER", 14, weight=700)
    s.tag(X + W - 18, Y + 14, REVIEW)
    s.rect(X + 20, Y + 48, W - 40, 58, 10, FILL)
    s.text(X + 36, Y + 73, "WINDOW", 13, weight=700)
    s.text(X + 36, Y + 92, "B2 SCREENS AND ONE SEARCH", 11, SOFT)
    for i in range(7):
        s.rect(X + 258 + 26 * i, Y + 66, 20, 22, 3, INK if i == 1 else WHITE, INK, .8)
    s.rect(X + 20, Y + 126, 112, 56, 10, FILL2)
    s.text(X + 76, Y + 150, "WAKE KEY", 13, anchor="middle", weight=700)
    s.text(X + 76, Y + 168, "COMMAND", 11, SOFT, "middle")
    s.note(X + 132, Y + 126, 6)
    s.rect(X + 158, Y + 126, W - 178, 56, 10, FILL)
    s.text(X + 174, Y + 150, "SHELL", 13, weight=700)
    s.text(X + 174, Y + 168, "HOLDS TOKEN P2, HIDES IT FROM THE WINDOW", 10, SOFT, space=.03)
    s.rect(X + 20, Y + 202, W - 40, 88, 10, FILL)
    s.text(X + 36, Y + 226, "LOCAL SERVICE", 13, weight=700)
    s.text(X + W - 36, Y + 226, "ONLY ON P1", 11, SOFT, "end")
    for i in range(10):
        s.rect(X + 36 + 40.4 * i, Y + 240, 34, 34, 9, WHITE, INK, .8)
        s.add(f'<circle cx="{X + 53 + 40.4 * i:.1f}" cy="{Y + 253}" r="5.5" fill="{FILL2}" stroke="{INK}" stroke-width=".8"/><path d="M{X + 44 + 40.4 * i:.1f} {Y + 270}a9 8 0 0 1 18 0" fill="{FILL2}" stroke="{INK}" stroke-width=".8"/>')
    s.dim(X + 36, X + 36 + 40.4 * 9 + 34, Y + 298, "", size=11)
    s.text(X + W / 2, Y + 315, "B1 HELPERS", 11, anchor="middle")
    s.rect(X + 20, Y + 322, 250, 54, 10, FILL2)
    s.text(X + 36, Y + 345, "ONE DATA FILE", 13, weight=700)
    s.text(X + 36, Y + 363, "JOBS, RESUME TEXT, CHATS", 11, SOFT)
    s.note(X + 252, Y + 349, 1)
    s.rect(X + 288, Y + 322, W - 308, 54, 10, "url(#h)")
    s.text(X + 369, Y + 345, "KEYCHAIN", 13, anchor="middle", weight=700, halo=True)
    s.text(X + 369, Y + 363, "YOUR AI KEY", 11, anchor="middle", halo=True)
    s.line([(X + 208, Y + 106), (X + 208, Y + 126)], 1, start=True, end=True)
    s.line([(X + 132, Y + 154), (X + 158, Y + 154)], 1, end=True)
    s.line([(X + 300, Y + 182), (X + 300, Y + 202)], 1, start=True, end=True)

    # outside
    ox, ow = 1106, 250
    rows = [("CAREER PAGES", "N2 PAGES, READ ONLY", None, Y - 8), ("HOURLY SCAN", "ON GITHUB, EVERY N4", LIVE, Y + 72), ("JOB LIST AND JOB BOARD", "N1 JOBS, N6 TO DOWNLOAD", LIVE, Y + 152),
            ("AI PROVIDER", "ONE OF B3, OR NONE", None, Y + 232), ("EMPLOYER'S OWN PAGE", "YOU PRESS SUBMIT", None, Y + 292), ("ACCOUNT SERVICE", "ON CLOUDFLARE", REVIEW, Y + 352)]
    for t, d, st, y in rows:
        s.rect(ox, y, ow, 48, 10, WHITE if st != LIVE else FILL, INK, 1.4 if st == LIVE else 1, "7 4" if st == REVIEW else None)
        s.text(ox + 14, y + 21, t, 12, weight=700, space=.03)
        s.text(ox + 14, y + 38, d, 10.5, SOFT)
        if st:
            s.tag(ox + ow - 8, y + 27, st, 9)
    for y in (Y + 40, Y + 120):
        s.line([(ox + 60, y), (ox + 60, y + 32)], 1.1, end=True)
    s.text(ox + 72, Y + 60, "READ", 10.5, SOFT)
    s.text(ox + 72, Y + 140, "WRITE", 10.5, SOFT)
    mid = Y + 246                                                    # into the local service
    s.line([(ox, Y + 176), (1050, Y + 176), (1050, mid - 26), (X + W - 20, mid - 26)], 1.3, end=True)
    s.text(1000, mid - 34, "N5", 12, halo=True)
    s.note(1076, Y + 176, 2)
    s.line([(X + W - 20, mid), (1060, mid), (1060, Y + 256), (ox, Y + 256)], 1, dash="6 4", start=True, end=True)
    s.note(1084, Y + 256, 3)
    s.line([(X + W - 20, mid + 22), (1040, mid + 22), (1040, Y + 316), (ox, Y + 316)], 1.1, end=True)
    s.note(1076, Y + 316, 4)
    s.line([(X + W, Y + 376), (ox, Y + 376)], 1, FAINT, "2 5")
    s.note(1048, Y + 376, 5)
    s.dim(X, X + W, Y - 24, "RUNS HERE", size=12)
    s.dim(ox, ox + ow, Y - 24, "OUTSIDE", size=12)
    s.line([(1018, Y - 36), (1018, Y + H + 8)], 1, FAINT, "16 4 3 4")
    s.text(1024, Y + H + 18, "EDGE", 10.5, SOFT, "middle")
    s.view(860, 772, "PLAN VIEW", "WHERE EACH PART RUNS")

    # ---- exploded view
    exploded(s, 392, 1150, .5, 48, 278, 12.5, False)
    s.view(400, 1326, "EXPLODED VIEW", "THE SAME PARTS IN LAYERS  ·  GAPS NOT TO SCALE")

    # ---- detail A: one job's path
    x0, y0 = 760, 868
    steps = (("FOUND", "SCOUT"), ("APPROVED", "YOU"), ("APPLIED", "YOU"), ("INTERVIEW", "YOU"), ("OFFER", "YOU"))
    for i, (t, who) in enumerate(steps):
        x = x0 + i * 124
        s.rect(x, y0, 98, 42, 21, FILL2 if who != "YOU" else WHITE, INK, 1.2)
        s.text(x + 49, y0 + 26, t, 11.5, anchor="middle", weight=700, space=.03)
        s.text(x + 49, y0 + 62, who, 11, SOFT, "middle")
        if i:
            s.line([(x - 26, y0 + 21), (x, y0 + 21)], 1.1, end=True)
    s.text(x0 - 12, y0 + 62, "MOVED BY", 11, SOFT, "end")
    s.view(x0 + 297, y0 + 100, "DETAIL A  ·  ONE JOB'S PATH", "PROPELO NEVER MARKS A JOB AS APPLIED BY ITSELF")

    # ---- detail B: the wake key
    bx, by = 730, 1066
    s.line([(bx, by + 60), (bx + 28, by + 60), (bx + 28, by + 22), (bx + 128, by + 22), (bx + 128, by + 60), (bx + 290, by + 60)], 1.7)
    s.text(bx + 78, by + 46, "KEY DOWN", 10.5, SOFT, "middle")
    for i in range(12):
        s.line([(bx + 28 + i * 9.1, by + 66), (bx + 28 + i * 9.1, by + 73)], .7)
    s.text(bx + 142, by + 76, "CHECKED EVERY K2", 10.5, SOFT)
    s.dim(bx + 28, bx + 128, by + 6, "K1 AT MOST", size=11.5)
    s.rect(bx + 236, by + 22, 54, 38, 10, FILL2)
    s.text(bx + 263, by + 45, "HELPER", 9.5, anchor="middle", space=.02)
    s.dim(bx + 128, bx + 236, by + 6, "K3", size=11.5)
    s.text(bx + 145, by + 108, "ANY OTHER KEY OR CLICK IN BETWEEN: NOTHING OPENS", 10.5, SOFT, "middle", space=.03)
    s.view(bx + 145, by + 142, "DETAIL B  ·  THE WAKE KEY", "MEASURED ON TWO TEST MACS AND ONE WINDOWS PC")

    # ---- detail C: what crosses the edge
    cx, cy = 1106, 1046
    s.rect(cx + 116, cy, 22, 116, 0, "url(#h)", INK, 1.2)
    s.text(cx + 58, cy - 10, "INSIDE", 11, SOFT, "middle")
    s.text(cx + 196, cy - 10, "OUTSIDE", 11, SOFT, "middle")
    for i, (inside, outside, dash, st, en) in enumerate((("JOB LIST", "IN ONLY", None, True, False), ("CHAT, IF YOU TURN IT ON", "AI PROVIDER", "6 4", True, True), ("RESUME, ANSWERS", "STAY IN", None, None, None))):
        y = cy + 24 + i * 36
        s.text(cx + 88, y + 4, inside if i != 1 else "CHAT, IF YOU ASK", 10.5, anchor="end", space=.02)
        if st is None:
            s.line([(cx + 94, y), (cx + 114, y)], 1.1)
            s.line([(cx + 114, y - 7), (cx + 114, y + 7)], 2.4)
        else:
            s.line([(cx + 94, y), (cx + 160, y)], 1.1, dash=dash, start=st, end=en)
        s.text(cx + 168, y + 4, outside, 10.5, space=.02)
    s.view(cx + 127, cy + 162, "DETAIL C  ·  THE EDGE", "WHAT PASSES, AND WHICH WAY")

    # ---- detail D: how fresh a job in the app is
    dx, dy = 740, 1284
    for a, b, code in ((0, 150, "N4"), (150, 330, "SCAN TIME [TBD]"), (330, 580, "N5")):
        s.dim(dx + a, dx + b, dy, code, size=11.5)
    s.view(dx + 290, dy + 36, "DETAIL D  ·  OLDEST THE LIST CAN BE", "N4 + SCAN TIME + N5  ·  THE SCAN'S OWN TIME VARIES AND IS NOT FIXED")

    # ---- tables
    y = 292
    for title, table in TABLES:
        s.text(1392, y - 8, title, 13, space=.08)
        for j, r in enumerate([("CODE", "WHAT", "VALUE"), *table]):
            x = 1392
            for w, cell in zip((46, 122, 104), r, strict=True):
                s.rect(x, y + j * 23, w, 23, 0, FILL if not j else "none", INK, .8)
                s.text(x + (w / 2 if x > 1392 else 8), y + j * 23 + 15.5, cell, 11, anchor="middle" if x > 1392 else "start", space=.01)
                x += w
        y += 23 * (len(table) + 1) + 42
    s.text(30, 1396, f"{DATE}  |  ARCHITECTURE REFERENCE", 12, SOFT)
    s.text(1670, 1396, "PROPELO, ARCHITECTURE  |  1", 12, INK, "end", 700)
    s.write("architecture.svg")


if __name__ == "__main__":
    layers()
    sheet()
