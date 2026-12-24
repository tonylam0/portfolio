import {
  DepthTexture,
  MathUtils,
  Matrix4,
  NearestFilter,
  PerspectiveCamera,
  Vector2,
  Vector3,
  WebGLRenderTarget,
  type Object3D,
  type Quaternion,
  type Texture,
} from "three"
import { shots, type ShotId } from "./items"

export const STILL = { aspect: 1.6, spare: 1.15 }

type Pair = { off: Texture; on: Texture }

export type StillPose = { at: Vector3; look: Vector3; turn: Quaternion; tan: number; near: number }

export type Cast = Record<string, { value: Texture | Matrix4 | Vector2 | number | null }>

const FAR = 12
const SEEN = { width: 1024, height: 640 }
const STOP = 0.72
const LIFT = 0.55
const FADE = { in: 1.7, out: 1.3, rush: 0.4 }
const HANDOVER = 0.45

const slotFunctions = `
  uniform sampler2D stillK;
  uniform sampler2D stillOnK;
  uniform sampler2D stillDepthK;
  uniform mat4 stillViewK;
  uniform vec2 stillLensK;
  uniform float stillNearK;
  uniform float stillAmountK;
  uniform float stillRiseK;
  uniform float stillClearK;
  uniform float stillPanelK;
  uniform float stillDriftK;
  uniform float stillFeatherK;
  float seenK(vec2 spot) {
    return stillNearK * FAR_ / (FAR_ - textureLod(stillDepthK, spot, 0.).r * (FAR_ - stillNearK));
  }
  bool blocksK(float noise) {
    if (stillClearK <= 0.) return false;
    vec3 p = (stillViewK * vec4(vPlace, 1.)).xyz;
    return p.z < 0. && p.z > -stillNearK && all(lessThan(abs(p.xy), -p.z * stillLensK * 1.6)) && noise < stillClearK;
  }
  vec4 layK(float panel, float lamp) {
    vec3 p = (stillViewK * vec4(vPlace, 1.)).xyz;
    float depth = max(-p.z, 1e-4);
    vec2 flat_ = p.xy / (depth * stillLensK);
    vec2 spot = flat_ * .5 + .5;
    vec2 dx = dFdx(spot);
    vec2 dy = dFdy(spot);
    float amount = stillAmountK * mix(1., stillPanelK, panel);
    if (amount <= 0. || p.z > -stillNearK || max(abs(flat_.x), abs(flat_.y)) >= 1.) return vec4(0.);
    vec2 edge = smoothstep(0., stillFeatherK, 1. - abs(flat_));
    amount *= edge.x * edge.y;
    if (amount <= 0.) return vec4(0.);
    if (stillDriftK > 0.) {
      vec2 away = vec2(0.);
      float hidden = 0.;
      for (int i = 0; i < 16; i++) {
        float turn = float(i) * 2.39996;
        vec2 step_ = sqrt((float(i) + .5) / 16.) * vec2(cos(turn), sin(turn));
        float near_ = smoothstep(.02, .045, depth - seenK(spot + step_ * vec2(1., 1.6) * .011));
        away -= step_ * near_;
        hidden += near_ / 16.;
      }
      if (hidden > 0.) spot += away / max(length(away), 1e-4) * vec2(1., 1.6) * .012 * min(1., hidden * 2.) * stillDriftK;
    }
    amount *= 1. - smoothstep(.003 * SLACK, .009 * SLACK, depth - seenK(spot));
    if (amount <= 0.) return vec4(0.);
    vec3 c = vec3(0.);
    if (lamp < 1.) c += textureGrad(stillK, spot, dx, dy).rgb * (1. - lamp);
    if (lamp > 0.) c += textureGrad(stillOnK, spot, dx, dy).rgb * lamp;
    return vec4(expose(c, rise - stillRiseK), amount);
  }
`

