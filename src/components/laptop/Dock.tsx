import type { KeyboardEvent, ReactNode, RefObject } from "react"
import { ArrowLeft, BookOpen, Music, Volume2, VolumeX } from "lucide-react"
import { player, usePlayer } from "@/lib/player"
import { cn } from "@/lib/utils"
import type { LaptopTab } from "./LaptopScreen"

type Props = {
  id: string
  tab: LaptopTab
  tabRefs: RefObject<Partial<Record<LaptopTab, HTMLButtonElement | null>>>
  onKeyDown(e: KeyboardEvent): void
  onTab(tab: LaptopTab): void
  onBack?(): void
}

const item =
  "relative flex h-[3.25rem] w-[4.25rem] flex-col items-center justify-center gap-[3px] rounded-full text-[11px] font-medium leading-none text-[#1e1a16]/70 transition-[color,scale] duration-200 active:scale-92 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[#1e1a16] motion-reduce:transition-none [&_svg]:size-[21px]"

const tabs: { id: LaptopTab; label: string; icon: ReactNode }[] = [
  { id: "writing", label: "Blog", icon: <BookOpen aria-hidden strokeWidth={1.9} /> },
  { id: "music", label: "Music", icon: <Music aria-hidden strokeWidth={1.9} /> },
]

export function Dock({ id, tab, tabRefs, onKeyDown, onTab, onBack }: Props) {
  const { muted } = usePlayer()

  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-[calc(0.875rem+env(safe-area-inset-bottom))] z-10 flex justify-center">
      <div className="pointer-events-auto flex rounded-full border border-white/70 bg-[#fbf9f6]/75 p-1 shadow-[0_12px_32px_rgb(30_22_16/0.2),0_1px_4px_rgb(30_22_16/0.14)] backdrop-blur-2xl backdrop-saturate-[1.8]">
        {onBack ? (
          <button type="button" aria-label="Back to the desk" onClick={onBack} className={item}>
            <ArrowLeft aria-hidden strokeWidth={1.9} />
            Desk
          </button>
        ) : null}
        <div role="tablist" aria-label="Laptop pages" onKeyDown={onKeyDown} className="relative flex">
          <span
            aria-hidden
            className={cn(
              "absolute inset-y-0 left-0 w-[4.25rem] rounded-full bg-[#1e1a16]/10 transition-transform duration-300 ease-[cubic-bezier(0.3,0.9,0.3,1)] motion-reduce:transition-none",
              tab === "music" && "translate-x-full",
            )}
          />
          {tabs.map(({ id: tabId, label, icon }) => (
            <button
              key={tabId}
              ref={(el) => {
                tabRefs.current[tabId] = el
              }}
              type="button"
              role="tab"
              id={`${id}-tab-${tabId}`}
              aria-controls={`${id}-panel-${tabId}`}
              aria-selected={tab === tabId}
              tabIndex={tab === tabId ? 0 : -1}
              onClick={() => onTab(tabId)}
              className={cn(item, tab === tabId && "font-semibold text-[#1e1a16]")}
            >
              {icon}
              {label}
            </button>
          ))}
        </div>
        <button type="button" aria-label="Sound" aria-pressed={!muted} onClick={() => player.setMuted(!muted)} className={item}>
          {muted ? <VolumeX aria-hidden strokeWidth={1.9} /> : <Volume2 aria-hidden strokeWidth={1.9} />}
          {muted ? "Muted" : "Sound"}
        </button>
      </div>
    </div>
  )
}
