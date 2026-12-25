"use client"

import { useEffect, useState } from "react"
import { captions } from "@/content/captions"
import { cn } from "@/lib/utils"
import type { SubjectId } from "./items"

const FIRST_CUE = 1500
const GAP = 260

const reading = (text: string) => Math.max(1900, (text.length / 15) * 1000 + 700)

export function Caption({ id }: { id: SubjectId | null }) {
  return (
    <>
      {(["top-0", "bottom-0"] as const).map((edge) => (
        <div
          key={edge}
          aria-hidden
          className={cn(
            "pointer-events-none absolute inset-x-0 z-20 h-[var(--letterbox)] bg-black transition-transform duration-[1400ms] ease-[cubic-bezier(0.65,0,0.35,1)] motion-reduce:transition-none pointer-coarse:hidden",
            edge,
            id ? "translate-y-0" : edge === "top-0" ? "-translate-y-full" : "translate-y-full",
          )}
        />
      ))}
      <div role="status" className="pointer-events-none absolute inset-x-0 bottom-[calc(var(--letterbox)+1.75rem)] z-20 flex justify-center px-6">
        {id && captions[id].length ? <Cues key={id} lines={captions[id]} /> : null}
      </div>
    </>
  )
}

function Cues({ lines }: { lines: string[] }) {
  const [cue, setCue] = useState(-1)
  const [shown, setShown] = useState(false)

  useEffect(() => {
    if (cue === lines.length - 1 && shown) return
    const wait = cue < 0 ? FIRST_CUE : shown ? reading(lines[cue]) : GAP
    const timer = window.setTimeout(() => {
      if (shown) return setShown(false)
      setCue(cue + 1)
      setShown(true)
    }, wait)
    return () => window.clearTimeout(timer)
  }, [cue, shown, lines])

  if (cue < 0) return null
  return (
    <p
      className={cn(
        "max-w-[42ch] text-balance text-center text-[clamp(1.05rem,1.65vw,1.6rem)] font-medium leading-[1.3] tracking-[0.005em] text-[#fbf6ea] transition-opacity duration-150 [text-shadow:0_0_2px_#000,0_1px_3px_rgba(0,0,0,.95),0_2px_14px_rgba(0,0,0,.7)]",
        shown ? "opacity-100" : "opacity-0",
      )}
    >
      {lines[cue]}
    </p>
  )
}
