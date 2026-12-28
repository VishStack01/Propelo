# Design system

The home and privacy pages of the website follow the app's newer look (`website/assets/home.css`). Every page shares one top, bottom and headline style (`website/assets/frame.css`). Distances are multiples of 4, headings and text start on the same two lines, and one curve moves everything. The pass on 24 December 2026 followed [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky (CC BY 4.0); the glossy buttons and the moving sky are the owner's choice. The prices are the page's second bright moment: windows in the app's colours, a helper looking over each one, and clouds from `design/sky/clouds.py`. Everything below
describes the other pages.

One system for the website, the job board, the app, the sign-in, pricing and legal pages, and the extension
popup. The values below were read from the rendered pages on 2 December 2026 (light and dark, 1280 px and
390 px), not copied from the stylesheets, and `tests/test_foundation_docs.py` re-reads them on every test run:
if a page drifts from this document, the suite fails.

The first pass that set these rules followed [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky
(CC BY 4.0).

## Brand identity

**What Propelo is.** A job search for international students and graduates in the United States, the United
Kingdom, Ireland and the Netherlands. It reads employers' own career pages, shows whether the employer can
sponsor a visa, checks each role with a quote from the posting, and prepares applications from the person's real
experience. The person presses Submit.

**Character.** Honest, bright, unhurried.

**World.** A campus notice board: printed notices, sticky notes, a strip of tape, a highlighter.

**Signature.** A yellow highlighter stroke under the one phrase that matters in a headline. It draws in once, as
the headline arrives. One phrase per heading; links get an underline, never the highlighter.

**Logo.** The word `propelo` in lowercase Figtree 600 followed by a pink dot. The app icon is the owner's artwork: a white
tile with a purple command-key symbol (`#5D00FF`) and an ink line drawing of a person with a magnifying glass. Every
size is built from one source file by `design/app-icon/build_icons.py`; purple appears only in the icon.

**Voice.**

- Plain words, short sentences, sentence case everywhere. No uppercase tracked labels, no italic emphasis.
- No em dashes in anything a visitor reads.
- Say what is true and no more: never "guaranteed job", never an "ATS score", never a number we did not measure.
- A number sits in a sentence that says what it counts ("302 days left on your Graduate visa").
- One label per intent (see UI rules). "Start free" is always "Start free".

**Colour.** Cream paper, ink text, one pink accent, and pastels used only as paper for notes.

| Role | Token | Light | Dark |
|---|---|---|---|
| Page | `--page` | `#FAF3E6` | `#141311` |
| Card | `--paper` (site), `--panel` (app) | `#FFFCF7` | `#1C1A17` |
| Raised panel | `--sand` (site), `--panel-2` (app) | `#F2EADC` | `#201E1B` |
| Primary text | `--ink` | `#151515` | `#F3ECE0` |
| Secondary text | `--text` (site), `--ink-2` (app) | `#4F4A44` | `#D2CABE` |
| Muted text | `--muted` | `#6E675D` | `#9E978B` |
| Hairline | `--line` | ink at 9% | cream at 9% |
| Ink fill (the dock, a selected chip, the selected side of a switch) | `--btn` / `--btn-ink` | `#151515` / `#FAF3E6` | `#F3ECE0` / `#141311` |
| Glossy main button | `--gel-top`, `--gel-mid`, `--gel-low`, `--gel-edge` | `#FFD6E8`, `#FF8FC0`, `#FFB9D8`, `#B42D6A` | the same |
| Accent | `--pink` | `#FF85BA` | `#FF85BA` |
| Accent as text | `--pink-ink` | `#B42D6A` | `#FF9CC8` |
| Notes | `--lav`, `--yellow`, `--orange`, `--gold` | `#BDB6FC`, `#FCF15C`, `#FF7034`, `#FCC63E` | the same |
| Success, error (app) | `--good`, `--bad` | `#4A6118`, `#C2341D` | `#B5C77F`, `#F27A63` |

- **One accent in the chrome: pink.** It marks the selection (the active tab, today's date) and the brand dot.
- **The main button is glossy pink with ink text**, the same in light and dark. Every other button is the same
  shape in paper (a warm grey in dark mode). Both come from one file, `scripts/gel.css`, copied into each page
  family by `scripts/sync_gel.py`.
- **The pastels are notes, not accents.** They appear only as paper inside the product's moments (the fit score,
  the Visa-Clock, the sponsor badge, the principle notes), with ink text and a 1.5 px ink outline.
- **No hue gradients, glows, coloured shadows or decorative blobs, with one exception: buttons.** A button is
  the only glossy thing on a page: a lighter cap across its top half, a one-pixel edge and a short drop shadow in
  its own colour. Cards, panels, notes and pages stay flat. Other shadows are neutral, soft, and only on a card
  that floats over a panel.
- **The one decoration is a sticker,** and only on the website, in the few places listed under Stickers. Its edge,
  light and shadow are drawn into the picture; CSS adds none.

**People.** The people on the pages are young characters from [Open Peeps](https://www.openpeeps.com/) by Pablo
Stanley (CC0), recoloured to this palette by `scripts/peeps` (`scripts/peeps/cast.json` lists every character and
where it is used). The drawing in the app icon is separate: it came with the owner's icon file. The only other
illustrations are the website's stickers, below.

- Where: the sign-up board, the 404 page, the app's first-run questions and its bare empty states. The marketing
  website has none. A page gets one or two, never one per section.
- Who: only young characters, with a range of skin tones and hair. The script refuses the grey-haired heads.
- How: standing beside a card, sitting on its edge, or behind its lower edge. They never cover text.
- Dark mode: a thin paper outline, like a sticker cut from the page. Decorative, so `alt=""` and `aria-hidden`.

## Stickers

Drawn for Propelo, for the website only. A visitor should notice one at a time, and each one should help them
understand the words beside it. A sticker that only fills empty space is left out. Fewer is better than one weak
placement.

- **Where, and nowhere else.** Home page: "You say yes" beside the lower right corner of the Command key, the
  follow-up day under the words of "You always know what's next", the mug on the lower right corner of the founder's
  letter, the locked laptop under "It stays with you". One each beside the headline of the sponsor check, "Is this
  job real?" and the UK, US, Ireland and Netherlands visa-jobs pages. The lost suitcase on the 404 page.
- **Never** on a headline or main button, a real picture of the app, the job counts, the Find, Check, Apply demo, the
  night-sky map, the ten helpers, the prices, the questions, the closing line of people, the footer, the privacy or
  docs pages, or the job list. Not in the desktop app.
- **One in view at a time** on a laptop screen. Never two side by side, never a pile, never a row.
- **Size.** 128 to 160 px wide on a desktop, 96 to 112 px on a phone, so that the stickers on one page carry about
  the same weight. A narrow drawing gets the wider file.
- **Tilt.** Between 4 and 10 degrees, some left and some right, never the same angle twice in a row.
- **Place.** Lined up with the page's columns by the drawing, not by the edge of the file. At least 24 px from any
  text or button. It may overlap the edge of the Command key or the letter card by up to a quarter of its size. It
  never covers words, buttons, links or a face. Where it doesn't fit at 390 px it is hidden, not squeezed in.
  Nothing else on the page moves to make room.
- **Nothing added.** No CSS shadow, border, background, rounded corner, filter or glow. No recolouring or cropping.
- **Movement.** It may land once when it first comes into view: from 1.12 times its size and 6 more degrees of turn,
  settling in 0.35 s on the page's own curve. No loop, float, wiggle, parallax or hover. With Reduce Motion, or with
  no JavaScript, it is simply there.
- **Not a control.** `pointer-events: none`, `alt=""`, `aria-hidden="true"`. If the words on a sticker matter, they
  are already in the page's own text.
- **Code.** One `.sticker` class in `website/assets/stickers.css`, with `--w`, `--tilt` and `--pull` set on the picture.
  Every picture has its width and height, `decoding="async"`, and `loading="lazy"` unless it is on the first screen.
  Only the files a page uses are in `website/assets/stickers`.
- **Not used yet:** "Paid once" (prices aren't confirmed), "Six free applications" (not live), and "Hand over the
  boring half" on the home page (it repeats the headline). The app's and the marketing stickers are not for the website.

## Typography

**Figtree everywhere**, weights 400, 500 and 600, loaded from Google Fonts with a system fallback
(`system-ui, -apple-system, "Segoe UI", sans-serif`).

| Element | Website | App | Sign-in pages |
|---|---|---|---|
| Body | 17 px, line height 1.6 | 15.5 px, line height 1.5 | 16 px |
| h1 | 500, 40 to 70 px (64 px at 1280), tracking -0.045em | 500, 54 px at 1280, 34 px on a phone | 500, 50 px |
| h2 | 400, 30 to 52 px (46 px at 1280), tracking -0.035em | 500, 28 px (22 px on a phone) | 600, 20 px |
| h3 | 600, 17 px | 600 | |
| Button | 500, 16 px (15 px small) | 500, 14.5 px (13.5 px small) | 500, 16 px |
| Tab | | 500, 14 px | |

- Headlines are weight 500 with tight tracking. Small text never gets negative tracking.
- **Figures use tabular numbers** (`font-variant-numeric: tabular-nums` on `body`).
- **Money is shown as the posting states it** ($, £, €). Lakhs appear only for roles in India.
- Form fields are at least 16 px on phones, so the page does not zoom when one is tapped.
- The resume templates (Editorial, Classic, Modern and the rest) use their own fonts, Newsreader and Hanken
  Grotesk among them. Those belong to the person's resume, not to Propelo's interface.

## Components

There is no shared component file yet: each page family carries its own styles, held together by the tokens
above and by the test that reads them back. Sizes are as rendered.

| Component | Looks like | Rules |
|---|---|---|
| Main button | Glossy pink pill, ink text, fully round. 52 px tall on the website and sign-in pages (40 px small), 42 px in the app | One per view. Press scales to 0.97 and loses its shine. Label is a verb: "Start free", "Review batch". Goes flat with a 2 px edge when the reader asks for more contrast |
| Second button | The same pill in glossy paper (warm grey in dark mode) | For the second action beside a main button |
| Ghost button (app) | No border, muted text | For the third action, or one inside a row |
| Pill and chip | Fully round, 12.5 to 15 px text | Status and filters. Never more than one colour meaning per screen |
| Card | 24 px radius. On the app: paper (`#FFFCF7`) with a one-pixel inset hairline. On the website: sand, no border | Cards in a row sit 16 px apart. No shadow unless the card floats over a panel |
| Field | 14 px radius, 52 px tall on sign-in pages | Label above, always visible. Error text under the field, in words |
| Tabs (app) | `role="tablist"`, 14 px text, 12 px radius; the active tab has the pink edge | Tabs are peers: switching replaces the history entry |
| Sidebar (app) | 256 px. Five places, then Ask Propelo, Settings and the theme switch at the foot | A count beside a place only when something waits |
| Dock (phones) | Ink bar, 62 px tall, the same five places | A dot when something waits. Each place's tabs sit in a row at the top |
| Job card | Company, title, place, fit score, sponsor badge, the quoted checks | The title is a real button. The card itself is not clickable |
| Swipe card (Fresh roles, "Swipe" view) | One role at a time on a 24 px card with a 1.5 px ink outline: company, title, place, pay, the sponsor record and what the posting says; the next card waits behind it | Right saves, left is "Not for me". It never applies. Three buttons and the arrow keys do everything a drag does, and the last action can be undone. The card follows the finger exactly, tilts a little, and springs back under the threshold; with reduced motion it fades instead |
| Fit score | Yellow note with an ink outline: "4.4 / 5 fit" | Always out of 5, always beside the checks that produced it. 4.0 is the apply line |
| Sponsor badge | Lavender pill: "On the UK sponsor register", "Has sponsored H-1B visas" | The employer's record only. What this posting says is a separate line, quoted |
| Quoted check | Label, the value, and the sentence from the posting in quotation marks | Every keep or skip has one |
| Visa-Clock | A lavender note pinned with tape, tilted 1.5 degrees; the number big, the label under it | Lavender when there is time, yellow inside 90 days (30 for day limits), pink inside 30 (14) and after a date has passed |
| Dialog | Native dialog or `role="dialog"`, with a dimmed page behind | Owns one history entry: the first back closes it |
| Status message | `role="status"` (or `role="alert"` for errors on sign-in pages) | Says what happened and what to do next. Never a silent failure |
| Empty state | A sentence that says how to fill it, sometimes with one illustrated person | On Today, it becomes the three steps that produce the first matches |
| Loading | A skeleton in the shape of what is coming | No spinner on a blank page |

## UI rules

**Shape and spacing**

- Everything sits on a 4 px grid. Equal things share one size and one padding.
- Buttons, chips and pills are fully round. Controls are 12 px, rows 14 px, cards 20 to 24 px, panels 28 px.
- Website sections are 128 px apart (96 on phones).

**Labels: one per intent**

| Intent | Label |
|---|---|
| Sign up (anywhere on the website or pricing) | Start free |
| Open the dashboard demo | Try the demo |
| The home place | Today |
| The list of matched roles | Fresh roles |
| Plan, filters, account | Settings |
| Start an application from a posting | New application |
| Approve the day's applications | Review batch |

**Navigation**

- The app has five places, each one step of a search: **Today** (Overview, Review queue), **Discover** (Fresh
  roles, New application, Skipped), **Pipeline** (Applications, Auto-apply, Inbox, Calendar), **Prep & outreach**
  (Outreach, Contacts, Writing & interviews) and **Career Brain** (Profile, Base resume, Guarantees).
- "Sponsored career or part-time" is a switch in the top bar for students whose visa allows term-time work.
- The job sheet and an application page each own one history entry, so the first back closes them.
- Sign-in, sign-up and email confirmation are one-way doors: a signed-in visitor who lands on them goes straight
  to the app.
- On phones the website's links fold into one menu button.

**States.** Every screen has a designed loading state, an empty state that says how to fill it, and inline
errors. A background sync that fails says so ("offline", "waking up", "can't reach") and says "Connected again."
when it recovers.

**Motion.** One easing curve, `cubic-bezier(.16,1,.3,1)`. Nothing loops and nothing moves while you read it.

- Headlines rise into place; the highlighter stroke draws in after the words.
- Other blocks fade and rise 20 px, 70 ms apart, the first time they scroll into view.
- A press scales to 0.98. A hover is a colour change or a lift of 2 px at most, and only where a mouse hovers
  (`@media (hover:hover) and (pointer:fine)`): a tap on a phone never lifts a card.
- In the app, tabs change instantly. There is no splash screen.
- Reduce Motion shows every page at rest.

**Accessibility**

- Focus is always visible: a 2 px ink outline, offset 2 to 3 px.
- Contrast, measured: body text on the page 7.9 to 1; muted text 5.1 to 1 on the page and 4.7 to 1 on a panel;
  pink text 5.4 to 1; ink on every pastel at least 6.6 to 1. Dark mode: muted text 6.4 to 1. All pass 4.5 to 1.
- Everything works from the keyboard. Buttons are buttons and links are links.
- Light and dark follow the system setting, with a switch in the app.
- Not yet tested with a screen reader.

**No template tells**

- No small label chips above headings, no big faded section numbers: the heading says what the section is.
- No single giant number as a card.
- No fake proof: no ratings, testimonials, logos of customers or user counts until they are real.

**Responsive.** The app changes layout at 900 px (sidebar becomes the dock) and tightens at 640 px and 520 px;
the website at 1080, 800 and 600 px. No page scrolls sideways at 390 px.

## The desktop app's window

The app (`desktop/ui`) uses the same palette, voice and people as the site, arranged for work rather than for reading.

- **The world.** A lavender notice board with one sheet of cream paper on it. The open section's tab is the same paper,
  so the menu and the page read as one piece. In the dark theme the board is a deep violet and the paper is near black.
- **Glossy pills.** Every button is a pill with the light caught along its top, defined once in `service/public/gel.css`
  for the app and the website. Pink is the one main thing on a screen, lavender is something a bot can do for you, paper
  is everything else, red deletes. The gloss is only on buttons, so what can be pressed is never in doubt.
- **Fields, icons and menus** have hand-drawn ink lines (Looseleaf). No paper texture, no tilt.
- **Type.** Figtree for everything a person reads, types or presses. Kevin Sans, the drawn letter, only for page titles,
  section titles and the stamp.
- **One pink button on a screen.** It is the next thing to do.
- **The helper.** A tap on Command brings one bot beside the pointer: its face, one line to type in, and lavender pills for
  what it can do. It is one card, as tall as what it says, and changes face to the bot that does the work.
- **The highlighter.** Yellow means two things only: the row you are on, and the exact words that decided something. A job's
  marked words are quoted from its posting or from the official sponsor register, never written by Propelo.
- **The stamp.** Approving stamps the sheet, then the sheet leaves. 0.5 seconds, once; with reduced motion there is none.
  While it leaves, a second press does nothing, because the next job has not been seen yet.
- **The ten bots** are Open Peeps people, one each, always the same. They sit beside their name on Today, Team, Activity
  and empty screens. They never stand in for a real person or a customer.
- **Keys.** J and K move through jobs, A approves, S skips, Esc stops what is running, Cmd or Ctrl with K finds anything.
- **Not used in the app, on purpose:** WebGL scenes, shader backgrounds, ASCII art and pixel effects. They slow an app that stays open
  all day and say nothing about a job. They can be considered for the website.

Kept true by: the same content policy in the tests as in the app, an accessibility scan of every screen in both themes
(`test_no_screen_fails_the_accessibility_scan`), and a check that nothing in the window is fetched from another site.

## How this is kept true, and what is not done

- `tests/test_foundation_docs.py` opens the website, the app, the sign-in page, pricing and the legal page in a
  browser and compares their rendered tokens with the colour table above, in light and dark.
- `dashboard/app.html` still contains older style blocks whose values are overridden by later ones (a white and
  black palette, Hanken Grotesk for the interface). They do nothing on screen. Removing them is tidying: register
  item R-063.
- Fonts come from Google Fonts. Hosting them ourselves is register item R-024.
- A shared stylesheet for components is on the roadmap's last stage.
