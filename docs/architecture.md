# Architecture

How Propelo is put together, where each part lives, how data moves through it, and what will have to change as
it grows. Written from the code on `main` on 27 December 2026. The lists of every route and every database table
are generated from the code in [docs/product/generated/](product/generated/); this page does not repeat them.

**The short version.** Propelo is an app that runs on the person's own computer. A public scan on GitHub finds the jobs for
everyone. A small account service for Cloudflare is built and not deployed. An earlier hosted version is still in the code and
is not running; it is described at the end of each section, marked *earlier*.

![How Propelo fits together: the scan and the job list on the web, the app and your data on your computer, and the optional parts.](assets/diagram-architecture.png)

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
    Lists["Official sponsor lists<br/>UK, Netherlands, US, Canada, Ireland"]
  end
  subgraph GitHub["GitHub (free, public)"]
    Scan["scan workflow<br/>about every hour"]
    Feed[("Public job list<br/>release feed-latest")]
    Site["Website and job board<br/>GitHub Pages"]
  end
  subgraph Person["The person's own computer"]
    Window["Window<br/>React"]
    Shell["Shell<br/>Rust, Tauri"]
    Service["Local service<br/>Python, 127.0.0.1"]
    Gate{"The gate"}
    Data[("SQLite file")]
    Keys["Keychain or<br/>Credential Manager"]
    Chrome["Its own Chrome window"]
  end
  Pages --> Scan
  Lists --> Scan
  Scan --> Feed
  Feed --> Site
  Feed --> Service
  Window <--> Shell
  Shell <--> Service
  Service --> Data
  Service --> Keys
  Service --> Gate
  Gate -->|"after a yes"| Chrome
  Chrome --> Forms["Employer's form"]
  Gate -->|"the person's own account"| Model["AI provider"]
  Service -.-> Account["Account service<br/>Cloudflare, not deployed"]
