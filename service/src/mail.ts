/* Email goes out through a queue, so a slow or failing mail service never holds up a page, and a failed send is tried again. */
import { env } from "cloudflare:workers";
import { log } from "./util.ts";

export type Mail =
	| { kind: "code"; to: string; code: string; id: string }
	| { kind: "pass"; to: string; plan: "pro" | "ultra"; until: string; id: string }
	| { kind: "deleted"; to: string; id: string };

export function write(m: Mail): { subject: string; text: string } {
	if (m.kind === "code") {
		return {
			subject: `${m.code} is your Propelo sign-in code`,
			text: `Your Propelo sign-in code is ${m.code}\n\nIt works once, for 10 minutes. Propelo will never ask you for it by phone or message.\n\nIf you didn't ask for it, ignore this email. Nobody can sign in without the code.`,
		};
	}
	if (m.kind === "pass") {
		return {
			subject: `Your Propelo ${m.plan === "ultra" ? "Ultra" : "Pro"} pass has started`,
			text: `Thank you. Your ${m.plan === "ultra" ? "Ultra" : "Pro"} pass runs until ${m.until}.\n\nIt was paid once. Nothing renews and there is nothing to cancel.`,
		};
	}
	return {
		subject: "Your Propelo account is deleted",
		text: "Your account and everything Propelo's servers held about it are deleted.\n\nThe jobs and answers in the app are on your own computer. Delete them there, in Settings.",
	};
}

/** False until the owner has entered the Resend key. Until then nobody is asked for an email address we could do nothing with. */
export const mailIsOn = (): boolean => env.RESEND_API_KEY.startsWith("re_");

export async function send(m: Mail): Promise<void> {
	const { subject, text } = write(m);
	const r = await fetch("https://api.resend.com/emails", {
		method: "POST",
		// The same key on every try: a send that worked but wasn't confirmed is not sent twice.
		headers: {
			Authorization: `Bearer ${env.RESEND_API_KEY}`,
			"Content-Type": "application/json",
			"Idempotency-Key": m.id,
		},
		body: JSON.stringify({ from: env.MAIL_FROM, to: [m.to], subject, text }),
	});
	await r.body?.cancel();
	if (!r.ok) {
		throw new Error(`mail service answered ${r.status}`);
	}
}

export async function deliver(batch: MessageBatch<Mail>): Promise<void> {
	for (const msg of batch.messages) {
		try {
			await send(msg.body);
			msg.ack();
		} catch (error) {
			log("mail-failed", {
				kind: msg.body.kind,
				attempt: msg.attempts,
				why: error instanceof Error ? error.message : "unknown",
			});
			msg.retry();
		}
	}
}
