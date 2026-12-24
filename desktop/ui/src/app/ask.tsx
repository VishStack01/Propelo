/* One dialog for the few moments that need an answer: a new name, or a yes to something that can't be undone. */
import * as React from "react"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"

interface Ask { title: string; text: string; ok: string; value?: string; danger?: boolean }
let open: ((a: Ask) => Promise<string | null>) | null = null
/** "" means yes when nothing was asked for in words; null means no. */
export const ask = (a: Ask) => (open ? open(a) : Promise.resolve(null))

export function AskHost() {
  const [a, set] = React.useState<Ask | null>(null)
  const [value, setValue] = React.useState("")
  const done = React.useRef<(v: string | null) => void>(() => {})
  React.useEffect(() => { open = q => { set(q); setValue(q.value ?? ""); return new Promise(r => { done.current = r }) }; return () => { open = null } }, [])
  const close = (v: string | null) => { set(null); done.current(v); done.current = () => {} }
  return (
    <Dialog open={!!a} onOpenChange={o => { if (!o) close(null) }}>
      {a ? (
        <DialogContent className="sm:max-w-[430px]" showCloseButton={false}>
          <form onSubmit={e => { e.preventDefault(); close(value.trim()) }} className="contents">
            <DialogHeader><DialogTitle>{a.title}</DialogTitle><DialogDescription>{a.text}</DialogDescription></DialogHeader>
            {a.value !== undefined ? <Input aria-label="New name" value={value} onChange={e => setValue(e.target.value)} autoFocus maxLength={120} /> : null}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => close(null)}>Cancel</Button>
              <Button type="submit" variant={a.danger ? "destructive" : "default"} autoFocus={a.value === undefined}>{a.ok}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      ) : null}
    </Dialog>
  )
}
