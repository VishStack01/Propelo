/* Propelo's AI. The app asks here, never the AI company itself, so the key stays with us and nobody needs their own.
   Two kinds of work, each with its own model: the steps of a task, and writing that goes out under the person's name.
   What a person may use depends on their plan, and is counted as what it cost us. Everyone together has a ceiling for
   the month. Nothing that is sent or comes back is kept or logged: only the count. */
import { env } from "cloudflare:workers";
import { planOf } from "./passes.ts";
import { log, Refusal } from "./util.ts";

const KINDS = ["propelo-steps", "propelo-writing"] as const;
type Kind = (typeof KINDS)[number];
const MILLION = 1_000_000;
const BIGGEST = 200_000; // characters in one request: far under the size at which the cheaper model costs five times as much
const LONGEST = 4096; // tokens in one answer
const dollars = (text: string): number => Math.round(Number(text) * MILLION) || 0;
/** "0.10/0.50": dollars for a million tokens in and out. The same numbers are millionths of a dollar for one token. */
const price = (kind: Kind): { in: number; out: number } => {
	const [a, b] = (kind === "propelo-steps" ? env.AI_PRICE_STEPS : env.AI_PRICE_WRITING).split("/");
	return { in: Number(a) || 0, out: Number(b) || 0 };
};
const month = (): string => new Date().toISOString().slice(0, 7);

export const isOn = (): boolean => {
	const mode: string = env.AI_MODE;
	return mode === "on" && Boolean(env.ANTHROPIC_API_KEY);
};

export interface Share {
	on: boolean;
	used: number; // hundredths of what the plan allows, 0 to 100
	left: boolean;
	renews: boolean; // false: what comes free is given once
}
interface Room {
	period: string;
	limit: number;
	used: number;
	everyone: number;
	renews: boolean;
}
async function room(user: string): Promise<Room> {
	const { plan } = await planOf(user);
	const period = plan === "free" ? "free" : month();
	const limit = dollars(plan === "free" ? env.AI_FREE : plan === "pro" ? env.AI_PRO : env.AI_ULTRA);
	const { results } = await env.DB.prepare(
		"SELECT user_id AS who, micro FROM ai_use WHERE (user_id = ? AND period = ?) OR (user_id = '*' AND period = ?)",
	)
		.bind(user, period, month())
		.all<{ who: string; micro: number }>();
	const of = (who: string): number => results.find((r) => r.who === who)?.micro ?? 0;
	return { period, limit, used: of(user), everyone: of("*"), renews: plan !== "free" };
}
export async function of(user: string): Promise<Share> {
	const r = await room(user);
	return {
		on: isOn(),
		used: r.limit ? Math.min(100, Math.floor((r.used * 100) / r.limit)) : 100,
		left: r.used < r.limit && r.everyone < dollars(env.AI_MONTH_CAP),
		renews: r.renews,
	};
}
async function count(user: string, period: string, micro: number, call: 0 | 1): Promise<void> {
	const add =
		"INSERT INTO ai_use (user_id, period, micro, calls) VALUES (?, ?, ?, ?) ON CONFLICT (user_id, period) DO UPDATE SET micro = micro + excluded.micro, calls = calls + excluded.calls";
	await env.DB.batch([
		env.DB.prepare(add).bind(user, period, micro, call),
		env.DB.prepare(add).bind("*", month(), micro, call),
	]);
}
/** Anything JSON can hold. What comes from outside is read into this before any part of it is used. */
type Json = null | boolean | number | string | Array<Json> | { [key: string]: Json };
const json = (v: unknown): Json => {
	if (v === null || typeof v === "boolean" || typeof v === "number" || typeof v === "string") {
		return v;
	}
	if (Array.isArray(v)) {
		return v.map(json);
	}
	return typeof v === "object"
		? Object.fromEntries(Object.entries(v).map(([k, x]): [string, Json] => [k, json(x)]))
		: null;
};
/** One named part, if it has one. */
const at = (o: Json | undefined, key: string): Json | undefined =>
	typeof o === "object" && o !== null && !Array.isArray(o) ? o[key] : undefined;
const num = (v: Json | undefined): number => (typeof v === "number" && v > 0 ? v : 0);
const tokensIn = (usage: Json | undefined): number =>
	num(at(usage, "input_tokens")) +
	num(at(usage, "cache_creation_input_tokens")) +
	num(at(usage, "cache_read_input_tokens"));
