import {
	createMessageBatch,
	createScheduledController,
	createExecutionContext,
	getQueueResult,
	waitOnExecutionContext,
} from "cloudflare:test";
import { env } from "cloudflare:workers";
import { describe, expect, it, vi } from "vite-plus/test";
import type { Allowance } from "../src/allowance.ts";
import worker from "../src/index.ts";
import type { Mail } from "../src/mail.ts";
import { clean } from "../src/reports.ts";
import { answers, outside } from "./setup.ts";

const SITE = "https://propelo.test";
let ip = 0;
const mails: Array<Mail> = [];
const call = async (
	method: string,
	path: string,
	body?: unknown,
	headers: Record<string, string> = {},
): Promise<Response> => {
	vi.spyOn(env.MAIL, "send").mockImplementation(async (m) => (mails.push(m), undefined as never));
	const ctx = createExecutionContext();
	const h = {
		...(method === "GET" ? {} : { "Content-Type": "application/json" }),
		"CF-Connecting-IP": `192.0.2.${ip % 250}`,
		...headers,
	};
	const r = await worker.fetch(
		new Request(SITE + path, {
			method,
			headers: h,
			body: body === undefined ? null : JSON.stringify(body),
		}),
		env,
		ctx,
	);
	await waitOnExecutionContext(ctx);
	return r;
};
const say = async (r: Response): Promise<string> => ((await r.json()) as { error: string }).error;
const cookieOf = (r: Response): string => r.headers.get("Set-Cookie")!.split(";")[0];
const askCode = async (email: string): Promise<string> => {
	ip++;
	mails.length = 0;
	expect((await call("POST", "/api/signin", { email, turnstile: "x" })).status).toBe(200);
	return (mails.find((m) => m.kind === "code") as { code: string }).code;
};
const signIn = async (email = "maya@example.com"): Promise<{ Cookie: string }> => ({
	Cookie: cookieOf(await call("POST", "/api/signin/check", { email, code: await askCode(email) })),
});

describe("signing in", () => {
	it("sends a code, accepts it once, and keeps only hashes", async () => {
		const code = await askCode("Maya@Example.com ");
		expect(code).toMatch(/^\d{6}$/);
		const r = await call("POST", "/api/signin/check", {
			email: "maya@example.com",
			code: ` ${code.slice(0, 3)} ${code.slice(3)}`,
		});
		expect(r.status).toBe(200);
		const set = r.headers.get("Set-Cookie")!;
		for (const x of ["__Host-propelo=", "HttpOnly", "Secure", "SameSite=Lax", "Path=/"]) {
			expect(set).toContain(x);
		}
		expect(
			await (await call("GET", "/api/me", undefined, { Cookie: cookieOf(r) })).json(),
		).toMatchObject({
			email: "maya@example.com",
			plan: "free",
			places: [{ kind: "web", here: true }],
		});
		const stored = JSON.stringify([
			(await env.DB.prepare("SELECT * FROM codes").all()).results,
			(await env.DB.prepare("SELECT * FROM sessions").all()).results,
		]);
		expect(stored).not.toContain(cookieOf(r).split("=")[1]);
		expect(stored).not.toContain(`"${code}"`);
		expect(
			(await call("POST", "/api/signin/check", { email: "maya@example.com", code })).status,
		).toBe(401);
	});
	it("stops after five wrong tries, even with the right code", async () => {
		const code = await askCode("a@example.com");
		const wrong = code === "000000" ? "111111" : "000000";
		for (let i = 0; i < 5; i++) {
			expect(
				(await call("POST", "/api/signin/check", { email: "a@example.com", code: wrong })).status,
			).toBe(401);
		}
		expect((await call("POST", "/api/signin/check", { email: "a@example.com", code })).status).toBe(
			401,
		);
	});
	it("counts guesses sent at the same moment", async () => {
		await askCode("b@example.com");
		await Promise.all(
			Array.from({ length: 12 }, (_, i) =>
				call("POST", "/api/signin/check", {
					email: "b@example.com",
					code: String(i).padStart(6, "9"),
				}),
			),
		);
		expect(await env.DB.prepare("SELECT tries FROM codes").first("tries")).toBe(5);
	});
	it("lets only the newest code work, and an old one expire", async () => {
		const first = await askCode("c@example.com");
		const second = await askCode("c@example.com");
		if (first !== second) {
			expect(
				(await call("POST", "/api/signin/check", { email: "c@example.com", code: first })).status,
			).toBe(401);
		}
		await env.DB.prepare("UPDATE codes SET expires_at = ? WHERE expires_at > 0")
			.bind(Date.now() - 1)
			.run();
		expect(
			(await call("POST", "/api/signin/check", { email: "c@example.com", code: second })).status,
		).toBe(401);
	});
	it("sends an address five codes an hour at most, and answers the same", async () => {
		for (let i = 0; i < 5; i++) {
			await askCode("d@example.com");
		}
		mails.length = 0;
		ip++;
		const r = await call("POST", "/api/signin", { email: "d@example.com", turnstile: "x" });
		expect(r.status).toBe(200);
		expect(mails).toEqual([]);
	});
	it("refuses a robot, a bad address and another website", async () => {
		answers["turnstile"] = () => Response.json({ success: false });
		expect((await call("POST", "/api/signin", { email: "e@example.com" })).status).toBe(403);
		for (const email of ["", "nope", "a@b", "a@b.com,c@d.com", "a b@example.com"]) {
			expect((await call("POST", "/api/signin", { email })).status, email).toBe(400);
		}
		expect(
			await say(
				await call(
					"POST",
					"/api/signin",
					{ email: "e@example.com" },
					{ Origin: "https://evil.example" },
				),
			),
		).toContain("another site");
		expect(await env.DB.prepare("SELECT count(*) AS n FROM codes").first("n")).toBe(0);
	});
	it("slows down one address that keeps trying", async () => {
		ip = 249;
		const seen = new Set<number>();
		// Twice the limit and a few more, so that a new minute starting halfway can't hide it.
		for (let i = 0; i < 45; i++) {
			seen.add(
				(await call("POST", "/api/signin/check", { email: "f@example.com", code: "1" })).status,
			);
		}
		expect(seen).toContain(429);
	});
});

