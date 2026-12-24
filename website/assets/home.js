/* The key on the home page. Nothing here is sent or stored. */
"use strict";
const $ = (s) => document.querySelector(s);

/* The helper, on this page: a tap on Command alone, or on the drawn key, brings it beside the pointer. What it answers here
   is an example, and it says so. In the app the answers are the person's own. */
function helper(real) {
	const box = $("#helper"), body = $("#helper-body"), windows = /Win/.test(navigator.platform), touch = matchMedia("(hover: none)").matches;
	// Command is the key. A Windows keyboard has none, so there the same thing is on Ctrl, and one line says so.
	const wakes = (key) => key === "Meta" || (windows && key === "Control");
	if (touch) $("#key-tip").textContent = "Go on, tap it. On a Mac it's one real key."; else if (windows) $("#key-tip").textContent = "On Windows it's the Ctrl key. Go on, tap it.";
	let at = null, back = null, turn = 0;
	const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
	const face = (bot, name) => { $("#helper-face").src = `assets/crew/${bot}.svg`; $("#helper-name").textContent = name; };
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
helper(Number(($('[data-stat="openings"]')?.textContent || "").replace(/\D/g, "")));
