"use client"

import { useEffect, useRef, useState, type MouseEvent } from "react"
import { Instrument_Serif, Source_Serif_4 } from "next/font/google"
import { ArrowUpRight } from "lucide-react"
import { blogUrl } from "@/components/laptop/WritingTab"
import { loadReview, type Review } from "@/lib/reviews"
import { cn } from "@/lib/utils"
import { books, items, type BookId } from "./items"

const heading = Instrument_Serif({ subsets: ["latin"], weight: "400" })
const body = Source_Serif_4({ subsets: ["latin"] })

export function BookReview({ id, open, onLeave, onFollow }: { id: BookId; open: boolean; onLeave(): void; onFollow(path: string): void }) {
  const panel = useRef<HTMLElement>(null)
  const [review, setReview] = useState<Review | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let gone = false
    loadReview(books[id].review).then(
      (r) => !gone && setReview(r),
      () => !gone && setFailed(true),
    )
    return () => {
      gone = true
    }
  }, [id])

  useEffect(() => {
    if (open) panel.current?.focus({ preventScroll: true })
  }, [open])

  const onClick = (e: MouseEvent) => {
    if (e.target === e.currentTarget) return onLeave()
    const href = (e.target as Element).closest("a")?.getAttribute("href")
    if (!href?.startsWith("/blog/")) return
    e.preventDefault()
    onFollow(href.replace(/^\/blog/, "").replace(/\.html.*$/, ""))
  }

  return (
    <article
      ref={panel}
      tabIndex={-1}
      inert={!open}
      aria-label={`Review of ${items[`book-${id}`].label}`}
      onClick={onClick}
      className={cn(
        "book-review absolute z-20 overflow-y-auto overscroll-contain text-[#f3e9d8] outline-none transition-opacity motion-reduce:transition-none",
        "landscape:inset-y-0 landscape:left-1/2 landscape:right-0 landscape:pr-[max(8%,calc(50%-38rem))] landscape:pb-28 landscape:pt-[max(6rem,16vh)]",
        "portrait:inset-x-0 portrait:bottom-0 portrait:top-[46%] portrait:px-6 portrait:pb-28 portrait:pt-4",
        open ? "opacity-100 starting:opacity-0 duration-500" : "opacity-0 duration-150",
      )}
    >
      <h2 className={cn(heading.className, "text-balance text-[clamp(2.5rem,4.2vw,4rem)] leading-[1.02] tracking-[-0.015em]")}>
        {review?.title ?? items[`book-${id}`].label}
      </h2>
      {review ? (
        <>
          <p className="mt-3 text-[15px] text-[#f3e9d8]/75">{review.meta}</p>
          <div className={cn(body.className, "prose-review mt-8 text-[19px] leading-[1.65]")} dangerouslySetInnerHTML={{ __html: review.html }} />
          <a
            href={blogUrl(books[id].review)}
            target="_blank"
            rel="noopener"
            className="mt-10 inline-flex items-center gap-1.5 text-[16px] underline decoration-1 underline-offset-4 hover:decoration-2 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-current"
          >
            Read on tonylam.marginplace.com
            <ArrowUpRight aria-hidden className="size-4" strokeWidth={1.75} />
          </a>
        </>
      ) : failed ? (
        <p className="mt-6 text-[17px]">This review could not load.</p>
      ) : null}
    </article>
  )
}