export const castFunctions = `
  #ifndef SLACK
  #define SLACK 1.
  #endif
  uniform float rise;
  varying vec3 vPlace;
  vec3 expose(vec3 c, float stops) {
    if (abs(stops) < .002) return c;
    vec3 shown = clamp(pow(c, vec3(1. / 2.2)), .002, .998);
    return pow(1. / (1. + (1. - shown) / shown * exp(-stops)), vec3(2.2));
  }
  ${["0", "1"].map((k) => slotFunctions.replace(/(still\w*|blocks|lay|seen)K\b/g, `$1${k}`)).join("")}
  void clearView() {
    float noise = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
    if (blocks0(noise) || blocks1(noise)) discard;
  }
  vec4 stillOver(float panel, float lamp) {
    vec4 a = lay0(panel, lamp);
    vec4 b = lay1(panel, lamp);
    return vec4((a.rgb * a.a + b.rgb * b.a) / max(a.a + b.a, 1e-4), 1. - (1. - a.a) * (1. - b.a));
  }
`.replaceAll("FAR_", FAR.toFixed(1))

type Options = {
  tier: string
  subject: Object3D
  lamp: { value: number }
  image(name: string, flipY?: boolean): Promise<Texture>
  prepare(texture: Texture): void
  from: Vector3
  screen: Vector3[]
  pose(id: ShotId): StillPose
  render(scene: Object3D, camera: PerspectiveCamera, target: WebGLRenderTarget): void
}

export function createCast() {
  const slots = [0, 1].map((k) => {
    const slot = {
      still: { value: null as Texture | null },
      stillOn: { value: null as Texture | null },
      stillDepth: { value: null as Texture | null },
      stillView: { value: new Matrix4() },
      stillLens: { value: new Vector2(1, 1) },
      stillNear: { value: 0.02 },
      stillAmount: { value: 0 },
      stillRise: { value: 0 },
      stillClear: { value: 0 },
      stillPanel: { value: 1 },
      stillDrift: { value: 0 },
      stillFeather: { value: 0.05 },
    }
    return { slot, uniforms: Object.fromEntries(Object.entries(slot).map(([name, uniform]) => [name + k, uniform])) }
  })
  const rise = { value: 0 }
  const uniforms: Cast = { rise, ...slots[0].uniforms, ...slots[1].uniforms }
  return { rise, slots: slots.map(({ slot }) => slot), uniforms }
}

type Slot = ReturnType<typeof createCast>["slots"][number]

