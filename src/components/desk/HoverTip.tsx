import type { Ref } from "react"
import { cn } from "@/lib/utils"
import { bookOf, items, type ItemId } from "./items"

function nameOf(id: ItemId) {
  const { label, name } = items[id]
  return bookOf(id) ? `${label.split(",")[0]} review` : (name ?? label)
}

export function HoverTip({ ref, id }: { ref: Ref<HTMLDivElement>; id: ItemId | null }) {
  return (
    <div
      ref={ref}
      aria-hidden
      className={cn(
        "pointer-events-none absolute left-0 top-0 z-20 w-max max-w-72 rounded-lg bg-[#1a0f08] px-3 py-1.5 text-[15px] font-medium text-[#f3e3c8]",
        !id && "invisible",
      )}
    >
      {id ? nameOf(id) : null}
    </div>
  )
}
