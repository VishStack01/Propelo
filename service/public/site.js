/* The website's few moving parts: sign-in, the account, connecting the app, and visitor statistics only after a yes. */
"use strict";
const $ = (s) => document.querySelector(s);
const page = document.body.dataset.page;
const say = (text, tone = "") => {
	$("#say").textContent = text;
	$("#say").className = "say " + tone;
};
async function ask(method, path, body) {
	const r = await fetch("/api" + path, {
		method,
		headers: body ? { "Content-Type": "application/json" } : {},
		body: body ? JSON.stringify(body) : undefined,
	}).catch(() => null);
	const b = r ? await r.json().catch(() => ({})) : {};
	if (!r || !r.ok) {
		throw Object.assign(new Error(b.error || "No answer. Check your connection and try again."), {
			status: r ? r.status : 0,
		});
	}
	return b;
}
/** Runs what a button does: one at a time, and always says when it didn't work. */
const doing = (button, work) => async (e) => {
	e?.preventDefault();
	if (button.disabled) {
		return;
	}
	const was = button.textContent;
	button.disabled = true;
	if (button.dataset.busy) {
		button.textContent = button.dataset.busy;
	}
	try {
		await work();
	} catch (error) {
		say(error.message, "bad");
	}
	if (button.dataset.busy) {
		button.textContent = was;
	}
	button.disabled = false;
};
const day = (t) =>
	new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
const next = () => {
	const n = new URLSearchParams(location.search).get("next") || "";
	return /^\/link(\?code=[A-Za-z0-9-]{1,12})?$/.test(n) ? n : "/account";
};
const script = (src) =>
	new Promise((ok, no) => {
		const s = document.createElement("script");
		s.src = src;
		s.onload = ok;
		s.onerror = no;
		document.head.append(s);
	});

const pages = {
	home(config) {
		const pick = (test) => config.builds.filter(test).at(-1), exe = pick((b) => b.endsWith(".exe")), mac = pick((b) => b.endsWith(".dmg") && !/x64|intel/i.test(b)), intel = pick((b) => b.endsWith(".dmg") && /x64|intel/i.test(b));
		for (const a of document.querySelectorAll("[data-get]")) { const f = a.dataset.get === "win" ? exe : mac || intel; if (f) a.href = "/files/app/" + f; }
		if (mac && intel) { const a = document.createElement("a"); a.href = "/files/app/" + intel; a.textContent = "Older Mac with an Intel chip? Download this one."; $("#get-note").replaceChildren(a); $("#get-note").hidden = false; }
		if (!exe && !mac && !intel) {
			// Nothing to download yet: say so where the buttons are, and offer what does work today.
			for (const row of document.querySelectorAll(".get")) { const a = document.createElement("a"); a.className = "gel gel-pink gel-l"; a.href = "/jobs"; a.textContent = "Browse today's jobs"; row.replaceChildren(a); }
			$("#get-note").textContent = "The Mac and Windows apps are being tested and aren't out yet."; $("#get-note").hidden = false; $(".get-say").textContent = "The Mac and Windows apps are being tested and aren't out yet. The job list is open now.";
		}
	},
	signin(config) {
		if (config.signin === false) { $("#email-form").remove(); $("#code-form").remove(); $("#swap").remove(); $("#title").textContent = "Accounts aren't open yet"; $("#lede").textContent = "You don't need one. The job list and both checks work without it, and so will the app."; return; }
		let widget;
		script("https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit").then(
			() => {
				widget = window.turnstile.render("#turnstile", { sitekey: config.turnstile });
			},
			() =>
				say(
					"The check that you're a person didn't load. Turn off any blocker for this page, then reload it.",
					"bad",
				),
		);
		const first = $("#email-form"),
			second = $("#code-form"),
			title = $("#title").textContent,
			lede = $("#lede").textContent;
		first.onsubmit = doing(first.querySelector("button"), async () => {
			const token = window.turnstile?.getResponse(widget);
			if (!token) {
				return say("Wait a moment for the check above, then press the button again.", "bad");
			}
			try {
				const r = await ask("POST", "/signin", { email: $("#email").value, turnstile: token });
				first.hidden = true;
				second.hidden = false;
				$("#title").textContent = "Check your email";
				$("#lede").textContent = `${r.say} It works for 10 minutes.`;
				$("#swap").hidden = true;
				say("");
				$("#code").focus();
			} finally {
				window.turnstile.reset(widget);
			}
		});
		second.onsubmit = doing(second.querySelector("button"), async () => {
			await ask("POST", "/signin/check", { email: $("#email").value, code: $("#code").value });
			location.href = next();
		});
		$("#again").onclick = () => {
			second.hidden = true;
			first.hidden = false;
			$("#code").value = "";
			$("#title").textContent = title;
			$("#lede").textContent = lede;
			$("#swap").hidden = false;
			say("");
			$("#email").focus();
		};
	},
	async account() {
		const me = await ask("GET", "/me");
		$("#mail").textContent = me.email;
		$("#plan").textContent =
			me.plan === "free"
				? "Free. Finding jobs, visa checks and every helper are included."
				: `${me.plan === "ultra" ? "Ultra" : "Pro"}, until ${day(me.until)}. Nothing renews.`;
		for (const [plan, label] of [
			["pro", "Get Pro for 90 days"],
			["ultra", "Get Ultra for 90 days"],
		]) {
			if (me.onSale[plan]) {
				const b = document.createElement("button");
				b.className = "gel gel-pink";
				b.textContent = label;
				b.onclick = doing(b, async () => {
					location.href = (await ask("POST", "/checkout", { plan })).url;
				});
				$("#buy").append(b);
			}
		}
		$("#places").replaceChildren(
			...me.places.map((p) => {
				const li = document.createElement("li"),
					text = document.createElement("span");
				text.textContent = `${p.kind === "app" ? "The app on " + p.name : p.name}, ${p.here ? "this one" : "last used " + day(p.seen)}`;
				li.append(text);
				if (!p.here) {
					const b = document.createElement("button");
					b.className = "gel gel-s";
					b.textContent = "Sign out";
					b.setAttribute("aria-label", "Sign out " + p.name);
					b.onclick = doing(b, async () => {
						await ask("DELETE", "/me/places/" + p.id, {});
						li.remove();
						say("Signed out.", "good");
					});
					li.append(b);
				}
				return li;
			}),
		);
		if (new URLSearchParams(location.search).has("paid") && me.plan === "free") {
			say("Your payment is being confirmed. This usually takes under a minute. Reload to check.");
		}
		$("#out").onclick = doing($("#out"), async () => {
			await ask("POST", "/signout", {});
			location.href = "/";
		});
		$("#delete").onsubmit = doing($("#delete button"), async () => {
			await ask("DELETE", "/me", { email: $("#sure").value });
			document.querySelectorAll("main section").forEach((s) => s.remove());
			$("#mail").textContent = "";
			say(
				"Your account is deleted. What the app keeps is on your computer; delete it there, in Settings.",
				"good",
			);
		});
	},
	async link() {
		await ask("GET", "/me");
		const box = $("#link-code"),
			given = new URLSearchParams(location.search).get("code") || "";
		box.value = given;
		const find = doing($("#find button"), async () => {
			const { name } = await ask("POST", "/link/look", { code: box.value });
			$("#where").textContent = name;
			$("#shown").textContent = box.value.toUpperCase();
			$("#find").hidden = true;
			$("#sure").hidden = false;
			say("");
		});
		$("#find").onsubmit = find;
		if (given) {
			await find();
		}
		$("#yes").onclick = doing($("#yes"), async () => {
			await ask("POST", "/link/confirm", { code: box.value });
			$("#sure").hidden = true;
			say("Connected. You can close this page and go back to the app.", "good");
		});
	},
};

