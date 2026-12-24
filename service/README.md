# Propelo's service on Cloudflare

One Worker that serves the website and answers the app. **Nothing here is deployed.** It runs and is tested on this
computer with Cloudflare's own local runtime.

| Need | What does it | Where |
|---|---|---|
| Website | Workers static assets | `public/` |
| Backend | Workers, with Hono | `src/index.ts` |
| Database | D1 | `migrations/` |
| Sign-in | A code by email, our own code on D1, with Turnstile against robots. No passwords | `src/auth.ts`, `src/link.ts` |
| Files | R2: the job file the app reads, and the installers | `src/files.ts` |
| Background jobs | Queues for email, scheduled jobs to copy the job file and clear what has expired | `src/mail.ts`, `cloudflare.config.ts` |
| Errors | Workers Logs and Issues for the service; crash reports from the app, only when its owner turned that on | `src/reports.ts` |
| Email | Resend | `src/mail.ts` |
| Visits | PostHog in the EU, loaded only after a visitor says yes | `public/site.js` |
| Payments | Dodo Payments, off until switched on | `src/passes.ts` |

Cloudflare has no sign-in product for customers; its Access product is for staff. That is why sign-in is our own code.

**The public job board stays on GitHub Pages.** It writes about 120,000 files every hour. Workers allows 100,000 files
for a site, and writing them to R2 would be about 86 million writes a month, near $380 at $4.50 a million
([R2 prices](https://developers.cloudflare.com/r2/pricing/)). `/jobs` sends people there.

## Working on it

```bash
npm ci
cp .env.example .env     # test values; never put a real key in a file
npm run check            # types, rules, format
npm test                 # 18 tests on the local runtime; no test reaches the internet
npm run dev              # http://localhost:5173
```

The pages are tested from the main folder: `python -m pytest tests/test_website_pages.py`.

## Before it can go live: what only the owner can do

1. Make a Cloudflare account and add the domain. Workers Paid starts at $5 a month; the free plan allows 10 ms of
   processor time a request, which the sign-in checks may pass.
2. In Turnstile, make a widget for the domain. In Resend, verify the domain. In PostHog, make a project in the EU.
3. Set `SITE`, `MAIL_FROM`, `TURNSTILE_SITE_KEY` and `POSTHOG_KEY` in `cloudflare.config.ts`. These aren't secret.
4. Enter the secrets in Cloudflare yourself, never in chat or a file: `PEPPER` (any long random text), `RESEND_API_KEY`,
   `TURNSTILE_SECRET`, `DODO_API_KEY`, `DODO_WEBHOOK_KEY`. While payments are off, put `not-set` in the last two.
5. Read `/privacy` and say whether its words are right.
6. Say yes to the first deployment.

Not tested yet: a real email through Resend, a real Turnstile check, a real payment, anything on Cloudflare itself.
