import { createHash } from "node:crypto"
import { mkdir, rename, rm, writeFile } from "node:fs/promises"
import path from "node:path"
import sharp from "sharp"

const SITE = "https://tonylam.marginplace.com"
const OUT = path.resolve("public/blog")
const NEXT = path.resolve("public/.blog-next")
const OLD = path.resolve("public/.blog-old")
const BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
const SUBSETS = new Set(["latin", "latin-ext", "vietnamese"])

const pages = new Map()
const assets = new Map()
const plain = (url) => url.replaceAll("&amp;", "&")
const hash = (text) => createHash("sha256").update(text).digest("hex").slice(0, 16)

async function get(url) {
  const res = await fetch(url, { headers: { "user-agent": BROWSER } })
  if (!res.ok) throw new Error(`${res.status} ${url}`)
  return res
}

function fileFor(pathname) {
  const clean = decodeURIComponent(pathname).replace(/^\/|\/$/g, "").replaceAll(" ", "-")
  return `${clean || "index"}.html`
}

function internal(href) {
  const url = new URL(plain(href), SITE)
  if (url.origin !== SITE || path.extname(url.pathname)) return null
  return url
}

async function crawl(pathname) {
  if (pages.has(pathname)) return
  pages.set(pathname, "")
  const html = await (await get(SITE + pathname)).text()
  pages.set(pathname, html)
  const found = [...html.matchAll(/<a\b[^>]*?\shref="([^"]+)"/g)].map((m) => internal(m[1])?.pathname)
  await Promise.all([...new Set(found)].filter(Boolean).map(crawl))
}

function asset(url, make) {
  if (!assets.has(url)) assets.set(url, make(url))
  return assets.get(url)
}

async function save(name, data) {
  await writeFile(path.join(NEXT, "assets", name), data)
  return `/blog/assets/${name}`
}

const shrunk = (width) => async (url) => {
  const input = Buffer.from(await (await get(url)).arrayBuffer())
  const data = await sharp(input).rotate().resize({ width, withoutEnlargement: true }).webp({ quality: 82 }).toBuffer()
  return save(`${hash(data)}.webp`, data)
}

const image = shrunk(1400)
const shelfImage = shrunk(480)

async function font(url) {
  const data = Buffer.from(await (await get(url)).arrayBuffer())
  return save(`${hash(data)}.woff2`, data)
}

async function fontCss(url) {
  const css = await (await get(url)).text()
  const blocks = [...css.matchAll(/\/\* ([\w-]+) \*\/\s*(@font-face \{[^}]+\})/g)].filter((m) => SUBSETS.has(m[1]))
  const local = await Promise.all(
    blocks.map(async ([, , block]) => {
      const source = block.match(/url\(([^)]+)\)/)[1]
      return block.replace(source, await asset(source, font))
    }),
  )
  return local.join("\n")
}

async function swap(text, pattern, replace) {
  const parts = await Promise.all([...text.matchAll(pattern)].map((m) => replace(...m)))
  return text.replace(pattern, () => parts.shift())
}

async function localise(html, shelf) {
  const sheets = /<link\b[^>]*href="(https:\/\/fonts\.googleapis\.com\/css2[^"]+)"[^>]*>/g
  const urls = [...new Set([...html.matchAll(sheets)].map((m) => plain(m[1])))]
  const css = (await Promise.all(urls.map((url) => asset(url, fontCss)))).join("\n")
  const style = css ? `<link rel="stylesheet" href="${await asset(css, () => save(`${hash(css)}.css`, css))}">` : ""

  let out = html
    .replace(sheets, "")
    .replace(/<link\b[^>]*rel="preconnect"[^>]*>/g, "")
    .replace(/<script>(?:(?!<\/script>)[\s\S])*__CF\$cv(?:(?!<\/script>)[\s\S])*<\/script>/g, "")
    .replace(/<script\b[^>]*application\/ld\+json[^>]*>[\s\S]*?<\/script>/g, "")
    .replace(/<script>(?:(?!<\/script>)[\s\S])*site-theme(?:(?!<\/script>)[\s\S])*<\/script>/g, "")
    .replace(/<button\b[^>]*class="mode"[^>]*>[\s\S]*?<\/button>/g, "")
    .replace("<html", '<html data-theme="light"')
    .replace("</head>", `${style}<meta name="robots" content="noindex"></head>`)
  if (/site-theme|class="mode"/.test(out)) throw new Error("the blog's dark mode markup changed, so it was not removed")
  out = await swap(out, /https:\/\/[a-z]+\.supabase\.co\/storage\/[^"'\s)]+/g, (url) =>
    shelf ? asset(`${plain(url)}#shelf`, () => shelfImage(plain(url))) : asset(plain(url), image),
  )
  return out.replace(/<a\b([^>]*?)\shref="([^"]+)"/g, (whole, before, href) => {
    if (href.startsWith("#")) return whole
    const url = internal(href)
    if (url && pages.has(url.pathname)) return `<a${before} href="/blog/${fileFor(url.pathname)}${url.hash}"`
    return `<a${before} target="_blank" href="${new URL(plain(href), SITE).href.replaceAll("&", "&amp;")}"`
  })
}

await rm(NEXT, { recursive: true, force: true })
await rm(OLD, { recursive: true, force: true })
await mkdir(path.join(NEXT, "assets"), { recursive: true })
await crawl("/")
await writeFile(path.join(NEXT, "logo.svg"), await (await get("https://marginplace.com/favicon.svg")).text())
await Promise.all(
  [...pages].map(async ([pathname, html]) => {
    const file = path.join(NEXT, fileFor(pathname))
    await mkdir(path.dirname(file), { recursive: true })
    await writeFile(file, await localise(html, pathname === "/" || pathname.startsWith("/tags/")))
  }),
)
await rename(OUT, OLD).catch((error) => {
  if (error.code !== "ENOENT") throw error
})
await rename(NEXT, OUT)
await rm(OLD, { recursive: true, force: true })
console.log(`${pages.size} pages, ${assets.size} assets`)
