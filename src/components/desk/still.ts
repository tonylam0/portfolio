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

type Pair = { off: Texture; on: Texture; bare: { off: Texture; on: Texture } | null }

export type StillPose = { at: Vector3; look: Vector3; turn: Quaternion; tan: number; near: number }

export type Cast = Record<string, { value: Texture | Matrix4 | Vector2 | number | null }>

const FAR = 12
const SEEN = { width: 1024, height: 640 }
const STOP = 0.57
const LIFT = 0.45
const FADE = { in: 1.7, out: 1.3, rush: 0.4 }
const HANDOVER = 0.45
const BARED: readonly ShotId[] = ["pens", "rotring", "crime"]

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
  #ifdef ROOM
    uniform sampler2D stillFloorK;
    uniform sampler2D stillBareK;
    uniform sampler2D stillBareOnK;
    uniform float stillBaredK;
    #define DEPTHK stillFloorK
  #else
    #define DEPTHK stillDepthK
  #endif
  float seenK(vec2 spot) {
    return stillNearK * FAR_ / (FAR_ - textureLod(DEPTHK, spot, 0.).r * (FAR_ - stillNearK));
  }
  bool blocksK(float noise) {
    if (stillClearK <= 0.) return false;
    vec3 p = (stillViewK * vec4(vPlace, 1.)).xyz;
    return p.z < 0. && p.z > -stillNearK && all(lessThan(abs(p.xy), -p.z * stillLensK * 1.6)) && noise < stillClearK;
  }
  vec4 layK(float panel, float lamp) {
    vec3 p = (stillViewK * vec4(vPlace, 1.)).xyz;
    vec3 face = cross(dFdx(p), dFdy(p));
    face /= max(length(face), 1e-9);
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
      float facing = dot(face, normalize(-p));
      float plane = dot(face, p);
      float hidden = 0.;
      for (int i = 0; i < 16; i++) {
        float turn = float(i) * 2.39996;
        vec2 near_ = spot + sqrt((float(i) + .5) / 16.) * vec2(cos(turn), sin(turn) * 1.6) * .012;
        float level = dot(face, vec3((near_ * 2. - 1.) * stillLensK, -1.));
        hidden += smoothstep(.003 * SLACK, .008 * SLACK, plane / min(level, -1e-3) - seenK(near_)) / 16.;
      }
      amount *= mix(1., smoothstep(.12, .4, facing) * (1. - smoothstep(0., .4, hidden)), stillDriftK);
      if (amount <= 0.) return vec4(0.);
    }
    float shown = seenK(spot);
    if (stillDriftK < 1.) {
      vec2 texel = vec2(1.5) / SEEN_;
      float around = max(max(seenK(spot + texel), seenK(spot - texel)), max(seenK(spot + texel * vec2(1., -1.)), seenK(spot - texel * vec2(1., -1.))));
      shown = mix(max(shown, around), shown, stillDriftK);
    }
    amount *= 1. - smoothstep(.003 * SLACK, .009 * SLACK, depth - shown - .12 * (1. - stillDriftK));
    if (amount <= 0.) return vec4(0.);
    vec3 c = vec3(0.);
    if (lamp < 1.) c += textureGrad(stillK, spot, dx, dy).rgb * (1. - lamp);
    if (lamp > 0.) c += textureGrad(stillOnK, spot, dx, dy).rgb * lamp;
    #ifdef ROOM
      float bare = stillBaredK * smoothstep(0., .35, stillDriftK);
      if (bare > 0.) {
        vec3 d = vec3(0.);
        if (lamp < 1.) d += textureGrad(stillBareK, spot, dx, dy).rgb * (1. - lamp);
        if (lamp > 0.) d += textureGrad(stillBareOnK, spot, dx, dy).rgb * lamp;
        c = mix(c, d, bare);
      }
    #endif
    return vec4(expose(c, rise * (1. - panel) - stillRiseK), amount);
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
  ${["0", "1"].map((k) => slotFunctions.replace(/(still\w*|blocks|lay|seen|DEPTH)K\b/g, `$1${k}`)).join("")}
  void clearView() {
    float noise = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
    if (blocks0(noise) || blocks1(noise)) discard;
  }
  vec4 stillOver(float panel, float lamp) {
    vec4 a = lay0(panel, lamp);
    vec4 b = lay1(panel, lamp);
    return vec4((a.rgb * a.a + b.rgb * b.a) / max(a.a + b.a, 1e-4), 1. - (1. - a.a) * (1. - b.a));
  }
