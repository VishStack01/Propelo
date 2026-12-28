# Roadmap

## Now: the app on your own computer

Written on 27 December 2026.

| Part | State |
|---|---|
| Finding and matching jobs, ten helpers, the wake key | Done. Built and tested on Apple Silicon, Intel and Windows machines |
| Filling in forms and sending after one yes | Done on a Mac, on practice forms. No real application sent yet |
| Ask: a goal in your own words, a plan, and a stop for your yes | Done. 282 of 300 right in five rounds with one real model |
| Voice and the notch | Done. Not tried on a Mac with a camera notch or with many accents |
| Skills and standing wishes | Built, in [pull request 66](https://github.com/VishStack01/Propelo/pull/66). Waits for one more test with a real model |
| First run from a resume | Built, in [pull request 67](https://github.com/VishStack01/Propelo/pull/67) |
| Sending email from your own Gmail or Outlook | Built, in [pull request 68](https://github.com/VishStack01/Propelo/pull/68). Propelo must be registered with Google and Microsoft first |
| A fair share of the job list for every country | Built, in [pull request 69](https://github.com/VishStack01/Propelo/pull/69) |

**Next, in this order**

1. Never apply to your current employer, and warn when a posting hides instructions for AI.
2. A truthful resume for each job inside the app, with the source of each line.
3. An interview brief from a reply you paste in.
4. Forms on Windows.
5. Encryption of the data file, signed downloads, and updates that install themselves.
6. Reading replies, if Google approves it.

**Waits for the owner:** one real application from a Mac, the Apple and Windows certificates, the right Cloudflare account for the account
service, and who pays for AI in the paid plans.

The agent has its own twelve-stage plan, where a stage starts only after the one before it has passed: [docs/agent/README.md](agent/README.md).

## The engine and the earlier plan

Status of the build order from the Propelo blueprint.

| Phase | Scope | Status |
|---|---|---|
| 0. Truth layer | Brain schema, evidence vault, temporal status, `brain-check`, claims gate | **Done** |
| 1. Discovery and gating | 8 hiring-system scouts, board discovery for 1,396 companies, 9 remote-board feeds, the hourly India feed, a 96-platform registry for the agent, 9 gates with quotes, dedupe, skip log | **Done** |
| 2. Generation | Research brief, decision A–F, tailoring skill, cover notes, screening answers | **Done** as skills; PDF rendering template planned |
| 3. Control plane | Dashboard, approvals, skip-log overrides, audit log, kill switch | **Done** |
| 4. Browser execution | Answer resolver, Playwright filler with dry run, idempotent submit, receipts, stop rules | **Done** for standard forms; Workday via the browser agent |
| 5. Learning | Funnel, skip mining, gap map, weekly experiment | **Skill** done; automatic score calibration planned |
| 6. Interview | Interview pack, mock interviews, negotiation brief | **Skill** done |
| 7. Autonomous operations | Scheduled search and apply prompts, caps, timing | **Done** (hosted and cron) |
| 8. Public job board | Static board on GitHub Pages from the hourly scan: search, faceted filters, role and company pages, JSON API and RSS | **Done** |
| 9. Multi-user service | Accounts, per-user pipelines on PostgreSQL, hourly matching worker, agent API with computer keys, Docker and Render deploys | **Done** as a beta; see the release checklist for what a public launch still needs |

## Next
- Cloud: two-factor sign-in or OIDC, uploads in object storage with a malware scan, an evaluation set run in CI.
- Resume PDF renderer from `resume.json` with a multi-parser round-trip test.
- Workday scout (its public job-search endpoint differs per company).
- Readers for Darwinbox, Keka and Zoho Recruit career pages, so unmapped companies join the scan.
- Job-search APIs with free keys (Adzuna, Jooble, Careerjet) as scan sources, via GitHub secrets.
- Companies found by x-ray searches proposed for the company list automatically, as pull requests.
- Score calibration from your own outcomes once there are enough of them.
- Proof-of-work builder: a small, real artifact per Reach-tier company.
- Evaluation harness: golden postings with known-correct gate results, run in CI.

Contributions welcome; see `CONTRIBUTING.md`.