describe("the app", () => {
	it("is connected by a person who is signed in, once, without seeing their cookie", async () => {
		const { code, secret } = (await (
			await call("POST", "/api/link", { name: "Maya's MacBook <b>" })
		).json()) as { code: string; secret: string };
		expect(code).toMatch(/^[A-Z2-9]{4}-[A-Z2-9]{4}$/);
		expect(await (await call("POST", "/api/link/collect", { secret })).json()).toEqual({
			waiting: true,
		});
		expect((await call("POST", "/api/link/confirm", { code })).status).toBe(401);
		const me = await signIn();
		expect(
			await (await call("POST", "/api/link/look", { code: code.toLowerCase() }, me)).json(),
		).toEqual({ name: "Maya's MacBook b" });
		expect((await call("POST", "/api/link/confirm", { code }, me)).status).toBe(200);
		expect((await call("POST", "/api/link/confirm", { code }, me)).status).toBe(404);
		const { token } = (await (await call("POST", "/api/link/collect", { secret })).json()) as {
			token: string;
		};
		expect((await call("POST", "/api/link/collect", { secret })).status).toBe(404);
		const app = { Authorization: `Bearer ${token}` };
		expect(await (await call("GET", "/api/me", undefined, app)).json()).toMatchObject({
			email: "maya@example.com",
		});
		expect(
			(await call("GET", "/api/me", undefined, { Cookie: `__Host-propelo=${token}` })).status,
		).toBe(401);
		expect((await call("DELETE", "/api/me", { email: "maya@example.com" }, app)).status).toBe(403);
		const { places } = (await (await call("GET", "/api/me", undefined, me)).json()) as {
			places: Array<{ id: string; kind: string }>;
		};
		await call("DELETE", `/api/me/places/${places.find((p) => p.kind === "app")!.id}`, {}, me);
		expect((await call("GET", "/api/me", undefined, app)).status).toBe(401);
	});
	it("can't be disconnected by somebody else", async () => {
		const maya = await signIn();
		const { places } = (await (await call("GET", "/api/me", undefined, maya)).json()) as {
			places: Array<{ id: string }>;
		};
		await call("DELETE", `/api/me/places/${places[0].id}`, {}, await signIn("other@example.com"));
		expect((await call("GET", "/api/me", undefined, maya)).status).toBe(200);
	});
});

