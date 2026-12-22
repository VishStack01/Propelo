# 16 · Redesign inventory

The complete list of what a person can see in Propelo: every page, every frame of the landing page, every view
of the app, every dialog, state, email and icon. It is the checklist the redesign works through, one row at a
time. Routes and auth are in [02-sitemap.md](02-sitemap.md); this file only tracks the look.

**Last updated:** 15 December 2026.

## How to read the status

| Mark | Meaning |
|---|---|
| **Buttons** | The glossy buttons are on this screen and were looked at in a browser (light and dark unless noted) |
| **Buttons (applied)** | The button style is in the page's styles (and, where the page has a button without signing in, was read back from the browser), but the screen was not looked at |
| **New** | Built in this pass |
| **To do** | Not started. The next pass for this row is named in "Order of work" |

Nothing else about a screen changed in pass 1: layout, type, colour, cards and copy are as they were.

## Passes

| Pass | What | State |
|---|---|---|
| 1 | One glossy button style on every page family (`scripts/gel.css`), the Swipe view of Fresh roles, the owner's new app icon in every size | Done on the branch `feat/swipe-and-gel-buttons`; awaiting review |
| 2 | Landing page, frame by frame: hero, proof, product, pricing, closing | To do |
| 3 | Sign-in and first run (the first five minutes of a new member) | To do |
| 4 | The app's five places on a phone, then on a desktop | To do |
| 5 | Job board and the free tools (scam check, sponsor check, visa job lists) | To do |
| 6 | Pricing, business, legal, emails, the extension | To do |
| 7 | Operator pages (admin, staff, business account) | To do |

Each pass ends the same way: screenshots at 390, 820 and 1280 px in light and dark, the review in the
`impeccable` and `web-design-guidelines` skills, the tests, and an entry here.

## 1. Website (propelo.org)

### Landing page frames (`website/index.html`)

| # | Frame | What it holds | Status |
|---|---|---|---|
| 1.1 | Top bar | Wordmark, six links, Sign in, Start free; one menu button on phones | Buttons |
| 1.2 | Hero | Headline, one line, Start free and Browse open roles, the role card example | Buttons |
| 1.3 | Sources strip | Where the roles come from | To do |
| 1.4 | Approach (`#approach`) | The three principle notes | To do |
| 1.5 | Product (`#product`) | What it does, with the fit score, sponsor badge and Visa-Clock | To do |
| 1.6 | How it works (`#how`) | The steps from resume to application | To do |
| 1.7 | The app (`#app`) | The dashboard picture and "Try the demo" | Buttons |
| 1.8 | Guarantees (`#guarantees`) | Interview Guarantee with its terms | Buttons (applied) |
| 1.9 | Pricing (`#pricing`) | Free, Pro, Ultra cards; the passes; the payment note | Buttons (pink on the yellow and lavender cards was looked at in light and dark) |
| 1.10 | Closing | Last call to action | Buttons (pink and paper on the yellow panel, looked at in light) |
| 1.11 | Footer | Links, legal, contact | To do |

### Other website pages

| # | Page | Frames and states | Status |
|---|---|---|---|
| 1.12 | Job board (`jobs.html`, from `propelo/site_app.html`) | List with search and filters; filter sheet on phones; role detail (`#/job/id`); companies (`#/companies`); API (`#/api`); empty result; loading skeleton | Buttons (Start free looked at; Filters only shows on phones) |
| 1.13 | Docs (`docs.html`) | Install, own key, run locally | Buttons (applied) |
| 1.14 | Scam check (`check.html`) | Paste box, result with quoted signals, "Lost money?" box | Buttons (applied) |
| 1.15 | Sponsor check (`sponsor-check.html`) | Search, result, no match | Buttons (applied) |
| 1.16 | Visa sponsor jobs (`visa-jobs.html` and seven country pages) | Generated lists | Buttons (applied) |
| 1.17 | Demo (`demo/index.html`) | The app with fictional data | Same as the app, section 3 |
| 1.18 | 404 (`404.html`) | Lost link | Buttons (applied) |

