# Propelo app icon (proposed, not yet in the product)

Three options made on 15 December 2026 with the `app-icon-gen` skill
([xzhih/app-icon-skill](https://github.com/xzhih/app-icon-skill), pinned in `skills-lock.json`).
`options.png` shows all three at 260, 120, 64, 48, 32 and 16 px on a light and a dark surface, and under a
round mask.

| Option | Looks like | Where it works |
|---|---|---|
| `propelo-icon-pink` (recommended) | Brand pink, a little lighter at the top; ink p; cream full stop | Visible on light and dark home screens. Closest to the icon in use today |
| `propelo-icon-ink` | Flat ink; cream p; pink full stop | Disappears on a dark home screen or a dark browser tab strip |
| `propelo-icon-paper` | Flat cream; ink p; pink full stop | Disappears on a light surface |

**The mark.** The p is Propelo's own letter, copied unchanged from `website/assets/favicon.svg` and scaled once.
The full stop is the one that ends the wordmark "propelo." It sits on the p's baseline. The whole mark stays
inside the middle 80% of the canvas (384 of 410 px from the centre at its furthest), so Android's round mask
never cuts it.

**What is in each folder.** `<name>.svg` and `<name>.png` are the square 1024 px artwork with no rounded
corners (phones, browsers and stores add their own). `<name>.preview.*` shows it with rounded corners, for
looking at only. `layers/` holds the background, the p and the full stop as separate SVG files. `spec.json` is
what the skill built it from; `<name>.origin.svg` is the icon it started from.

**Checked.** The skill's verifier reports `status: ok`, no warnings and no failures for all three. The layers
are flat: no bevel, glow or shine is drawn in, because each platform adds its own.

**Not done.** None of these is in the product yet. The icons in use are still the ink p on flat pink in
`propelo/cloud/static/app/icons/`, `extension/icons/` and `website/assets/favicon.svg`. Changing the brand's
icon is the owner's call: once one is chosen, the sizes for the web app, Android, the home-screen icon and the
Chrome extension are exported from its 1024 px file.

**Make them again.** `python3 design/app-icon/make_specs.py <output folder>` writes the three specs; then, from
the skill's folder, `npm --prefix scripts ci` once and
`npm --prefix scripts run author-icon -- --spec <folder>/<name>/tmp/work/spec.json --out <folder>/<name>` and
`npm --prefix scripts run verify -- --out <folder>/<name>`.