describe("what comes free", () => {
	const linked = async (email: string): Promise<{ Authorization: string }> => {
		const { code, secret } = (await (
			await call("POST", "/api/link", { name: "A Mac" })
		).json()) as {
			code: string;
			secret: string;
		};
		await call("POST", "/api/link/confirm", { code }, await signIn(email));
		const { token } = (await (await call("POST", "/api/link/collect", { secret })).json()) as {
			token: string;
		};
		return { Authorization: `Bearer ${token}` };
	};
	const ref = (n: number): string => n.toString(16).padStart(64, "0");
	const left = async (h: Record<string, string>): Promise<Allowance> =>
		((await (await call("GET", "/api/me", undefined, h)).json()) as { allowance: Allowance })
			.allowance;

	it("is six applications, each counted once, and only the app can count them", async () => {
		const app = await linked("six@example.com");
		expect(await left(app)).toEqual({ applications: { free: 6, used: 0, left: 6 } });
		for (let n = 1; n <= 6; n++) {
			expect((await call("POST", "/api/use", { ref: ref(n) }, app)).status).toBe(200);
		}
		expect((await call("POST", "/api/use", { ref: ref(3) }, app)).status).toBe(200); // told twice, counted once
		expect(await left(app)).toEqual({ applications: { free: 6, used: 6, left: 0 } });
		const no = await call("POST", "/api/use", { ref: ref(7) }, app);
		expect(no.status).toBe(402);
		expect(await say(no)).toBe("Your 6 free applications are used.");
		expect((await call("POST", "/api/use", { ref: "the job at Northwind" }, app)).status).toBe(400);
		expect(
			(await call("POST", "/api/use", { ref: ref(9) }, await signIn("six@example.com"))).status,
		).toBe(403);
		expect((await call("POST", "/api/use", { ref: ref(9) })).status).toBe(401);
		// Another account starts with its own six, and the download of this one says what was counted and nothing about the jobs.
		expect(await left(await linked("other@example.com"))).toMatchObject({
			applications: { left: 6 },
		});
		const mine = (await (
			await call("GET", "/api/me/export", undefined, await signIn("six@example.com"))
		).json()) as { used: Array<Record<string, unknown>> };
		expect(mine.used).toHaveLength(6);
		expect(Object.keys(mine.used[0]!).sort()).toEqual(["at", "kind"]);
	});
});

describe("your data", () => {
	it("can be downloaded and is all gone after deleting the account", async () => {
		const me = await signIn();
		await env.DB.prepare(
			"INSERT INTO passes SELECT 'pay_1', id, 'pro', 0, 1, NULL FROM users",
		).run();
		expect(await (await call("GET", "/api/me/export", undefined, me)).json()).toMatchObject({
			account: { email: "maya@example.com" },
			passes: [{ payment_id: "pay_1" }],
		});
		expect((await call("DELETE", "/api/me", { email: "wrong@example.com" }, me)).status).toBe(400);
		expect((await call("DELETE", "/api/me", { email: "maya@example.com" }, me)).status).toBe(200);
		for (const t of ["users", "codes", "sessions", "passes"]) {
			expect(await env.DB.prepare(`SELECT count(*) AS n FROM ${t}`).first("n"), t).toBe(0);
		}
		expect((await call("GET", "/api/me", undefined, me)).status).toBe(401);
	});
	it("has names, addresses and keys removed from a crash report, and repeats are counted", async () => {
		const trace =
			"at C:\\Users\\Maya\\app.py line 3\nmaya@example.com /Users/maya/cv.pdf sk-live-abcdefghijklmnop https://example.com/jobs/1?me=maya";
		expect(clean(trace, 999)).not.toMatch(/maya|abcdefghijkl/i);
		for (const n of [1, 2]) {
			expect(
				(
					await call("POST", "/api/errors", {
						version: "0.3.0",
						system: "macOS 15",
						message: `Job ${n} failed`,
						trace,
					})
				).status,
			).toBe(200);
		}
		const { results } = await env.DB.prepare("SELECT times, trace FROM errors").all();
		expect(results).toHaveLength(1);
		expect(results[0]).toMatchObject({ times: 2 });
	});
});

