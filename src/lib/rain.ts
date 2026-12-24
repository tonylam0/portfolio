
const LOOP = 14
const ROOM = 0.16

let context: AudioContext | null = null
let output: GainNode | null = null
let muted = true

function level() {
  return muted ? 0 : ROOM
}

function ramp(seconds: number) {
  if (context && output) output.gain.setTargetAtTime(level(), context.currentTime, seconds)
}

function noise(ctx: BaseAudioContext, seconds: number) {
  const buffer = ctx.createBuffer(2, seconds * ctx.sampleRate, ctx.sampleRate)
  for (let c = 0; c < 2; c++) {
    const data = buffer.getChannelData(c)
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  }
  return buffer
}

async function renderLoop(rate: number) {
  const fade = 2
  const length = LOOP + fade
  const ctx = new OfflineAudioContext(2, length * rate, rate)
  const bed = noise(ctx, length)

  for (const [type, frequency, q, gain] of [
    ["bandpass", 5200, 0.35, 0.16],
    ["bandpass", 1100, 0.5, 0.14],
    ["lowpass", 210, 0.4, 0.34],
  ] as const) {
    const source = new AudioBufferSourceNode(ctx, { buffer: bed })
    const filter = new BiquadFilterNode(ctx, { type, frequency, Q: q })
    source.connect(filter).connect(new GainNode(ctx, { gain })).connect(ctx.destination)
    source.start(0, Math.random())
  }

  const tick = noise(ctx, 0.05)
  for (let t = 0; t < length - 0.1; t += -Math.log(1 - Math.random()) / 26) {
    const sill = Math.random() < 0.2
    const source = new AudioBufferSourceNode(ctx, { buffer: tick })
    const filter = new BiquadFilterNode(ctx, {
      type: "bandpass",
      frequency: sill ? 500 + Math.random() * 600 : 1800 + Math.random() * 4200,
      Q: sill ? 5 : 3,
    })
    const gain = new GainNode(ctx, { gain: 0 })
    const peak = (sill ? 0.5 : 0.28) * Math.random() ** 2
    gain.gain.setValueAtTime(peak, t)
    gain.gain.exponentialRampToValueAtTime(0.0001, t + (sill ? 0.045 : 0.018))
    source
      .connect(filter)
      .connect(gain)
      .connect(new StereoPannerNode(ctx, { pan: Math.random() * 1.4 - 1 }))
      .connect(ctx.destination)
    source.start(t)
  }

  const full = await ctx.startRendering()
  const loop = new AudioBuffer({ length: LOOP * rate, numberOfChannels: 2, sampleRate: rate })
  for (let c = 0; c < 2; c++) {
    const from = full.getChannelData(c)
    const to = loop.getChannelData(c)
    to.set(from.subarray(0, to.length))
    for (let i = 0; i < fade * rate; i++) {
      const x = i / (fade * rate)
      to[i] = from[i] * Math.sqrt(x) + from[to.length + i] * Math.sqrt(1 - x)
    }
  }
  return loop
}

export const rain = {
  start() {
    if (context) {
      if (context.state === "suspended") void context.resume()
      return
    }
    const ctx = new AudioContext()
    context = ctx
    output = new GainNode(ctx, { gain: 0 })
    output.connect(ctx.destination)
    void renderLoop(ctx.sampleRate).then((buffer) => {
      const source = new AudioBufferSourceNode(ctx, { buffer, loop: true })
      source.connect(output!)
      source.start()
      ramp(1.2)
    })
  },
  setMuted(next: boolean) {
    muted = next
    ramp(0.15)
  },
}
