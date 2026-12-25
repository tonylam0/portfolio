"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import { ArrowLeft, Lightbulb, LightbulbOff, Volume2, VolumeX } from "lucide-react"
import { LaptopScreen, type LaptopTab } from "@/components/laptop/LaptopScreen"
import { clickLamp } from "@/lib/lampSwitch"
import { player, usePlayer } from "@/lib/player"
import { rain } from "@/lib/rain"
import { loadReview } from "@/lib/reviews"
import { cn } from "@/lib/utils"
import { BookReview } from "./BookReview"
import { Caption } from "./Caption"
import { HoverTip } from "./HoverTip"
import { Postcard } from "./Postcard"
import { bookOf, books, bookOrder, itemIds, items, pages, shotOf, type BookId, type ItemId } from "./items"
import { SCREEN, SCREEN_ROUNDING, type Desk as DeskScene, type DeskView } from "./scene"

const DESK: DeskView = { kind: "desk" }
const SHEET = "(max-width: 760px)"

const roundButton =
  "fixed z-30 grid size-11 place-items-center rounded-full bg-[#1a0f08]/55 text-[#fbf9f6] transition-colors duration-150 hover:bg-[#1a0f08]/80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#fbf9f6]"

export function Desk() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const pane = useRef<HTMLCanvasElement>(null)
  const grain = useRef<HTMLDivElement>(null)
  const display = useRef<HTMLDivElement>(null)
  const card = useRef<HTMLFormElement>(null)
  const tip = useRef<HTMLDivElement>(null)
  const desk = useRef<DeskScene | null>(null)
  const pick = useRef<(id: ItemId | null) => void>(() => {})
  const opener = useRef<HTMLElement | null>(null)
  const [status, setStatus] = useState<"loading" | "ready" | "flat">("loading")
  const [view, setView] = useState<DeskView>(DESK)
  const [hovered, setHovered] = useState<ItemId | null>(null)
  const [reading, setReading] = useState<BookId | null>(null)
  const [arrived, setArrived] = useState(false)
  const [tab, setTab] = useState<LaptopTab>("writing")
  const [path, setPath] = useState("/")
  const [sheet, setSheet] = useState(false)
  const [covered, setCovered] = useState(false)
  const [lit, setLit] = useState(false)
  const [visited, setVisited] = useState(false)
  const { muted } = usePlayer()

  const go = useCallback((next: DeskView) => {
    setView(next)
    desk.current?.show(next)
  }, [])

  const leave = useCallback(() => {
    go(DESK)
  }, [go])

  useEffect(() => {
    if (view.kind !== "desk") return
    if (!opener.current) return
    opener.current.focus({ preventScroll: true })
    opener.current = null
    desk.current?.hover(null)
  }, [view])

  const switchLamp = (byHand: boolean) => {
    if ((byHand && !lit && player.wake()) || !muted) clickLamp(!lit)
    setLit(!lit)
    desk.current?.light(!lit)
  }

  const open = (id: ItemId | null) => {
    if (view.kind === "book") {
      if (id !== `book-${view.id}`) leave()
      return
    }
    if (view.kind === "laptop") {
      if (id === "laptop") return
      if (!id) return leave()
    }
    if (id === "lamp") return switchLamp(true)
    if (id && pages[id]) {
      window.open(pages[id], "_blank", "noopener,noreferrer")
      return
    }
    if (view.kind === "item" && (!id || id === view.id)) return leave()
    if (!id) return
    const shot = shotOf(id)
    if (shot) return go({ kind: "item", id: shot })
    const book = bookOf(id)
    if (book) setReading(book)
    go(book ? { kind: "book", id: book } : { kind: "laptop" })
  }

  useEffect(() => {
    pick.current = open
  })

  useEffect(() => {
    let gone = false
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches
    const narrow = matchMedia(SHEET)
    const measure = () => setSheet(narrow.matches)
    measure()
    narrow.addEventListener("change", measure)
    import("./scene")
      .then(({ createDesk }) =>
        createDesk({
          canvas: canvas.current!,
          pane: pane.current!,
          grain: grain.current!,
          display: display.current!,
          card: card.current!,
          tip: tip.current!,
          reducedMotion,
          onHover: setHovered,
          onPick: (id) => pick.current(id),
          onArrive: setArrived,
          onCover: setCovered,
        }),
      )
      .then((made) => {
        if (gone) return made.dispose()
        desk.current = made
        setStatus("ready")
        for (const id of bookOrder) loadReview(books[id].review).catch(() => {})
      })
      .catch((error) => {
        console.error(error)
        if (!gone) setStatus("flat")
      })
    return () => {
      gone = true
      narrow.removeEventListener("change", measure)
      desk.current?.dispose()
      desk.current = null
    }
  }, [])

  useEffect(() => {
    rain.start()
  }, [])

  useEffect(() => {
    rain.setMuted(muted)
    if (muted) return
    const wakeUp = () => {
      rain.start()
      player.start()
    }
    const onKey = (e: KeyboardEvent) => {
      if (!(e.target as Element).closest("button, a")) wakeUp()
    }
    wakeUp()
    window.addEventListener("click", wakeUp)
    window.addEventListener("keydown", onKey)
    return () => {
      window.removeEventListener("click", wakeUp)
      window.removeEventListener("keydown", onKey)
    }
  }, [muted])

  useEffect(() => {
    if (view.kind === "desk") return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") leave()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [view, leave])

  if (arrived && !visited) setVisited(true)
  useEffect(() => {
    if (status === "ready") desk.current?.live(visited)
  }, [visited, status])

  useEffect(() => {
    if (hovered === "lamp") player.warm()
  }, [hovered])

  useEffect(() => {
    if (status !== "loading" && matchMedia("(pointer: coarse)").matches) player.warm()
  }, [status])

  const flat = status === "flat"
  const atLaptop = view.kind === "laptop"
  const laptopOpen = flat || (atLaptop && (sheet || arrived))
  const full = flat || (sheet && atLaptop)
  const docked = full && sheet
  const onSubject = (view.kind === "laptop" && hovered === "laptop") || (view.kind === "item" && hovered === view.id)
  const tipId = view.kind === "book" || onSubject ? null : hovered
  const clickable = view.kind === "book" ? hovered === null : hovered !== null || view.kind !== "desk"

  return (
    <main className="fixed inset-0 overflow-hidden bg-[#140b06] [--letterbox:clamp(3rem,9.5vh,7rem)]">
      <h1 className="sr-only">Tony Lam</h1>

      {flat ? null : (
        <canvas
          ref={pane}
          aria-hidden
          className={cn(
            "absolute left-0 top-0 z-0 origin-top-left will-change-transform",
            status === "ready" ? "opacity-100 transition-opacity duration-1000" : "opacity-0",
          )}
        />
      )}
      {flat ? null : (
        <canvas
          ref={canvas}
          aria-hidden
          className={cn(
            "absolute inset-0 z-10 size-full touch-none transition-opacity duration-1000",
            status === "ready" ? "opacity-100" : "opacity-0",
            clickable ? "cursor-pointer" : "cursor-grab",
            "data-[dragging]:cursor-grabbing",
          )}
        />
      )}
      {flat ? null : <Postcard card={card} open={view.kind === "item" && view.id === "egg3"} lit={lit} />}
      <div aria-hidden className="desk-film z-10" data-clear={view.kind === "desk" ? undefined : ""}>
        <div ref={grain} className="desk-grain" />
      </div>

      {status === "ready" ? (
        <nav aria-label="On the desk" className="sr-only" inert={view.kind !== "desk" && view.kind !== "item"}>
          {itemIds.filter((id) => id !== "lamp" && !pages[id]).map((id) => (
            <button
              key={id}
              type="button"
              onFocus={() => desk.current?.hover(id)}
              onBlur={() => desk.current?.hover(null)}
              onClick={(e) => {
                opener.current = e.currentTarget
                open(id)
              }}
            >
              {items[id].label}
            </button>
          ))}
          {itemIds.filter((id) => pages[id]).map((id) => (
            <a
              key={id}
              href={pages[id]}
              target="_blank"
              rel="noreferrer"
              onFocus={() => desk.current?.hover(id)}
              onBlur={() => desk.current?.hover(null)}
            >
              {items[id].label}
            </a>
          ))}
        </nav>
      ) : null}

      <div
        ref={display}
        inert={!laptopOpen}
        className={cn(
          "absolute left-0 top-0 isolate origin-top-left overflow-hidden",
          laptopOpen ? "z-20" : "z-0",
          !laptopOpen && "will-change-transform",
          full && "visible! transform-none!",
          status === "loading" ? "opacity-0" : "transition-opacity duration-1000",
        )}
        style={full ? { width: "100%", height: "100%" } : { ...SCREEN, borderTopLeftRadius: SCREEN_ROUNDING, borderTopRightRadius: SCREEN_ROUNDING }}
      >
        <LaptopScreen
          tab={tab}
          path={path}
          ready={status !== "loading"}
          active={laptopOpen}
          onTab={setTab}
          onPath={setPath}
          compact={docked}
          onBack={atLaptop ? leave : undefined}
        />
        {full ? null : (
          <>
            <div aria-hidden className="screen-matte bg-[#808080] opacity-40 mix-blend-saturation" />
            <div aria-hidden className="screen-matte screen-tint" />
            <div aria-hidden className={cn("screen-matte screen-tooth", !laptopOpen && "hidden")} />
          </>
        )}
      </div>

      {flat ? null : <HoverTip ref={tip} id={tipId} />}
      {flat ? null : <Caption id={view.kind === "item" ? view.id : null} />}

      {reading ? (
        <BookReview
          key={reading}
          id={reading}
          open={view.kind === "book" && covered}
          canvas={canvas}
          onScroll={(distance) => desk.current?.scroll(distance)}
          onFollow={(next) => {
            setTab("writing")
            setPath(next)
            go({ kind: "laptop" })
          }}
        />
      ) : null}

      {view.kind !== "desk" && !docked ? (
        <button
          type="button"
          aria-label="Back to the desk"
          onClick={leave}
          className={cn(roundButton, full ? "bottom-4 left-4" : "left-4 top-4")}
        >
          <ArrowLeft aria-hidden className="size-5" strokeWidth={1.75} />
        </button>
      ) : null}

      {full || view.kind === "book" ? null : (
        <button
          type="button"
          aria-label="Desk lamp"
          aria-pressed={lit}
          onClick={() => switchLamp(false)}
          className={cn(roundButton, "bottom-4 right-[4.25rem]")}
        >
          {lit ? (
            <Lightbulb aria-hidden className="size-5" strokeWidth={1.75} />
          ) : (
            <LightbulbOff aria-hidden className="size-5" strokeWidth={1.75} />
          )}
        </button>
      )}

      {docked ? null : (
        <button
          type="button"
          aria-label="Sound"
          onPointerEnter={player.warm}
          aria-pressed={!muted}
          onClick={() => player.setMuted(!muted)}
          className={cn(roundButton, "bottom-4 right-4")}
        >
          {muted ? (
            <VolumeX aria-hidden className="size-5" strokeWidth={1.75} />
          ) : (
            <Volume2 aria-hidden className="size-5" strokeWidth={1.75} />
          )}
        </button>
      )}
    </main>
  )
}
