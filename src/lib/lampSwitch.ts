let context: AudioContext | null = null

const strikes = {
  on: [
    { at: 0, frequency: 2900, q: 2.2, gain: 0.9, decay: 0.011 },
    { at: 0.021, frequency: 1750, q: 3, gain: 0.55, decay: 0.02 },
    { at: 0.022, frequency: 310, q: 1.6, gain: 1.1, decay: 0.032 },
  ],
  off: [
    { at: 0, frequency: 2100, q: 2.2, gain: 0.75, decay: 0.012 },
    { at: 0.016, frequency: 1250, q: 3, gain: 0.55, decay: 0.022 },
    { at: 0.017, frequency: 230, q: 1.6, gain: 1.2, decay: 0.038 },
  ],
}

export function clickLamp(on: boolean) {
  context ??= new AudioContext()
  const ctx = context
  if (ctx.state === "suspended") void ctx.resume()
  const buffer = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * 0.25), ctx.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  const start = ctx.currentTime + 0.005
  const output = new GainNode(ctx, { gain: 0.6 })
  output.connect(new StereoPannerNode(ctx, { pan: -0.35 })).connect(ctx.destination)
  for (const { at, frequency, q, gain, decay } of strikes[on ? "on" : "off"]) {
    const source = new AudioBufferSourceNode(ctx, { buffer })
    const envelope = new GainNode(ctx, { gain: 0 })
    envelope.gain.setValueAtTime(gain, start + at)
    envelope.gain.setTargetAtTime(0, start + at, decay / 2.5)
    source.connect(new BiquadFilterNode(ctx, { type: "bandpass", frequency, Q: q })).connect(envelope).connect(output)
    source.start(start + at)
    source.stop(start + at + 0.2)
  }
}
