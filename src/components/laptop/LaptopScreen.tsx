"use client"

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react"
import Image from "next/image"
import { JetBrains_Mono } from "next/font/google"
import {
  ArrowLeft,
  ArrowRight,
  Download,
  ExternalLink,
  Menu,
  Music,
  Puzzle,
  RotateCw,
  Settings2,
  ShieldCheck,
  Star,
  Volume2,
  X,
} from "lucide-react"
import { blogUrl } from "@/lib/blog"
import { usePlayer } from "@/lib/player"
import { cn } from "@/lib/utils"
import { Dock } from "./Dock"
import { MusicTab } from "./MusicTab"
import { WritingTab } from "./WritingTab"

export type LaptopTab = "writing" | "music"

type Props = {
  tab: LaptopTab
  path: string
  ready: boolean
  active: boolean
  compact: boolean
  onTab(tab: LaptopTab): void
  onPath(path: string): void
  onBack?(): void
}

const TABS = [
  { id: "writing", label: "The Lamboratory", Icon: null },
  { id: "music", label: "Listening to right now", Icon: Music },
] as const satisfies readonly { id: LaptopTab; label: string; Icon: typeof Music | null }[]

const mono = JetBrains_Mono({ preload: false, subsets: ["latin"] })

const toolButton =
  "grid size-8 shrink-0 place-items-center rounded-md text-[#efe9f7] transition-colors duration-150 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-[#d3b4ff] disabled:pointer-events-none disabled:opacity-40"

function Address({ url }: { url: string }) {
  if (!url.includes("://")) return <span className="truncate text-[#f7f4fb]">{url}</span>
  const { protocol, host, pathname } = new URL(url)
  return (
    <span className="truncate text-[#a39cab]">
      {`${protocol}//`}<span className="text-[#f7f4fb]">{host}</span>
      {pathname}
    </span>
  )
}

