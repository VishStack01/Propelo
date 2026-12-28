import { applyD1Migrations } from "cloudflare:test";
import type { D1Migration } from "cloudflare:test";
import { env } from "cloudflare:workers";
import { afterEach, beforeEach, vi } from "vite-plus/test";

/** What the service asked other companies for, and what they answered. No test reaches the internet. */
export const outside: Array<{ url: string; body: string; headers: Headers }> = [];
export const answers: Record<string, () => Response> = {};

beforeEach(async () => {
	await applyD1Migrations(
		env.DB,
		(env as unknown as { MIGRATIONS: Array<D1Migration> }).MIGRATIONS,
	);
	outside.length = 0;
	for (const k of Object.keys(answers)) {
		delete answers[k];
	}
	vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
		const r = new Request(input, init);
		outside.push({ url: r.url, body: await r.text(), headers: r.headers });
		const hit = Object.keys(answers).find((k) => r.url.includes(k));
		if (hit) {
			return answers[hit]();
		}
		if (r.url.includes("turnstile")) {
			return Response.json({ success: true });
		}
		if (r.url.includes("resend")) {
			return Response.json({ id: "mail" });
		}
		throw new Error(`nothing answers ${r.url}`);
	});
});
afterEach(async () => {
	vi.restoreAllMocks();
	for (const t of ["users", "codes", "sessions", "links", "passes", "hooks", "errors", "ai_use"]) {
		await env.DB.prepare(`DELETE FROM ${t}`).run();
	}
});
