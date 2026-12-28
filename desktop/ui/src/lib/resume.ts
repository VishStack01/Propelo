/* What a resume says, for the person to check. Nothing here is used until they press Continue on it. */
import { localImport } from "@/lib/resume-read"

export interface Facts { me: Record<string, string>; jobs: { title: string; company: string; start: string; end: string }[]; schools: { degree: string; school: string; end: string }[]; skills: string[]; projects: number; years: number | null; titles: string[]; place: string }

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
/** Months since year 0. A bare year counts as its middle, so 2020 to 2022 is two years. */
function month(s: string, today: Date): number | null {
  if (/present|current|now|ongoing/i.test(s)) return today.getFullYear() * 12 + today.getMonth()
  const y = s.match(/(19|20)\d{2}/); if (!y) return null
  const m = MONTHS.findIndex(x => s.toLowerCase().startsWith(x))
  return Number(y[0]) * 12 + (m < 0 ? 5 : m)
}
/** Years of work, counting a stretch with two jobs once. */
export function yearsOf(jobs: { start: string; end: string }[], today = new Date()): number | null {
  const spans = jobs.map(j => [month(j.start, today), month(j.end, today)]).filter((s): s is [number, number] => s[0] !== null && s[1] !== null && s[1] >= s[0]).sort((a, b) => a[0] - b[0])
  if (!spans.length) return null
  let all = 0, end = -1
  for (const [a, b] of spans) { all += Math.max(0, b - Math.max(a, end)); end = Math.max(end, b) }
  return Math.round(all / 6) / 2
}

const host = (u: string) => { try { return new URL(u).hostname.toLowerCase().replace(/^www\./, "") } catch { return "" } }
const proper = (s: string) => (s === s.toUpperCase() ? s.toLowerCase().replace(/(^|[\s'-])\p{L}/gu, c => c.toUpperCase()) : s)

export function factsOf(text: string): Facts {
  const r = localImport(text), b = r.basics, me: Record<string, string> = {}
  const name = proper((b.name || "").trim()).split(/\s+/).filter(Boolean)
  if (name.length > 1) { me.last_name = name[name.length - 1]; me.first_name = name.slice(0, -1).join(" ") }
  if (b.email) me.email = b.email.replace(/\.$/, "")
  if (b.phone) me.phone = b.phone
  for (const u of b.links) { const url = u.replace(/[).,]+$/, ""), at = host(url), k = at === "linkedin.com" ? "linkedin" : at === "github.com" ? "github" : "website"; me[k] ||= url }
  const jobs = (r.experience || []).filter(j => j.title || j.company), now = jobs.find(j => /present|current|now|ongoing/i.test(j.end))
  if (now) { if (now.title) me.job_title = now.title; if (now.company) me.company = now.company }
  const schools = (r.education || []).filter(e => e.degree || e.school)
  if (schools[0]) { if (schools[0].degree) me.degree = schools[0].degree; if (schools[0].school) me.college = schools[0].school; const y = schools[0].end.match(/(19|20)\d{2}/); if (y) me.graduation_year = y[0] }
  const titles = [...new Set(jobs.map(j => j.title.replace(/\s*\([^)]*\)/g, "").trim()).filter(t => t && t.length <= 50))].slice(0, 5)
  return { me, jobs, schools, skills: r.skills || [], projects: (r.projects || []).length, years: yearsOf(jobs), titles, place: b.location || "" }
}
