# Third-party notices

## The app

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

## The website

What this repository includes from other projects, and the licence each came with.

| Part | From | Licence | Used for |
|---|---|---|---|
| Kevin Sans (`website/assets/fonts/KevinSans-Bold.woff2`) | [Looseleaf](https://github.com/kevintngo/looseleaf), Copyright (c) 2026 Looseleaf contributors | MIT, text below | Titles on the website |
| Figtree (`website/assets/fonts/figtree.woff2`) | [@fontsource-variable/figtree](https://fontsource.org/fonts/figtree) | SIL OFL 1.1 | Text on the website |
| Characters (`website/assets/crew`) | [Open Peeps](https://www.openpeeps.com) by Pablo Stanley | CC0 | The ten helpers |
| Country flags (`website/assets/flags`) | [flag-icons](https://github.com/lipis/flag-icons), Copyright (c) 2013 Panayiotis Lipiridis | MIT, text below | The four countries |
| Stickers (`website/assets/stickers`) | Drawn for Propelo. Their lettering is set in Kevin Sans and Figtree, and the four country tags carry flags from [flag-icons](https://github.com/lipis/flag-icons) | Propelo's own drawings. Kevin Sans is MIT, Figtree is SIL OFL 1.1 and flag-icons is MIT, as in the rows above | Eleven places on the website |
| Logos of the sources (`website/assets/logos`) | Each company's own website, saved unchanged by `scripts/source_logos.py` | Trademarks of their owners, shown only to name them. Propelo isn't affiliated with them | Where the jobs come from |
| The idea of a helper woken by one key | [Clicky](https://github.com/farzaa/clicky), Copyright (c) 2026 Farza | MIT | No code copied |

## The MIT licence

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files
(the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE
FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Speech to text in Propelo Desktop

- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 2.0.4, Apache License 2.0, and [ONNX Runtime](https://github.com/microsoft/onnxruntime), MIT, are packed into the desktop app.
- [cpal](https://github.com/RustAudio/cpal), Apache License 2.0, opens the microphone.
- Downloaded by the person, not packed: Moonshine tiny by Useful Sensors, MIT; [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) by NVIDIA, CC BY 4.0, converted for sherpa-onnx; [Silero VAD](https://github.com/snakers4/silero-vad), MIT.
