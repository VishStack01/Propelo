# Propelo's service on Cloudflare

One Worker that serves the website and answers the app. The account has its database, queues, robot check and secrets,
and a placeholder at `propelo.propelo.workers.dev`. **The code itself is not deployed until GitHub is connected** (below).

| Need | What does it | Where |
|---|---|---|
| Website | Workers static assets | `public/` |
| Backend | Workers, with Hono | `src/index.ts` |
| Database | D1 | `migrations/` |
| Sign-in | A code by email, our own code on D1, with Turnstile against robots. No passwords | `src/auth.ts`, `src/link.ts` |
| Files | R2: the job file the app reads, and the installers. **Off** (`R2_IS_ON`) until the owner signs up for it; the job file is read from GitHub meanwhile | `src/files.ts` |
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
npm test                 # 20 tests on the local runtime; no test reaches the internet
npm run dev              # http://localhost:5173
```

The pages are tested from the main folder: `python -m pytest tests/test_website_pages.py`.

## Deploying

Cloudflare builds it from GitHub. In the dashboard: Workers & Pages, `propelo`, Settings, Builds, Connect.

| Setting | Value |
|---|---|
| Repository | `VishStack01/Propelo` |
| Production branch | `feat/cloudflare`, later `main` |
| Root directory | `service` |
| Build command | `npm run build` |
| Deploy command | `npx cf deploy --prebuilt --no-provision` |
| Builds for other branches | off: they would share the real database |

After that, every push to the production branch goes live. A new file in `migrations/` has to be applied by hand first,
because `cf deploy` doesn't do it.

## Propelo's AI

`POST /api/ai/v1/messages` takes a question from the app (never from a web page), in Anthropic's own shape, and passes
it on with Propelo's key. The app sends `propelo-steps` or `propelo-writing` as the model; the service puts the real
model in (`AI_MODEL_STEPS`, `AI_MODEL_WRITING`) and refuses any other. What each account used is kept in `ai_use` as
millionths of a dollar, worked out from the prices in `AI_PRICE_STEPS` and `AI_PRICE_WRITING` (dollars for a million
tokens, in and out). Nothing that was asked or answered is kept or logged.

| Setting | Meaning | First value |
|---|---|---|
| `AI_MODE` | `on` or `off`. Off: every question is refused with "Propelo's AI isn't open yet" | `off` |
| `AI_FREE` | Dollars of AI that come free, once | `0.50` |
| `AI_PRO`, `AI_ULTRA` | Dollars of AI in a month while a pass is on | `8`, `20` |
| `AI_MONTH_CAP` | The most the service spends in a month, everyone together | `50` |
| `ANTHROPIC_API_KEY` | A secret. The owner types it into Cloudflare, never into chat or a file | none |

To turn it on: apply `migrations/0003_ai.sql`, enter `ANTHROPIC_API_KEY` in Cloudflare, set `AI_MODE` to `on`, deploy.
If the prices of the models change, change the two price settings in the same deploy.

## What only the owner can do

1. Connect GitHub, as above.
2. In Resend, verify the domain, then enter the key in Cloudflare (Settings, Variables and Secrets, `RESEND_API_KEY`),
   never in chat or a file. Until then `/signin` says accounts aren't open yet and asks nobody for an email address.
3. Before moving the nameservers: give the job board its own address (it uses `propelo.org` today), and compare every
   DNS record with the ones at the present host, above all the ones Resend needs.
4. In PostHog, make a project in the EU and put its public key in `POSTHOG_KEY`. Empty means no statistics, no banner.
5. Optional and billed: R2 for files, and Workers Paid from $5 a month. The free plan allows 10 ms of processor time a
   request, which the sign-in checks may pass.
6. Read `/privacy` and say whether its words are right.
7. Say yes, separately, to test payments and to live payments. `DODO_MODE` is `off`.

Not tested yet: a real email through Resend, a real Turnstile check, a real payment.
