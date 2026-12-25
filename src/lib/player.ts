import { useSyncExternalStore } from "react"
import { openerId, tracks } from "@/content/tracks"

export type PlayerStatus = "idle" | "loading" | "playing" | "paused" | "blocked"

export type PlayerState = {
  status: PlayerStatus
  trackId: string
  muted: boolean
  musicMuted: boolean
  volume: number
  position: number
  duration: number
}

type YTPlayer = {
  loadVideoById(id: string, startSeconds?: number): void
  cueVideoById(id: string, startSeconds?: number): void
  playVideo(): void
  pauseVideo(): void
  seekTo(seconds: number, allowSeekAhead: boolean): void
  mute(): void
  unMute(): void
  setVolume(volume: number): void
  getCurrentTime(): number
  getDuration(): number
  destroy(): void
}

type YTNamespace = {
  Player: new (
    el: HTMLElement,
    options: {
      host: string
      width: string
      height: string
      playerVars: Record<string, string | number>
      events: {
        onReady(): void
        onStateChange(event: { data: number }): void
        onError(): void
        onAutoplayBlocked(): void
      }
    },
  ) => YTPlayer
}

declare global {
  interface Window {
    YT?: Partial<YTNamespace>
    onYouTubeIframeAPIReady?: () => void
  }
}

const MUSIC_MUTED_KEY = "music-muted"
const VOLUME_KEY = "music-volume"
const VOLUME = 35
const FAINT = 5
const OPENER_START = 3
const YT_ENDED = 0
const YT_PLAYING = 1
const YT_PAUSED = 2
const YT_BUFFERING = 3

const initialState: PlayerState = {
  status: "idle",
  trackId: openerId,
  muted: true,
  musicMuted: false,
  volume: VOLUME,
  position: 0,
  duration: 0,
}

function readVolume() {
  try {
    const saved = Number(sessionStorage.getItem(VOLUME_KEY))
    return saved > 0 && saved <= 100 ? saved : VOLUME
  } catch {
    return VOLUME
  }
}

function writeVolume(volume: number) {
  try {
    sessionStorage.setItem(VOLUME_KEY, String(volume))
  } catch {
  }
}

function readFlag(key: string) {
  try {
    return sessionStorage.getItem(key) === "1"
  } catch {
    return false
  }
}

function writeFlag(key: string, on: boolean) {
  try {
    sessionStorage.setItem(key, on ? "1" : "0")
  } catch {
  }
}

function applyMute() {
  if (!ready) return
  if (state.muted || state.musicMuted) yt?.mute()
  else yt?.unMute()
}

let state: PlayerState =
  typeof window === "undefined" ? initialState : { ...initialState, musicMuted: readFlag(MUSIC_MUTED_KEY), volume: readVolume() }
const order = [openerId, ...shuffled(tracks.map((track) => track.id).filter((id) => id !== openerId))]
let host: HTMLElement | null = null
let yt: YTPlayer | null = null
let ready = false
let failures = 0
let chosen = false
let poll: number | undefined
let api: Promise<YTNamespace> | null = null
const listeners = new Set<() => void>()

function shuffled<T>(list: T[]) {
  const out = [...list]
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[out[i], out[j]] = [out[j], out[i]]
  }
  return out
}

function set(patch: Partial<PlayerState>) {
  state = { ...state, ...patch }
  if (state.status === "playing") {
    poll ??= window.setInterval(readProgress, 500)
  } else {
    window.clearInterval(poll)
    poll = undefined
  }
  listeners.forEach((listener) => listener())
}

function readProgress() {
  if (yt) set({ position: yt.getCurrentTime(), duration: yt.getDuration() })
}

function loadApi() {
  api ??= new Promise<YTNamespace>((resolve, reject) => {
    const settle = () => resolve(window.YT as YTNamespace)
    if (window.YT?.Player) return settle()
    const previous = window.onYouTubeIframeAPIReady
    window.onYouTubeIframeAPIReady = () => {
      previous?.()
      settle()
    }
    const script = document.createElement("script")
    script.src = "https://www.youtube.com/iframe_api"
    script.onerror = () => {
      script.remove()
      api = null
      reject(new Error("YouTube API failed to load"))
    }
    document.head.append(script)
  })
  return api
}