## 2. Pages the app serves before sign-in (app.propelo.org)

| # | Page | Frames and states | Status |
|---|---|---|---|
| 2.1 | Sign in (`/login`) | Form; wrong password; unverified; throttled; two-step code; LinkedIn button | Buttons (Sign in looked at in light and dark; the provider buttons appear only when configured) |
| 2.2 | Create account (`/signup`) | Form; closed or allow-list; "check your inbox" with resend | Buttons (applied) |
| 2.3 | Confirm email (`/verify`) | Working; expired; already used | Buttons (applied) |
| 2.4 | Forgot and new password (`/forgot`, `/reset`) | Form; sent; expired link | Buttons (applied) |
| 2.5 | Pricing (`/pricing`) | Header; plan cards (drawn from the server); questions | Buttons (header looked at; plan cards applied) |
| 2.6 | For business (`/business`) | Pitch; plans; start dialog | Buttons (applied) |
| 2.7 | Join a consultancy (`/join/{code}`) | Invite; consent; joined; bad code | Buttons (applied) |
| 2.8 | Legal (`/privacy`, `/terms`, `/refunds`, `/contact`, `/optout`) | Text pages; opt-out confirmation | To do (no buttons to change) |
| 2.9 | 404 | Lost link with one person drawing | Buttons (applied) |
| 2.10 | Offline (`/offline`) | Shown by the installed app without a connection | To do |

## 3. The app (`/app`, `dashboard/app.html`)

### Frame around every view

| # | Part | Status |
|---|---|---|
| 3.1 | Sidebar (desktop): wordmark, New application, five places with their tabs, Ask Propelo, Settings, theme switch, account | Buttons |
| 3.2 | Dock (phones): five places; the place's tabs in a row at the top | To do |
| 3.3 | Top strip: demo notice, Visa-Clock days, Change filters, Review batch | Buttons |
| 3.4 | Toast and status messages | To do |
| 3.5 | Side sheet (one drawer for every dialog, section 3.3 below) | Buttons (applied) |

### Views, by place

| # | Place | View (tab) | Status |
|---|---|---|---|
| 3.6 | Today | Overview (`#home`): summary, getting started, guarantee card, queue card | Buttons |
| 3.7 | Today | Review queue (`#queue`): one card at a time, apply kit | Buttons (applied) |
| 3.8 | Discover | Fresh roles (`#today`), List view | Buttons |
| 3.9 | Discover | Fresh roles (`#today`), **Swipe view** | **New**; looked at on desktop, phone width and dark |
| 3.10 | Discover | New application (`#new`) | Buttons (applied) |
| 3.11 | Discover | Skipped (`#skipped`) | Buttons (applied) |
| 3.12 | Pipeline | Applications (`#pipeline`): board and list | Buttons (applied) |
| 3.13 | Pipeline | One application (`#app`): documents, checks, HR note | Buttons (applied) |
| 3.14 | Pipeline | Auto-apply (`#auto`) | Buttons (applied) |
| 3.15 | Pipeline | Inbox (`#inbox`) | Buttons (applied) |
| 3.16 | Pipeline | Calendar (`#calendar`) | Buttons (applied) |
| 3.17 | Prep & outreach | Outreach (`#outreach`) | Buttons (applied) |
| 3.18 | Prep & outreach | Contacts (`#contacts`) | Buttons (applied) |
| 3.19 | Prep & outreach | Writing & interviews (`#tools`): cover notes, mock interview, resume defence | Buttons (applied) |
| 3.20 | Prep & outreach | Ask Propelo (`#ask`) | Buttons (applied) |
| 3.21 | Career Brain | Profile (`#profile`) | Buttons (applied) |
| 3.22 | Career Brain | Base resume (`#resume`) | Buttons (applied) |
| 3.23 | Career Brain | Guarantees (`#guarantee`) | Buttons (applied) |
| 3.24 | Career Brain | Job Guarantee (`#concierge`), retired; shown only to an open case | To do (leave as is) |
| 3.25 | Career Brain | Settings (`#setup`): search, application details, AI key, computer keys, prompts, billing, account; new field "Companies to hide" | Buttons (applied) |

