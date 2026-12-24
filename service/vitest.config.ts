import { cloudflareTest, readD1Migrations } from "@cloudflare/vitest-plugin";
import { defineConfig } from "vite-plus";

export default defineConfig(async () => ({
	plugins: [
		cloudflareTest({
			config: true,
			miniflare: {
				bindings: {
					MIGRATIONS: await readD1Migrations("migrations"),
					PEPPER: "test-pepper",
					RESEND_API_KEY: "test-mail-key",
					TURNSTILE_SECRET: "test-turnstile",
					DODO_API_KEY: "test-dodo",
					DODO_WEBHOOK_KEY: "whsec_dGVzdC1zZWNyZXQtdGVzdC1zZWNyZXQtMTIzNA==",
					DODO_MODE: "test_mode",
					DODO_PASS_PRO: "pdt_pro",
					DODO_PASS_ULTRA: "pdt_ultra",
				},
			},
		}),
	],
	test: { setupFiles: ["./test/setup.ts"] },
}));