export function LaptopScreen({ tab, path, ready, active, compact, onTab, onPath, onBack }: Props) {
  const id = useId()
  const tabRefs = useRef<Partial<Record<LaptopTab, HTMLButtonElement | null>>>({})
  const [opened, setOpened] = useState(active)
  const [visit, setVisit] = useState(0)
  const [listened, setListened] = useState(false)
  if (active && !opened) setOpened(true)
  if (tab === "music" && !listened) setListened(true)

  useEffect(() => {
    if (!ready) return
    const timer = window.setTimeout(() => setOpened(true), 1500)
    return () => window.clearTimeout(timer)
  }, [ready])

  const writing = tab === "writing"
  const address = writing ? blogUrl(path) : "listeningtorightnow.com"
  const { status, muted, musicMuted } = usePlayer()
  const playing = status === "playing" && !muted && !musicMuted

  const onTabKey = (e: KeyboardEvent) => {
    const current = TABS.findIndex((t) => t.id === tab)
    const target = {
      ArrowRight: (current + 1) % TABS.length,
      ArrowLeft: (current + TABS.length - 1) % TABS.length,
      Home: 0,
      End: TABS.length - 1,
    }[e.key]
    if (target === undefined) return
    e.preventDefault()
    onTab(TABS[target].id)
    tabRefs.current[TABS[target].id]?.focus()
  }

  return (
    <div className="laptop @container flex [filter:var(--soft,none)] size-full flex-col overflow-hidden bg-[#2b2437] text-[#1e1a16]">
      {compact ? null : (
        <>
          <div
            className={cn(
              mono.className,
              "flex h-11 shrink-0 items-center gap-2 bg-[linear-gradient(90deg,#322b44_35%,#3a2a39_62%,#402830_78%,#482321)] px-3 text-[14px] tracking-normal",
            )}
          >
            <div aria-hidden className="mr-5 flex gap-2">
              <span className="size-3 rounded-full bg-[#ff5f57]" />
              <span className="size-3 rounded-full bg-[#febc2e]" />
              <span className="size-3 rounded-full bg-[#28c840]" />
            </div>
            <div role="tablist" aria-label="Browser tabs" onKeyDown={onTabKey} className="flex min-w-0 gap-1">
              {TABS.map(({ id: tabId, label, Icon }) => (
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
                  onPointerEnter={() => tabId === "music" && setListened(true)}
                  onClick={() => onTab(tabId)}
                  className={cn(
                    "flex h-[34px] w-52 items-center gap-2 rounded-full border-[1.5px] border-transparent px-3 transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[#d3b4ff]",
                    tabId === "music" && "w-[268px]",
                    tab === tabId
                      ? "text-[#f7f4fb] [background:linear-gradient(#171519,#171519)_padding-box,linear-gradient(100deg,#b89aff,#fbafd0_45%,#ffab6e)_border-box]"
                      : "text-[#aaa3b3] hover:bg-white/8 hover:text-[#f7f4fb]",
                  )}
                >
                  {tabId === "music" && playing ? (
                    <Volume2 aria-hidden className="size-4 shrink-0" fill="currentColor" strokeWidth={2} />
                  ) : Icon ? (
                    <Icon aria-hidden className="size-4 shrink-0" strokeWidth={2.5} />
                  ) : (
                    <Image src="/blog/logo.svg" alt="" width={18} height={18} unoptimized className="size-[18px] shrink-0" />
                  )}
                  <span className="min-w-0 flex-1 truncate text-left">{label}</span>
                  <X aria-hidden className="size-4 shrink-0 text-[#f7f4fb]" strokeWidth={1.75} />
                </button>
              ))}
            </div>
          </div>

          <div className={cn(mono.className, "shrink-0 bg-[linear-gradient(90deg,#272237_40%,#2e222e_62%,#332026_78%,#3a1b1a)] text-[14px] tracking-normal text-[#efe9f7]")}>
            <div className="flex h-11 items-center gap-1 px-3">
              <button
                type="button"
                aria-label="Back to blog home"
                disabled={!writing || path === "/"}
                onClick={() => {
                  onPath("/")
                  setVisit((n) => n + 1)
                }}
                className={toolButton}
              >
                <ArrowLeft aria-hidden className="size-[18px]" strokeWidth={1.75} />
              </button>
              <ArrowRight aria-hidden className="size-[18px] shrink-0 mx-[7px] opacity-40" strokeWidth={1.75} />
              <button
                type="button"
                aria-label="Reload"
                disabled={!writing}
                onClick={() => setVisit((n) => n + 1)}
                className={toolButton}
              >
                <RotateCw aria-hidden className="size-[17px]" strokeWidth={2} />
              </button>
              <div className="mx-auto flex h-[34px] w-[62%] min-w-0 items-center gap-2.5 rounded-full border border-[#3f3d42] bg-[#1c1722]/75 pl-3 pr-1.5">
                <ShieldCheck aria-hidden className="size-[17px] shrink-0" strokeWidth={1.75} />
                <Settings2 aria-hidden className="size-[17px] shrink-0" strokeWidth={1.75} />
                <div className="flex min-w-0 flex-1 select-text">
                  <Address url={address} />
                </div>
                {writing ? (
                  <a href={blogUrl(path)} target="_blank" rel="noreferrer" aria-label="Open in a new tab" className={cn(toolButton, "size-7")}>
                    <ExternalLink aria-hidden className="size-4" strokeWidth={1.75} />
                  </a>
                ) : null}
                <Star aria-hidden className="size-[17px] shrink-0 mr-1.5" strokeWidth={1.75} />
              </div>
              <div aria-hidden className="flex shrink-0 items-center gap-4 px-1.5">
                <Download className="size-[18px] text-[#b89aff]" strokeWidth={1.75} />
                <Puzzle className="size-[18px]" strokeWidth={1.75} />
                <Menu className="size-[18px]" strokeWidth={1.75} />
              </div>
            </div>
          </div>
        </>
      )}

      <div className="relative min-h-0 flex-1">
        {TABS.map(({ id: tabId }) => (
          <div
            key={tabId}
            role="tabpanel"
            id={`${id}-panel-${tabId}`}
            aria-labelledby={`${id}-tab-${tabId}`}
            className={cn(
              "absolute inset-0 transition-[opacity,visibility] duration-150",
              tab === tabId ? "visible opacity-100" : "invisible opacity-0",
            )}
          >
            {tabId === "writing" && opened ? (
              <WritingTab key={`${path} ${visit}`} path={path} compact={compact} />
            ) : null}
            {tabId === "music" ? <MusicTab warm={listened} /> : null}
          </div>
        ))}
        {compact ? (
          <Dock
            id={id}
            tab={tab}
            tabRefs={tabRefs}
            onKeyDown={onTabKey}
            onTab={(next) => {
              if (next === "writing" && writing) {
                onPath("/")
                setVisit((n) => n + 1)
              }
              if (next === "music") setListened(true)
              onTab(next)
            }}
            onBack={onBack}
          />
        ) : null}
      </div>
    </div>
  )
}