```

| Part | State | What it does | Where |
|---|---|---|---|
| Scanner | Live | Keeps about 28,000 career pages in turn, 2,400 a run, and writes one list of open roles with sponsor facts | `propelo/scan.py`, `propelo/sources/`, `propelo/sponsors.py`, `propelo/registers.py`, `.github/workflows/scan.yml` |
| Website | Live | Static pages and the job board, built from the list | `website/`, `propelo/site.py`, `.github/workflows/pages.yml` |
| Checks | Live | Decide keep or skip for a role against a person's rules, each with a quote. The app, the command line and the scan share them | `propelo/gates.py`, `propelo/extract.py`, `propelo/geo.py`, `propelo/scamcheck.py` |
| App: window | Not released | Everything the person sees. It holds no key, no token and no address | `desktop/ui/` |
| App: shell | Not released | Windows, tray, wake key, microphone and notch. Starts and stops the service and passes requests on | `desktop/src-tauri/` |
| App: local service | Not released | The hunt, the ten helpers, applications, Ask, chat and speech | `propelo/desktop/` |
| Truth layer | Works from the code | The Career Brain (claims with evidence) and the check on every resume line | `propelo/brain.py`, `propelo/claims.py` |
| Account service | Built, not deployed | Sign-in by email code, linking the app, passes, crash reports | `service/` |
| Extension | Works, not in a store | Manifest V3. Runs only on the tab where it is clicked. Never presses Submit | `extension/` |
| Command-line form filler | Works from the code | Fills a form with Playwright, and submits only on a site the person named | `propelo/apply/`, `propelo/store.py` |
| *Earlier:* hosted web app | Not running | Accounts, plans, the pipeline, staff and admin desks. 149 routes | `propelo/cloud/app.py`, `dashboard/app.html` |
| *Earlier:* worker and database | Not running | Matching, email and alerts. 32 tables | `propelo/cloud/worker.py`, `propelo/cloud/migrations/` |
| *Earlier:* phone shell | Not in any store | The hosted web app inside a Capacitor wrapper | `mobile/` |

### Inside the app

![Three programs and one gate: the window, the shell and the local service, the five steps before anything matters, and what the service keeps on the computer.](assets/diagram-inside-the-app.png)

- **Three programs.** The shell makes a new random token at every start, launches the service with it and adds it to each request.
  The service listens on 127.0.0.1 only and refuses anything without the token. When the shell closes or crashes, the service ends.
- **One engine.** Every task runs on `propelo/desktop/engine.py`. A step is written to the disk before it starts and again when it
  ends, so after a crash the app knows what was under way, and asks when it can't know.
- **One gate.** It allows, asks or refuses, and writes every answer down. A yes covers one place and exactly the details that were
  shown. If one letter changes, the yes no longer fits. Pressing Submit has a key for that job: once done, or once it may have been
  done, the gate refuses it for good.
- **The agent.** `propelo/desktop/agent.py` runs the Ask screen: a goal, a plan of steps, one tool at a time, at most 14 turns. The
  model has 13 tools and none that sends anything. The engine works out whether the task is done, not the model.
- **Speech.** `propelo/desktop/voice.py` turns sound into words with a model on the computer. A yes is always a press, never spoken.

Never, whatever anyone says: making an account, solving a captcha, reading a secret, or using a site that forbids software. More:
[docs/desktop/privacy-security.md](desktop/privacy-security.md) and [docs/agent/README.md](agent/README.md).

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| App shell | Rust and Tauri 2 | A small native app. Why, with measurements: [adr-0001](desktop/adr-0001-desktop-framework.md) |
| App window | React 19, TypeScript, Tailwind CSS 4, Vite, Radix UI | Runs in the system's own web view, so no browser is shipped inside |
| App service | Python standard library HTTP server, packed with PyInstaller | The engine was already in Python and tested |
| App data | One SQLite file; AI keys in macOS Keychain or Windows Credential Manager through `keyring` | Nothing to set up, and nothing on our servers |
| Form filling in the app | The person's own Chrome, Edge or Brave in a separate window, driven over a private pipe | No network port is opened, and it is apart from their everyday browser |
| Speech | sherpa-onnx with Moonshine tiny or Parakeet TDT 0.6B v3, and Silero VAD | Works without the internet |
| Account service | Cloudflare Workers, Hono, D1, Queues, Turnstile | No server to run |
| Language of the engine | Python 3.11 to 3.13 | One language for the scanner, the checks and the tools |
| Core package | Standard library only (`dependencies = []`) | Anyone can run the scanner and the gates with nothing to install |
| *Earlier:* web service | FastAPI and Uvicorn (`pip install ".[cloud]"`) | Small, typed, well known |
| *Earlier:* database | PostgreSQL 16 (psycopg 3); SQLite locally and in tests | The whole suite runs on both |
| *Earlier:* background work | A table used as a queue, with leases and retries; no broker | One fewer service to run; several workers can share it |
| Website and local dashboard | Plain HTML, CSS and JavaScript in single files; Figtree from Google Fonts | No build to break; a page is one request |
| Browser automation | Playwright, optional (`.[browser]`) | Only the command-line form filler and the tests need it |
| AI | Anthropic, OpenAI, Gemini, OpenRouter or Ollama. The app uses `propelo/desktop/providers.py`, the command line `propelo/llm.py` | The person brings their own account and picks the model. Propelo never switches to another by itself |
| Payments, switched off | Dodo Payments as merchant of record, in US dollars; Razorpay only for rupee payment links to businesses | Dodo handles tax and local currencies |
| *Earlier:* email | SMTP, or Resend's API (`SMTP_URL=resend://...`) | Free hosts block SMTP ports |
| *Earlier:* secrets at rest | Members' AI keys and Gmail tokens are encrypted with `SECRETS_KEY` (`cryptography`) | A database leak alone does not expose them |
| *Earlier:* hosting | Render: a web service, a worker and PostgreSQL from one Docker image (`render.yaml`); a one-service free setup (`render.free.yaml`) | Blueprint deploys from the repository |
| Scan and site | GitHub Actions and GitHub Pages; the feed is a GitHub Release | Free, public and auditable |
| *Earlier:* mobile | Capacitor 8 | The hosted app in a native shell |
| *Earlier:* monitoring | Sentry, optional (`.[monitoring]`, `SENTRY_DSN`) | Not set up yet |
| Tests and checks | pytest on Python 3.11, 3.12 and 3.13 with SQLite and PostgreSQL; the app built, started and measured on three systems; the window used in a real browser; Vitest and cargo test; CodeQL; dependency audit; secret scan; a check that no personal file is tracked | Every pull request |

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
  apply/                 form answers and the command line's form filler
  desktop/               the app's local service: engine.py, agent.py, apply.py, team.py, hunt.py, voice.py
  site.py                builds the public website and job board
  pkgdata.py, data/      the rule files shipped inside the package
  cloud/                 the earlier hosted service, not running
    app.py               routes
    worker.py            the task queue
    ingest.py, matching.py   feed in, matches out
    plans.py, passes.py, guarantee.py, partners.py   billing and business accounts
    security.py, mfa.py, oauth.py   sign-in and protection
    mailer.py            every email the service sends
    migrations/          the database, one numbered file per change
    static/              sign-in, pricing, legal, admin, staff and partner pages
