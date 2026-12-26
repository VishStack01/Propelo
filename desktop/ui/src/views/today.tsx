import { Button } from "@/components/ui/button"
import { Icon } from "@/components/ui/icon"
import { Head, LinkButton, Nothing } from "@/app/bits"
import { Face } from "@/app/crew"
import { act, go, useApp } from "@/lib/store"
import { cn } from "@/lib/utils"


export function TodayView() {
  const t = useApp(s => s.today), applied = useApp(s => s.hunt?.counts.applied || 0)
  if (!t) return null
  const date = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })
  return (
    <>
      <Head title="Today" sub={date} />
      <div className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto px-7 pb-8 max-[720px]:px-4">
        {t.visa ? <Visa {...t.visa} /> : null}
        {t.items.length ? (
          <ul className="flex max-w-[860px] flex-col" aria-label="Waiting for you">
            {t.items.map((i, n) => n === 0 ? (
              <li key={i.id} data-item={i.id} className="board mb-3 flex items-end gap-4 rounded-[20px] px-6 py-6 max-[720px]:flex-wrap max-[720px]:px-4">
                <Face bot={i.bot} full className="-mb-6 h-32 w-28 max-[720px]:hidden" />
                <div className="bubble tail flex w-full! min-w-0 flex-1 flex-wrap items-center gap-x-5 gap-y-3 px-5! py-4!">
                  <div className="min-w-0 flex-1 basis-[260px]"><div className="text-[13px] font-semibold text-quiet">{i.name}</div><div className="title text-[24px] leading-tight font-bold text-balance">{i.title}</div><div className="mt-1 text-[15.5px]">{i.text}</div></div>
                  <div className="flex flex-wrap items-center gap-2">{i.acts.map(a => <Button key={a.label} size={a.main ? "lg" : "default"} variant={a.main ? "default" : "outline"} onClick={() => void act(a)}>{a.label}</Button>)}</div>
                </div>
              </li>
            ) : (
              <li key={i.id} data-item={i.id} className="flex items-center gap-4 border-t border-line py-4 [&:nth-child(2)]:border-t-0 max-[720px]:flex-wrap">
                <Face bot={i.bot} className="size-13" />
                <div className="min-w-0 flex-1 basis-[240px]">
                  <div className="text-[13px] text-quiet">{i.name}</div>
                  <div className="text-[16.5px] leading-snug font-semibold">{i.title}</div>
                  <div className="text-[14.5px] text-quiet">{i.text}</div>
                </div>
                <div className="flex flex-wrap items-center gap-2 max-[720px]:pl-17">{i.acts.map(a => <Button key={a.label} variant={a.main ? "bot" : "outline"} onClick={() => void act(a)}>{a.label}</Button>)}</div>
              </li>
            ))}
          </ul>
        ) : (
          <Nothing face={<Face bot="guide" full className="h-40 w-36" />} title="Nothing is waiting for you" actions={<Button variant="outline" onClick={() => go("team")}>Ask the team for something</Button>}>
            {applied ? `You have ${applied} application${applied === 1 ? "" : "s"} out. When a follow-up is due, it will be here.` : "New jobs and reminders appear here as they come."}
          </Nothing>
        )}
      </div>
    </>
  )
}

function Visa({ days, label, tone, total }: { days: number; label: string; tone: string; total: number | null }) {
  const hurry = tone === "urgent" || tone === "over"
  return (
    <div className={cn("flex max-w-[860px] flex-wrap items-center gap-x-4 gap-y-1 rounded-[12px] px-5 py-3.5", hurry ? "bg-bad-soft" : "bg-paper-shade")} data-slot="visa">
      <Icon name="calendar" size={22} className={hurry ? "text-bad" : undefined} />
      <div className="min-w-0 flex-1"><b className="text-[19px] font-bold tabular-nums">{days}</b> <span className="text-[15.5px]">{label}{total ? ` of ${total}` : ""}</span></div>
      <LinkButton onClick={() => go("team", { bot: "guide", task: "dates" })}>See my dates</LinkButton>
    </div>
  )
}