export function createStill(cast: ReturnType<typeof createCast>, { tier, subject, lamp, image, prepare, from, screen, pose, render }: Options) {
  const layers = cast.slots.map((slot) => {
    const depth = new DepthTexture(SEEN.width, SEEN.height)
    depth.minFilter = depth.magFilter = NearestFilter
    const seen = new WebGLRenderTarget(SEEN.width, SEEN.height, { depthTexture: depth, generateMipmaps: false })
    return { slot, depth, seen, at: new Vector3(), id: null as ShotId | null, progress: 0, soft: 0 }
  })
  const eye = new PerspectiveCamera()
  const pairs = new Map<ShotId, Promise<Pair>>()
  const loaded = new Map<ShotId, Pair>()
  let wanted: ShotId | null = null
  let disposed = false

  const warm = (id: ShotId) => {
    if (pairs.has(id)) return
    const pair = Promise.all([image(`shot_${id}-off${tier}`, true), image(`shot_${id}${tier}`, true)]).then(([off, on]) => {
      if (disposed) {
        off.dispose()
        on.dispose()
        return { off, on }
      }
      prepare(off)
      prepare(on)
      loaded.set(id, { off, on })
      return { off, on }
    })
    pairs.set(id, pair)
    pair.catch((error) => {
      pairs.delete(id)
      console.error(error)
    })
  }

  const across = screen[1].clone().sub(screen[0])
  const down = screen[3].clone().sub(screen[0])
  const spot = new Vector3()
  const softness = (id: ShotId) => {
    const { at, look, tan } = pose(id)
    const focus = at.distanceTo(look)
    const lens = 0.012 / (tan * STILL.spare)
    let sum = 0
    let count = 0
    for (let i = 0; i <= 12; i++)
      for (let j = 0; j <= 8; j++) {
        spot.copy(screen[0]).addScaledVector(across, i / 12).addScaledVector(down, j / 8).applyMatrix4(eye.matrixWorldInverse)
        const depth = -spot.z
        if (depth <= 0 || Math.abs(spot.y) > depth * tan || Math.abs(spot.x) > depth * tan * STILL.aspect) continue
        sum += Math.abs(depth - focus) / focus
        count++
      }
    return count ? ((lens / shots[id].stop) * (sum / count)) / 4 / across.length() : 0
  }

  const project = (layer: (typeof layers)[number], id: ShotId, pair: Pair) => {
    const { at, turn, tan, near } = pose(id)
    const slot: Slot = layer.slot
    layer.id = id
    layer.at.copy(at)
    eye.position.copy(at)
    eye.quaternion.copy(turn)
    eye.fov = MathUtils.radToDeg(2 * Math.atan(tan * STILL.spare))
    eye.aspect = STILL.aspect
    eye.near = near
    eye.far = FAR
    eye.updateProjectionMatrix()
    eye.updateMatrixWorld()
    layer.soft = id === "laptop" ? 0 : softness(id)
    const clear = cast.slots.map((s) => s.stillClear.value)
    cast.slots.forEach((s) => (s.stillClear.value = 0))
    slot.stillDepth.value = null
    render(subject, eye, layer.seen)
    cast.slots.forEach((s, k) => (s.stillClear.value = clear[k]))
    slot.stillClear.value = 0
    slot.still.value = pair.off
    slot.stillOn.value = pair.on
    slot.stillDepth.value = layer.depth
    slot.stillView.value.copy(eye.matrixWorldInverse)
    slot.stillLens.value.set(tan * STILL.spare * STILL.aspect, tan * STILL.spare)
    slot.stillNear.value = near
    slot.stillPanel.value = id === "laptop" ? 0 : 1
  }

  const level = (id: ShotId, bright: number) => bright * STOP * (1 - lamp.value) + (id === "laptop" ? 0 : LIFT * (1 - lamp.value))

  return {
    warm,
    want(id: ShotId | null) {
      wanted = id
      if (id) warm(id)
    },
    update(dt: number, instant: boolean) {
      const pair = wanted && loaded.get(wanted)
      let next = layers.find((l) => l.id === wanted && l.id !== null)
      if (wanted && pair && !next) {
        next = layers.find((l) => l.progress === 0)
        if (next) project(next, wanted, pair)
      }
      const crowded = wanted && pair && !next
      const faintest = layers[0].progress < layers[1].progress ? layers[0] : layers[1]
      const covered = next && next.progress > HANDOVER
      for (const layer of layers) {
        let speed = 0
        if (layer === next) speed = 1 / FADE.in
        else if (crowded && layer === faintest) speed = -1 / FADE.rush
        else if (!wanted || covered) speed = -1 / FADE.out
        layer.progress = MathUtils.clamp(layer.progress + (instant ? Math.sign(speed) : speed * dt), 0, 1)
        layer.slot.stillAmount.value = MathUtils.smoothstep(layer.progress, 0, 1)
        layer.slot.stillClear.value = MathUtils.smoothstep(layer.progress, 0.02, 0.22)
        const drift = layer.at.distanceTo(from)
        layer.slot.stillDrift.value = MathUtils.smoothstep(drift, 0.002, 0.04)
        layer.slot.stillFeather.value = MathUtils.lerp(0.05, 0.7, MathUtils.smoothstep(drift, 0.02, 0.35))
        layer.slot.stillRise.value = layer.id ? shots[layer.id].open * STOP * (1 - lamp.value) : 0
      }
      const rise = wanted ? level(wanted, shots[wanted].bright ?? shots[wanted].open) : 0
      cast.rise.value += (rise - cast.rise.value) * (instant ? 1 : 1 - Math.exp(-dt * 3))
    },
    soft: () => layers.reduce((sum, layer) => Math.max(sum, layer.slot.stillAmount.value * layer.soft), 0),
    dispose() {
      disposed = true
      for (const { off, on } of loaded.values()) {
        off.dispose()
        on.dispose()
      }
      for (const { depth, seen } of layers) {
        depth.dispose()
        seen.dispose()
      }
    },
  }
}
