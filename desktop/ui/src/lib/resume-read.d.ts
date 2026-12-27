export interface Imported {
  basics: { name?: string; headline?: string; email?: string; phone?: string; location?: string; links: string[] }
  skills?: string[]; summary?: string
  experience?: { title: string; company: string; location: string; start: string; end: string; bullets: string[] }[]
  education?: { degree: string; school: string; start: string; end: string; note: string }[]
  projects?: { name: string }[]
}
export function localImport(text: string): Imported
