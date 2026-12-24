import { createHash } from "node:crypto"
import { readFileSync, readdirSync } from "node:fs"

const desk = createHash("sha256")
for (const name of readdirSync("public/desk").sort()) desk.update(name).update(readFileSync(`public/desk/${name}`))

const kept = { key: "Cache-Control", value: "public, max-age=31536000, immutable" }

const nextConfig = {
  env: { DESK_VERSION: desk.digest("hex").slice(0, 12) },
  reactStrictMode: true,
  devIndicators: false,
  async headers() {
    if (process.env.NODE_ENV !== "production") return []
    return [
      { source: "/desk/:file*", has: [{ type: "query", key: "v" }], headers: [kept] },
      { source: "/blog/assets/:file*", headers: [kept] },
      { source: "/:dir(covers|projects)/:file*", headers: [{ key: "Cache-Control", value: "public, max-age=2592000" }] },
    ]
  },
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "**" },
    ],
  },
};

export default nextConfig;

