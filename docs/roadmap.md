# Roadmap

## Now: the app on your own computer

| Part | State |
|---|---|
| App for Mac and Windows: seven screens, ten helpers, the wake key | Built and tested on Apple Silicon, Intel and Windows machines. In review |
| Service on Cloudflare: website, sign-in by email code, connecting the app | Built and tested. Not open |
| Filling in application forms in your own browser, with you pressing Submit | Next |
| Voice, looking at the screen when asked, reading replies, sending email you approved | Later |
| Signed installers people can download | Needs an Apple Developer ID and a Windows certificate |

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
