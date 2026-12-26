/* Files people download: the job file the app reads, and the app itself. Reading from R2 costs nothing per gigabyte. */
import { env } from "cloudflare:workers";
import { log, Refusal } from "./util.ts";

const JOBS = ["india.jsonl.gz", "summary.json"] as const;
const OPEN = /^(?:jobs\/(?:india\.jsonl\.gz|summary\.json)|app\/[\w.-]{1,80}\.(?:dmg|exe|json))$/;

export async function file(name: string, request: Request): Promise<Response> {
	if (!OPEN.test(name)) {
		throw new Refusal(404, "There is no such file.");
	}
	const bucket = env.FILES;
	if (!bucket) {
		return fromFeed(name);
	}
	const o = await bucket.get(name, { onlyIf: request.headers, range: request.headers });
	if (!o) {
		throw new Refusal(404, "There is no such file.");
	}
	const h = new Headers({
		ETag: o.httpEtag,
		"Accept-Ranges": "bytes",
		"Cache-Control": name.startsWith("jobs/") ? "public, max-age=300" : "public, max-age=3600",
		"X-Content-Type-Options": "nosniff",
	});
	o.writeHttpMetadata(h);
	if (!("body" in o)) {
		return new Response(null, { status: 304, headers: h });
	}
	const r =
		request.headers.has("range") && o.range && "offset" in o.range
			? { from: o.range.offset ?? 0, size: o.range.length ?? o.size - (o.range.offset ?? 0) }
			: null;
	h.set("Content-Length", String(r ? r.size : o.size));
	if (r) {
		h.set("Content-Range", `bytes ${r.from}-${r.from + r.size - 1}/${o.size}`);
	}
	return new Response(o.body, { status: r ? 206 : 200, headers: h });
}

/** While storage is off: the small summary is passed on, the large list is fetched from where it is published. */
async function fromFeed(name: string): Promise<Response> {
	if (name === "jobs/india.jsonl.gz") {
		return Response.redirect(`${env.JOB_FEED}/india.jsonl.gz`, 302);
	}
	if (name !== "jobs/summary.json") {
		throw new Refusal(404, "There is no such file.");
	}
	const r = await fetch(`${env.JOB_FEED}/summary.json`, {
		headers: { "User-Agent": "propelo" },
		cf: { cacheEverything: true, cacheTtl: 300 },
	});
	if (!r.ok) {
		await r.body?.cancel();
		throw new Refusal(502, "The job list can't be reached right now.");
	}
	return new Response(r.body, {
		headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=300" },
	});
}

/** Copies the newest job file here. The list of jobs goes first and its summary last, so a summary never describes a list that isn't there. */
export async function copyJobs(): Promise<string> {
	const bucket = env.FILES;
	if (!bucket) {
		return "off";
	}
	const latest = await fetch(`${env.JOB_FEED}/summary.json`, {
		headers: { "User-Agent": "propelo" },
	});
	if (!latest.ok) {
		throw new Error(`the job feed answered ${latest.status}`);
	}
	const text = await latest.text();
	const generatedAt = /"generatedAt"\s*:\s*"([0-9TZ:.+-]{10,40})"/.exec(text)?.[1];
	if (!generatedAt) {
		throw new Error("the job feed has no date");
	}
	const have = await bucket.head("jobs/summary.json");
	if (have?.customMetadata?.generatedAt === generatedAt) {
		return "same";
	}
	const list = await fetch(`${env.JOB_FEED}/${JOBS[0]}`, { headers: { "User-Agent": "propelo" } });
	const size = Number(list.headers.get("Content-Length") ?? 0);
	if (!list.ok || !list.body || !size) {
		throw new Error(`the job list answered ${list.status}`);
	}
	await bucket.put(`jobs/${JOBS[0]}`, list.body.pipeThrough(new FixedLengthStream(size)), {
		httpMetadata: { contentType: "application/gzip" },
		customMetadata: { generatedAt },
	});
	await bucket.put("jobs/summary.json", text, {
		httpMetadata: { contentType: "application/json" },
		customMetadata: { generatedAt },
	});
	log("jobs-copied", { generatedAt, size });
	return "copied";
}
