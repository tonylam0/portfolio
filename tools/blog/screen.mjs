import { spawn } from "node:child_process"
import { once } from "node:events"
import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import path from "node:path"
import { setTimeout as sleep } from "node:timers/promises"
import sharp from "sharp"

const SITE = process.argv[2] ?? "http://localhost:3000"
const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
const SCREEN = { width: 1440, height: 954 }

const profile = await mkdtemp(path.join(tmpdir(), "laptop-screen-"))
// Without WebGL the site shows only the laptop screen, filling the window.
const chrome = spawn(CHROME, ["--headless", "--disable-3d-apis", "--hide-scrollbars", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"])

try {
  const endpoint = await new Promise((resolve, reject) => {
    let log = ""
    chrome.on("error", reject)
    chrome.on("exit", () => reject(new Error(`Chrome quit\n${log}`)))
    chrome.stderr.on("data", (data) => {
      log += data
      const found = log.match(/ws:\/\/([^/\s]+)\/devtools\/browser\/\S+/)
      if (found) resolve(found[1])
    })
  })
  const targets = await (await fetch(`http://${endpoint}/json`)).json()
  const socket = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl)
  await once(socket, "open")

  let last = 0
  const waiting = new Map()
  socket.addEventListener("message", ({ data }) => {
    const { id, result, error } = JSON.parse(data)
    if (!waiting.has(id)) return
    const { resolve, reject } = waiting.get(id)
    waiting.delete(id)
    if (error) reject(new Error(error.message))
    else resolve(result)
  })
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      waiting.set(++last, { resolve, reject })
      socket.send(JSON.stringify({ id: last, method, params }))
    })
  const run = async (expression) => {
    const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text)
    return result.value
  }

  await send("Emulation.setDeviceMetricsOverride", { ...SCREEN, deviceScaleFactor: 2, mobile: false })
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] })
  const { errorText } = await send("Page.navigate", { url: SITE })
  if (errorText) throw new Error(`${errorText} ${SITE}`)

  const shelf = `document.querySelector(".laptop iframe")?.contentDocument`
  const deadline = Date.now() + 40_000
  while (!(await run(`${shelf}?.readyState === "complete" && !!${shelf}.querySelector(".shelf .book")`))) {
    if (Date.now() > deadline) throw new Error(`no blog shelf at ${SITE}. Is the portfolio running there?`)
    await sleep(200)
  }
  await run(`document.head.insertAdjacentHTML("beforeend", "<style>nextjs-portal, main > :not(:has(.laptop)) { display: none !important }</style>")`)
  await run(`Promise.all([document.fonts.ready, ${shelf}.fonts.ready]).then(() => true)`)
  await sleep(2000)

  const { data } = await send("Page.captureScreenshot", { format: "png" })
  const shot = Buffer.from(data, "base64")
  await sharp(shot).webp({ quality: 90, effort: 6 }).toFile("public/desk/laptop.webp")
  await sharp(shot).resize({ width: SCREEN.width }).webp({ quality: 90, effort: 6 }).toFile("public/desk/laptop-sm.webp")
  socket.close()
  console.log("laptop screen updated")
} finally {
  if (chrome.exitCode === null && chrome.pid) {
    const gone = once(chrome, "exit")
    chrome.kill()
    await gone
  }
  await rm(profile, { recursive: true, force: true, maxRetries: 5 })
}
