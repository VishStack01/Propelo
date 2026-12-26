<p align="center">
  <a href="https://propelo.org/"><img src="website/assets/icon-192.png" alt="" width="96"></a>
</p>

<h1 align="center">Propelo</h1>

<p align="center">
  <b>Your whole job hunt, on your own computer.</b><br>
  Tap Command. A small team finds jobs that fit you, checks who can sponsor a visa,<br>
  and keeps track of every application. Nothing is sent until you say yes to it.
</p>

<p align="center">
  <a href="https://github.com/VishStack01/Propelo/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/VishStack01/Propelo/actions/workflows/tests.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-FF7034"></a>
  <img alt="Python 3.11 to 3.13" src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-BDB6FC">
</p>

<p align="center">
  <a href="https://propelo.org/"><b>Website</b></a> ·
  <a href="https://propelo.org/jobs.html"><b>Live job board</b></a> ·
  <a href="#architecture"><b>Architecture</b></a> ·
  <a href="https://propelo.org/docs.html"><b>Docs</b></a>
</p>

![The Jobs screen of the app with example jobs. One job is open, and the sentence in its posting that offers visa sponsorship is marked in yellow.](website/assets/home/jobs.webp)

Propelo is for people looking for work in the United Kingdom, the United States, Ireland and the Netherlands, and
international students and graduates first. It reads employers' own career pages, keeps the jobs that fit, and shows the
sentence that decided it. It can't promise you a job. Nobody can.

## What works today

