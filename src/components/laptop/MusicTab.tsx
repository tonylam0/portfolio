"use client"

import { useEffect, useRef } from "react"
import Image from "next/image"
import { Pause, Play, SkipBack, SkipForward, Volume2, VolumeX } from "lucide-react"
import { coverUrl, tracks } from "@/content/tracks"
import { player, useAdjustableVolume, usePlayer } from "@/lib/player"
import { cn } from "@/lib/utils"

const focusRing = "focus-visible:outline-2 focus-visible:outline-[#1e1a16]"
const iconButton = cn(
  "grid size-11 place-items-center rounded-full text-[#1e1a16] transition-colors duration-150 hover:bg-[#1e1a16]/8",
  focusRing,
)
const slider = cn(
  "block h-5 appearance-none rounded-sm",
  "[&::-webkit-slider-thumb]:size-3 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-[#1e1a16]",
  "[&::-moz-range-thumb]:size-3 [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-0 [&::-moz-range-thumb]:bg-[#1e1a16]",
  focusRing,
)

function rail(progress: number) {
  const filled = `calc(6px + (100% - 12px) * ${progress})`
  return {
    background: `linear-gradient(to right, #1e1a16 ${filled}, rgba(30, 26, 22, 0.18) ${filled}) center / 100% 3px no-repeat`,
  }
}

