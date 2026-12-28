import { env } from "cloudflare:workers";
import { Hono } from "hono";
import type { HonoRequest } from "hono";
import { bodyLimit } from "hono/body-limit";
import { except } from "hono/combine";
import * as ai from "./ai.ts";
import * as allowance from "./allowance.ts";
import * as auth from "./auth.ts";
import { copyJobs, file } from "./files.ts";
import * as link from "./link.ts";
import { deliver, mailIsOn } from "./mail.ts";
import type { Mail } from "./mail.ts";
import * as passes from "./passes.ts";
import { report, sweep } from "./reports.ts";
import { log, Refusal, token } from "./util.ts";

const app = new Hono();
const CLOSED = "Accounts aren't open yet. The job list works without one, and so will the app.";
const ip = (h: Headers): string => h.get("CF-Connecting-IP") ?? "local";

app.onError((e, c) => {
	if (e instanceof Refusal) {
		return c.json({ error: e.message }, e.status);
	}
	console.error(
		JSON.stringify({ event: "error", path: c.req.path, message: e.message, stack: e.stack }),
	);
	return c.json(
		{ error: "Something went wrong on our side. Nothing was changed. Try again in a minute." },
		500,
	);
});
app.notFound((c) => c.json({ error: "There is nothing at this address." }, 404));

app.use("/api/*", async (c, next) => {
	c.header("Cache-Control", "no-store");
	if (c.req.method !== "GET") {
		// A page on another site can make a browser send its cookie. It can't send our own address as its origin.
		const origin = c.req.header("Origin");
		if (origin && origin !== new URL(c.req.url).origin) {
			throw new Refusal(403, "That request came from another site.");
		}
		if (!c.req.header("Content-Type")?.startsWith("application/json")) {
			throw new Refusal(400, "Send JSON.");
		}
		if (
			c.req.path !== "/api/link/collect" &&
			!c.req.path.startsWith("/api/ai/") && // counted for each account instead, where it is asked
			!(await env.BURST.limit({ key: `${c.req.path}:${ip(c.req.raw.headers)}` })).success
		) {
			throw new Refusal(429, "Too many tries. Wait a minute, then try again.");
		}
	}
	await next();
});
const tooLarge = (): never => {
	throw new Refusal(413, "That is too large.");
};
const small = bodyLimit({ maxSize: 16_384, onError: tooLarge });
const large = bodyLimit({ maxSize: 262_144, onError: tooLarge }); // a question for the AI carries a resume and a posting
app.use("/api/*", except("/api/ai/*", small));
app.use("/api/ai/*", large);
app.use(
	"/hooks/*",
	bodyLimit({
		maxSize: 262_144,
		onError: () => {
			throw new Refusal(413, "That is too large.");
		},
	}),
);

type Field =
	| "code"
	| "email"
	| "message"
	| "name"
	| "plan"
	| "ref"
	| "secret"
	| "system"
	| "trace"
	| "turnstile"
	| "version";
/** The fields a page or the app may send, as text. Anything else in the message is dropped here. */
const read = async (r: HonoRequest): Promise<Partial<Record<Field, string>>> => {
	const given: unknown = await r.json().catch(() => null);
	if (typeof given !== "object" || given === null || Array.isArray(given)) {
		throw new Refusal(400, "Send JSON.");
	}
	const fields: Array<Field> = [
		"code",
		"email",
		"message",
		"name",
		"plan",
		"ref",
		"secret",
		"system",
		"trace",
		"turnstile",
		"version",
	];
	const all = new Map<string, unknown>(Object.entries(given));
	return Object.fromEntries(
		fields.flatMap((f) => {
			const v = all.get(f);
			return typeof v === "string" ? [[f, v]] : [];
		}),
	);
};

app.get("/api/health", async (c) => {
	await env.DB.prepare("SELECT 1").first();
	return c.json({ ok: true });
});
/** What the pages need to know. Nothing here is secret. */
app.get("/api/config", async (c) => {
	const builds = await env.FILES?.list({ prefix: "app/", limit: 20 });
	return c.json({
		signin: mailIsOn(),
		turnstile: env.TURNSTILE_SITE_KEY,
		posthog: env.POSTHOG_KEY || null,
		builds: (builds?.objects ?? []).map((o) => o.key.slice(4)).filter((k) => !k.endsWith(".json")),
	});
});

app.post("/api/signin", async (c) => {
	const b = await read(c.req);
	if (!mailIsOn()) {
		throw new Refusal(503, CLOSED);
	}
	const email = auth.address(b.email);
	await auth.human(b.turnstile, ip(c.req.raw.headers));
	await auth.sendCode(email);
	return c.json({ ok: true, say: `If ${email} can receive email, a code is on its way.` });
});
app.post("/api/signin/check", async (c) => {
	const b = await read(c.req);
	const user = await auth.checkCode(auth.address(b.email), b.code);
	auth.keep(c, await auth.open(user, "web", "A browser"));
	return c.json({ ok: true });
});
app.post("/api/signout", async (c) => {
	const w = await auth.who(c);
	if (w) {
		await env.DB.prepare("DELETE FROM sessions WHERE id = ?").bind(w.session).run();
	}
	auth.forget(c);
	return c.json({ ok: true });
});