describe("passes", () => {
	const pay = async (
		type: string,
		data: Record<string, unknown>,
		id = "msg_1",
		key = btoa("made up for these tests"),
	): Promise<Response> => {
		const at = String(Math.floor(Date.now() / 1000));
		const body = JSON.stringify({
			business_id: "b",
			type,
			timestamp: new Date().toISOString(),
			data,
		});
		const k = await crypto.subtle.importKey(
			"raw",
			Uint8Array.from(atob(key), (c) => c.charCodeAt(0)),
			{ name: "HMAC", hash: "SHA-256" },
			false,
			["sign"],
		);
		const sig = btoa(
			String.fromCharCode(
				...new Uint8Array(
					await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(`${id}.${at}.${body}`)),
				),
			),
		);
		return worker.fetch(
			new Request(`${SITE}/hooks/dodo`, {
				method: "POST",
				body,
				headers: { "webhook-id": id, "webhook-timestamp": at, "webhook-signature": `v1,${sig}` },
			}),
			env,
			createExecutionContext(),
		);
	};
	const paid = async (
		plan: string,
		product: string,
		payment = "pay_1",
	): Promise<Record<string, unknown>> => ({
		payment_id: payment,
		metadata: { user: await env.DB.prepare("SELECT id FROM users").first("id"), plan },
		product_cart: [{ product_id: product, quantity: 1 }],
	});
	const plan = async (me: { Cookie: string }): Promise<{ plan: string; until: number }> =>
		(await call("GET", "/api/me", undefined, me)).json();

	it("start on a signed payment message, once, last 90 days and add up", async () => {
		const me = await signIn();
		expect(
			(
				await pay(
					"payment.succeeded",
					await paid("pro", "pdt_pro"),
					"m",
					btoa("a different made up one"),
				)
			).status,
		).toBe(401);
		expect((await plan(me)).plan).toBe("free");
		expect(await (await pay("payment.succeeded", await paid("pro", "pdt_pro"))).json()).toEqual({
			result: "granted",
		});
		expect(await (await pay("payment.succeeded", await paid("pro", "pdt_pro"))).json()).toEqual({
			result: "repeat",
		});
		const one = await plan(me);
		expect(one.plan).toBe("pro");
		expect(Math.round((one.until - Date.now()) / 864e5)).toBe(90);
		// A pass lifts the limit of six applications while it lasts.
		expect(
			((await (await call("GET", "/api/me", undefined, me)).json()) as { allowance: unknown })
				.allowance,
		).toEqual({ applications: { free: 6, used: 0, left: null } });
		await pay("payment.succeeded", await paid("pro", "pdt_pro", "pay_2"), "msg_2");
		expect(Math.round(((await plan(me)).until - Date.now()) / 864e5)).toBe(180);
	});
	it("aren't given for paying for something else, and end with a full refund", async () => {
		const me = await signIn();
		expect(await (await pay("payment.succeeded", await paid("ultra", "pdt_pro"))).json()).toEqual({
			result: "ignored",
		});
		expect((await plan(me)).plan).toBe("free");
		await pay("payment.succeeded", await paid("ultra", "pdt_ultra", "pay_9"), "msg_9");
		expect((await plan(me)).plan).toBe("ultra");
		await pay("refund.succeeded", { payment_id: "pay_9", is_partial: true }, "msg_10");
		expect((await plan(me)).plan).toBe("ultra");
		await pay("refund.succeeded", { payment_id: "pay_9", is_partial: false }, "msg_11");
		expect((await plan(me)).plan).toBe("free");
	});
	it("open the payment page in test mode with the right product", async () => {
		const me = await signIn();
		answers["test.dodopayments.com"] = () =>
			Response.json({ session_id: "s", checkout_url: "https://test.checkout.example/s" });
		expect(await (await call("POST", "/api/checkout", { plan: "ultra" }, me)).json()).toEqual({
			url: "https://test.checkout.example/s",
		});
		expect(outside.at(-1)!.body).toContain("pdt_ultra");
		expect((await call("POST", "/api/checkout", { plan: "gold" }, me)).status).toBe(400);
	});
});

