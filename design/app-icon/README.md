# Propelo app icon (proposed, not yet in the product)

A three-blade propeller with the wordmark's full stop at its centre, made on 15 December 2026 with the
`app-icon-gen` skill ([xzhih/app-icon-skill](https://github.com/xzhih/app-icon-skill), pinned in
`skills-lock.json`). `options.png` shows the three colourways at 260, 120, 64, 48, 32 and 16 px on a light and
a dark surface, and under a round mask.

| Colourway | Looks like | Where it works |
|---|---|---|
| `propelo-icon-yellow` (recommended) | The yellow of the fit score; ink propeller; yellow centre dot | Visible on light and dark home screens. The strongest of the three at 32 px |
| `propelo-icon-lavender` | The lavender of the sponsor badge; ink propeller; lavender centre dot | Visible on light and dark, a little softer |
| `propelo-icon-ink` | Flat ink; cream propeller; yellow centre dot | On a dark home screen the tile edge disappears and only the propeller shows |

**The idea.** Propelo, propeller: the thing that moves you forward. The dot at its centre is the full stop that
ends the wordmark "propelo." There is no letter and no pink in it, as the owner asked. The style follows the
icons the owner sent as inspiration (one bold flat mark on one flat colour); none of those icons has a
propeller, and nothing was copied from them.

**The mark.** It is drawn from a formula in `make_specs.py`, with no tracing, font or bitmap. Each blade is one
smooth petal of 14 curve segments; three copies sit 120 degrees apart and curl the same way. A disc covers
where they meet and the dot sits on top as its own layer. The hub is 20 px above the middle of the canvas
because a three-blade shape otherwise looks low. The furthest point is 358 px from the centre, inside the
410 px that Android's round mask leaves.

**What is in each folder.** `<name>.svg` and `<name>.png` are the square 1024 px artwork with no rounded
corners (phones, browsers and stores add their own). `<name>.preview.*` shows it with rounded corners, for
looking at only. `layers/` holds the background, blades, hub and centre dot as separate SVG files.
`design.json` is the design contract, `spec.json` is what the skill built from, and `visual-review.json` is
the recorded look-over.

**Checked.** The skill's verifier reports `status: ok`, no warnings and no failures for all three. Its geometry
audit of the blades reports no noise, only that the path has three parts, which is intended. The layers are
flat: no bevel, glow or shine is drawn in, because each platform adds its own.

**Not checked.** No trademark search was run. A propeller is a common symbol, so a search is worth doing
before the icon goes into a store listing.

**Not done.** None of these is in the product yet. The icons in use are still the ink p on flat pink in
`propelo/cloud/static/app/icons/`, `extension/icons/` and `website/assets/favicon.svg`. Once a colourway is
chosen, the sizes for the web app, Android, the home-screen icon and the Chrome extension are exported from
its 1024 px file. The wordmark keeps its pink dot unless the owner says otherwise.

**An earlier round** (the p with a full stop, on pink, ink and paper) was declined on the same day and removed;
it is in the history of pull request 50.

**Make them again.** `python3 design/app-icon/make_specs.py <output folder>` writes the design and spec for
each colourway; then, from the skill's folder, `npm --prefix scripts ci` once and, for each,
`npm --prefix scripts run author-icon -- --spec <folder>/<name>/tmp/work/spec.json --out <folder>/<name>` and
`npm --prefix scripts run verify -- --out <folder>/<name>`.
