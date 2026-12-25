export function blogUrl(path: string) {
  return new URL(path, "https://tonylam.marginplace.com").href
}
