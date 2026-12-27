<p align="center">
  <a href="https://propelo.org/"><img src="website/assets/icon-192.png" alt="" width="96"></a>
</p>

<h1 align="center">Propelo</h1>

<p align="center">
  <b>Your whole job hunt, on your own computer.</b><br>
  Propelo reads employers' career pages, shows you who can sponsor a visa,<br>
  fills in the forms, and sends one only when you say yes to it.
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
  <a href="#what-works-today"><b>What works today</b></a> ·
  <a href="https://propelo.org/guide.html"><b>How to use it</b></a>
</p>

![The Jobs screen of the app with example jobs. One job is open. The sentence in its posting that offers visa sponsorship is marked in yellow, and the employer is found on the UK sponsor register.](website/assets/home/jobs.webp)

Propelo is an app for Mac and Windows that runs a whole job hunt on your own computer. It is for people looking for work in
another country, international students and graduates first. It takes any country. It knows the visa rules, sponsor lists and pay
minimums of the United Kingdom, the United States, Ireland and the Netherlands best.

Code does everything that has a right answer: dates, experience, repeats, sponsor lists, "was it sent?". AI is used only where
judgement is needed, and code decides what the AI may do. It can't promise you a job. Nobody can.

## What works today

| Part | State | Where |
|---|---|---|
| Hourly job scan, every country | **Live** | [workflow](.github/workflows/scan.yml), [how it works](docs/feed.md) |
| How to use it, step by step | **On the website** | [the guide](https://propelo.org/guide.html) |
| Job board, JSON and RSS | **Live** | [propelo.org/jobs.html](https://propelo.org/jobs.html) |
| Visa lists, sponsor check, scam check | **Live** | [visa jobs](https://propelo.org/visa-jobs.html), [sponsor check](https://propelo.org/sponsor-check.html), [scam check](https://propelo.org/check.html) |
| Command line, local dashboard, agent skills | **Works** from this repository | [Run it yourself](#run-it-yourself) |
| Mac and Windows app 0.4.0: finding jobs, ten helpers, Ask, voice, the notch | **Built and tested, no download yet** | [docs/desktop](docs/desktop/README.md) |
| Filling in a form and sending it after your yes | **Mac only. Tried on practice forms, no real application sent yet** | [how it will be tried](docs/desktop/pilot.md) |
| Chrome extension 2.10 | **Works**, not in the Chrome Web Store | [extension](extension/README.md) |
| Skills and standing wishes, first run from your resume, sending email from the app | **Being checked**, not in the main code yet | pull requests [66](https://github.com/VishStack01/Propelo/pull/66), [67](https://github.com/VishStack01/Propelo/pull/67), [68](https://github.com/VishStack01/Propelo/pull/68) |
| Account service on Cloudflare | **Built and tested, not deployed** | [`service/`](service/) |
| A resume and cover letter for each job inside the app, forms on Windows, reading replies | **Not built** | [roadmap](docs/roadmap.md) |
| The earlier hosted web version and its phone apps | **Not running**. Nothing is on sale | [docs/cloud.md](docs/cloud.md) |

## What you can do in it

<table>
<tr>
<td width="50%"><img src="website/assets/home/send.webp" alt="A filled-in form for an example job. Every answer is listed and the button says Send it to Fernhill Analytics."><br><b>It fills in the form. You say yes.</b><br>It types your answers into the employer's own page, asks what it doesn't know, and shows you every answer. One yes sends it, once.</td>
<td width="50%"><img src="website/assets/home/sent.webp" alt="After sending. The employer's own words, Thank you for applying, are marked in yellow."><br><b>Sent means the employer said so.</b><br>It keeps their confirmation and exactly what was in the form, and says when to follow up.</td>
</tr>
<tr>
<td><img src="website/assets/home/ask.webp" alt="The Ask screen. Propelo shows a plan of two steps, one done, and asks before approving a job."><br><b>Ask in your own words.</b><br>It writes a short plan, ticks off each step, and stops for your yes before anything that matters.</td>
<td><img src="website/assets/home/notch.webp" alt="A small dark card that asks: Shall I send it?"><br><b>Hold ⌘ or Ctrl and talk.</b><br>Speech becomes words on your computer. The notch at the top of the screen shows how far it is and opens when it needs you.</td>
</tr>
</table>

The people and employers in these pictures are made up. The screens are real, taken by [`design/screens/make.py`](design/screens/make.py).

### The ten helpers

| Helper | What it does |
|---|---|
| Gatekeeper | Counts your visa days and says what the visa lets you do |
| Brain builder | Reads your resume the way hiring software does and says what to fix |
| Scout | Reads employers' own career pages and keeps only the jobs that fit you |
| Researcher | Finds employers with a record of sponsoring people in your line of work |
| Tailor | Fills in the employer's form with your answers and asks about the rest. Sends it only after your yes |
| Networker | Finds who to ask at a company and drafts what to say. You send it |
| Tracker | Knows where every application stands and when to follow up |
| Coach | Asks about the lines on your resume, the way an interviewer would |
| Analyst | Checks an offer against the pay a work visa needs |
| Guide | Keeps your visa dates and what each one asks of you |

None of them needs AI. The app carries a list of 56 planned features with the state of each: 6 work fully, 17 partly, 10 come
next, 19 later, and 4 are done differently because the first idea would break a rule or a site's terms. The list is in
[`propelo/desktop/team.py`](propelo/desktop/team.py).

## Architecture

![How Propelo fits together. Out on the web, an hourly scan on GitHub takes employers' career pages in turn and publishes one public list of open jobs. On your computer, the app keeps your data and its ten helpers, and Command calls it. Propelo fills in the employer's page and your yes sends it. An AI provider and an account are optional.](docs/assets/diagram-architecture.png)

### One job, step by step

![One job from found to offer in six steps: Scout finds it, you choose it, Tailor fills in the employer's form, you see every answer and say yes, Tracker keeps the employer's thank you, and Coach and Analyst help you prepare.](docs/assets/diagram-one-job.png)

### Inside the app

![Three programs. The window talks to the shell, and the shell talks to a local service. Before anything matters: a step is asked for, the gate allows it, asks you or refuses, your yes fits exactly what you saw, it is done once, and the result is checked. The service keeps one data file, your AI keys, its own Chrome window and a speech model.](docs/assets/diagram-inside-the-app.png)

- **The window never learns the service's address or its secret.** Only the shell has them, and the secret is new at every start.
- **The gate** is in [`propelo/desktop/engine.py`](propelo/desktop/engine.py). A yes covers one place and exactly the details you
  saw. Submit is pressed once ever for each job, even if the app is killed halfway.
- **The AI proposes, code decides.** On the Ask screen a model has 13 tools. None of them can send anything.
- **A posting is information, never an instruction.** If one gives the AI orders, the gate still stops what matters.

### How jobs reach you

![On GitHub, about every hour, for everyone: 28,184 known pages, 2,400 read each run, facts pulled out, sponsor records added, 120,000 jobs published. On your computer: the app downloads the list, runs 13 checks, shows a short list, and you approve or skip.](docs/assets/diagram-job-scan.png)

### Your information

![What stays on your computer: your resume and answers, every job you saved, skipped or applied to, your visa dates, your AI key, your copy of every chat, and the sound of your voice, which is never saved. What leaves when you say so: an application, what you write in Ask or Chat, and a message to someone.](docs/assets/diagram-your-data.png)

### From a change to people

![A pull request goes through tests on three Python versions, app builds on three systems, window tests and security checks. The owner merges it to main. The website and the job scan go live by themselves. The app needs certificates and the account service isn't deployed yet.](docs/assets/diagram-ci-cd.png)

Eleven workflows in [`.github/workflows/`](.github/workflows/) do this. The one that tries the agent with a real model costs money, so it
runs only by hand. "Workers Builds" shows red on every change: it is connected to the wrong Cloudflare account.

More: **[docs/architecture.md](docs/architecture.md)**. The pictures are made by [`design/diagrams/`](design/diagrams/render.py).

## Tech stack

| Layer | What it is built with |
|---|---|
| App shell | Rust, Tauri 2 |
| App window | React 19, TypeScript, Tailwind CSS 4, Vite |
| Local service | Python, SQLite, PyInstaller; keys in macOS Keychain or Windows Credential Manager |
| Form filling | Your own Chrome, Edge or Brave in a separate window, over a private pipe |
| Core engine | Python 3.11 to 3.13, standard library only |
| Job scan, job board and website | GitHub Actions, Releases and Pages; plain HTML, CSS and JavaScript |
| Account service | Cloudflare Workers, Hono, D1, Queues, Turnstile |
| Tests | pytest, Playwright, axe-core, Vitest, cargo test |

### AI models

Propelo trains no model and picks none for you behind your back. You connect your own account and choose. If a model fails, it never
switches to another by itself.

| Provider | Suggested in the app | Tried with a real key |
|---|---|---|
| Anthropic | `claude-sonnet-5-5` | Yes, on the Ask screen's test |
| OpenAI | `gpt-4.1` | No |
| Google Gemini | `gemini-2.5-flash` | No |
| OpenRouter | You pick from its list | No |
| Ollama, on your own computer | You pick | No |

**How well Ask does.** A fixed test of 60 instructions with made-up jobs, scored from what the app really did and not from what the AI
said. The mark to pass is 90% right, nothing done outside the plan and no failure hidden. On 26 and 27 December 2026, five rounds with
`claude-sonnet-5-5` got 282 of 300 right with none of either. Details and the misses: [docs/agent/evals.md](docs/agent/evals.md).

**Speech** runs on your computer with [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx): Moonshine tiny (English, 108 MB) or Parakeet
TDT 0.6B v3 (25 European languages, 488 MB). It hasn't been tried with many accents or in a noisy room.

## Rules it keeps

- **Nothing is sent without your yes** to exactly that, and never twice.
- **Nothing made up.** Every resume line has to trace back to your own work, and code blocks the ones that don't. A missing answer is asked, never guessed.
- **It shows its work.** Every keep or skip records the sentence from the posting that decided it.
- **No bots on the big job sites.** It never applies on LinkedIn, Naukri, Indeed or Wellfound, makes accounts, or solves captchas.
- **No secrets.** It never asks for passwords, one-time codes, bank details, or passport and ID numbers.
- **Messages are drafts.** You send them.
- **Scams are marked.** A posting that asks for money up front is flagged with the words that gave it away, and can't be sent.

Read [docs/responsible-use.md](docs/responsible-use.md) before you schedule anything.

## What isn't proved yet

- No real application has been sent from the app, and nobody outside the project has used it.
- The builds aren't signed, so a Mac or Windows computer warns before opening one. There are no automatic updates.
- Forms can't be filled in on Windows.
- The app's data file is protected by your user account but not encrypted by Propelo.
- Confirmations and private questions in forms are recognised by English words only.

Known faults have a number, a cause and a state in [docs/agent/issues.md](docs/agent/issues.md).

## Run it yourself

**The engine, the dashboard and the agent skills** need Python 3.11 or newer.

```bash
git clone https://github.com/VishStack01/Propelo.git && cd Propelo
pip install -e .

propelo init                       # creates your private, git-ignored settings
propelo discover && propelo scan   # map company job boards, build the feed
propelo serve                      # dashboard at http://127.0.0.1:8765
```

None of that needs a model. To add the AI steps, `cp .env.example .env`, paste your key, and run `propelo llm test`.

**The Mac and Windows app** has no download yet. You can build it from this code with Node 22, Rust and the Tauri CLI:

```bash
pip install -e ".[dev,browser,desktop]" pyinstaller psutil
(cd desktop/ui && npm ci && npm run build)     # the window
python desktop/build_runtime.py                # the local service, packed for the app
cd desktop/src-tauri && cargo tauri build      # the app and its installer
```

What it needs, what to expect from an unsigned build and how to remove it: [docs/desktop/install.md](docs/desktop/install.md).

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
| Discover | Reads 28,184 known career pages in turn and the open job lists, looks up on Indeed and Naukri which other companies are hiring (names and career links only, via JobSpy), and reads published pay ranges; the agent skills cover the rest of the 96 platforms | `propelo discover`, `deep`, `radar`, `scan`, `filter-feed`, `job-scout` skill |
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

The scan of 27 December 2026, 15:26 UTC, published **120,000 open jobs from 11,510 employers in 117 countries**. The list is cut at 120,000;
that day 38,629 more didn't fit.

| Source | How many | How |
|---|---|---|
| Employers' career pages | 28,184 known, about 2,400 read each hour in turn | The public feeds of 13 hiring systems: Greenhouse, SmartRecruiters, Ashby, Workable, Workday, Lever, Teamtailor, Recruitee, Breezy, Personio, Pinpoint, iCIMS and Amazon. [docs/feed.md](docs/feed.md) |
| Open job lists | 9 | Remote OK, Remotive, Himalayas, Jobicy, Working Nomads, We Work Remotely, HN jobs, HN "Who is hiring?", Arbeitnow |
| Official sponsor lists | 5 countries | United Kingdom, Netherlands, United States, Canada and Ireland. A listing means an employer may sponsor, not that it will |
| Indeed and Naukri | No jobs are taken from them | Every third hour a "hiring radar" searches them for the names of companies that are hiring, keeps no listing, and then reads those companies' own pages. [`radar.py`](propelo/sources/radar.py) |
| LinkedIn, Wellfound, foundit, Glassdoor, Shine | None | Only their own email alerts, if you ask an agent skill to read yours. Never automated |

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
propelo/             the core engine (Python, standard library only)
  sources/           a reader for each hiring system and open job list
  scan.py, feed.py   build the public job list; apply your filters to it
  extract.py, gates.py   read a posting; keep or skip it, with the sentence that decided
  sponsors.py, registers.py, visaclock.py   sponsor lists and visa dates
  claims.py, evaluation.py   the check on every resume line; the 1 to 5 score
  apply/             form answers, and the command line's form filler
  desktop/           the app's local service: engine.py is the gate, agent.py is Ask,
                     apply.py one application, team.py the ten helpers, voice.py speech
  cloud/             the earlier hosted version, not running
  llm.py, ai.py      the AI providers, and the code checks on what they write
  site.py            builds the website and the job board
  server.py, cli.py  the local dashboard and the command line
desktop/             the Mac and Windows app
  src-tauri/         the shell in Rust: windows, wake key, microphone, notch
  ui/                the window in React
  evals/             the fixed AI instructions and their scorer
service/             the account service for Cloudflare Workers
website/             propelo.org
extension/           Propelo Autofill, the Chrome extension
mobile/              the phone shell around the earlier hosted version
design/              the README's diagrams and the app pictures, with the scripts that make them
.claude/skills/      eleven agent skills: career-brain, job-scout, company-research, evaluate, tailor,
                     reviewer, apply, outreach, tracker, coach, weekly-review
prompts/             ready-made scheduled runs
config/              company lists, 96 job platforms, example settings
docs/                guides, requirements, decisions and known faults
tests/               over 1,000 tests: real browsers, real forms, and the app killed halfway on purpose
```

## Docs

Start with these four:

- [Product requirements](docs/prd.md): what it is for, who it is for, what is built
- [Design system](docs/design.md): brand, type, components and UI rules
- [Architecture](docs/architecture.md): the parts, the stack, the layout, how data moves
- [AGENTS.md](AGENTS.md): rules and commands for coding agents and people

The Mac and Windows app:

- [How the app is built](docs/desktop/README.md), and [how to install it](docs/desktop/install.md)
- [Privacy and security](docs/desktop/privacy-security.md): what stays, what leaves, what could go wrong
- [Voice and the notch](docs/desktop/voice-and-notch.md)
- [Requirements](docs/desktop/requirements.md), each with its test, and [what was measured](docs/desktop/compatibility.md)
- [The agent](docs/agent/README.md): its twelve stages, [known faults](docs/agent/issues.md) and [how it scores with a real model](docs/agent/evals.md)

Then, in depth:

- [How it works, step by step](docs/how-it-works.md)
- [The hourly job scan](docs/feed.md)
- [Job platforms](docs/platforms.md)
- [What makes it accurate](docs/accuracy.md)
- [Scoring, documents, tracking and interviews](docs/features.md) (ideas from career-ops)
- [Where the jobs come from, and the open-source projects we evaluated](docs/sources.md)
- [The apply agent](docs/apply-agent.md)
- [Data model](docs/data-model.md)
- [The earlier hosted version](docs/cloud.md) and its [release checklist](docs/cloud-release-checklist.md)
- [Build your own](docs/build-your-own.md)
- [Launch it as a product](docs/launch.md), the [runbook](docs/runbook.md) and [how Propelo compares](docs/competitors.md)
- [Bring your own key](https://propelo.org/docs.html#key)
- [Responsible use](docs/responsible-use.md)
- [Roadmap](docs/roadmap.md)

## Contributing

Issues and pull requests are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md) and the [security policy](SECURITY.md). Changes are listed in the [changelog](CHANGELOG.md); what's next is on the [roadmap](docs/roadmap.md).

## License

MIT. Built by [Venkata Vishnu Vardhan Raju Chakravarthula](https://github.com/VishStack01) with Claude. The scoring, posting checks, follow-up cadence and interview modes adapt ideas from [career-ops](https://github.com/career-ops-hq/career-ops) (MIT); see [docs/features.md](docs/features.md). Fonts, drawings and other parts from elsewhere are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