describe("files and jobs", () => {
	it("copies a new job file once and serves it, in parts too", async () => {
		const list = new Uint8Array(5000).map((_, i) => i % 251);
		answers["summary.json"] = () =>
			Response.json({ generatedAt: "2026-12-24T10:00:00Z", openings: 3 });
		answers["india.jsonl.gz"] = () => new Response(list, { headers: { "Content-Length": "5000" } });
		const tick = async (cron: string): Promise<void> => {
			await worker.scheduled(createScheduledController({ cron, scheduledTime: new Date() }));
		};
		await tick("7 * * * *");
		await tick("7 * * * *");
		expect(outside.filter((o) => o.url.includes("india")).length).toBe(1);
		const all = await call("GET", "/files/jobs/india.jsonl.gz");
		expect([all.status, all.headers.get("Content-Length")]).toEqual([200, "5000"]);
		expect(new Uint8Array(await all.arrayBuffer())).toEqual(list);
		const part = await call("GET", "/files/jobs/india.jsonl.gz", undefined, {
			Range: "bytes=10-19",
		});
		expect([part.status, part.headers.get("Content-Range")]).toEqual([206, "bytes 10-19/5000"]);
		expect(new Uint8Array(await part.arrayBuffer())).toEqual(list.slice(10, 20));
		expect(
			(
				await call("GET", "/files/jobs/india.jsonl.gz", undefined, {
					"If-None-Match": all.headers.get("ETag")!,
				})
			).status,
		).toBe(304);
		for (const f of ["secret.txt", "jobs/../secret", "app/x.html", "app/"]) {
			expect((await call("GET", `/files/${f}`)).status, f).toBe(404);
		}
	});
	it("keeps the last good job file when the new one can't be read", async () => {
		await env.FILES!.put("jobs/india.jsonl.gz", "good");
		answers["summary.json"] = () => Response.json({ generatedAt: "2026-12-25T10:00:00Z" });
		answers["india.jsonl.gz"] = () => new Response("no", { status: 500 });
		await expect(
			worker.scheduled(createScheduledController({ cron: "7 * * * *", scheduledTime: new Date() })),
		).rejects.toThrow("500");
		expect(await (await env.FILES!.get("jobs/india.jsonl.gz"))!.text()).toBe("good");
	});
	it("deletes what has expired once a day", async () => {
		const me = await signIn();
		await env.DB.prepare("UPDATE sessions SET expires_at = 1").run();
		await env.DB.prepare("UPDATE codes SET created_at = 1").run();
		await worker.scheduled(
			createScheduledController({ cron: "23 3 * * *", scheduledTime: new Date() }),
		);
		for (const t of ["sessions", "codes"]) {
			expect(await env.DB.prepare(`SELECT count(*) AS n FROM ${t}`).first("n")).toBe(0);
		}
		expect((await call("GET", "/api/me", undefined, me)).status).toBe(401);
	});
});

describe("email", () => {
	const batch = async (body: Mail): Promise<{ acks: number; retries: number }> => {
		const b = createMessageBatch<Mail>("propelo-mail", [
			{ id: "1", timestamp: new Date(), attempts: 1, body },
		]);
		const ctx = createExecutionContext();
		await worker.queue(b);
		const r = await getQueueResult(b, ctx);
		return { acks: r.explicitAcks.length, retries: r.retryMessages.length };
	};
	it("is sent through Resend with a key that stops doubles, and tried again when Resend fails", async () => {
		const m: Mail = { kind: "code", to: "maya@example.com", code: "123456", id: "code-1" };
		expect(await batch(m)).toEqual({ acks: 1, retries: 0 });
		expect(outside[0].headers.get("Idempotency-Key")).toBe("code-1");
		expect(outside[0].body).toContain("123456");
		answers["resend"] = () => new Response("down", { status: 500 });
		const said: Array<string> = [];
		vi.spyOn(console, "log").mockImplementation((x: string) => void said.push(x));
		expect(await batch(m)).toEqual({ acks: 0, retries: 1 });
		expect(said.join()).not.toMatch(/maya|123456/); // the log says what failed, not whose it was
	});
});

describe("before the owner has turned everything on", () => {
	it("asks nobody for an email address while no email can be sent", async () => {
		vi.spyOn(env, "RESEND_API_KEY", "get").mockReturnValue("not-set");
		expect(await (await call("GET", "/api/config")).json()).toMatchObject({ signin: false });
		const r = await call("POST", "/api/signin", { email: "maya@example.com", turnstile: "x" });
		expect([r.status, await say(r)]).toEqual([503, expect.stringContaining("aren't open yet")]);
		expect(outside).toEqual([]);
		expect(await env.DB.prepare("SELECT count(*) AS n FROM codes").first("n")).toBe(0);
	});
	it("reads the job file from where it is published while storage is off", async () => {
		vi.spyOn(env, "FILES", "get").mockReturnValue(undefined);
		answers["summary.json"] = () => Response.json({ openings: 3 });
		expect(await (await call("GET", "/files/jobs/summary.json")).json()).toEqual({ openings: 3 });
		expect((await call("GET", "/files/jobs/india.jsonl.gz")).headers.get("Location")).toContain(
			"/india.jsonl.gz",
		);
		expect((await call("GET", "/files/app/Propelo.dmg")).status).toBe(404);
		expect(await (await call("GET", "/api/config")).json()).toMatchObject({ builds: [] });
		await worker.scheduled(
			createScheduledController({ cron: "7 * * * *", scheduledTime: new Date() }),
		);
		expect(outside).toHaveLength(1);
	});
});
