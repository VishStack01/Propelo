import analyst from "@/assets/crew/analyst.svg"
import builder from "@/assets/crew/builder.svg"
import coach from "@/assets/crew/coach.svg"
import gatekeeper from "@/assets/crew/gatekeeper.svg"
import guide from "@/assets/crew/guide.svg"
import networker from "@/assets/crew/networker.svg"
import researcher from "@/assets/crew/researcher.svg"
import scout from "@/assets/crew/scout.svg"
import tailor from "@/assets/crew/tailor.svg"
import tracker from "@/assets/crew/tracker.svg"
import { cn } from "@/lib/utils"

const FACES: Record<string, string> = { analyst, builder, coach, gatekeeper, guide, networker, researcher, scout, tailor, tracker }
/* The paper behind each person. The drawings are ink on pale paper, so it stays pale in the dark theme too. */
const PAPER: Record<string, string> = { yellow: "bg-[#fcf15c]", pink: "bg-[#ffc2dc]", lav: "bg-[#d9d5ff]", orange: "bg-[#ffb08c]" }
const COLOUR: Record<string, string> = { gatekeeper: "yellow", builder: "lav", scout: "yellow", researcher: "orange", tailor: "lav", networker: "pink", tracker: "yellow", coach: "lav", analyst: "pink", guide: "lav" }

const LIGHT: Record<string, string> = { yellow: "#f5e23a", pink: "#ff85ba", lav: "#9c90ff", orange: "#ff9a6b" }
/** The colour a helper lights things up with. */
export const lightOf = (bot: string) => LIGHT[COLOUR[bot]] || LIGHT.lav

/** So that a face is there the moment its bot takes over. */
export const fetchFaces = () => { for (const f of Object.values(FACES)) new Image().src = f }

/** A bot's portrait. Decorative: its name is always written beside it. */
export function Face({ bot, className, full, round }: { bot: string; className?: string; full?: boolean; round?: boolean }) {
  return (
    <span aria-hidden className={cn("relative block shrink-0 overflow-hidden", round ? "rounded-full" : "rounded-[10px]", PAPER[COLOUR[bot]] || PAPER.lav, className)}>
      <img src={FACES[bot]} alt="" draggable={false} className={cn("absolute max-w-none", full ? "bottom-0 left-1/2 h-[94%] -translate-x-1/2" : round ? "top-[11%] left-[46%] w-[122%] -translate-x-1/2" : "top-[6%] left-1/2 w-[150%] -translate-x-1/2")} />
    </span>
  )
}
