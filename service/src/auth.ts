/* Sign-in by a code sent to the person's email. No passwords exist, so none can leak. */
import { env } from "cloudflare:workers";
import type { Context } from "hono";
import { deleteCookie, getCookie, setCookie } from "hono/cookie";
import { DAY, HOUR, keyed, MINUTE, now, pick, Refusal, same, sha, token } from "./util.ts";

const CODE_LIFE = 10 * MINUTE;
const TRIES = 5;
const CODES_AN_HOUR = 5;
const LIFE = { web: 30 * DAY, app: 180 * DAY };
const COOKIE = "propelo";
const WRONG =
	"That code isn't right, or it has expired. Check the newest email, or ask for a new code.";

export interface Who {
	session: string;
	user: string;
	email: string;
	kind: "web" | "app";
}

export function address(raw: string | undefined): string {
	const email = (raw ?? "").trim().toLowerCase();
	if (email.length > 254 || !/^[^\s@<>"',;]+@[^\s@<>"',;]+\.[a-z0-9-]{2,}$/.test(email)) {
		throw new Refusal(400, "Enter your email address, like name@example.com.");
	}
	return email;
}

export async function human(response: string | undefined, ip: string): Promise<void> {
	const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
		method: "POST",
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify({
			secret: env.TURNSTILE_SECRET,
			response: response ?? "",
			remoteip: ip,
		}),
	});
	const body: { success?: boolean } = await r.json();
	if (!body.success) {
		throw new Refusal(
			403,
			"The check that you're a person didn't pass. Reload the page and try again.",
		);
	}
}

/** Sends a code, unless this address has had too many. The answer is the same either way, so it can't be used to learn who has an account. */
export async function sendCode(email: string): Promise<void> {
	const t = now();
	const recent = await env.DB.prepare(
		"SELECT count(*) AS n FROM codes WHERE email = ? AND created_at > ?",
	)
		.bind(email, t - HOUR)
		.first<{ n: number }>();
	if ((recent?.n ?? 0) >= CODES_AN_HOUR) {
		return;
	}
	const code = pick("0123456789", 6);
	const id = token(12);
	await env.DB.batch([
		env.DB.prepare("UPDATE codes SET expires_at = 0 WHERE email = ?").bind(email), // only the newest code works
		env.DB.prepare(
			"INSERT INTO codes (id, email, hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
		).bind(id, email, await keyed(env.PEPPER, `${email}:${code}`), t, t + CODE_LIFE),
	]);
	await env.MAIL.send({ kind: "code", to: email, code, id: `code-${id}` });
}

/** The user id for a right code. The try is counted before the code is compared, so guesses sent together can't slip past the limit. */
export async function checkCode(email: string, given: string | undefined): Promise<string> {
	const row = await env.DB.prepare(
		"UPDATE codes SET tries = tries + 1 WHERE id = (SELECT id FROM codes WHERE email = ? AND expires_at > ? ORDER BY created_at DESC LIMIT 1) AND tries < ? RETURNING id, hash",
	)
		.bind(email, now(), TRIES)
		.first<{ id: string; hash: string }>();
	const code = (given ?? "").replaceAll(/\D/g, "");
	if (!row || !same(row.hash, await keyed(env.PEPPER, `${email}:${code}`))) {
		throw new Refusal(401, WRONG);
	}
	const used = await env.DB.prepare(
		"UPDATE codes SET expires_at = 0 WHERE id = ? AND expires_at > 0 RETURNING id",
	)
		.bind(row.id)
		.first();
	if (!used) {
		throw new Refusal(401, WRONG);
	}
	await env.DB.prepare(
		"INSERT INTO users (id, email, created_at) VALUES (?, ?, ?) ON CONFLICT (email) DO NOTHING",
	)
		.bind(token(12), email, now())
		.run();
	const user = await env.DB.prepare("SELECT id FROM users WHERE email = ?")
		.bind(email)
		.first<{ id: string }>();
	if (!user) {
		throw new Error("the account wasn't saved");
	}
	return user.id;
}

export async function open(user: string, kind: "web" | "app", name: string): Promise<string> {
	const t = token();
	const at = now();
	await env.DB.prepare(
		"INSERT INTO sessions (id, hash, user_id, kind, name, created_at, seen_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
	)
		.bind(token(12), await sha(t), user, kind, name.slice(0, 60), at, at, at + LIFE[kind])
		.run();
	return t;
}

const secure = (c: Context): boolean => new URL(c.req.url).protocol === "https:";
export function keep(c: Context, t: string): void {
	setCookie(c, COOKIE, t, {
		path: "/",
		httpOnly: true,
		sameSite: "Lax",
		secure: secure(c),
		maxAge: LIFE.web / 1000,
		prefix: secure(c) ? "host" : undefined,
	});
}
export function forget(c: Context): void {
	deleteCookie(c, COOKIE, { path: "/", secure: secure(c), prefix: secure(c) ? "host" : undefined });
}

export async function who(c: Context): Promise<Who | null> {
	const bearer = /^Bearer ([0-9a-f]{64})$/.exec(c.req.header("Authorization") ?? "")?.[1];
	const t = bearer ?? getCookie(c, COOKIE, secure(c) ? "host" : undefined);
	if (!t) {
		return null;
	}
	const at = now();
	const s = await env.DB.prepare(
		"SELECT s.id AS session, s.user_id AS user, u.email, s.kind, s.seen_at AS seen FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.hash = ? AND s.expires_at > ? AND s.kind = ?",
	)
		.bind(await sha(t), at, bearer ? "app" : "web")
		.first<Who & { seen: number }>();
	if (!s) {
		return null;
	}
	if (at - s.seen > DAY) {
		await env.DB.prepare("UPDATE sessions SET seen_at = ?, expires_at = ? WHERE id = ?")
			.bind(at, at + LIFE[s.kind], s.session)
			.run();
	}
	return { session: s.session, user: s.user, email: s.email, kind: s.kind };
}
export async function need(c: Context): Promise<Who> {
	const w = await who(c);
	if (!w) {
		throw new Refusal(401, "Sign in first.");
	}
	return w;
}
