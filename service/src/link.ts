/* Connecting the app to an account. The app shows a short code and opens the website; the person, already signed in there,
   checks that the two codes match. The app never sees a password, a cookie or the email code. */
import { env } from "cloudflare:workers";
import { open } from "./auth.ts";
import { MINUTE, now, pick, Refusal, sha, token } from "./util.ts";

const LIFE = 10 * MINUTE;
const LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"; // no letters that look like numbers
const GONE = "That code has expired. Go back to the app and connect again.";
const tidy = (code: string | undefined): string =>
	(code ?? "").toUpperCase().replaceAll(/[^A-Z0-9]/g, "");
const computer = (name: string | undefined): string =>
	(name ?? "")
		.replaceAll(/[^\p{L}\p{N} .'()-]/gu, "")
		.trim()
		.slice(0, 60) || "A computer";

export async function start(
	name: string | undefined,
): Promise<{ code: string; secret: string; minutes: number }> {
	const code = pick(LETTERS, 8);
	const secret = token();
	const t = now();
	await env.DB.prepare(
		"INSERT INTO links (code, secret_hash, name, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
	)
		.bind(code, await sha(secret), computer(name), t, t + LIFE)
		.run();
	return { code: `${code.slice(0, 4)}-${code.slice(4)}`, secret, minutes: LIFE / MINUTE };
}
export async function look(code: string | undefined): Promise<{ name: string }> {
	const row = await env.DB.prepare(
		"SELECT name FROM links WHERE code = ? AND expires_at > ? AND user_id IS NULL",
	)
		.bind(tidy(code), now())
		.first<{ name: string }>();
	if (!row) {
		throw new Refusal(404, GONE);
	}
	return row;
}
export async function confirm(code: string | undefined, user: string): Promise<void> {
	const row = await env.DB.prepare(
		"UPDATE links SET user_id = ? WHERE code = ? AND expires_at > ? AND user_id IS NULL RETURNING code",
	)
		.bind(user, tidy(code), now())
		.first();
	if (!row) {
		throw new Refusal(404, GONE);
	}
}
/** The app asks until the person has confirmed. The answer is given once. */
export async function collect(
	secret: string | undefined,
): Promise<{ waiting: true } | { token: string }> {
	const hash = await sha(secret ?? "");
	const done = await env.DB.prepare(
		"DELETE FROM links WHERE secret_hash = ? AND expires_at > ? AND user_id IS NOT NULL RETURNING user_id, name",
	)
		.bind(hash, now())
		.first<{ user_id: string; name: string }>();
	if (done) {
		return { token: await open(done.user_id, "app", done.name) };
	}
	const waiting = await env.DB.prepare(
		"SELECT 1 AS x FROM links WHERE secret_hash = ? AND expires_at > ?",
	)
		.bind(hash, now())
		.first();
	if (!waiting) {
		throw new Refusal(404, GONE);
	}
	return { waiting: true };
}
