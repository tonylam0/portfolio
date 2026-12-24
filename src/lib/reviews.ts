export type Review = { title: string; meta: string; html: string }

const loaded = new Map<string, Promise<Review>>()

async function read(path: string): Promise<Review> {
  const res = await fetch(`/blog${path}.html`)
  if (!res.ok) throw new Error(`${res.status} ${path}`)
  const page = new DOMParser().parseFromString(await res.text(), "text/html")
  const prose = page.querySelector(".prose")
  if (!prose) throw new Error(`no review in ${path}`)
  return {
    title: page.querySelector("h1")?.textContent ?? "",
    meta: page.querySelector(".meta")?.textContent ?? "",
    html: prose.innerHTML,
  }
}

export function loadReview(path: string) {
  let review = loaded.get(path)
  if (!review) {
    review = read(path)
    review.catch(() => loaded.delete(path))
    loaded.set(path, review)
  }
  return review
}
