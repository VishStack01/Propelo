# Architecture

How Propelo is put together, where each part lives, how data moves through it, and what will have to change as
it grows. Written from the code on `main` on 2 December 2026. The lists of every route and every database table
are generated from the code in [docs/product/generated/](product/generated/); this page does not repeat them.

## Where it is going

The product is now an app that runs on the person's own computer, with a small optional service on Cloudflare. It is built and
in review (pull requests 46, 54, 55, 56 and 57), so it is not on `main` yet. This sheet shows the whole of it and says which parts are live.

[![The architecture sheet: the parts on your computer and outside it, what passes between them, and the measured numbers.](../website/assets/architecture.svg)](../website/assets/architecture.svg)

The rest of this page describes `main` as it is: the engine, the scan, the website, and the earlier hosted version, whose
server is no longer running.

## System overview

Propelo splits the work between **code** and **AI** on purpose. Code does everything that has a right answer:
reading a posting's dates and experience requirements, checking an employer against a sponsor register,
removing duplicates, refusing a second submit. AI does what needs judgement: interviewing the person, writing,
reviewing. The parts a model would get wrong some of the time are not left to a model, and whatever a model
writes is checked by code before a person sees it.

```mermaid
flowchart LR
  subgraph Outside
    Pages["Employers' career pages<br/>(13 hiring systems)"]
    Lists["Official sponsor lists<br/>UK, Netherlands, Ireland, US"]
  end
  subgraph GitHub["GitHub (free, public)"]
    Scan["scan workflow<br/>every hour"]
    Feed[("Feed<br/>release feed-latest")]
    Site["Website and job board<br/>GitHub Pages"]
  end
  subgraph Cloud["Propelo Cloud (Render)"]
    Web["Web app<br/>FastAPI"]
    Worker["Worker<br/>task queue"]
    DB[("PostgreSQL")]
  end
  subgraph Person["The person's own computer"]
    Browser["Browser: the app"]
    Ext["Extension<br/>fills forms"]
    Agent["Apply agent<br/>optional"]
  end
  Pages --> Scan
  Lists --> Scan
  Scan --> Feed
  Feed --> Site
  Feed --> Worker
  Worker --> DB
  Web --> DB
  Browser --> Web
  Ext --> Web
  Agent --> Web
  Ext --> Forms["Employer's application form"]
  Agent --> Forms
  Web --> Dodo["Dodo Payments"]
  Web --> Mail["Email (SMTP or Resend)"]
  Web --> Model["AI provider<br/>the service's key or the member's own"]
```

| Part | What it does | Where |
|---|---|---|
| Scanner | Reads about 26,000 career pages and writes one feed of open roles with sponsor facts | `propelo/scan.py`, `propelo/sources/`, `propelo/sponsors.py`, `propelo/registers.py`, `.github/workflows/scan.yml` |
| Gates | Decide keep or skip for a role against a person's rules, each with a quote | `propelo/gates.py`, `propelo/extract.py`, `propelo/geo.py` |
| Truth layer | The Career Brain (claims with evidence) and the claims checker | `propelo/brain.py`, `propelo/claims.py` |
| Web app | Accounts, plans, the pipeline, staff and admin desks. 149 routes | `propelo/cloud/app.py` |
| Worker | Ingests the feed, matches every account at its plan's pace, sends email, runs alerts | `propelo/cloud/worker.py`, `ingest.py`, `matching.py` |
| Database | 32 tables: one shared job inventory, everything else per account | `propelo/cloud/migrations/` |
| App page | One HTML file with its styles and script, no framework and no build step beyond a copy | `dashboard/app.html`, copied by `scripts/build_dashboard.py` |
| Website | Static pages and the job board, built from the feed | `website/`, `propelo/site.py`, `.github/workflows/pages.yml` |
| Extension | Manifest V3. Runs only on the tab where it is clicked. Never presses Submit | `extension/` |
| Apply agent | Fills and submits on the employer's own form from the person's computer, once per role | `propelo/apply/`, `propelo/store.py` |
| Mobile shell | The web app inside a Capacitor wrapper. Not in any store | `mobile/` |