desktop/                 the Mac and Windows app
  src-tauri/             the shell in Rust
  ui/                    the window in React
  evals/                 the fixed AI instructions and their scorer
service/                 the account service for Cloudflare Workers
design/                  the README's diagrams and the app pictures, with their scripts
dashboard/app.html       the local dashboard (source of truth; `scripts/build_dashboard.py` copies it)
website/                 landing page, sponsor check, scam check, docs, styles
extension/               the browser extension
mobile/                  the Capacitor shell around the earlier hosted app
.claude/skills/          instructions for the AI steps (brain, research, tailor, review, coach and others)
prompts/                 ready-made scheduled runs
config/                  company lists, platforms, example settings
scripts/                 builders and sync tools (dashboard, product docs, rule files, illustrations)
tests/                   one file per area; fixtures from real misreads
docs/                    this folder; `docs/product/` is the audited product record
.github/workflows/       scan, registers, pages, tests, desktop, security, codeql, extension, mobile
render.yaml, Dockerfile  hosting of the earlier version
```

Kept out of git on purpose: `founder/` (private business notes), `config/*.toml` without `.example`,
`brain/brain.json`, `data/`, `packages/`, `receipts/`. A check in CI fails if a personal file is tracked.

## Data flow

**1. Roles in, every hour.**
The scan workflow starts at 23 minutes past each hour, and each scan starts the next. One job prepares the lists, twelve runners each look
for new boards and read their own share of the pages through the hiring systems' public feeds, and a last job puts the shares together
(`propelo/shards.py`). Each role gets what the posting says about sponsorship and whether the employer is on an official list. The result
is published as one file per country on the `feed-latest` release. The UK and Dutch lists are refreshed daily inside the scan; the US,
Canadian and Irish lists weekly by the `registers` workflow.

![From career pages to a short list: five steps on GitHub for everyone, four on the person's computer.](assets/diagram-job-scan.png)

**2. Matching on the person's computer.**
The app downloads the files of the countries the person chose (at most every 6 hours) and runs 13 checks against what the person asked for. The request
says nothing about them. Jobs that offer sponsorship come first when they need it, and likely scams last.

**3. From an approved job to a sent application.**
The app reads the whole posting again and stops if a sentence in it rules the person out. It opens the form in its own Chrome
window and works out each answer: private numbers never, work and visa answers only as the person gave them for that country, and
anything it doesn't know is asked. The person sees every answer and says yes. It types them in, reads them back, checks the form
once more and presses Submit one time. The result is the employer's own confirmation, a clear no, or "not sure", which is asked.

**4. An answer from Ask.**
The question and what the tools looked up go to the person's AI provider, with email address, phone number and profile links taken
out. Each step the model proposes passes the gate.

### From a change to people

![A pull request, four groups of checks, the owner's yes, main, and the four places it goes from there.](assets/diagram-ci-cd.png)

| Workflow | When | What it does |
|---|---|---|
| tests | Every push and pull request | The Python suite on 3.11, 3.12 and 3.13, with SQLite and PostgreSQL 16, then the account service |
| desktop | Changes to the app | On Apple Silicon, Intel Mac and Windows: builds, tests, packs and starts the app, then measures it. Limits: first start 30 s, later 8 s, 400 MB and 5% processor when idle |
| security, codeql | Every pull request, and on a schedule | Known holes in packages, secrets, private files, security mistakes in the code |
| scan, registers | About hourly; Mondays | The job list and the sponsor lists |
| pages | Website changes on main | Publishes propelo.org |
| agent-evals | By hand only | The fixed AI instructions with a real model. It costs money |
| desktop-audit, extension, mobile | On demand or on their own changes | Installs and tries to break the app; packages the extension; builds the phone shell |

There is no release step for the app yet. It needs an Apple and a Windows certificate first.

### The earlier hosted version

This is how the hosted version worked. Its server is not running.

**Feed into the service.**
The worker checks for a new feed every 15 minutes. Ingestion fails closed: an empty or unreadable feed, or an
inventory that shrinks by more than half, changes nothing. A role is closed only when its company's board was
read successfully and no longer lists it.

**Matching.**
After an ingest the worker queues a match for each verified account at its plan's pace (Ultra every ingest, Pro
hourly, Free daily). Matching runs the gates with that person's settings and writes kept roles with their quoted
checks and skipped roles with the reason. Saving new filters queues a match at once.

**From a role to an application.**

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

**An AI action.**
The app sends only the text that action needs to the provider: the service's key on the plan's allowance, or the
member's own key. The reply is checked by code (the claims checker for anything that will be sent to an
employer) and counted against the month's allowance.

**Money.**
Checkout happens on Dodo's page. Access is granted only when Dodo's signed webhook arrives, never from the
return address. Each webhook is stored once, so a repeated delivery changes nothing.

**What is shared and what is private.**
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
| The app | Each computer does its own work, so more people cost us almost nothing | Two computers for one person: nothing is shared between them | Optional sync through the account service |
| App updates | None. A new version is a new download | The first person outside the project | Signed builds, then updates that install themselves |
| The public list | One file per country, no limit. One file of at most 120,000 roles stays for older apps and the website | The website: GitHub Pages allows 1 GB, and a role takes about 10 KB there | Read a role's full text when someone opens it |
| Download size | The chosen countries only; the US file is the largest | Someone who picks the US on a slow line | Send only what changed since the last download |
| Who pays for AI | The person, with their own account | People who don't want to set one up | Decide who pays before anything is sold |
| *Earlier:* hosting plan | The free Render setup sleeps after 15 minutes without visitors and its free database is deleted 30 days after it is created | The first real user | Move to the paid blueprint (`render.yaml`) with database backups before inviting anyone. Register R-001 |
| *Earlier:* web service | One instance; uploads on its disk | A second web instance | Move uploads to object storage (R-025), then add instances |
| *Earlier:* worker | One worker; the queue already supports several | Matching falls behind the hourly scan | Add workers. No code change needed |
| *Earlier:* matching | Every account matched against the new part of the feed | Tens of thousands of accounts | Match by segment (country, role family) before per-account rules |
| *Earlier:* database | 32 tables on one PostgreSQL; the job inventory is about half a gigabyte | Storage on small plans | Archive closed roles older than 90 days |
| Scan | GitHub Actions, twelve runners at the same time | Workday and Workable limit how fast one reader may go, so their pages take turns; GitHub's 20 jobs at a time | Move the scan to a small always-on worker with its own address |
| *Earlier:* app page | One 770 KB HTML file | Slow first load on phones; hard reviews | Remove dead style blocks (R-063), then split scripts by place |
| *Earlier:* `cloud/app.py` | One 2,700-line module with most routes | Slower reviews | Split by area (accounts, billing, partners, staff) with the next large feature |
| *Earlier:* AI cost | Metered per account, capped per plan | A provider price change | The provider is a setting; members can bring their own key |
| *Earlier:* regions | One region | Latency far from it | Acceptable for the UK and US at this size |
| Support | An email address, answered by a person | More than a few requests a day | A ticket form in the app |
| Environments | Local, CI, production. No staging | A risky release | A Render preview environment with test keys |

Planned, not built:

- **In the app:** a truthful resume for each job, forms on Windows, sending email from the person's own address (pull request 68),
  encryption of the data file, signed downloads and updates. The order is in [docs/roadmap.md](roadmap.md).
- **"Not for me" on a role** that matching learns from.
- **Role pages on the website** with structured data, for search traffic (R-021).
- **Mobile apps in the stores** (R-028).

Decisions that should not be reversed without a written reason:

- The core package keeps no third-party dependencies.
- Nothing is submitted for a person without their approval or their own apply line.
- Web content and email are data; nothing in them is treated as an instruction.
- The service never stores card details, government ID numbers or dates of birth.