| Part | State | Where |
|---|---|---|
| Hourly scan of employers' career pages | **Live** | [workflow](.github/workflows/scan.yml), [how it works](docs/feed.md) |
| Public job board, JSON and RSS | **Live** | [propelo.org/jobs.html](https://propelo.org/jobs.html) |
| Visa sponsor lists, sponsor check, scam check | **Live** | [visa jobs](https://propelo.org/visa-jobs.html), [sponsor check](https://propelo.org/sponsor-check.html), [scam check](https://propelo.org/check.html) |
| Command line, local dashboard and agent skills | **Works** from this repository | [Run it yourself](#run-it-yourself) |
| Mac and Windows app, with ten helpers and the wake key | **Built and tested, not released** | pull requests [46](https://github.com/VishStack01/Propelo/pull/46), [54](https://github.com/VishStack01/Propelo/pull/54), [55](https://github.com/VishStack01/Propelo/pull/55), [56](https://github.com/VishStack01/Propelo/pull/56), [57](https://github.com/VishStack01/Propelo/pull/57) |
| Account service on Cloudflare | **Built and tested, not open** | pull request [57](https://github.com/VishStack01/Propelo/pull/57) |
| Filling in application forms from the Mac app, and sending each one after your yes | **Built, tried on practice forms only, not released** | [what it does and doesn't do](docs/desktop/README.md), [how it will be tried](docs/desktop/pilot.md) |
| A resume written for each job, voice, sending email for you | **Not built** | [roadmap](docs/roadmap.md) |
| The earlier hosted web version | **Not running**, nothing is on sale | code in `propelo/cloud/`, [docs](docs/cloud.md) |

## Architecture

![How Propelo fits together. Out on the web, an hourly scan on GitHub reads employers' career pages and publishes one public list of open jobs. On your computer, the app keeps your data and its ten helpers, and Command calls it. Propelo opens the employer's page and you press Submit. An AI provider and an account are optional.](docs/assets/diagram-architecture.png)

- **The scan** runs on GitHub every hour and publishes one public file. The app downloads it and matches jobs on your computer.
- **Inside the app**, the window asks a shell and the shell asks a local service. Only the shell knows that service's address and
  its token, which is new at every launch.
- **AI is optional.** Finding jobs, the visa checks and all ten helpers work without it. Only free chat uses it, with your own
  account at Anthropic, OpenAI, Google or OpenRouter, or with Ollama on your own machine.

### One job, step by step

![One job from found to offer in six steps: Scout finds it, you approve it, Tailor compares it with your resume, you submit it on the employer's page, Tracker reminds you to follow up, and Coach and Analyst help you prepare.](docs/assets/diagram-one-job.png)

### Your information

![What stays on your computer: your resume and answers, every job you saved, skipped or applied to, your visa dates, your AI key, and your copy of every chat. What leaves only if you send it: an application, what you write in chat, and a message to someone.](docs/assets/diagram-your-data.png)

Code does everything that has a right answer: dates, experience, removing repeats, checking a sponsor register. AI is kept for
judgement, and code checks what it writes. More: **[docs/architecture.md](docs/architecture.md)**. The pictures are made by
[`design/diagrams/`](design/diagrams/render.py).

## The ten helpers

| Helper | What it does |
|---|---|
| Gatekeeper | Keeps track of your visa: what it lets you do and how long you have |
| Brain builder | Reads your resume the way hiring software does and says what to fix |
| Scout | Reads employers' own career pages and keeps only the jobs that fit you |
| Researcher | Finds employers with a record of sponsoring people in your line of work |
| Tailor | Compares your resume with the full posting before you apply |
| Networker | Finds who to ask at a company and drafts what to say. You send it |
| Tracker | Knows where every application stands and when to follow up |
| Coach | Asks about the lines on your resume, the way an interviewer would |
| Analyst | Checks an offer against the pay a work visa needs |
| Guide | Keeps your visa dates and what each one asks of you |

They are part of the app, so they arrive with it. To run the app from its branch before then, see the
[install guide](https://github.com/VishStack01/Propelo/blob/feat/cloudflare/docs/desktop/install.md).

## Rules it keeps

- **Nothing made up.** Every resume line has to trace back to your own work, and code blocks the ones that don't.
- **It shows its work.** Every keep or skip records the sentence from the posting that decided it.
- **No bots on the big job sites.** It never automates LinkedIn, Naukri, Indeed or Wellfound, makes accounts, or solves captchas.
- **No secrets.** It never asks for passwords, one-time codes, bank details, or passport and ID numbers.
- **Messages are drafts.** You send them.
- **Scams are marked.** A posting that asks for money up front is flagged with the words that gave it away.

Read [docs/responsible-use.md](docs/responsible-use.md) before you schedule anything.

## Run it yourself

The engine, the dashboard and the agent skills run from this repository. You need Python 3.11 or newer.

```bash
git clone https://github.com/VishStack01/Propelo.git && cd Propelo
pip install -e .

propelo init                       # creates your private, git-ignored settings
propelo discover && propelo scan   # map company job boards, build the feed
propelo serve                      # dashboard at http://127.0.0.1:8765
```

None of that needs a model. To add the AI steps, `cp .env.example .env`, paste your key, and run `propelo llm test`.

<details>
<summary><b>Bring your own model</b></summary>

Propelo calls the provider you choose with your key, using only Python's standard library (no SDKs).

| Provider | `.env` | Notes |
|---|---|---|
| Anthropic | `PROPELO_LLM=anthropic`, `ANTHROPIC_API_KEY` | Claude models |
| OpenAI | `PROPELO_LLM=openai`, `OPENAI_API_KEY` | Set `OPENAI_BASE_URL` for any OpenAI-compatible API (OpenRouter, Groq, Together, vLLM) |
| Google Gemini | `PROPELO_LLM=gemini`, `GEMINI_API_KEY` | Gemini models |
| Ollama | `PROPELO_LLM=ollama`, `OLLAMA_HOST` (optional) | Free and fully local |

Pin models with `PROPELO_MODEL` and `PROPELO_MODEL_QUICK`. Your key is read at call time, sent only to your provider, and never printed, logged or stored. The local dashboard accepts AI requests only from its own page, so another website can't spend your key.

```bash
propelo ai profile resume.pdf -o profile.json        # resume to profile; unsupported values removed
propelo ai posting posting.txt                       # requirements kept only with a verbatim quote
propelo ai evaluate --jd posting.txt --resume resume.pdf -o eval.json   # 1 to 5 fit, code-checked
```

Every AI output passes a code check before you see it: quotes must appear in the posting, scores must stay inside their dimension ranges, and anything your resume doesn't contain is dropped and listed. A draft that fails gets the errors back once; if it fails again, nothing is written.

</details>

<details>
<summary><b>Everything the toolkit does, stage by stage</b></summary>

| Stage | What happens | How |
|---|---|---|
| Brain | Interviews you and turns your career into claims with evidence | `career-brain` skill, `propelo brain-check` |
| Discover | Scans ~2,000 career pages and 9 remote boards several times a day, sweeps ~20,000 more startup boards (open ats-scrapers inventory) for developer roles open to India, adds companies the hiring radar sees on Indeed and Naukri (via JobSpy), reads published pay ranges (Ashby, Lever, Greenhouse) and tags roles that state 20 LPA+; the agent covers the rest of the 96 platforms | `propelo discover`, `deep`, `radar`, `scan`, `filter-feed`, `job-scout` skill |
| Gate | Role, seniority, experience, freshness, open, location, pay, dealbreakers, company; each with a quote | `propelo/gates.py` |
| Check | Still open? A real opening? Re-listed? Work authorization you can meet? | `propelo liveness`, `propelo/signals.py` |
| Research | Company brief, the three problems the team needs solved | `company-research` skill |
| Score | 1–5 against your brain with evidence per requirement, gaps, confidence and a verdict; 4.0 is the apply line | `evaluate` skill, `propelo eval-check` |
| Tailor | Resume where every bullet cites the brain, an ATS-safe PDF checked line by line, cover note, screening answers, keyword coverage, cliché check | `tailor` skill, `propelo claims-check`, `render`, `keywords`, `writing-check` |
| Review | Independent model checks claims, defensibility, 6-second scan, objections | `reviewer` skill |
| Apply | Fills the company's form and stops for you to press Submit. Never guesses an answer about work or visas | `propelo apply`, `apply` skill |
| Outreach | Referral asks to people you already know, hiring-manager, recruiter and LinkedIn notes, follow-ups on day 7 and 14 | `outreach` skill, `propelo warm-intros`, `followups` |
| Track & learn | Inbox sync, funnel, score calibration, skills gap, weekly experiment | `tracker`, `weekly-review` skills, `propelo stats`, `calibrate`, `gaps` |
| Interview & offer | Prep plan, practice, debriefs, red flags, offer-letter walk-through, negotiation brief | `coach` skill, `propelo salary-gap` |

![A role's package with its checks](docs/assets/dashboard-package.png)

</details>

<details>
<summary><b>Agent skills for Claude Code, Codex and others</b></summary>

Open the folder in Claude Code and say *"Use the career-brain skill"* with your resume attached. The full walkthrough, including Codex, Antigravity, cron and a fully hosted setup on claude.ai, is in **[docs/build-your-own.md](docs/build-your-own.md)**.

Try the gates on any posting:

```bash
propelo evaluate --company "Demo Co" --title "Junior AI Engineer" --location "Remote, India" \
  --mode remote --text-file posting.txt
```

</details>

<details>
<summary><b>Auto-apply from your own browser, and the autofill extension</b></summary>

The dashboard has an **Auto-apply** switch. Fill in your application details and upload your resume on the dashboard, then a scheduled task in the Claude desktop app applies from your computer's browser, where you sign in to job sites yourself:

- roles you press **Auto-apply** on go first, then, with the switch on, roles whose must-have requirements your resume or Career Brain can back up;
- newest and remote-worldwide roles first, up to your daily cap;
- every field comes from your saved details; short "why us" answers use one real proof point; a tailored resume once your Career Brain is built;
- it stops and lists the role under **Auto-apply needs you** with the exact reason for a sign-in, captcha, one-time code, assessment or any answer it would have to guess.

It never stores passwords, Aadhaar, PAN, bank details, passport or date of birth, and never applies through LinkedIn, Naukri, Indeed or Wellfound. The run's instructions: [prompts/scheduled-apply.md](prompts/scheduled-apply.md).

### Autofill extension

For roles you apply to yourself, **Propelo Autofill** ([extension/](extension/README.md)) is a Chrome extension that fills a company's application form from your saved details, attaches your resume, lists the questions only you can answer and saves roles to Propelo from any careers page with the posting's details. You review it and press Submit. It uses the same computer key, runs only when you press its button, and never runs on LinkedIn, Naukri, Indeed or Wellfound.

</details>

## Where the jobs come from

| Source | How many | How |
|---|---|---|
| Company career pages | 1,396 product companies: Indian product companies, India engineering centres, the [moreThanFAANGM](https://github.com/Kaustubh-Natuskar/moreThanFAANGM) list, and YC companies in India or hiring remotely | Public feeds of 12 hiring systems (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Breezy, Personio, Pinpoint, Teamtailor, Workday and iCIMS), scanned several times a day on GitHub Actions. [docs/feed.md](docs/feed.md) |
| Remote job boards with feeds | 9 | Remote OK, Remotive, Himalayas, Jobicy, Working Nomads, We Work Remotely, HN jobs, HN "Who is hiring?", Arbeitnow |
| Other platforms | 96 in the registry, 50 low-competition | 26 VC portfolio boards, Indian startup and fresher boards, 11 x-ray searches that find career pages on Keka, Zoho Recruit, Darwinbox and others. [docs/platforms.md](docs/platforms.md) |
| Big boards | LinkedIn, Naukri, Indeed, Wellfound, foundit, Glassdoor, Shine | Their own email alerts only; never automated |

<details>
<summary><b>The job board and its open data</b></summary>

The hourly scan also publishes a public job board on GitHub Pages ([jobs.html](https://propelo.org/jobs.html)), in the spirit of Arbeitnow: seven job families (Software Engineering, AI & Data, Product & Design, Marketing & Growth, Sales & Accounts, Finance & Strategy, Operations & People), quick lists (internships, new grads, remote, 20 LPA and up, last 24 hours), search, filters with counts (where you can work from, experience, posted date, contract, specialty, skills, perks), a page per role with the full posting and the quoted facts, and a page per company. Only roles still open and posted in the last 60 days are listed.

| Endpoint | What |
|---|---|
| [`/api/jobs.json`](https://propelo.org/api/jobs.json) | 100 roles per page, newest first; `links.next` points to `api/jobs/page-2.json` |
| [`/feed.xml`](https://propelo.org/feed.xml) | RSS of the 100 newest roles |
| `/data/jobs/<id>.json` | One role with its full text and facts |

Build it yourself with `propelo site --feed feed --out site`. The home page comes from `website/`, and the board lives at `jobs.html`.

</details>

## Repository map

```
propelo/            Python package (standard library only; Playwright optional)
  sources/           8 hiring-system scouts and 9 remote-board feeds
  discover.py        find each company's job board
  scan.py, feed.py   build the India feed; apply your filters to it
  platforms.py       the job-platform registry and per-run rotation
  extract.py         experience, work mode, remote scope, pay, dates
  gates.py           the gatekeeper
  store.py           SQLite docs, dedupe keys, submit state machine, audit log
  claims.py          resume truth gate, and the same check on the PDF
  signals.py, liveness.py  real-opening signals, re-listing, work authorization, still open?
  evaluation.py      the 1-5 score and its rules
  render.py, jd.py   ATS-safe PDFs; posting archive
  keywords.py, writing.py  keyword coverage; cliché check
  followups.py, replies.py, analytics.py, connections.py  tracking and warm intros
  salary_gap.py, funded.py, doctor.py
  apply/answers.py   form-answer resolver with confidence
  apply/runner.py    Playwright form filler
  site.py, tags.py   the public job board and its tags
  cloud/             the multi-user service: API, worker, plans and billing, migrations, pages
  llm.py             bring-your-own-key client: Anthropic, OpenAI-compatible, Gemini, Ollama
  ai.py              AI steps (profile, posting, evaluate) with code checks on every output
  server.py, cli.py  local dashboard API and command line
.claude/skills/      agent skills: career-brain, job-scout, company-research, evaluate,
                     tailor, reviewer, apply, outreach, tracker, coach, weekly-review
dashboard/           app.html (single source), demo data, built index.html
website/             the project website and docs (GitHub Pages)
mobile/              Android and iOS apps (Capacitor) around the hosted app
extension/           Propelo Autofill, the Chrome extension (Manifest V3)
prompts/             scheduled search and apply prompts
config/companies/    the company list (curated + moreThanFAANGM + YC), 1,396 companies
config/platforms.toml  96 job platforms with access and competition
config/, brain/      example settings, watchlist, profile and brain
examples/            a tailored resume, an application package, a posting and its evaluation
docs/                architecture, how it works, accuracy, apply agent, data model, guides
tests/               over 750 tests, including real browser form fills, every LLM provider
                     (mocked), and the cloud service on SQLite and PostgreSQL
```

## Docs

Start with these four:

- [Product requirements](docs/prd.md): what it is for, who it is for, what is built
- [Design system](docs/design.md): brand, type, components and UI rules
- [Architecture](docs/architecture.md): the parts, the stack, the layout, how data moves
- [AGENTS.md](AGENTS.md): rules and commands for coding agents and people

Then, in depth:

- [How it works, step by step](docs/how-it-works.md)
- [The India feed: 1,400 career pages](docs/feed.md)
- [Job platforms](docs/platforms.md)
- [What makes it accurate](docs/accuracy.md)
- [Scoring, documents, tracking and interviews](docs/features.md) (ideas from career-ops)
- [Where the jobs come from, and the open-source projects we evaluated](docs/sources.md)
- [The apply agent](docs/apply-agent.md)
- [Data model](docs/data-model.md)
- [Propelo Cloud (multi-user)](docs/cloud.md) and its [release checklist](docs/cloud-release-checklist.md)
- [Build your own](docs/build-your-own.md)
- [Launch it as a product](docs/launch.md), the [runbook](docs/runbook.md) and [how Propelo compares](docs/competitors.md)
- [Bring your own key](https://propelo.org/docs.html#key)
- [Responsible use](docs/responsible-use.md)
- [Roadmap](docs/roadmap.md)

## Contributing

Issues and pull requests are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md) and the [security policy](SECURITY.md). Changes are listed in the [changelog](CHANGELOG.md); what's next is on the [roadmap](docs/roadmap.md).

## License

MIT. Built by [Venkata Vishnu Vardhan Raju Chakravarthula](https://github.com/VishStack01) with Claude. The scoring, posting checks, follow-up cadence and interview modes adapt ideas from [career-ops](https://github.com/career-ops-hq/career-ops) (MIT); see [docs/features.md](docs/features.md). Fonts, drawings and other parts from elsewhere are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
