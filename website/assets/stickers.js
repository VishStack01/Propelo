/* Each sticker lands once, when it first comes into view. With Reduce Motion, or without this file, it is simply there. */
if (!matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
	const seen = new IntersectionObserver((all, watch) => {
		for (const one of all) {
			if (one.isIntersecting) {
				one.target.classList.add("land");
				watch.unobserve(one.target);
			}
		}
	}, { threshold: 0.6 });
	for (const sticker of document.querySelectorAll(".sticker")) seen.observe(sticker);
}
