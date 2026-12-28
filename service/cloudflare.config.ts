import { bindings, defineConfig, triggers } from "cf/config";
import * as entrypoint from "./src/index.ts" with { type: "cf-worker" };
import type { Mail } from "./src/mail.ts";

// Everything Propelo runs on Cloudflare: the website, the API behind the app, the database, files, jobs and logs.
// Secrets are set by the owner with `cf workers secrets update`, never written here. See README.md.
// R2 needs a billing sign-up in the Cloudflare dashboard, even for its free allowance. Until the owner has done that and
// says yes, this stays false: the job file is read from GitHub instead, and there are no installers to download.
const R2_IS_ON: boolean = false;

export default defineConfig(({ mode }) => {
	const local = mode === "development"; // `npm run dev`
	return {
		worker: {
			name: "propelo",
			compatibilityDate: "2026-12-17",
			entrypoint,
			assets: {
				htmlHandling: "auto-trailing-slash",
				notFoundHandling: "404-page",
				runWorkerFirst: ["/api/*", "/hooks/*", "/files/*", "/jobs"],
			},
			triggers: [
				triggers.queue({
					name: "propelo-mail",
					maxBatchSize: 10,
					maxBatchTimeout: 1,
					maxRetries: 4,
					retryDelay: 30,
					deadLetterQueue: "propelo-mail-failed",
				}),
				triggers.scheduled({ schedule: "7 * * * *" }), // copy the newest job file
				triggers.scheduled({ schedule: "23 3 * * *" }), // clear what has expired
			],
			observability: {
				enabled: true,
				logs: { enabled: true },
				traces: { enabled: true, headSamplingRate: 0.05 },
				issues: { enabled: true },
			},
			env: {
				ASSETS: bindings.assets(),
				DB: bindings.d1({ name: "propelo", id: "218b15fe-07db-400f-bd80-7bcaee564e1b" }),
				...(R2_IS_ON ? { FILES: bindings.r2({ name: "propelo-files" }) } : null),
				MAIL: bindings.queue<Mail>({ name: "propelo-mail" }),
				BURST: bindings.rateLimit({ namespace: "1001", simple: { limit: 20, period: 60 } }),
				AI_BURST: bindings.rateLimit({ namespace: "1002", simple: { limit: 60, period: 60 } }),
				SITE: bindings.text(
					local ? "http://localhost:5173" : "https://propelo.propelo.workers.dev",
				),
				MAIL_FROM: bindings.text("Propelo <hello@propelo.org>"),
				JOB_FEED: bindings.text(
					"https://github.com/VishStack01/Propelo/releases/download/feed-latest",
				),
				JOB_BOARD: bindings.text("https://vishstack01.github.io/Propelo/jobs.html"),
				TURNSTILE_SITE_KEY: bindings.text(
					local ? "1x00000000000000000000AA" : "0x4AAAAAAG_qZ4r85ZXAH1Ie",
				),
				POSTHOG_KEY: bindings.text(""), // empty: no visitor statistics and no banner
				DODO_MODE: bindings.text("off"), // off, test_mode or live_mode
				DODO_PASS_PRO: bindings.text(""),
				DODO_PASS_ULTRA: bindings.text(""),
				// Propelo's AI. Off until the owner turns it on and types the key in. Prices are dollars for a million tokens, in and out.
				AI_MODE: bindings.text("off"), // off or on
				AI_MODEL_STEPS: bindings.text("claude-haiku-5-5"),
				AI_MODEL_WRITING: bindings.text("claude-sonnet-5-6"),
				AI_PRICE_STEPS: bindings.text("0.10/0.50"),
				AI_PRICE_WRITING: bindings.text("2/10"),
				AI_FREE: bindings.text("0.50"), // dollars of AI that come free, once
				AI_PRO: bindings.text("8"), // dollars of AI a month with a pass
				AI_ULTRA: bindings.text("20"),
				AI_MONTH_CAP: bindings.text("50"), // the most Propelo spends on AI in a month, everyone together
				ANTHROPIC_API_KEY: bindings.secret(),
				PEPPER: bindings.secret(),
				RESEND_API_KEY: bindings.secret(),
				TURNSTILE_SECRET: bindings.secret(),
				DODO_API_KEY: bindings.secret(),
				DODO_WEBHOOK_KEY: bindings.secret(),
			},
		},
	};
});
