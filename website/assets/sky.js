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
		new IntersectionObserver(([e]) => { on = e.isIntersecting; go(); }).observe(box);
		document.addEventListener("visibilitychange", go); calm.addEventListener("change", go);
		return { fit, pause(p) { paused = p; go(); } };
	}
	function stars(n, seed) { const r = random(seed); return Array.from({ length: n }, () => ({ x: r(), y: r(), s: 0.5 + r() ** 3 * 1.5, p: r() * TAU, v: 0.5 + r() * 1.3, z: 0.3 + r() * 0.7 })); }
	function drawStars(c, w, h, t, list, dx, dy, fade) {
		c.fillStyle = "#fff";
		for (const s of list) {
			const a = (0.28 + 0.62 * (0.5 + 0.5 * Math.sin(s.p + t * s.v))) * Math.max(0, 1 - s.y * fade);
			if (a < 0.02) continue;
			c.globalAlpha = a; c.beginPath(); c.arc(s.x * w + dx * s.z, s.y * h + dy * s.z, s.s, 0, TAU); c.fill();
		}
		c.globalAlpha = 1;
	}

	const map = document.querySelector("#sky-map"), core = document.querySelector("#core"), section = map.parentElement;
	const hub = { id: "core", el: core, x: 0, y: 0, fx: 0, fy: 0, lit: 0 };
	const nodes = [...map.querySelectorAll(".star")].map((el, i) => ({ id: el.id, el, i, way: el.closest(".group").dataset.way, lit: 0.5, p: i * 1.7, x: 0, y: 0, fx: 0, fy: 0 }));
	const heads = [...map.querySelectorAll("h3")], by = new Map([hub, ...nodes].map((n) => [n.id, n])), many = stars(190, 11).filter((s) => !(s.y < 0.23 && Math.abs(s.x - 0.5) < 0.32)), near = { x: 0, y: 0, tx: 0, ty: 0 };
	let links = [], lights = [], due = 0, off = { x: 0, y: 0 };
	map.classList.add("up");

	function place() {
		const W = map.clientWidth, H = map.clientHeight, small = W < 720, a = map.getBoundingClientRect(), b = section.getBoundingClientRect();
		off = { x: a.left - b.left, y: a.top - b.top };
		hub.x = W / 2; hub.y = H * (small ? 0.445 : 0.5); hub.r = core.offsetWidth / 2;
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
		const parent = (n) => { let p = by.get(n.el.dataset.to); while (p !== hub && !p.on) p = by.get(p.el.dataset.to); return p; };
		links = nodes.filter((n) => n.on).map((n) => {
			const to = parent(n), dx = to.x - n.x, dy = to.y - n.y, bend = n.i % 2 ? 0.09 : -0.09;
			n.next = to;
			return (n.link = { a: n, b: to, cx: (n.x + to.x) / 2 - dy * bend, cy: (n.y + to.y) / 2 + dx * bend, len: Math.hypot(dx, dy) });
		});
		lights = [];
	}
	const spot = (l, t) => {
		const u = 1 - t, ax = l.a.x + l.a.fx, ay = l.a.y + l.a.fy, bx = l.b.x + l.b.fx, by2 = l.b.y + l.b.fy;
		return [u * u * ax + 2 * u * t * l.cx + t * t * bx, u * u * ay + 2 * u * t * l.cy + t * t * by2];
	};
	/** Puts every element where it belongs this instant: a slow float, and a slight lean towards the pointer. */
	function settle(t) {
		const f = calm.matches ? 0 : 1;
		for (const n of nodes) {
			if (!n.on) continue;
			n.fx = f * Math.sin(t * 0.7 + n.p) * 3 + near.x * 5; n.fy = f * Math.cos(t * 0.55 + n.p * 1.3) * 4 + near.y * 4;
			n.el.style.transform = `translate3d(${(n.x - n.w / 2 + n.fx).toFixed(2)}px, ${(n.y - n.top + n.fy).toFixed(2)}px, 0)`;
		}
		hub.fx = near.x * 8; hub.fy = f * Math.sin(t * 1.1) * 7 + near.y * 6;
		core.style.transform = `translate3d(${(hub.x - hub.r + hub.fx).toFixed(2)}px, ${(hub.y - hub.r + hub.fy).toFixed(2)}px, 0) rotate(${(f * Math.sin(t * 0.8) * 3).toFixed(2)}deg) scale(${(1 + hub.lit * 0.05).toFixed(3)})`;
	}
	const send = (n, out) => { const path = []; for (let x = n; x !== hub; x = x.next) path.push(x.link); lights.push({ path: out ? path.reverse() : path, out, i: 0, d: 0, trail: [] }); };
	function draw(c, w, h, t, dt) {
		near.x += (near.tx - near.x) * Math.min(1, dt * 3); near.y += (near.ty - near.y) * Math.min(1, dt * 3);
		settle(t);
		c.clearRect(0, 0, w, h); drawStars(c, w, h, t, many, near.x * 14, near.y * 14, 0);
		c.save(); c.translate(off.x, off.y);
		c.lineWidth = 1.4; c.setLineDash([7, 8]); c.lineDashOffset = -t * 5;
		for (const l of links) { c.strokeStyle = `rgb(201 194 240 / ${(0.26 + 0.2 * Math.min(l.a.lit, 1)).toFixed(3)})`; c.beginPath(); c.moveTo(l.a.x + l.a.fx, l.a.y + l.a.fy); c.quadraticCurveTo(l.cx, l.cy, l.b.x + l.b.fx, l.b.y + l.b.fy); c.stroke(); }
		c.setLineDash([]);
		due -= dt;
		if (dt && due <= 0) {
			const n = pickOne(nodes.filter((x) => x.on && x.way === "in" && !links.some((l) => l.b === x)));
			if (n) { send(n, false); n.lit = 1; }
			due = 0.42 + Math.random() * 0.5;
		}
		for (const p of lights) {
			const l = p.path[p.i]; p.d += dt * 175;
			const k = Math.min(1, p.d / l.len), [x, y] = spot(l, p.out ? 1 - k : k);
			p.trail.unshift([x, y]); p.trail.length = Math.min(p.trail.length, 24);
			c.fillStyle = p.out ? "#ffc2dc" : "#fcf15c";
			for (let i = 3; i < p.trail.length; i += 3) { c.globalAlpha = 0.6 * (1 - i / 25); c.beginPath(); c.arc(p.trail[i][0], p.trail[i][1], 2.6 * (1 - i / 32), 0, TAU); c.fill(); }
			c.globalAlpha = 0.22; c.beginPath(); c.arc(x, y, 10, 0, TAU); c.fill(); c.globalAlpha = 1; c.beginPath(); c.arc(x, y, 3.6, 0, TAU); c.fill();
			if (k < 1) continue;
			(p.out ? l.a : l.b).lit = 1; p.i++; p.d = 0;
			if (p.i === p.path.length) { p.done = true; if (!p.out && Math.random() < 0.55) { const n = pickOne(nodes.filter((x2) => x2.on && x2.way === "out")); if (n) due = Math.max(due, 0.2), p.then = n; } }
		}
		const next = lights.filter((p) => p.then); lights = lights.filter((p) => !p.done); for (const p of next) send(p.then, true);
		c.restore();
		for (const n of [hub, ...nodes]) {
			const rest = n === hub ? 0 : 0.42 + 0.22 * Math.sin(t * 0.9 + n.p); n.lit += (rest - n.lit) * Math.min(1, dt * 1.7);
			const v = calm.matches ? "0.8" : n.lit.toFixed(2);
			if (v !== n.said) { n.el.style.setProperty("--lit", v); n.said = v; }
		}
	}
	const sky = air(document.querySelector("#sky-air"), place, draw);
	const late = stars(130, 29).filter((s) => Math.abs(s.x - 0.5) > 0.27 || s.y < 0.14); air(document.querySelector("#dusk-air"), () => {}, (c, w, h, t) => { c.clearRect(0, 0, w, h); drawStars(c, w, h, t, late, 0, 0, 1.9); });
	document.fonts?.ready.then(sky.fit);
	section.addEventListener("pointermove", (e) => { if (e.pointerType !== "mouse") return; const b = section.getBoundingClientRect(); near.tx = ((e.clientX - b.left) / b.width - 0.5) * 2; near.ty = ((e.clientY - b.top) / b.height - 0.5) * 2; });
	section.addEventListener("pointerleave", () => { near.tx = near.ty = 0; });
	const hush = document.querySelector("#hush"); hush.hidden = calm.matches; let quiet = false;
	hush.onclick = () => { quiet = !quiet; sky.pause(quiet); hush.textContent = quiet ? "Play the motion" : "Pause the motion"; };
}