async function connect() {
  if (!host || yt) return
  let YT: YTNamespace
  try {
    YT = await loadApi()
  } catch {
    set({ status: "blocked" })
    return
  }
  if (!host || yt) return

  const slot = document.createElement("div")
  host.replaceChildren(slot)
  yt = new YT.Player(slot, {
    host: "https://www.youtube-nocookie.com",
    width: "100%",
    height: "100%",
    playerVars: {
      controls: 0,
      disablekb: 1,
      playsinline: 1,
      rel: 0,
      iv_load_policy: 3,
      origin: window.location.origin,
    },
    events: {
      onReady() {
        ready = true
        yt?.setVolume(state.volume)
        applyMute()
        if (state.status === "loading") yt?.loadVideoById(youtubeId(state.trackId), state.position)
        else yt?.cueVideoById(youtubeId(state.trackId), state.status === "idle" ? openerStart() : state.position)
      },
      onStateChange({ data }) {
        if (data === YT_PLAYING) {
          failures = 0
          set({ status: "playing" })
          readProgress()
        } else if (data === YT_PAUSED) {
          set({ status: "paused" })
        } else if (data === YT_BUFFERING) {
          set({ status: "loading" })
        } else if (data === YT_ENDED) {
          step(1)
        }
      },
      onError() {
        failures += 1
        if (failures < tracks.length) step(1)
        else set({ status: "blocked" })
      },
      onAutoplayBlocked() {
        set({ status: "blocked" })
      },
    },
  })
}

function youtubeId(trackId: string) {
  return (tracks.find((track) => track.id === trackId) ?? tracks[0]).youtubeId
}

function openerStart() {
  return state.trackId === openerId ? OPENER_START : 0
}

function load(trackId: string, position = 0) {
  set({ status: "loading", trackId, position, duration: 0 })
  if (yt && ready) yt.loadVideoById(youtubeId(trackId), position)
  else void connect()
}

function resume() {
  set({ status: "loading" })
  if (yt && ready) yt.playVideo()
  else void connect()
}

function step(offset: number) {
  const index = order.indexOf(state.trackId)
  load(order[(index + offset + order.length) % order.length])
}

export const player = {
  mount(el: HTMLElement) {
    if (host === el) return
    if (yt) {
      yt.destroy()
      yt = null
      ready = false
    }
    host = el
    if (state.status === "playing") set({ status: "loading" })
    if (state.status === "loading") void connect()
  },

  warm() {
    void connect()
  },

  start() {
    if (state.status === "idle" && ready) resume()
    else if (state.status === "idle" || state.status === "blocked") load(state.trackId, openerStart())
  },

  wake() {
    if (chosen) return false
    player.setMuted(false)
    return true
  },

  play(id: string) {
    player.wake()
    failures = 0
    if (id === state.trackId && state.status === "paused") resume()
    else load(id)
  },

  toggle() {
    if (state.status === "playing" || state.status === "loading") {
      set({ status: "paused" })
      if (ready) yt?.pauseVideo()
    } else if (state.status === "paused") {
      player.wake()
      resume()
    } else {
      player.wake()
      failures = 0
      load(state.trackId)
    }
  },

  next() {
    failures = 0
    step(1)
  },

  prev() {
    failures = 0
    step(-1)
  },

  seek(seconds: number) {
    if (!yt || !ready || state.duration === 0) return
    const position = Math.min(Math.max(seconds, 0), state.duration)
    set({ position })
    yt.seekTo(position, true)
  },

  setMuted(muted: boolean) {
    chosen = true
    set({ muted })
    applyMute()
  },

  setVolume(volume: number) {
    if (volume === 0) {
      player.setMusicMuted(true)
      if (state.volume < FAINT) {
        set({ volume: VOLUME })
        if (ready) yt?.setVolume(VOLUME)
        writeVolume(VOLUME)
      }
      return
    }
    set({ volume })
    if (ready) yt?.setVolume(volume)
    writeVolume(volume)
    if (state.muted) player.setMuted(false)
    if (state.musicMuted) player.setMusicMuted(false)
  },

  setMusicMuted(musicMuted: boolean) {
    set({ musicMuted })
    applyMute()
    writeFlag(MUSIC_MUTED_KEY, musicMuted)
  },
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function usePlayer(): PlayerState {
  return useSyncExternalStore(subscribe, () => state, () => initialState)
}

let adjustable: boolean | undefined

function canSetVolume() {
  if (adjustable === undefined) {
    const probe = document.createElement("audio")
    probe.volume = 0.5
    adjustable = probe.volume === 0.5
  }
  return adjustable
}

export function useAdjustableVolume() {
  return useSyncExternalStore(subscribe, canSetVolume, () => false)
}