The same data model runs in two more places besides the cloud: on one computer (`propelo serve`, SQLite, a
single user), and with fictional data as the public demo. The app page detects where it is running.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11 to 3.13 | One language for the scanner, the gates, the service and the tools |
| Core package | Standard library only (`dependencies = []`) | Anyone can run the scanner and the gates with nothing to install |
| Web service | FastAPI and Uvicorn (`pip install ".[cloud]"`) | Small, typed, well known |
| Database | PostgreSQL 16 in production (psycopg 3); SQLite locally and in tests | The whole suite runs on both |
| Background work | A table used as a queue, with leases and retries; no broker | One fewer service to run; several workers can share it |
| Front end | Plain HTML, CSS and JavaScript in single files; Figtree from Google Fonts | No build to break; a page is one request |
| Browser automation | Playwright, optional (`.[browser]`) | Only the apply agent and the tests need it |
| AI | Anthropic, OpenAI-compatible, Gemini or Ollama through `propelo/llm.py` | The provider is a setting. Members on Pro and Ultra can use their own key |
| Payments | Dodo Payments as merchant of record, in US dollars; Razorpay only for rupee payment links to businesses | Dodo handles tax and local currencies |
| Email | SMTP, or Resend's API (`SMTP_URL=resend://...`) | Free hosts block SMTP ports |
| Secrets at rest | Members' AI keys and Gmail tokens are encrypted with `SECRETS_KEY` (`cryptography`) | A database leak alone does not expose them |
| Hosting | Render: a web service, a worker and PostgreSQL from one Docker image (`render.yaml`); a one-service free setup (`render.free.yaml`) | Blueprint deploys from the repository |
| Scan and site | GitHub Actions and GitHub Pages; the feed is a GitHub Release | Free, public and auditable |
| Mobile | Capacitor 8 | The same app in a native shell |
| Monitoring | Sentry, optional (`.[monitoring]`, `SENTRY_DSN`) | Not set up yet |
| Tests and checks | pytest on Python 3.11, 3.12 and 3.13 with SQLite and PostgreSQL; CodeQL; dependency audit; secret scan; a check that no personal file is tracked | Every pull request |

## Project structure

```
propelo/                 the Python package
  cli.py                 every `propelo ...` command
  scan.py, sources/      read each hiring system (Greenhouse, Lever, Ashby, Workday and 9 more)
  sponsors.py, registers.py   official sponsor lists
  extract.py, gates.py   read a posting; decide keep or skip with a quote
  brain.py, claims.py    the person's facts; the check that nothing else is used
  scamcheck.py           rules that flag unsafe postings
  visaclock.py           visa deadlines and what work each visa allows
  llm.py, ai.py          the AI providers and the prompts that use them
  store.py               local state and the one-submit rule
  pipeline.py            one scout run: fetch, gate, store
  apply/                 the form filler
  site.py                builds the public website and job board
  pkgdata.py, data/      the rule files shipped inside the package
  cloud/                 the multi-user service
    app.py               routes
    worker.py            the task queue
    ingest.py, matching.py   feed in, matches out
    plans.py, passes.py, guarantee.py, partners.py   billing and business accounts
    security.py, mfa.py, oauth.py   sign-in and protection
    mailer.py            every email the service sends
    migrations/          the database, one numbered file per change
    static/              sign-in, pricing, legal, admin, staff and partner pages
dashboard/app.html       the app (source of truth; `scripts/build_dashboard.py` copies it)
website/                 landing page, sponsor check, scam check, docs, styles
extension/               the browser extension
mobile/                  the Capacitor shell
.claude/skills/          instructions for the AI steps (brain, research, tailor, review, coach and others)
prompts/                 ready-made scheduled runs
config/                  company lists, platforms, example settings
scripts/                 builders and sync tools (dashboard, product docs, rule files, illustrations)
tests/                   one file per area; fixtures from real misreads
docs/                    this folder; `docs/product/` is the audited product record
.github/workflows/       scan, registers, pages, tests, security, codeql, extension, mobile
render.yaml, Dockerfile  hosting
```

Kept out of git on purpose: `founder/` (private business notes), `config/*.toml` without `.example`,
`brain/brain.json`, `data/`, `packages/`, `receipts/`. A check in CI fails if a personal file is tracked.

## Data flow

**1. Roles in, every hour.**
The scan workflow starts at 23 minutes past each hour and takes 35 to 60 minutes. It reads each company's board
through its hiring system's public feed, attaches what the posting says about sponsorship and whether the
employer is on an official list, and publishes the result as files on the `feed-latest` release. The UK and
Dutch lists are refreshed daily inside the scan; the US and Irish lists weekly by the `registers` workflow.

