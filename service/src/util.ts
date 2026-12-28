const enc = new TextEncoder();
const hex = (b: ArrayBuffer): string =>
	[...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");

export const now = (): number => Date.now();
export const MINUTE = 60_000;
export const HOUR = 60 * MINUTE;
export const DAY = 24 * HOUR;

export function token(bytes = 32): string {
	return hex(crypto.getRandomValues(new Uint8Array(bytes)).buffer);
}
/** For long random values, which can't be guessed from their hash. */
export async function sha(text: string): Promise<string> {
	return hex(await crypto.subtle.digest("SHA-256", enc.encode(text)));
}
/** For short codes, which could be: without the secret, the hash says nothing. */
export async function keyed(secret: string, text: string): Promise<string> {
	const key = await crypto.subtle.importKey(
		"raw",
		enc.encode(secret),
		{ name: "HMAC", hash: "SHA-256" },
		false,
		["sign"],
	);
	return hex(await crypto.subtle.sign("HMAC", key, enc.encode(text)));
}
export function same(a: string, b: string): boolean {
	const x = enc.encode(a);
	const y = enc.encode(b);
	return x.byteLength === y.byteLength && crypto.subtle.timingSafeEqual(x, y);
}
/** Evenly spread picks from a list, without the bias of a plain remainder. */
export function pick(alphabet: string, length: number): string {
	const max = 256 - (256 % alphabet.length);
	let out = "";
	while (out.length < length) {
		for (const b of crypto.getRandomValues(new Uint8Array(length))) {
			if (b < max && out.length < length) {
				out += alphabet[b % alphabet.length];
			}
		}
	}
	return out;
}

/** A refusal whose words are written for the person reading them. */
export class Refusal extends Error {
	status: 400 | 401 | 402 | 403 | 404 | 409 | 413 | 429 | 502 | 503;
	constructor(status: Refusal["status"], message: string) {
		super(message);
		this.status = status;
	}
}
export function log(event: string, more: Record<string, string | number | boolean> = {}): void {
	console.log(JSON.stringify({ event, ...more }));
}
