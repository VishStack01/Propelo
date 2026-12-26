export const num = (n: unknown) => Number(n || 0).toLocaleString()
export const day = (iso?: string) => { const d = new Date(iso || ""); return isNaN(+d) ? "" : d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) }
export const clock = (iso?: string) => { const d = new Date(iso || ""); return isNaN(+d) ? "" : d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) }
export const ago = (iso?: string) => { const d = Math.floor((Date.now() - +new Date(iso || "")) / 864e5); return isNaN(d) ? "" : d <= 0 ? "Posted today" : d === 1 ? "Posted yesterday" : `Posted ${d} days ago` }
export const mac = /Mac/.test(navigator.platform)
export const key = (k: string) => (mac ? "⌘" : "Ctrl ") + k

/** "the United Kingdom", but "Ireland": how a country is named in the middle of a sentence. */
export const inside = (country: string) => (/^(United|Netherlands|Czech Rep|Philippines|Bahamas|Maldives|Gambia|Dominican Rep)/.test(country) ? "the " : "") + country
