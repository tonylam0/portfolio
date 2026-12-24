const deskFile = (name: string) => `/desk/${name}?v=${process.env.DESK_VERSION}`

async function read(name: string, tries = 2): Promise<ArrayBuffer> {
  try {
    const res = await fetch(deskFile(name))
    if (!res.ok) throw new Error(`${res.status} ${name}`)
    return await res.arrayBuffer()
  } catch (error) {
    if (tries <= 1) throw error
    return read(name, tries - 1)
  }
}

export async function picture(name: string, flipY: boolean) {
  return createImageBitmap(new Blob([await read(name)]), {
    imageOrientation: flipY ? "flipY" : "from-image",
    premultiplyAlpha: "none",
    colorSpaceConversion: "none",
  })
}

export async function unpack(name: string) {
  const packed = new Blob([await read(name)]).stream()
  return new Response(packed.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()
}
