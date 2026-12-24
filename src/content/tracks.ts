export type Track = {
  id: string
  title: string
  artist: string
  youtubeId: string
  cover: string
}

export const tracks: Track[] = [
  { id: "on-and-on", title: "On & On", artist: "Erykah Badu", youtubeId: "TW28iWV7nxE", cover: "on-and-on" },
  { id: "national-park", title: "National Park", artist: "Michael Tai", youtubeId: "1xnCr073Se0", cover: "national-park-piano" },
  { id: "its-possible", title: "It's Possible", artist: "Piero Piccioni", youtubeId: "-Vi1n-B65yo", cover: "its-possible" },
  { id: "introvert", title: "Introvert", artist: "Little Simz", youtubeId: "4MPfJc2uWTw", cover: "introvert" },
  { id: "fly-me-to-the-moon", title: "Fly Me to the Moon", artist: "Claire Littley", youtubeId: "wNhuXQyyBr8", cover: "fly-me-to-the-moon" },
  { id: "seed", title: "Seed", artist: "Ivana June", youtubeId: "YpESyEVy4mA", cover: "seed" },
  { id: "maad-city", title: "m.A.A.d city", artist: "Kendrick Lamar", youtubeId: "AuikIJZpt_8", cover: "maad-city" },
  { id: "mia-and-sebastians-theme", title: "Mia & Sebastian's Theme", artist: "Justin Hurwitz", youtubeId: "Wk7RrtEGDyo", cover: "mia-and-sebastians-theme" },
  { id: "remember-summer-days", title: "Remember Summer Days", artist: "Anri", youtubeId: "3agC6do-624", cover: "remember-summer-days" },
  { id: "it-had-to-be-you", title: "It Had to Be You", artist: "Frank Sinatra", youtubeId: "BXmEJL1mnuU", cover: "it-had-to-be-you" },
  { id: "woman", title: "Woman", artist: "Little Simz ft. Cleo Sol", youtubeId: "-oOLHXNXi_Y", cover: "introvert" },
  { id: "sacred-pool-of-tears", title: "Sacred Pool of Tears", artist: "Hans Zimmer", youtubeId: "Vd6MA5KGXIA", cover: "sacred-pool-of-tears" },
  { id: "let-you-break-my-heart-again", title: "Let You Break My Heart Again", artist: "Laufey & Philharmonia Orchestra", youtubeId: "NLphEFOyoqM", cover: "let-you-break-my-heart-again" },
]

export const openerId = "its-possible"

export function coverUrl(track: Track, small = false) {
  return `/covers/${track.cover}${small ? "-sm" : ""}.webp`
}