function clock(seconds: number) {
  const whole = Math.floor(seconds)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`
}

export function MusicTab({ warm }: { warm: boolean }) {
  const { status, trackId, muted, musicMuted, volume, position, duration } = usePlayer()
  const adjustable = useAdjustableVolume()
  const silent = muted || musicMuted
  const level = silent ? 0 : volume
  const artwork = useRef<HTMLDivElement>(null)
  const current = tracks.find((track) => track.id === trackId) ?? tracks[0]
  const wantsPlay = status === "playing" || status === "loading"
  const progress = duration > 0 ? Math.min(1, Math.round(position) / duration) : 0

  useEffect(() => {
    if (artwork.current) player.mount(artwork.current)
  }, [])

  useEffect(() => {
    if (warm) player.warm()
  }, [warm])

  return (
    <div className="grid size-full grid-cols-[460px_1fr] items-center gap-20 overflow-y-auto bg-[#fdfcfa] px-24 py-10 [align-content:safe_center] @max-3xl:block @max-3xl:px-5 @max-3xl:pb-28 @max-3xl:pt-5">
      <section aria-label="Now playing">
        <div className="relative aspect-square w-full overflow-hidden rounded-md bg-[#fdfcfa]">
          <div ref={artwork} inert aria-hidden className="absolute inset-0" />
          <div className="absolute inset-0 bg-[#fdfcfa]">
            {warm
              ? tracks.map((track) => (
                  <Image
                    key={track.id}
                    src={coverUrl(track)}
                    alt={track.id === trackId ? `${track.title} cover` : ""}
                    fill
                    unoptimized
                    loading="eager"
                    className={cn("object-cover", track.id !== trackId && "invisible")}
                  />
                ))
              : null}
          </div>
        </div>

        <div className="mt-5 flex items-start justify-between gap-8">
          <div className="min-w-0">
            <h2 className="truncate text-[28px] font-semibold leading-tight tracking-[-0.022em]">
              {current.title}
            </h2>
            <p className="mt-1 truncate text-[17px] text-[#453e33]">{current.artist}</p>
          </div>
          {status === "blocked" ? (
            <p className="mt-2 shrink-0 text-[15px] text-[#453e33]">Playback stopped. Press play.</p>
          ) : null}
        </div>

        <input
          type="range"
          autoComplete="off"
          aria-label="Seek"
          aria-valuetext={`${clock(position)} of ${clock(duration)}`}
          min={0}
          max={duration || 1}
          step={1}
          value={Math.round(position)}
          disabled={duration === 0}
          onChange={(e) => player.seek(Number(e.target.value))}
          style={rail(progress)}
          className={cn(slider, "mt-3 w-full")}
        />
        <div className="mt-1 flex justify-between text-[14px] tabular-nums text-[#453e33]">
          <span>{clock(position)}</span>
          <span>{clock(duration)}</span>
        </div>

        <div className="mt-1 grid grid-cols-[1fr_auto_1fr] items-center">
          <div className="col-start-2 flex items-center gap-4">
            <button type="button" aria-label="Previous" onClick={player.prev} className={iconButton}>
              <SkipBack aria-hidden className="size-5" fill="currentColor" strokeWidth={1.5} />
            </button>
            <button
              type="button"
              aria-label={wantsPlay ? "Pause" : "Play"}
              onClick={player.toggle}
              className={cn(
                "grid size-14 place-items-center rounded-full bg-[#1e1a16] text-[#fdfcfa] transition-colors duration-150 hover:bg-[#3a342c] focus-visible:outline-offset-2",
                focusRing,
              )}
            >
              {wantsPlay ? (
                <Pause aria-hidden className="size-6" fill="currentColor" strokeWidth={0} />
              ) : (
                <Play aria-hidden className="ml-0.5 size-6" fill="currentColor" strokeWidth={0} />
              )}
            </button>
            <button type="button" aria-label="Next" onClick={player.next} className={iconButton}>
              <SkipForward aria-hidden className="size-5" fill="currentColor" strokeWidth={1.5} />
            </button>
          </div>
          <div
            className={cn(
              "flex items-center justify-self-end",
              adjustable && "@max-3xl:col-span-3 @max-3xl:mt-2 @max-3xl:w-full",
            )}
          >
            <button
              type="button"
              aria-label={silent ? "Unmute music" : "Mute music"}
              onClick={() => {
                if (muted) player.setMuted(false)
                player.setMusicMuted(!silent)
              }}
              className={cn(iconButton, "shrink-0")}
            >
              {silent ? (
                <VolumeX aria-hidden className="size-5" strokeWidth={1.75} />
              ) : (
                <Volume2 aria-hidden className="size-5" strokeWidth={1.75} />
              )}
            </button>
            {adjustable ? (
              <input
                type="range"
                autoComplete="off"
                aria-label="Volume"
                aria-valuetext={`${level}%`}
                min={0}
                max={100}
                step={1}
                value={level}
                onChange={(e) => player.setVolume(Number(e.target.value))}
                style={rail(level / 100)}
                className={cn(slider, "w-20 @max-3xl:w-auto @max-3xl:min-w-0 @max-3xl:flex-1")}
              />
            ) : null}
          </div>
        </div>
      </section>

      <ol aria-label="Tracks" className="@max-3xl:mt-8">
        {tracks.map((track) => {
          const isCurrent = track.id === trackId
          return (
            <li key={track.id}>
              <button
                type="button"
                aria-current={isCurrent ? "true" : undefined}
                onClick={() => (isCurrent ? player.toggle() : player.play(track.id))}
                className={cn(
                  "flex h-[52px] w-full items-center gap-4 rounded-md px-3 text-left transition-colors duration-150",
                  isCurrent ? "bg-[#1e1a16]/8" : "hover:bg-[#1e1a16]/5",
                  focusRing,
                )}
              >
                <span className="relative size-10 shrink-0 overflow-hidden rounded-[3px] bg-[#1e1a16]/10">
                  {warm ? (
                    <Image src={coverUrl(track, true)} alt="" fill unoptimized loading="eager" className="object-cover" />
                  ) : null}
                </span>
                <span className={cn("shrink-0 text-[17px]", isCurrent && "font-semibold")}>
                  {track.title}
                </span>
                <span className="ml-auto truncate text-[15px] text-[#453e33]">{track.artist}</span>
              </button>
            </li>
          )
        })}
      </ol>
    </div>
  )
}
