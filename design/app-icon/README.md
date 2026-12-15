# Propelo app icon

The icon is the owner's own artwork, supplied on 15 December 2026: `source/Group_1920.svg`. A white tile, a
purple command-key symbol (`#5D00FF`) in the upper left, and a line drawing of a person looking through a
magnifying glass that runs off the lower-right corner.

`build_icons.py` turns that one file into every icon the product ships:

```
python3 design/app-icon/build_icons.py                    # writes the files below
python3 design/app-icon/build_icons.py --preview out.png  # one sheet to look at, nothing else written
python3 design/app-icon/build_icons.py --check             # exits 1 if a web icon is missing or the wrong size
```

It needs Pillow and Playwright's Chromium (`pip install pillow`, `pip install -e ".[browser]"`).

## What is built, and where it goes

| Where it shows | Files | Shape |
|---|---|---|
| Browser tab | `website/assets/favicon.png`, `propelo/cloud/static/app/icons/favicon-64.png` (served at `/favicon.ico`) | Rounded, 64 px |
| Installed web app | `icons/icon-192.png`, `icon-512.png` | Rounded, clear corners |
| Android (web app and the phone app) | `icons/maskable-512.png`, `android-foreground-432.png`; `mobile/android/.../mipmap-*/ic_launcher*.png`; `mobile/assets/icon-foreground.png`, `icon-background.png` | Safe layout (see below) |
| iPhone home screen and App Store | `icons/apple-touch-icon.png` (180 px), `mobile/assets/icon-only.png`, `mobile/ios/.../AppIcon-512@2x.png` (1024 px) | Square, no transparency; the phone adds the corners |
| Chrome extension | `extension/icons/icon-16.png`, `-32`, `-48`, `-128` | Rounded, clear corners |

## How the source was adapted

The source is a 737 x 763 tile with its own rounded corners, rim and soft shadow. Phones, browsers and stores
add their own corners and shadow, so the builder takes the two parts out of the file (the symbol, which is a
vector, and the drawing, which is a 1254 px picture with a clear background) and places them on a plain white
1024 px square at the same relative size and position as in the source.

- **Full.** The owner's composition, edge to edge.
- **Rounded.** The same with 22.5% corners and a hairline edge (ink at 15%), so a white tile still has an edge
  on a white page or a light tab strip. This stands in for the shadow in the source.
- **Safe.** Android cuts icons to a circle or a rounded square of its choosing. Both parts are scaled to 87%
  about the lower-right corner so the symbol stays inside the middle 80% and the drawing still runs off the
  corner. A test checks the symbol is inside that zone.
- **Small sizes.** At 64 px and below the in-between tones are darkened a little after shrinking, so the thin
  lines do not fade to grey. Nothing is redrawn.

## What to know

- **At 16 px the drawing is a few pixels.** The tile, a purple dot and a dark shape remain; the person does
  not read. At 32 px it is a recognisable miniature. If a sharper tab icon is wanted, the symbol alone on the
  white tile stays crisp at 16 px; that would be a design change, so it has not been made.
- **White on white.** The tile is white. The hairline keeps it visible, but it is quieter on a light home
  screen than a coloured tile would be.
- **Where the drawing came from.** The picture inside the source file carries content credentials that say it
  was made with ChatGPT image generation on 15 December 2026. The exported icons are re-drawn pixels and do not
  carry that record; the source file here keeps it.
- **The command-key symbol** is a standard character (U+2318, also the "place of interest" sign), not a logo.
- **Not checked.** No trademark search was run on the combined icon. Nothing was installed on a real phone;
  the phone app's icons were written at the sizes its build expects but the app was not built.
- **The rest of the brand is unchanged**: the wordmark, the pink dot, the cream page and the buttons.

## Earlier proposals

Two rounds made with the `app-icon-gen` skill (a "p." mark, then a propeller) were declined on the same day in
favour of the owner's artwork. They are in the history of pull request 50.
