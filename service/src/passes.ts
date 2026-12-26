/* A pass: Pro or Ultra bought once for 90 days, with nothing that renews. It starts only on Dodo's signed message, never on
   the page the buyer comes back to. */
import { env } from "cloudflare:workers";
import DodoPayments from "dodopayments";
import { DAY, log, now, Refusal } from "./util.ts";

const DAYS = 90;
export type Plan = "pro" | "ultra";
const mode = (): "test_mode" | "live_mode" | null => {
	const set: string = env.DODO_MODE;
	return set === "live_mode" || set === "test_mode" ? set : null;
};
const product = (plan: Plan): string =>
	plan === "ultra" ? env.DODO_PASS_ULTRA : env.DODO_PASS_PRO;
export const onSale = (plan: Plan): boolean => mode() !== null && product(plan).length > 0;
const dodo = (environment: "test_mode" | "live_mode"): DodoPayments =>
	new DodoPayments({
		bearerToken: env.DODO_API_KEY,
		webhookKey: env.DODO_WEBHOOK_KEY,
		environment,
	});

export async function planOf(user: string): Promise<{ plan: "free" | Plan; until: number | null }> {
	const t = now();
	const p = await env.DB.prepare(
		"SELECT plan FROM passes WHERE user_id = ? AND refunded_at IS NULL AND starts_at <= ? AND ends_at > ? ORDER BY plan DESC LIMIT 1",
	)
		.bind(user, t, t)
		.first<{ plan: Plan }>();
	if (!p) {
		return { plan: "free", until: null };
	}
	const end = await env.DB.prepare(
		"SELECT max(ends_at) AS until FROM passes WHERE user_id = ? AND refunded_at IS NULL",
	)
		.bind(user)
		.first<{ until: number }>();
	return { plan: p.plan, until: end?.until ?? null };
}

export async function checkout(
	user: string,
	email: string,
	plan: string | undefined,
): Promise<string> {
	const m = mode();
	if (plan !== "pro" && plan !== "ultra") {
		throw new Refusal(400, "Choose Pro or Ultra.");
	}
	if (!m || !onSale(plan)) {
		throw new Refusal(503, "Passes aren't on sale yet.");
	}
	const s = await dodo(m).checkoutSessions.create({
		product_cart: [{ product_id: product(plan), quantity: 1 }],
		customer: { email },
		metadata: { user, plan },
		return_url: `${env.SITE}/account?paid=1`,
	});
	if (!s.checkout_url) {
		throw new Refusal(502, "The payment page didn't open. Nothing was charged. Try again.");
	}
	return s.checkout_url;
}

export async function hook(raw: string, headers: Headers): Promise<string> {
	const m = mode();
	if (!m) {
		throw new Refusal(503, "Payments are off.");
	}
	const id = headers.get("webhook-id") ?? "";
	let event;
	try {
		event = dodo(m).webhooks.unwrap(raw, {
			headers: {
				"webhook-id": id,
				"webhook-signature": headers.get("webhook-signature") ?? "",
				"webhook-timestamp": headers.get("webhook-timestamp") ?? "",
			},
		});
	} catch {
		throw new Refusal(401, "Bad signature.");
	}
	const seen = env.DB.prepare("INSERT INTO hooks (id, kind, at) VALUES (?, ?, ?)").bind(
		id,
		event.type,
		now(),
	);
	if (await env.DB.prepare("SELECT 1 AS x FROM hooks WHERE id = ?").bind(id).first()) {
		return "repeat";
	}
	if (event.type === "payment.succeeded") {
		const { payment_id: payment, metadata, product_cart: cart } = event.data;
		const plan = metadata.plan === "ultra" ? "ultra" : metadata.plan === "pro" ? "pro" : null;
		const user = await env.DB.prepare("SELECT id, email FROM users WHERE id = ?")
			.bind(String(metadata.user ?? ""))
			.first<{ id: string; email: string }>();
		// What was paid for has to be the pass being granted: the plan in the note alone isn't proof.
		if (!plan || !user || !cart?.some((x) => x.product_id === product(plan))) {
			await seen.run();
			log("payment-not-matched", { payment });
			return "ignored";
		}
		const last = await env.DB.prepare(
			"SELECT max(ends_at) AS until FROM passes WHERE user_id = ? AND plan = ? AND refunded_at IS NULL",
		)
			.bind(user.id, plan)
			.first<{ until: number | null }>();
		const from = Math.max(now(), last?.until ?? 0); // a second pass of the same kind adds its days to the end
		await env.DB.batch([
			seen,
			env.DB.prepare(
				"INSERT INTO passes (payment_id, user_id, plan, starts_at, ends_at) VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
			).bind(payment, user.id, plan, from, from + DAYS * DAY),
		]);
		await env.MAIL.send({
			kind: "pass",
			to: user.email,
			plan,
			until: new Date(from + DAYS * DAY).toISOString().slice(0, 10),
			id: `pass-${payment}`,
		});
		return "granted";
	}
	if (event.type === "refund.succeeded" && !event.data.is_partial) {
		await env.DB.batch([
			seen,
			env.DB.prepare(
				"UPDATE passes SET refunded_at = ? WHERE payment_id = ? AND refunded_at IS NULL",
			).bind(now(), event.data.payment_id),
		]);
		return "taken back";
	}
	await seen.run();
	return "ignored";
}