interface Passed {
	model: string;
	max_tokens: number;
	messages?: Json;
	system?: Json;
	tools?: Json;
	tool_choice?: Json;
	stream?: Json;
}

/** One question to the AI for this person, passed on with our key. The answer comes back as the AI company sent it. */
export async function relay(user: string, text: string): Promise<Response> {
	if (!isOn()) {
		throw new Refusal(503, "Propelo's AI isn't open yet.");
	}
	if (text.length > BIGGEST) {
		throw new Refusal(413, "That is too much to send to the AI in one go.");
	}
	let asked: Json;
	try {
		asked = json(JSON.parse(text));
	} catch {
		throw new Refusal(400, "Send JSON.");
	}
	const kind = KINDS.find((k) => k === at(asked, "model"));
	if (!kind || !Array.isArray(at(asked, "messages"))) {
		throw new Refusal(400, "That isn't a question Propelo's AI can take.");
	}
	const r = await room(user);
	if (r.used >= r.limit) {
		throw new Refusal(
			402,
			r.renews
				? "You've used this month's AI. It comes back on the 1st."
				: "You've used the AI that comes free. A pass gives you more every month.",
		);
	}
	if (r.everyone >= dollars(env.AI_MONTH_CAP)) {
		log("ai-ceiling", { month: month() });
		throw new Refusal(503, "Propelo's AI is resting until next month. Nothing you did is lost.");
	}
	const cost = price(kind);
	const body: Passed = {
		model: kind === "propelo-steps" ? env.AI_MODEL_STEPS : env.AI_MODEL_WRITING,
		max_tokens: Math.min(num(at(asked, "max_tokens")) || 1024, LONGEST),
		messages: at(asked, "messages"),
		system: at(asked, "system"),
		tools: at(asked, "tools"),
		tool_choice: at(asked, "tool_choice"),
		stream: at(asked, "stream"),
	};
	const answer = await fetch("https://api.anthropic.com/v1/messages", {
		method: "POST",
		headers: {
			"x-api-key": env.ANTHROPIC_API_KEY,
			"anthropic-version": "2023-06-01",
			"content-type": "application/json",
		},
		body: JSON.stringify(body),
	});
	if (!answer.ok || !answer.body) {
		log("ai-refused", { status: answer.status, kind });
		await answer.body?.cancel();
		throw new Refusal(
			answer.status === 429 || answer.status >= 500 ? 503 : 502,
			answer.status === 429 || answer.status >= 500
				? "The AI is busy. Try again in a minute."
				: "The AI couldn't take that. Nothing was counted.",
		);
	}
	if (body.stream !== true) {
		const got = json(await answer.json());
		const usage = at(got, "usage");
		const micro = Math.ceil(tokensIn(usage) * cost.in + num(at(usage, "output_tokens")) * cost.out);
		await count(user, r.period, micro, 1);
		return Response.json(got);
	}
	// A streamed answer is passed on as it arrives. What went in is counted as soon as it is known, what came out at the end.
	const read = new TextDecoder();
	let rest = "";
	let out = 0;
	const see = async (line: string): Promise<void> => {
		if (!line.startsWith("data:")) {
			return;
		}
		let e: Json;
		try {
			e = json(JSON.parse(line.slice(5)));
		} catch {
			return;
		}
		if (at(e, "type") === "message_start") {
			await count(user, r.period, Math.ceil(tokensIn(at(at(e, "message"), "usage")) * cost.in), 1);
		} else if (at(e, "type") === "message_delta") {
			out = num(at(at(e, "usage"), "output_tokens")) || out;
		}
	};
	const through = new TransformStream<Uint8Array, Uint8Array>({
		async transform(chunk, to) {
			to.enqueue(chunk);
			const lines = (rest + read.decode(chunk, { stream: true })).split("\n");
			rest = lines.pop() ?? "";
			for (const l of lines) {
				await see(l);
			}
		},
		async flush() {
			await see(rest);
			await count(user, r.period, Math.ceil(out * cost.out), 0);
		},
	});
	return new Response(answer.body.pipeThrough(through), {
		headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store" },
	});
}
