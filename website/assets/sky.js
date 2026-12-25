/* The sky on the home page. The names and faces are ordinary page elements; the stars, lines and moving lights are drawn on a
   canvas behind them. It runs only while it is on screen, and stands still for people who ask for less motion. */
"use strict";
{
	const calm = matchMedia("(prefers-reduced-motion: reduce)"), TAU = Math.PI * 2;
	const random = (seed) => () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
	const pickOne = (list) => list[Math.floor(Math.random() * list.length)];

	/** A canvas that fills its section, sharp on any screen, and a loop that sleeps when nobody can see it. */
	function air(canvas, resize, draw) {
		const c = canvas.getContext("2d"), box = canvas.parentElement;
		canvas.style.position = "absolute"; // it must never push the section it measures
		let w = 0, h = 0, on = false, frame = 0, last = 0, time = 0, paused = false;
		const fit = () => {
			const d = Math.min(devicePixelRatio || 1, 2);
			w = box.clientWidth; h = box.clientHeight; canvas.width = w * d; canvas.height = h * d;
			c.setTransform(d, 0, 0, d, 0, 0); resize(); draw(c, w, h, time, 0);
		};
		const tick = (now) => { const dt = Math.min(0.05, Math.max(0, now - last) / 1000); last = now; time += dt; draw(c, w, h, time, dt); frame = requestAnimationFrame(tick); };
		const go = () => { cancelAnimationFrame(frame); if (on && !paused && !calm.matches && !document.hidden) { last = performance.now(); frame = requestAnimationFrame(tick); } };
		new ResizeObserver(fit).observe(box);
		new IntersectionObserver((all) => { on = all.at(-1).isIntersecting; go(); }).observe(box);
		document.addEventListener("visibilitychange", go); calm.addEventListener("change", go);
		return { fit, pause(p) { paused = p; go(); } };
	}
	function stars(n, seed) { const r = random(seed); return Array.from({ length: n }, () => ({ x: r(), y: r(), s: 0.5 + r() ** 3 * 1.1, p: r() * TAU, v: 0.4 + r() * 0.9 })); }
	function drawStars(c, w, h, t, list) {
		c.fillStyle = "#fff";
		for (const s of list) {
			c.globalAlpha = 0.16 + 0.44 * (0.5 + 0.5 * Math.sin(s.p + t * s.v)); c.beginPath(); c.arc(s.x * w, s.y * h, s.s, 0, TAU); c.fill();
		}
		c.globalAlpha = 1;
	}

	const map = document.querySelector("#sky-map"), core = document.querySelector("#core"), section = map.parentElement;
	const hub = { id: "core", el: core, x: 0, y: 0, lit: 0 };
	const nodes = [...map.querySelectorAll(".star")].map((el, i) => ({ id: el.id, el, i, way: el.closest(".group").dataset.way, lit: 0, x: 0, y: 0 }));
	const heads = [...map.querySelectorAll("h3")], by = new Map([hub, ...nodes].map((n) => [n.id, n])), many = stars(150, 11).filter((s) => s.y > 0.27 || Math.abs(s.x - 0.5) > 0.42);
	let links = [], lights = [], due = 0, said = 0, off = { x: 0, y: 0 };
	const reading = document.querySelector("#reading"), name = (n) => n.el.dataset.say || n.el.querySelector("span").textContent;
	map.classList.add("up");

	function place() {
		const W = map.clientWidth, H = map.clientHeight, small = W < 720, a = map.getBoundingClientRect(), b = section.getBoundingClientRect();
		off = { x: a.left - b.left, y: a.top - b.top };
		hub.x = W / 2; hub.y = H * (small ? 0.45 : 0.5); hub.r = core.offsetWidth / 2;
		for (const n of nodes) {
			const d = n.el.dataset;
			n.on = !small || "mx" in d; n.el.classList.toggle("off", !n.on);
			if (!n.on) continue;
			n.x = (W * Number(small ? d.mx : d.x)) / 100; n.y = (H * Number(small ? d.my : d.y)) / 100;
			n.w = n.el.offsetWidth; n.top = n.el.firstElementChild.offsetHeight / 2;
		}
		for (const el of heads) {
			const d = el.dataset, x = small ? d.mx : d.x, y = small ? d.my : d.y;
			el.hidden = x === undefined;
			if (el.hidden) continue;
			const half = el.offsetWidth / 2, px = Math.max(half, Math.min(W - half, (W * x) / 100));
			el.style.transform = `translate(${px - half}px, ${(H * y) / 100 - el.offsetHeight / 2}px)`;
		}
		// A name that has no room on a phone hands its line on to the next one along the way.
		const parent = (n) => { let p = by.get((small && n.el.dataset.mto) || n.el.dataset.to); while (p !== hub && !p.on) p = by.get(p.el.dataset.to); return p; };
		links = nodes.filter((n) => n.on).map((n) => {
			const to = parent(n);
			n.next = to;
			const dx = to.x - n.x, dy = to.y - n.y, len = Math.hypot(dx, dy), steep = Math.abs(dy) > Math.abs(dx);
			// The line stops short of the picture, and of the name under it when it would run through that.
			const room = (x, down) => (x === hub ? hub.r + 12 : x.top + (steep && down ? 32 : 8));
			const from = room(n, dy > 0) / len, end = 1 - room(to, dy < 0) / len;
			return (n.link = { a: n, b: to, len, from: [n.x + dx * from, n.y + dy * from], end: [n.x + dx * end, n.y + dy * end] });
		});
		for (const n of nodes) { n.deep = 0; for (let x = n; x.on && x !== hub; x = x.next) n.deep++; }
		reading.style.top = `${hub.y + hub.r + 16}px`;
		lights = []; settle();
	}
	const spot = (l, k) => [l.a.x + (l.b.x - l.a.x) * k, l.a.y + (l.b.y - l.a.y) * k];
	/** The names stand still, so they can be read. Only the key moves: it dips each time a light reaches it. */
	function settle() {
		for (const n of nodes) if (n.on) n.el.style.transform = `translate(${Math.round(n.x - n.w / 2)}px, ${Math.round(n.y - n.top)}px)`;
	}
	const send = (n, out) => { const path = []; for (let x = n; x !== hub; x = x.next) path.push(x.link); lights.push({ path: out ? path.reverse() : path, out, i: 0, d: 0, trail: [] }); };
	function draw(c, w, h, t, dt) {
		const dip = 6 * hub.lit;
		core.style.transform = `translate(${hub.x - hub.r}px, ${(hub.y - hub.r - 6 + dip).toFixed(2)}px)`;
		c.clearRect(0, 0, w, h); drawStars(c, w, h, t, many);
		c.save(); c.translate(off.x, off.y);
		c.lineWidth = 1; c.setLineDash([4, 8]);
		// Connecting: the lines grow out from the key, and each name appears as its line gets there.
		const grown = (deep) => (calm.matches ? 1 : 1 - (1 - Math.max(0, Math.min(1, (t - 0.3 - (deep - 1) * 0.45) / 0.6))) ** 3);
		if (t < 4 || calm.matches) { for (const n of nodes) if (n.on) n.el.style.opacity = Math.max(0, grown(n.deep) * 3 - 2).toFixed(2); for (const el of heads) el.style.opacity = grown(3).toFixed(2); }
		for (const l of links) { c.strokeStyle = `rgb(228 224 244 / ${(0.22 + 0.2 * Math.min(l.a.lit, 1)).toFixed(3)})`; c.beginPath(); const g = grown(l.a.deep); if (!g) continue; c.moveTo(...l.end); c.lineTo(l.end[0] + (l.from[0] - l.end[0]) * g, l.end[1] + (l.from[1] - l.end[1]) * g); c.stroke(); }
		c.setLineDash([]);
		due -= dt;
		if (dt && due <= 0 && t > 2) {
			const n = pickOne(nodes.filter((x) => x.on && x.way === "in" && !links.some((l) => l.b === x)));
			if (n) { send(n, false); n.lit = 1; if (t - said > 1.5) { said = t; reading.textContent = "Reading " + name(n); } }
			due = 0.42 + Math.random() * 0.5;
		}
		for (const p of lights) {
			const l = p.path[p.i]; p.d += dt * 175;
			const k = Math.min(1, p.d / l.len), [x, y] = spot(l, p.out ? 1 - k : k);
			p.trail.unshift([x, y]); p.trail.length = Math.min(p.trail.length, 24);
			c.fillStyle = "#fcf15c";
			for (let i = 3; i < p.trail.length; i += 3) { c.globalAlpha = 0.6 * (1 - i / 25); c.beginPath(); c.arc(p.trail[i][0], p.trail[i][1], 2.6 * (1 - i / 32), 0, TAU); c.fill(); }
			c.globalAlpha = 1; c.beginPath(); c.arc(x, y, 4, 0, TAU); c.fill();
			if (k < 1) continue;
			(p.out ? l.a : l.b).lit = 1; p.i++; p.d = 0;
			if (p.i === p.path.length) { p.done = true; if (!p.out && Math.random() < 0.55) { const n = pickOne(nodes.filter((x2) => x2.on && x2.way === "out")); if (n) due = Math.max(due, 0.2), p.then = n; } }
		}
		const next = lights.filter((p) => p.then); lights = lights.filter((p) => !p.done); for (const p of next) send(p.then, true);
		c.restore();
		for (const n of [hub, ...nodes]) {
			n.lit += (0 - n.lit) * Math.min(1, dt * (n === hub ? 6 : 1.6));
			const v = calm.matches ? "0" : n.lit.toFixed(2);
			if (v !== n.said) { n.el.style.setProperty("--lit", v); n.said = v; }
		}
	}
	const sky = air(document.querySelector("#sky-air"), place, draw);
	document.fonts?.ready.then(sky.fit);
	const hush = document.querySelector("#hush"); hush.hidden = calm.matches; let quiet = false;
	hush.onclick = () => { quiet = !quiet; sky.pause(quiet); hush.textContent = quiet ? "Play the motion" : "Pause the motion"; };
}
