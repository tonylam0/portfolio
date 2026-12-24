import shotList from "./shots.json"

export type ShotId = keyof typeof shotList

export type SubjectId = Exclude<ShotId, "laptop">

export type Shot = { at: number[]; look: number[]; up: number[]; fov: number; wide: number; near: number; stop: number; open: number; bright?: number }

export const shots: Record<ShotId, Shot> = shotList

export type BookId = "vagabond" | "goggins" | "vinland" | "1984" | "frankenstein" | "kingdom"

export type ItemId = "laptop" | "lamp" | "credit" | "marginplace" | SubjectId | `book-${BookId}`

export type Item = {
  label: string
  name?: string
  meshes: string[]
}

export type Book = {
  size: [number, number, number]
  yaw: number
  wash: [number, number, number]
  review: string
}

export const books: Record<BookId, Book> = {
  vagabond: { size: [0.146, 0.222, 0.042], yaw: 4, wash: [84, 22, 18], review: "/vagabond-review" },
  goggins: { size: [0.152, 0.229, 0.029], yaw: -9, wash: [66, 52, 26], review: "/cant-hurt-me-review" },
  vinland: { size: [0.14, 0.203, 0.036], yaw: 7, wash: [22, 54, 74], review: "/vinland-saga-review" },
  "1984": { size: [0.129, 0.198, 0.022], yaw: -13, wash: [58, 28, 24], review: "/1984" },
  frankenstein: { size: [0.132, 0.202, 0.02], yaw: 2, wash: [20, 60, 48], review: "/frankenstein" },
  kingdom: { size: [0.127, 0.19, 0.019], yaw: -21, wash: [98, 50, 34], review: "/kingdom-review" },
}

export const bookOrder: BookId[] = ["vagabond", "goggins", "vinland", "1984", "frankenstein", "kingdom"]

export const items: Record<ItemId, Item> = {
  laptop: { label: "Laptop: writing and music", name: "Laptop", meshes: ["macbook", "screen"] },
  lamp: { label: "Desk lamp", meshes: ["lamp"] },
  credit: { label: "View from the window: Roanoke by Joe Ravi, CC BY-SA 3.0, regraded", name: "Roanoke, by Joe Ravi", meshes: ["credit"] },
  "book-kingdom": { label: "Kingdom, volume 1", meshes: ["book_kingdom"] },
  "book-frankenstein": { label: "Frankenstein", meshes: ["book_frankenstein"] },
  "book-1984": { label: "1984", meshes: ["book_1984"] },
  "book-vinland": { label: "Vinland Saga, book one", meshes: ["book_vinland"] },
  "book-goggins": { label: "Can't Hurt Me", meshes: ["book_goggins"] },
  "book-vagabond": { label: "Vagabond, volume 1", meshes: ["book_vagabond"] },
  crime: { label: "Crime and Punishment", name: "Currently reading", meshes: ["book_crime"] },
  rotring: { label: "Rotring 600", meshes: ["rotring"] },
  pens: { label: "Pen holder", meshes: ["pens"] },
  fieldnotes: { label: "Pocket notebook", meshes: ["fieldnotes"] },
  journal: { label: "Journal", meshes: ["journal"] },
  camera: { label: "Camera", meshes: ["camera"] },
  hichew: { label: "Grape Hi-Chew", meshes: ["hichew"] },
  sketchbook: { label: "Walnut notebook", meshes: ["sketchbook"] },
  marginplace: { label: "Marginplace, opens marginplace.com", name: "marginplace.com", meshes: [] },
  igor: { label: "IGOR poster", meshes: ["igor"] },
  kungfu: { label: "Kung Fu Panda banner", meshes: ["kungfu"] },
  goals: { label: "2027 goals", meshes: ["goals"] },
  photo: { label: "Polaroid", meshes: ["photo"] },
  ripped: { label: "Note: to live life most vividly", name: "My current motto", meshes: ["ripped"] },
  egg1: { label: "Easter egg #1", meshes: ["egg1"] },
  egg2: { label: "Easter egg #2", meshes: ["egg2"] },
  egg3: { label: "Easter egg #3", meshes: ["egg3"] },
}

export const photoPage =
  "https://commons.wikimedia.org/wiki/File:Roanoke_City_(Virginia)_from_Mill_Mountain_Star_at_Dusk.jpg"

export const pages: Partial<Record<ItemId, string>> = { credit: photoPage, marginplace: "https://marginplace.com" }

export const itemIds = Object.keys(items) as ItemId[]

export function shotOf(id: ItemId): SubjectId | null {
  return id !== "laptop" && id in shots ? (id as SubjectId) : null
}

export function bookOf(id: ItemId): BookId | null {
  return id.startsWith("book-") ? (id.slice(5) as BookId) : null
}
