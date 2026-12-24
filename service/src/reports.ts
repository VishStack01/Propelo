/* Crashes from the app, sent only when its owner turned that on. What could name a person is removed again here. */
import { env } from "cloudflare:workers";
import { DAY, now, Refusal, sha } from "./util.ts";

export function clean(text: string | undefined, max: number): string {
	return (text ?? "")
		.slice(0, max * 2)
		.replaceAll(/[^\s@<>"']+@[^\s@<>"']+\.[a-z]{2,}/gi, "[email]")
		.replaceAll(/(\/Users\/|\/home\/|[A-Z]:\\+Users\\+)[^/\\\s"':]+/gi, "$1[name]")
		.replaceAll(/\b(?:sk|pk|re|dodo|key|token|bearer)[-_ ][\w-]{12,}/gi, "[key]")
		.replaceAll(/\b[0-9a-f]{32,}\b/gi, "[key]")
		.replaceAll(/https?:\/\/\S+/g, (u) => (URL.canParse(u) ? new URL(u).origin : "[address]"))
		.slice(0, max);
}
export async function report(body: {
	version?: string | undefined;
	system?: string | undefined;
	message?: string | undefined;
	trace?: string | undefined;
}): Promise<void> {
	const [version, system, message, trace] = [
		clean(body.version, 20),
		clean(body.system, 60),
		clean(body.message, 400),
		clean(body.trace, 3000),
	];
	if (!version || !message) {
		throw new Refusal(400, "That report is empty.");
	}
	const id = (
		await sha(
			`${version}|${message.replaceAll(/\d+/g, "#")}|${trace.split("\n").slice(0, 3).join("|")}`,
		)
	).slice(0, 24);
	const t = now();
	await env.DB.prepare(
		"INSERT INTO errors (id, version, system, message, trace, first_at, last_at) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET times = times + 1, last_at = excluded.last_at",
	)
		.bind(id, version, system, message, trace, t, t)
		.run();
}
/** Once a day: what has expired is deleted, not kept. */
export async function sweep(): Promise<void> {
	const t = now();
	await env.DB.batch([
		env.DB.prepare("DELETE FROM codes WHERE created_at < ?").bind(t - DAY),
		env.DB.prepare("DELETE FROM links WHERE expires_at < ?").bind(t),
		env.DB.prepare("DELETE FROM sessions WHERE expires_at < ?").bind(t),
		env.DB.prepare("DELETE FROM hooks WHERE at < ?").bind(t - 90 * DAY),
		env.DB.prepare("DELETE FROM errors WHERE last_at < ?").bind(t - 90 * DAY),
	]);
}