app.get("/api/me", async (c) => {
	const w = await auth.need(c);
	const { results } = await env.DB.prepare(
		"SELECT id, kind, name, created_at AS since, seen_at AS seen FROM sessions WHERE user_id = ? AND expires_at > ? ORDER BY seen_at DESC",
	)
		.bind(w.user, Date.now())
		.all<{ id: string }>();
	return c.json({
		email: w.email,
		...(await passes.planOf(w.user)),
		onSale: { pro: passes.onSale("pro"), ultra: passes.onSale("ultra") },
		allowance: { ...(await allowance.of(w.user)), ai: await ai.of(w.user) },
		places: results.map((r) => ({ ...r, here: r.id === w.session })),
	});
});
app.delete("/api/me/places/:id", async (c) => {
	const w = await auth.need(c);
	await env.DB.prepare("DELETE FROM sessions WHERE id = ? AND user_id = ?")
		.bind(c.req.param("id"), w.user)
		.run();
	return c.json({ ok: true });
});
/** Everything held about this person. */
app.get("/api/me/export", async (c) => {
	const w = await auth.need(c);
	const [user, sessions, bought, uses] = await env.DB.batch([
		env.DB.prepare("SELECT email, created_at FROM users WHERE id = ?").bind(w.user),
		env.DB.prepare(
			"SELECT kind, name, created_at, seen_at, expires_at FROM sessions WHERE user_id = ?",
		).bind(w.user),
		env.DB.prepare(
			"SELECT payment_id, plan, starts_at, ends_at, refunded_at FROM passes WHERE user_id = ?",
		).bind(w.user),
		env.DB.prepare("SELECT kind, at FROM uses WHERE user_id = ?").bind(w.user),
	]);
	c.header("Content-Disposition", 'attachment; filename="propelo-account.json"');
	return c.json({
		account: user?.results[0],
		signedIn: sessions?.results,
		passes: bought?.results,
		used: uses?.results,
	});
});
app.delete("/api/me", async (c) => {
	const w = await auth.need(c);
	if (w.kind !== "web") {
		throw new Refusal(403, "Delete the account on the website.");
	}
	if (auth.address((await read(c.req)).email) !== w.email) {
		throw new Refusal(400, "That isn't the email address of this account.");
	}
	await env.DB.batch([
		env.DB.prepare("DELETE FROM codes WHERE email = ?").bind(w.email),
		env.DB.prepare("DELETE FROM ai_use WHERE user_id = ?").bind(w.user),
		env.DB.prepare("DELETE FROM users WHERE id = ?").bind(w.user),
	]);
	await env.MAIL.send({ kind: "deleted", to: w.email, id: `deleted-${token(12)}` });
	auth.forget(c);
	return c.json({ ok: true });
});

/** The app sent an application for this person. */
app.post("/api/use", async (c) => {
	const w = await auth.need(c);
	if (w.kind !== "app") {
		throw new Refusal(403, "Only the app can say this.");
	}
	return c.json({ allowance: await allowance.used(w.user, (await read(c.req)).ref) });
});

/** A question for Propelo's AI, from the app. Shaped like the AI company's own address, so the app speaks one language. */
app.post("/api/ai/v1/messages", async (c) => {
	const w = await auth.need(c);
	if (w.kind !== "app") {
		throw new Refusal(403, "Only the app can ask this.");
	}
	if (!(await env.AI_BURST.limit({ key: w.user })).success) {
		throw new Refusal(429, "That's a lot of questions at once. Wait a minute, then carry on.");
	}
	return ai.relay(w.user, await c.req.text());
});

app.post("/api/link", async (c) => c.json(await link.start((await read(c.req)).name)));
app.post("/api/link/collect", async (c) => c.json(await link.collect((await read(c.req)).secret)));
app.post("/api/link/look", async (c) => {
	await auth.need(c);
	return c.json(await link.look((await read(c.req)).code));
});
app.post("/api/link/confirm", async (c) => {
	const w = await auth.need(c);
	if (w.kind !== "web") {
		throw new Refusal(403, "Confirm this in your browser.");
	}
	await link.confirm((await read(c.req)).code, w.user);
	return c.json({ ok: true });
});

app.post("/api/checkout", async (c) => {
	const w = await auth.need(c);
	return c.json({ url: await passes.checkout(w.user, w.email, (await read(c.req)).plan) });
});
app.post("/api/errors", async (c) => {
	await report(await read(c.req));
	return c.json({ ok: true });
});
app.post("/hooks/dodo", async (c) => {
	const result = await passes.hook(await c.req.text(), c.req.raw.headers);
	log("payment-message", { result });
	return c.json({ result });
});
app.get("/files/*", (c) => file(c.req.path.slice("/files/".length), c.req.raw));
app.get("/jobs", (c) => c.redirect(env.JOB_BOARD, 302));

export default {
	fetch: app.fetch,
	queue: deliver,
	async scheduled(event) {
		if (event.cron === "7 * * * *") {
			await copyJobs();
		} else {
			await sweep();
		}
	},
} satisfies ExportedHandler<Cloudflare.Env, Mail>;
