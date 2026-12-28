import { cloudflareTest, readD1Migrations } from "@cloudflare/vitest-plugin";
import { defineConfig } from "vite-plus";

export default defineConfig(async () => ({
	plugins: [
		cloudflareTest({
			config: true,
			miniflare: {
				r2Buckets: ["FILES"], // tested on, though it is off until the owner turns it on
				bindings: {
					MIGRATIONS: await readD1Migrations("migrations"),
					PEPPER: "test-pepper",
					RESEND_API_KEY: "re_test",
					TURNSTILE_SECRET: "test-turnstile",
					DODO_API_KEY: "test-dodo",
					DODO_WEBHOOK_KEY: `whsec_${btoa("made up for these tests")}`,
					AI_MODE: "on",
					ANTHROPIC_API_KEY: "test-ai-key",
					AI_FREE: "0.01", // small, so a test can reach the end of it
					AI_MONTH_CAP: "0.05",
					DODO_MODE: "test_mode",
					DODO_PASS_PRO: "pdt_pro",
					DODO_PASS_ULTRA: "pdt_ultra",
				},
			},
		}),
	],
	test: { setupFiles: ["./test/setup.ts"] },
}));