/* PostHog is asked for nothing, and told nothing, until the visitor says yes. A no is remembered and never asked again. */
function visits(key) {
	const remembered = () => {
		try {
			return localStorage.getItem("visits");
		} catch {
			return "no";
		}
	};
	const start = async () => {
		await script("https://eu-assets.i.posthog.com/static/array.js").catch(() => {});
		window.posthog?.init(key, {
			api_host: "https://eu.i.posthog.com",
			person_profiles: "never",
			autocapture: false,
			disable_session_recording: true,
			capture_pageview: true,
			persistence: "localStorage",
		});
	};
	if (!key || navigator.globalPrivacyControl || remembered() === "no") {
		return;
	}
	if (remembered() === "yes") {
		return void start();
	}
	const box = document.createElement("section");
	box.className = "consent";
	box.setAttribute("aria-label", "Visitor statistics");
	box.innerHTML =
		'<p>May we count your visit? It shows us which pages help. No ads, no recording, and the site works the same either way.</p><div class="row"><button class="gel" type="button">Yes</button><button class="gel" type="button">No</button></div>';
	const [yes, no] = box.querySelectorAll("button"),
		answer = (a) => {
			try {
				localStorage.setItem("visits", a);
			} catch {
				/* asked again next time */
			}
			box.remove();
			if (a === "yes") {
				void start();
			}
		};
	yes.onclick = () => answer("yes");
	no.onclick = () => answer("no");
	document.body.append(box);
}

/* The helper, on this page: a tap on Command alone, or on the drawn key, brings it beside the pointer. What it answers here
   is an example, and it says so. In the app the answers are the person's own. */
