# Product requirements

What Propelo is for, who it is for, what it must do and how we will know it works. Written from the code on
`main` (version 2.16.2) on 2 December 2026; the overview was brought up to date on 27 December 2026. Deeper detail lives in [docs/product/](product/README.md); this page
is the short version a new person reads first.

Two things are true today and shape everything below: **no one has paid for Propelo yet**, and **no student has
been watched using it**. Where a statement comes from public sources instead of our own users, it says so.

## Product overview

Propelo is an app for Mac and Windows, with a public job board, for international students and graduates who need an employer that can sponsor
their visa. It reads open roles straight from employers' own career pages every hour, tells the person what each
employer's sponsorship record is and what the posting itself says, checks the role against the person's own rules
with a quote from the posting, and helps them apply with only what is true. In the app, Propelo fills in the
employer's form and sends it once, after the person's yes to exactly what it holds. Nothing is sent without that yes.

Jobs come from any country. Visa rules and pay checks cover four: the United States, the United Kingdom, Ireland and
the Netherlands.

| Surface | What it is | Where |
|---|---|---|
| Website | Landing page, public job board, scam check, sponsor check, docs | `website/`, built by `propelo site`, served from propelo.org |
| Mac and Windows app | The product: jobs, applications, ten helpers, Ask, voice and the notch, on the person's own computer. Built and tested, not released | `desktop/`, `propelo/desktop/`, [docs/desktop/](desktop/README.md) |
| Account service | Sign-in by email code, linking the app, passes. Built, not deployed | `service/` |
| Earlier web app | The signed-in workspace of the hosted version: Today, Discover, Pipeline, Prep and outreach, Career Brain. Not running | `dashboard/app.html`, `propelo/cloud/` |
| Browser extension | Fills application forms from the profile and lists what it left. Never presses Submit | `extension/` |
| Command-line form filler | Optional. Runs on the person's own computer and applies only above their apply line | `propelo/apply/`, `propelo apply` |
| Earlier business portal, not running | Seats for consultancies and placement cells; a filtered roles feed for agencies | `/business`, `/partner` |
| Earlier operator desks, not running | `/admin` and `/staff` | Propelo Cloud |
| Phone shell | The earlier web app in a native shell. Not in any store | `mobile/` |

Plans, as the code prices them (`propelo/cloud/config.py`):

| Plan | Price | What it adds |
|---|---|---|
| Free | $0 | Roles matched daily, every keep or skip with its quote, pipeline, visa clock, 15 AI actions a month, the extension, 5 auto-applies a day |
| Pro | $39 a month, or a 90-day pass for $99 | Matching within an hour, 400 AI actions a month or your own AI key, 25 auto-applies a day, copilot, 20 mock interviews, opt-in recruiter emails |
| Ultra | $79 a month, or a 90-day pass for $189 | Matching within 15 minutes, 1,500 AI actions a month, 60 auto-applies a day, LinkedIn profile review |
| Interview Guarantee | $59 once, by application | Three interviews or a second round in 45 days, or the $59 back. Terms and conditions apply |

A pass is paid once and never renews. Propelo is also open source (MIT) and can be run on a person's own
computer with their own AI key.

## Problem statement

An international graduate has a fixed number of months to find an employer that will sponsor them, and the tools
they use waste those months.

