/* What comes free with an account: six applications sent through the app. A pass lifts the limit while it lasts. Each
   application is counted once, however often the app tells us about it. */
import { env } from "cloudflare:workers";
import { planOf } from "./passes.ts";
import { now, Refusal } from "./util.ts";

export const FREE_APPLICATIONS = 6;
export interface Allowance {
	applications: { free: number; used: number; left: number | null }; // left is null while a pass lifts the limit
}

export async function of(user: string): Promise<Allowance> {
	const used =
		(
			await env.DB.prepare(
				"SELECT count(*) AS n FROM uses WHERE user_id = ? AND kind = 'application'",
			)
				.bind(user)
				.first<{ n: number }>()
		)?.n ?? 0;
	const { plan } = await planOf(user);
	return {
		applications: {
			free: FREE_APPLICATIONS,
			used,
			left: plan === "free" ? Math.max(0, FREE_APPLICATIONS - used) : null,
		},
	};
}

/** The app sent an application. Told twice about the same one, it counts once. */
export async function used(user: string, ref: string | undefined): Promise<Allowance> {
	if (!/^[0-9a-f]{64}$/.test(ref ?? "")) {
		throw new Refusal(400, "That isn't something Propelo can count.");
	}
	const before = await of(user);
	const known = await env.DB.prepare(
		"SELECT 1 AS x FROM uses WHERE user_id = ? AND kind = 'application' AND ref = ?",
	)
		.bind(user, ref)
		.first();
	if (!known && before.applications.left === 0) {
		throw new Refusal(402, `Your ${FREE_APPLICATIONS} free applications are used.`);
	}
	await env.DB.prepare(
		"INSERT INTO uses (user_id, kind, ref, at) VALUES (?, 'application', ?, ?) ON CONFLICT DO NOTHING",
	)
		.bind(user, ref, now())
		.run();
	return of(user);
}