function helper(real) {
	const box = $("#helper"), body = $("#helper-body"), windows = /Win/.test(navigator.platform), touch = matchMedia("(hover: none)").matches;
	// Command is the key. A Windows keyboard has none, so there the same thing is on Ctrl, and one line says so.
	const wakes = (key) => key === "Meta" || (windows && key === "Control");
	if (touch) $("#key-tip").textContent = "Go on, tap it. On a Mac it's one real key."; else if (windows) $("#key-tip").textContent = "On Windows it's the Ctrl key. Go on, tap it.";
	let at = null, back = null, turn = 0;
	const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
	const face = (bot, name) => { $("#helper-face").src = `/crew/${bot}.svg`; $("#helper-name").textContent = name; };
	const wait = (ms) => new Promise((r) => setTimeout(r, ms));
	const DO = [
		["Find new jobs", "scout", "Scout", ["Starting…", real ? `Checking ${real.toLocaleString()} jobs…` : "Checking jobs…"], "6 new jobs fit", ["Data Analyst at Fernhill Analytics, offers sponsorship", "Product Data Analyst at Marlowe Health", "One looks like a scam. I marked it."]],
		["How long is my visa?", "gatekeeper", "Gatekeeper", ["Counting the days…"], "178 days left on your Graduate visa", ["You can work in most jobs, for any employer.", "To stay longer, switch to a Skilled Worker visa before it ends."]],
		["Check my resume", "builder", "Brain builder", ["Reading it the way hiring software does…"], "2 things to fix", ["Your phone number is in the header, where some systems miss it.", "Two lines say what you did but not what came of it."]],
		["What needs me today?", "guide", "Guide", ["Looking…"], "2 things for you", ["Did you apply to Bramble Retail?", "Follow up with Tidewater Energy. It has been 7 days."]],
	];
	function menu() { turn++; face("guide", "Guide"); $("#helper-ask").textContent = "What do you need?"; const pills = el("div", "", "pills"); for (const d of DO) { const b = el("button", d[0], "gel gel-lav gel-s"); b.type = "button"; b.onclick = () => run(d); pills.append(b); } body.replaceChildren(pills); }
	async function run([ask, bot, name, steps, title, lines]) {
		const mine = ++turn; face(bot, name); $("#helper-ask").textContent = ask;
		for (const s of steps) { body.replaceChildren(el("p", s, "working")); await wait(850); if (mine !== turn) return; }
		const out = el("div", "", "result"), ul = el("ul"); lines.forEach((l) => ul.append(el("li", l))); out.append(el("h3", title), ul);
		const again = el("button", "Ask something else", "gel gel-s"); again.type = "button"; again.onclick = () => { menu(); body.querySelector("button").focus(); };
		body.replaceChildren(out, el("p", "This is an example. In the app, the answers are about you.", "example"), again); again.focus({ preventScroll: true });
	}
	function show(x, y) {
		back = document.activeElement; menu(); box.hidden = false; const w = box.offsetWidth, h = Math.max(box.offsetHeight, 330);
		box.style.left = Math.max(12, Math.min(x + 14, innerWidth - w - 12)) + "px"; box.style.top = Math.max(12, Math.min(y + 14, innerHeight - h - 12)) + "px"; body.querySelector("button").focus({ preventScroll: true });
	}
	function hide() { if (box.hidden) return; turn++; box.hidden = true; if (back?.isConnected) back.focus({ preventScroll: true }); }
	const toggle = (x, y) => (box.hidden ? show(x, y) : hide());
	let pointer = [innerWidth / 2, innerHeight / 3]; addEventListener("pointermove", (e) => { pointer = [e.clientX, e.clientY]; }, { passive: true });
	addEventListener("keydown", (e) => { if (e.key === "Escape") return hide(); if (wakes(e.key) && !e.repeat && !e.shiftKey && !e.altKey) { at = performance.now(); $("#key").classList.add("down"); } else if (!wakes(e.key)) at = null; });
	addEventListener("keyup", (e) => { if (!wakes(e.key)) return; $("#key").classList.remove("down"); if (at && performance.now() - at < 350) toggle(...pointer); at = null; });
	addEventListener("pointerdown", (e) => { at = null; if (!box.hidden && !box.contains(e.target) && !$("#key").contains(e.target)) hide(); }); addEventListener("blur", () => { at = null; $("#key").classList.remove("down"); });
	$("#key").onclick = () => { const r = $("#key").getBoundingClientRect(); toggle(r.left + r.width * 0.3, r.top + r.height * 0.55); }; $("#helper-close").onclick = hide;
}
if (page === "home") {
	helper(0);
	fetch("/files/jobs/summary.json").then((r) => (r.ok ? r.json() : null)).then((s) => {
		if (!s?.openings) return; const n = (x) => { const b = document.createElement("b"); b.textContent = x.toLocaleString(); return b; };
		$("#live").append("Right now: ", n(s.openings), " open jobs from ", n(s.companies), " employers, last read ", new Date(s.generatedAt).toLocaleString(undefined, { weekday: "long", hour: "numeric", minute: "2-digit" }), "."); $("#live").hidden = false;
	}).catch(() => {});
}

ask("GET", "/config")
	.then(async (config) => {
		await pages[page]?.(config);
		visits(config.posthog);
	})
	.catch((error) => {
		if (error.status === 401)
			{location.href =
				"/signin" +
				(page === "link" ? "?next=" + encodeURIComponent("/link" + location.search) : "");}
		else if ($("#say")) {say(error.message, "bad");}
	});