### Dialogs (all open in the side sheet)

| # | Dialog | Status |
|---|---|---|
| 3.26 | Role details: posting, every check with its quote, what hiring you takes | Buttons (applied) |
| 3.27 | Apply kit | Buttons (applied) |
| 3.28 | Guarantee offer | Buttons (applied) |
| 3.29 | Plan and pass checkout | Buttons (applied) |
| 3.30 | First-run questions (roles, places, visa) | Buttons (applied) |

### States every view has

| # | State | Status |
|---|---|---|
| 3.31 | Empty (a sentence that says how to fill it, sometimes with one person drawing) | To do |
| 3.32 | Loading skeleton | To do |
| 3.33 | Error and offline messages | To do |
| 3.34 | Demo mode banner | Buttons |
| 3.35 | Dark mode | Buttons (the second button turns warm grey; the pink one is unchanged) |
| 3.36 | More contrast (`prefers-contrast: more`) | Buttons go flat with a 2 px edge (in the styles; not looked at) |
| 3.37 | Reduced motion | Swipe fades instead of flying (tested) |

## 4. Operator pages

| # | Page | Status |
|---|---|---|
| 4.1 | Admin console (`/admin`): look up, plans, funnel, audit log | Buttons (applied) |
| 4.2 | Staff desk (`/staff`) | Buttons (applied) |
| 4.3 | Business account (`/partner`): seats, invites, feed key | Buttons (applied) |

## 5. Browser extension (`extension/`)

| # | Part | Status |
|---|---|---|
| 5.1 | Popup: status, fill this page, open Propelo | Buttons (applied) |
| 5.2 | On-page fit gauge and fill panel (`gauge.js`, `fill.js`) | To do |
| 5.3 | Store listing pictures (`extension/store/`) | To do |

## 6. Emails (`propelo/cloud/mailer.py`)

| # | Email | Status |
|---|---|---|
| 6.1 | Confirm your email | To do |
| 6.2 | You already have an account | To do |
| 6.3 | Reset your password | To do |
| 6.4 | Password changed | To do |
| 6.5 | Welcome to Pro or Ultra | To do |
| 6.6 | Pass started | To do |
| 6.7 | Interview Guarantee updates | To do |
| 6.8 | Business account updates | To do |
| 6.9 | Job Guarantee updates (retired service; open cases only) | To do (leave as is) |
| 6.10 | Renewal notice (pull request 47, not merged) | To do |

Emails are plain and text-first on purpose. The redesign there is the button and the header, nothing more.

## 7. Icons and pictures

| # | Asset | Status |
|---|---|---|
| 7.1 | App icon: browser tab (`website/assets/favicon.png`, `/favicon.ico`), `propelo/cloud/static/app/icons/` (192, 512, maskable 512, Android foreground, home-screen icon), `extension/icons/` (16, 32, 48, 128), the phone app's icon files | **New**: the owner's artwork, built into every size by `design/app-icon/build_icons.py`. Looked at on light and dark and under Android's masks; not on a real phone |
| 7.2 | Share picture (`website/assets/og.png`) | To do |
| 7.3 | People drawings (Open Peeps) on sign-in, 404 and empty states | To do |
| 7.4 | Shapes (`website/assets/shapes.svg`) | To do |

## 8. Desktop app

Propelo Desktop 0.1.0 is a draft (pull request 46) and is parked until the product is ready. It is not part of
this inventory until it is taken up again.

## Order of work

Passes 2 to 7 in the table at the top. Within a pass, rows are done top to bottom, and a row moves to done only
after it was looked at in a browser at three widths in light and dark.

## What pass 1 could not check

- Buttons marked "applied" were not looked at: most of those screens need a signed-in session or the server.
  They share the same rule as the buttons that were looked at.
- Nothing was checked on a real phone, with a screen reader used by a person, or on the live site.
- The app is still down at app.propelo.org (see [12-readiness.md](12-readiness.md)); this work is on a branch.
