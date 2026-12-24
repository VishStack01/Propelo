# Third-party notices

What Propelo's app window includes from other projects, and the licence each came with. npm packages that are only
used to build or test the window are not in the app.

| Part | From | Licence | Used for |
|---|---|---|---|
| Drawn components, ink engine, icons (`desktop/ui/src/lib/ink`, `src/components/ui`, `src/hooks`, `src/styles/looseleaf.css`) | [Looseleaf](https://github.com/kevintngo/looseleaf), Copyright (c) 2026 Looseleaf contributors | MIT, full text in `desktop/ui/src/lib/ink/LICENSE` | Buttons, fields, menus, dialogs, icons, stamps |
| Kevin Sans (`desktop/ui/src/styles/fonts`) | Looseleaf | MIT, same text | Titles and stamps |
| Figtree | [@fontsource-variable/figtree](https://fontsource.org/fonts/figtree) | SIL OFL 1.1 | All other text |
| Characters (`desktop/ui/src/assets/crew`) | [Open Peeps](https://www.openpeeps.com) by Pablo Stanley | CC0 | The ten bots |
| React, React DOM | [react.dev](https://react.dev) | MIT | The window |
| Radix UI, cmdk, clsx, tailwind-merge, tw-animate-css, Tailwind CSS | npm | MIT | Menus, dialogs, search, styles |
| class-variance-authority | npm | Apache 2.0 | Component variants |
| GSAP | [gsap.com](https://gsap.com/standard-license) | GSAP Standard "no charge" licence, not an open source licence | The approve and skip motion |
| The idea of a helper woken by one key | [Clicky](https://github.com/farzaa/clicky), Copyright (c) 2026 Farza | MIT | No code copied; credited in `wake.rs` |

Propelo changed the Looseleaf files: no request to its author's site for a font, no paper textures, and no inline
style attributes, because the window's security policy refuses them. Each change is marked "Propelo" in the file.