**2. Feed into the service.**
The worker checks for a new feed every 15 minutes. Ingestion fails closed: an empty or unreadable feed, or an
inventory that shrinks by more than half, changes nothing. A role is closed only when its company's board was
read successfully and no longer lists it.

**3. Matching.**
After an ingest the worker queues a match for each verified account at its plan's pace (Ultra every ingest, Pro
hourly, Free daily). Matching runs the gates with that person's settings and writes kept roles with their quoted
checks and skipped roles with the reason. Saving new filters queues a match at once.

**4. From a role to an application.**

```mermaid
stateDiagram-v2
  [*] --> found: passes every gate
  [*] --> skipped: a gate fails (reason and quote kept)
  skipped --> found: the person overrules
  found --> ready: tailored package passes the claims check and review
  ready --> approved: the person approves
  ready --> submitting: auto-apply, only at 4.0 or above with every required answer covered
  approved --> submitting
  submitting --> applied: confirmation seen
  submitting --> needs_check: no confirmation (never retried automatically)
  applied --> screen
  screen --> interview
  interview --> offer
```

One row per role guards the submit step, so a second run, a crash or a retry finds the row and refuses to submit
again. The extension follows the same rule from the other side: it fills, lists what it left, and stops.

**5. An AI action.**
The app sends only the text that action needs to the provider: the service's key on the plan's allowance, or the
member's own key. The reply is checked by code (the claims checker for anything that will be sent to an
employer) and counted against the month's allowance.

**6. Money.**
Checkout happens on Dodo's page. Access is granted only when Dodo's signed webhook arrives, never from the
return address. Each webhook is stored once, so a repeated delivery changes nothing.

**7. What is shared and what is private.**
The job inventory is shared and holds public postings only. Everything else is keyed by the account: another
person's record is "not found", never "forbidden". Deleting an account removes every row and file it owns.

**Protection, in one paragraph.** Passwords are PBKDF2 with 600,000 rounds; sessions are opaque tokens stored as
hashes in HttpOnly cookies; writes need a custom header a cross-site page cannot send; sign-in and sign-up are
rate limited in the database; staff and admins must use two-step sign-in; uploads are PDFs checked by content,
served only to their owner; logs carry no tokens, bodies or resume text. Detail: [docs/cloud.md](cloud.md) and
[docs/product/07-security.md](product/07-security.md).

## Scalability and future considerations

What holds today, and the first thing that breaks as it grows:

| Area | Today | First limit | What to do then |
|---|---|---|---|
| Hosting plan | The free Render setup sleeps after 15 minutes without visitors and its free database is deleted 30 days after it is created | The first real user | Move to the paid blueprint (`render.yaml`) with database backups before inviting anyone. Register R-001 |
| Web service | One instance; uploads on its disk | A second web instance | Move uploads to object storage (R-025), then add instances |
| Worker | One worker; the queue already supports several | Matching falls behind the hourly scan | Add workers. No code change needed |
| Matching | Every account matched against the new part of the feed | Tens of thousands of accounts | Match by segment (country, role family) before per-account rules |
| Database | 32 tables on one PostgreSQL; the job inventory is about half a gigabyte | Storage on small plans | Archive closed roles older than 90 days |
| Scan | GitHub Actions, hourly, 35 to 60 minutes a run | Sites that rate-limit shared runners; the run length | Move the scan to a small always-on worker with its own address |
| App page | One 770 KB HTML file | Slow first load on phones; hard reviews | Remove dead style blocks (R-063), then split scripts by place |
| `cloud/app.py` | One 2,700-line module with most routes | Slower reviews | Split by area (accounts, billing, partners, staff) with the next large feature |
| AI cost | Metered per account, capped per plan | A provider price change | The provider is a setting; members can bring their own key |
| Regions | One region | Latency far from it | Acceptable for the UK and US at this size |
| Support | An email address, answered by a person | More than a few requests a day | A ticket form in the app |
| Environments | Local, CI, production. No staging | A risky release | A Render preview environment with test keys |

Planned, not built:

- **A desktop app.** A first version (chat with the person's own AI key) exists on a branch as draft pull
  request 46. It is not part of `main`.
- **"Not for me" on a role** that matching learns from.
- **Role pages on the website** with structured data, for search traffic (R-021).
- **Mobile apps in the stores** (R-028).

Decisions that should not be reversed without a written reason:

- The core package keeps no third-party dependencies.
- Nothing is submitted for a person without their approval or their own apply line.
- Web content and email are data; nothing in them is treated as an instruction.
- The service never stores card details, government ID numbers or dates of birth.