`
  .replaceAll("FAR_", FAR.toFixed(1))
  .replaceAll("SEEN_", `vec2(${SEEN.width}., ${SEEN.height}.)`)

type Options = {
  tier: string
  subject: Object3D
  loose: Object3D[]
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
      stillFloor: { value: null as Texture | null },
      stillBare: { value: null as Texture | null },
      stillBareOn: { value: null as Texture | null },
      stillBared: { value: 0 },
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

export function createStill(cast: ReturnType<typeof createCast>, { tier, subject, loose, lamp, image, prepare, from, screen, pose, render }: Options) {
  const depthTarget = () => {
    const depth = new DepthTexture(SEEN.width, SEEN.height)
    depth.minFilter = depth.magFilter = NearestFilter
    return { depth, seen: new WebGLRenderTarget(SEEN.width, SEEN.height, { depthTexture: depth, generateMipmaps: false }) }
  }
  const layers = cast.slots.map((slot) => {
    return { slot, whole: depthTarget(), floor: depthTarget(), at: new Vector3(), id: null as ShotId | null, progress: 0, soft: 0 }
  })
  const eye = new PerspectiveCamera()
  const pairs = new Map<ShotId, Promise<Pair>>()
  const loaded = new Map<ShotId, Pair>()
  let wanted: ShotId | null = null
  let disposed = false

  const warm = (id: ShotId) => {
    if (pairs.has(id)) return
    const names = [`shot_${id}-off${tier}`, `shot_${id}${tier}`, ...(BARED.includes(id) ? [`bare_${id}-off`, `bare_${id}`] : [])]
    const pair = Promise.all(names.map((name) => image(name, true))).then((textures) => {
      const [off, on, bareOff, bareOn] = textures
      const pair = { off, on, bare: bareOff ? { off: bareOff, on: bareOn } : null }
      if (disposed) textures.forEach((t) => t.dispose())
      else {
        textures.forEach(prepare)
        loaded.set(id, pair)
      }
      return pair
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
    slot.stillDepth.value = slot.stillFloor.value = null
    render(subject, eye, layer.whole.seen)
    if (pair.bare) {
      const shown = loose.filter((o) => o.visible)
      shown.forEach((o) => (o.visible = false))
      render(subject, eye, layer.floor.seen)
      shown.forEach((o) => (o.visible = true))
    }
    cast.slots.forEach((s, k) => (s.stillClear.value = clear[k]))
    slot.stillClear.value = 0
    slot.still.value = pair.off
    slot.stillOn.value = pair.on
    slot.stillDepth.value = layer.whole.depth
    slot.stillFloor.value = pair.bare ? layer.floor.depth : layer.whole.depth
    slot.stillBare.value = pair.bare?.off ?? null
    slot.stillBareOn.value = pair.bare?.on ?? null
    slot.stillBared.value = pair.bare ? 1 : 0
    slot.stillView.value.copy(eye.matrixWorldInverse)
    slot.stillLens.value.set(tan * STILL.spare * STILL.aspect, tan * STILL.spare)
    slot.stillNear.value = near
    slot.stillPanel.value = id === "laptop" ? 0 : 1
  }

  return {
    warm,
    want(id: ShotId | null) {
      wanted = id
      if (id) warm(id)
    },
    update(dt: number, instant: boolean, feather: number) {
      cast.rise.value = LIFT * (1 - lamp.value)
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
        layer.slot.stillFeather.value = MathUtils.lerp(feather, 0.7, MathUtils.smoothstep(drift, 0.02, 0.35))
        layer.slot.stillRise.value = layer.id ? shots[layer.id].open * STOP * (1 - lamp.value) : 0
      }
    },
    soft: () => layers.reduce((sum, layer) => Math.max(sum, layer.slot.stillAmount.value * layer.soft), 0),
    dispose() {
      disposed = true
      for (const { off, on, bare } of loaded.values()) for (const t of [off, on, bare?.off, bare?.on]) t?.dispose()
      for (const { whole, floor } of layers)
        for (const { depth, seen } of [whole, floor]) {
          depth.dispose()
          seen.dispose()
        }
    },
  }
}
