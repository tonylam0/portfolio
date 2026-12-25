"use client"

import { useState } from "react"
import { cn } from "@/lib/utils"

export function blogUrl(path: string) {
  return new URL(path, "https://tonylam.marginplace.com").href
}

function localPath(path: string) {
  return `/blog${path === "/" ? "/index" : path}.html`
}

export function WritingTab({ path, compact }: { path: string; compact: boolean }) {
  const [loaded, setLoaded] = useState(false)

  return (
    <div className="relative size-full overflow-hidden">
      <iframe
        title="Tony's blog"
        src={localPath(path)}
        onLoad={(e) => {
          const page = e.currentTarget.contentDocument?.body
          if (page && compact) page.style.paddingBottom = "6rem"
          setLoaded(true)
        }}
        className={cn(
          "size-full origin-top-left border-0 transition-opacity duration-150 @3xl:h-[125%] @3xl:w-[125%] @3xl:scale-80",
          loaded ? "opacity-100" : "opacity-0",
        )}
      />
      {loaded ? null : (
        <p className="absolute inset-x-0 top-1/2 -translate-y-1/2 text-center text-[16px] text-[#6a6050]">
          Loading
        </p>
      )}
    </div>
  )
}
