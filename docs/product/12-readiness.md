# 12 · Launch readiness

## Launch rehearsal, 22 December 2026

The launch setup (`render.launch.yaml`: one service, PostgreSQL, real feed, encrypted email) was run on a test machine
and a first member was walked through it.

| Step | Result |
| --- | --- |
| Empty database to running app | 17 migrations applied, `/api/ready` answers ok |
| Sign up, confirmation email, confirm, sign in | Works. Email in 2 s (was over 40 s on a new server: fixed) |
| First questions as a UK student, then matches | 6 roles in 9 s from 7,421 read, employers who sponsor first |
| Reset email, data export, every public page | Work |
| Memory | About 200 MB of the 512 MB on the smallest paid server |
| Payments and AI while their keys are missing | Checkout answers "not switched on yet"; the pricing page now says so |

**Still true:** nothing is hosted. The connected Render account has no Propelo service, and the Dodo account has no
products. **Not tested:** real email delivery to Gmail and Outlook, a real payment, a real phone, more than one member at a time.

The owner's steps for a free launch, in order: 1. create the `render.launch.yaml` blueprint in Render, 2. give it a
working Resend key, 3. point `app.propelo.org` at the new service, 4. sign in as admin and turn on two-step sign-in,
5. add an uptime check. AI, payments, the Chrome Web Store and the lawyer's read come before anyone pays.

## Ready for real users? 2 December 2026

**Not yet. The code is ready; the service a user would reach is switched off.** Nothing below can be fixed from
the repository: each item needs the owner's accounts.

Checked today:

| What | Result | How it was checked |
| --- | --- | --- |
| Website, propelo.org | Up. 101,965 open roles from 9,952 companies on the board | Opened in a browser |
| App, app.propelo.org | **Down.** The page does not load; the Render address answers "Not Found" on `/api/health` | Opened in a browser |
| Hourly scan | Publishes the feed, but every one of the last 100 runs ended as "failed" because of one broken packaging step. Fixed in this change (R-064) | GitHub Actions history and log |
| Tests | Pass on SQLite and PostgreSQL | CI |

Before the first real user, in this order:

| # | Owner action | Why a user cannot do without it | Register |
| --- | --- | --- | --- |
| 1 | Bring the service back on Render's **paid** blueprint (`render.yaml`), with database backups. The free setup sleeps, and its free database is deleted 30 days after it is created, which may be what happened | There is no app to sign in to | R-001, R-002 |
| 2 | Set a working `SMTP_URL` (the Resend key was invalid at the last check) and confirm a sign-up email arrives | Nobody can confirm their email, so nobody can sign in | R-003 |
| 3 | Set `PROPELO_LLM` and the provider key, with a spending limit at the provider | Tailoring, fit scores, interview prep and the copilot do nothing without it | R-061 |
| 4 | Create the Dodo products (Pro, Ultra, both passes, the guarantee) and the webhook; buy one pass with a real card and refund it | Nobody can pay | R-005 |
| 5 | Sign in as admin, turn on two-step sign-in, keep the recovery codes and a copy of `SECRETS_KEY` | Losing `SECRETS_KEY` loses every member's saved AI key | R-006, R-007 |
| 6 | Add an uptime check on `/api/health` and set `SENTRY_DSN` | The app was down for at least a week before anyone was told | R-002, R-035 |
| 7 | Publish the extension to the Chrome Web Store, or tell the first students how to load it by hand | Autofill is a core feature and cannot be installed from a store today | R-029 |
| 8 | Have the terms, the refund rule and the guarantee read by a lawyer before charging for the guarantee | Money and promises | R-040 |

Items 1 and 2 are enough to let five students in for free and watch them. Items 3 and 4 are needed before
anyone pays.

Then the part no setting can do: the first five students ([docs/prd.md](../prd.md), "Success metrics").

---

The assessment below is the audit of 22 November 2026, kept as written.

**Verdict (22 Nov 2026): the code is ready for free pilots with hand-picked businesses now, and for a public paid
launch once the seven owner actions below are done.** Nothing in the code blocks launch; what blocks it is
configuration and checks that can only be done with access to Render, DNS, Razorpay and email, which this audit
did not have.

## Scorecard (out of 10; "Not verified" where it could not be tested here)
| category | score | basis |
| --- | --- | --- |
| Product clarity | 8 | One promise, consistent across site, app and business pages |
| Sitemap completeness | 8 | Every page documented and checked by a test; About, blog, status page missing |
| User journeys | 7 | J1, J5, J6, J7 driven end to end locally; J2 payments only with test webhooks |
| UX | 7 | Clear empty states; dashboard navigation is long; no in-app help |
| UI consistency | 7 | Shared tokens; no shared component file |
| Accessibility | 8 | axe 0 violations on 23 pages; keyboard pass on key forms; screen readers not tested |
| Mobile responsiveness | 8 | No overflow at 390/820; mobile apps Not verified |
| Security | 8 | Controls verified locally (07); production headers Not verified |
| Privacy | 6 | Export/delete exist; grievance contact, self-hosted fonts and legal review pending |
| Performance | 7 | Pages load in about 2 s locally including fonts; no production measurement |
| SEO | 6 | Technical basics done; no per-role pages, no content |
| Architecture | 7 | Simple and tested on two databases; single-disk uploads |
| Testing | 8 | Large automated suite on SQLite and PostgreSQL plus journey scripts; other browsers not run |
| Documentation | 8 | This repository, generated parts checked in CI |
| Analytics | 2 | None in the product |
| Operations / admin | 7 | Admin console, staff desk, audit log; no ticketing |
| Production readiness | Not verified | Production could not be reached |

## Owner actions before a public paid launch (P0)
1. **Database:** paid Render PostgreSQL with backups; test one restore (R-001).
2. **Email:** `SMTP_URL`, `MAIL_FROM` on propelo.org, SPF/DKIM/DMARC; confirm a sign-up email lands in the inbox (R-003).
3. **Domains:** propelo.org → GitHub Pages, app.propelo.org → Render, repository variable `SITE_URL`, `PUBLIC_URL` (R-004).
4. **Payments:** Razorpay live keys and webhook; one real purchase and refund (R-005). Dodo for USD if wanted.
5. **Admin:** sign in, turn on two-step sign-in, store recovery codes (R-006); keep a copy of `SECRETS_KEY` (R-007).
6. **Health check:** `/api/ready`, headers (`curl -I`), one full sign-up on production (R-002, R-034).
7. **Legal:** lawyer review of terms, refunds, privacy and both guarantees before charging for guarantees (R-040).

## Fine to start without
Free pilots with 3-5 consultancies can start as soon as 1-3 and 5-6 are done (no payments needed: pilots are free
and approved by staff). GST invoices (R-036) become necessary at the first business purchase.

## Top risks
| risk | likelihood | impact | mitigation |
| --- | --- | --- | --- |
| No one buys (R-042) | High | High | Pilots first; convert with real usage numbers |
| Confirm emails go to spam | Medium | High | DKIM/DMARC; test with Gmail and Outlook |
| Feed gaps when the scan is slow | Medium | Medium | Deadline + carry-over (R-011); stale banner |
| Guarantee claims disputed | Medium | High | Legal review; keep guarantees invite-only until then |
| Data loss | Low with backups | Critical | R-001, R-043 |