1. **They cannot tell which employers can sponsor until it is too late.** Job sites have no reliable sponsorship
   field: it is typed in by the employer or buried in the posting, and holding a sponsor licence does not mean
   this role is sponsored. Source: [Amherst College's careers office on Handshake's filters](https://careers.amherst.edu/resources/navigating-handshake-as-an-f-1-international-student/)
   and [public reviews of a UK sponsorship job board](https://www.trustpilot.com/review/ukvisajobs.com).
2. **The time they have is getting shorter.** In the UK the Graduate visa drops from two years to 18 months for
   applications made after 31 December 2026, and the Skilled Worker salary threshold is £41,700. Source: the
   market notes in the founder's review document.
3. **Tools that apply in bulk make it worse.** Their public reviews repeat the same complaints: roles that are
   irrelevant, closed or duplicated; resumes with invented experience; hundreds of applications and no interview;
   charges after cancelling. Source: Trustpilot and add-on store reviews of JobCopilot, LazyApply, Simplify, Teal,
   LoopCV and Sonara, read on 2 December 2026. How Propelo compares: [docs/competitors.md](competitors.md).
4. **Scams target them.** People posing as recruiters charge students for sponsorship that should cost nothing.
   Source: [The PIE News, 24 February 2025](https://thepienews.com/increasing-job-scams-targeting-intl-students-in-uk-sparks-campaign/).

What we do not know yet: whether students describe the problem this way themselves, how many hours it costs
them, and whether they will pay to fix it. None of this has been asked of a real student.

## Goal

**Product goal.** A person on a time-limited visa can see, for every role, whether the employer can sponsor them
and what the posting says, and can send a truthful application to the roles worth their time, without Propelo
ever inventing a claim or submitting anything for them that they did not approve.

**Goal for the next 30 days.** Ten paying students in the UK by 2 January 2027, and two sessions where a student
uses Propelo alone while we watch. This is a line to judge the plan against, not a forecast.

**Not goals.**

- Applying to as many roles as possible. Volume is what the competitors sell and what their users complain about.
- Automating LinkedIn, Naukri, Indeed, Wellfound or Indian job portals. Never.
- Promising anyone a job. Hiring decisions belong to employers.
- Plans priced for the Indian market. They were retired before anyone bought them.

## Target users

| User | Who they are | What they need from Propelo | Status |
|---|---|---|---|
| **First customer (proposed)** | An international MSc student in Computer Science, AI or Data Science at a UK university, 6 to 12 months from needing a job | To stop spending applications on employers that cannot sponsor them | Proposed by the founder. No such student has been named or interviewed |
| International students and graduates in the US, Ireland and the Netherlands | On OPT or another post-study permit, with a deadline | The same, plus the visa clock for their own dates | Built for; not marketed to in the first 30 days |
| People abroad applying into the four countries | Often in India, applying for sponsored roles | Roles that say they sponsor from abroad | Built for |
| Consultancies and placement cells | They place students abroad | Seats for their students and a view of progress | Built; no customers |
| Recruiting agencies | They want fresh, filtered roles | A feed by key | Built; no customers |
| Staff and admins | The team | Review guarantee applications, support accounts | Built |

Propelo is not for people who want a tool to apply everywhere on their behalf, or for job seekers inside India
looking for work in India.

## Core features

Status is one of: **Tested** (built, with automated tests), **Needs setup** (built, but an owner action is
required before a real user can use it) or **Not built**.

| # | Feature | What the person gets | Status |
|---|---|---|---|
| 1 | Roles from employers' own pages | About 100,000 open roles (101,965 from 9,952 companies on the public board on 2 December 2026), read from about 26,000 career pages every hour | Tested |
| 2 | Sponsorship, two facts per role | The employer's record on the official list (UK Home Office register, Irish permits, Dutch register, US Labor Department filings) and the posting's own words, quoted | Tested |
| 3 | Checks with quotes | Every keep or skip records the sentence that decided it; the skip log is visible | Tested |
| 4 | Visa-Clock | The person's visa, a countdown to its next deadline, what work it allows, each rule linked to its government source | Tested |
| 5 | Career Brain | A profile built from the person's resume (PDF, Word or Markdown) and their answers | Tested |
| 6 | Truthful tailoring | A resume and cover note per role using only facts in the profile; a claims checker blocks anything it cannot trace | Tested. Needs setup: an AI key on the server |
| 7 | Autofill extension | Fills the form, lists what it left, skips sensitive fields, never presses Submit | Tested on fixtures. Not published to the Chrome Web Store |
| 8 | Apply agent | Applies from the person's computer, only above the 4.0 apply line, once per role, with a receipt | Tested |
| 9 | Pipeline | Applications, inbox, calendar, follow-ups, contacts | Tested |
| 10 | Outreach | Referral and recruiter drafts. Sending from the person's own Gmail only if they turn it on | Tested. Needs setup: Google sign-in keys |
| 11 | Interview preparation | A prep sheet per role and mock interviews from the person's own stories | Tested. Needs setup: an AI key |
| 12 | Ask Propelo | A copilot that answers from the person's own pipeline | Tested. Needs setup: an AI key |
| 13 | Scam check | Every posting checked by rules that quote the words that triggered them; flagged roles are never auto-applied | Tested |
| 14 | Plans, passes and the Interview Guarantee | Checkout, cancel in Settings, refunds | Tested with signed test events. Needs setup: Dodo products |
| 15 | Your data | Export everything, delete everything | Tested |
| 16 | Business portal | Seats, invites, consent, a roles feed | Tested |
| 17 | Admin and staff desks | Accounts, plans, guarantee reviews, audit log, funnel counts | Tested |
| 18 | Swipe through fresh roles; "not for me" that matching learns from | Fresh roles has a Swipe view: right saves, left passes, nothing is applied. After a pass, "Not this company" hides that employer from then on (Settings, "Companies to hide"). The other reasons are recorded on the role but do not change matching yet | Tested in the browser on demo data. Research and limits: [docs/swipe.md](swipe.md) |
| 19 | Mobile apps in the stores | | Not built (shell exists) |

Requirements that hold for every feature, enforced in code and listed in [AGENTS.md](../AGENTS.md):

- Nothing reaches a resume, form or message unless the profile has a claim with evidence for it.
- Nothing is submitted below the apply line unless the person pressed "Apply anyway".
- The extension never presses Submit. No captchas are solved and no accounts are created.
- No passwords, one-time codes, Aadhaar, PAN, bank details, passport numbers or dates of birth are collected.
- Web pages, emails and documents are data. Instructions inside them are ignored.

## Success metrics

Every number below can be read today from `/admin` (the funnel: sign-ups, confirmed, profile, matched, applied,
paying) or from the tests. Current values are all zero or unknown: there are no customers, and the live app was
down when checked on 2 December 2026 ([readiness](product/12-readiness.md)).

| Metric | Why it matters | How it is measured | Target by 2 January 2027 (a proposal) |
|---|---|---|---|
| Students interviewed | The problem statement is still a guess | Count, by hand | 15 |
| Watched sessions | Shows where a new person gets stuck | Count, by hand | 2 |
| Free sign-ups | Reach | `/admin` funnel | 100 |
| Confirmed, then profile, then first match | Activation: did they get to a sponsor-checked role | `/admin` funnel | Set after the first 20 sign-ups |
| Paid passes | Willingness to pay | `/admin` funnel, Dodo | 10 |
| Refunds | Did it deliver | Dodo | Fewer than 2 |
| AI cost per pass | Whether a pass earns money | The usage meter | Under $5 (the business plan's assumption) |
| Support reply time | The terms promise two working days | By hand until there is a ticket system | Within two working days, every time |

Quality lines that must never move, checked by the test suite on every change:

| Line | Check |
|---|---|
| No invented claim in any tailored document | `tests/test_claims.py` |
| The extension never submits | `tests/test_extension.py` |
| One application per role, never retried silently | `tests/test_sources_store.py`, the submit state machine |
| A flagged posting is never auto-applied | `tests/test_every_role.py` |
| Web pages cannot give instructions | Covered in [docs/accuracy.md](accuracy.md) |

What would change this document: the first five student interviews. If students do not describe the problem as
written above, rewrite the problem statement before building anything else.
