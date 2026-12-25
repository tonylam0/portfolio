import {
  AddEquation,
  Box3,
  BufferAttribute,
  CanvasTexture,
  CustomBlending,
  LinearMipmapLinearFilter,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MirroredRepeatWrapping,
  NoColorSpace,
  NoToneMapping,
  OneFactor,
  PerspectiveCamera,
  Quaternion,
  Raycaster,
  Scene,
  Sprite,
  SrcAlphaFactor,
  SpriteMaterial,
  SRGBColorSpace,
  Vector2,
  Vector3,
  WebGLRenderer,
  ZeroFactor,
  BufferGeometry,
  type Object3D,
  Texture,
} from "three"
import { picture, unpack } from "./files"
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js"
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js"
import { createGlass } from "./glass"
import { graded, type LampOn } from "./grade"
import { createHole, createOpening } from "./opening"
import { corners, createProjection } from "./project"
import { createStack } from "./stack"
import { createUnderline } from "./underline"
import { createCast, createStill, STILL, type StillPose } from "./still"
import { bookOf, itemIds, items, shotOf, shots, type BookId, type ItemId, type ShotId, type SubjectId } from "./items"

export const SCREEN = { width: 1440, height: 954 }
const SCREEN_CORNER = 0.0068
export const SCREEN_ROUNDING = `${((SCREEN_CORNER / 0.2957) * SCREEN.width).toFixed(1)}px`

const HOME = { at: new Vector3(0.005, 0.48, 1.09), look: new Vector3(0.005, 0.228, -0.14), fov: 40.5, aspect: 16 / 9 }
const YAW = MathUtils.degToRad(11)
const PITCH = MathUtils.degToRad(6)
const HOVER_LIGHT = { laptop: 0.6, shot: 0.7, other: 1.6 }
const NEAR = 0.02
const SWING = 0.55
const DETOUR = 0.75
const CARD = { width: 0.14, height: (0.14 * 7) / 11, away: 0.3575, turn: MathUtils.degToRad(7), least: 680 }
const DOLLY = { in: 2.4, out: 1.9, push: 0.07, pushTime: 16 }
const GLOW_FRAME = 30
const SETTLE = 250
const MOVING_RATIO = 1.1
const RAIN_FRAME = 1000 / 24
const GRAIN_FRAME = 1000 / 8
const MAX_RATIO = 2
const LAMP = new Vector3(-0.366, 0.288, 0.014)

export type DeskView = { kind: "desk" } | { kind: "laptop" } | { kind: "book"; id: BookId } | { kind: "item"; id: SubjectId }

export type Desk = {
  show(view: DeskView): void
  hover(id: ItemId | null): void
  light(on: boolean): void
  live(on: boolean): void
  scroll(distance: number): void
  dispose(): void
}

type Options = {
  canvas: HTMLCanvasElement
  pane: HTMLCanvasElement
  grain: HTMLElement
  display: HTMLElement
  card: HTMLElement
  tip: HTMLElement
  reducedMotion: boolean
  onHover(id: ItemId | null): void
  onPick(id: ItemId | null): void
  onArrive(atLaptop: boolean): void
  onCover(solid: boolean): void
}

type Drag = { pointer: number; x: number; y: number; fromX: number; fromY: number; moved: boolean; held: boolean }

type Pose = { at: Vector3; turn: Quaternion; tan: number; near: number }

type Part = { mesh: Mesh<BufferGeometry, MeshBasicMaterial>; item: ItemId | null }

export async function createDesk({ canvas, pane, grain, display, card, tip, reducedMotion, onHover, onPick, onArrive, onCover }: Options): Promise<Desk> {
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance", stencil: false })
  renderer.toneMapping = NoToneMapping
  const small = Math.min(renderer.capabilities.maxTextureSize, 8192) < 4096 || matchMedia("(pointer: coarse)").matches
  const tier = small ? "-sm" : ""

  const image = async (name: string, flipY = false) => {
    const t = new Texture(await picture(`${name}.webp`, flipY))
    t.colorSpace = SRGBColorSpace
    t.flipY = false
    t.needsUpdate = true
    t.minFilter = LinearMipmapLinearFilter
    t.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy())
    return t
  }
  const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const [model, room, curtain, left, right, stacked, city, page] = await Promise.all([
    unpack("desk.bin").then((data) => gltf.parseAsync(data, "")),
    image(`room-off${tier}`),
    image(`curtain-off${tier}`),
    image(`left-off${tier}`),
    image(`right-off${tier}`),
    image(`books-off${tier}`),
    image("city", true),
    image(`laptop${tier}`),
  ])
  const atlas: Record<string, Texture> = { atlas_room: room, atlas_curtain: curtain, atlas_left: left, atlas_right: right, atlas_books: stacked }
  page.colorSpace = NoColorSpace
  const lamp = { value: 0 }
  const cast = createCast()
  const on: Record<string, LampOn> = {
    atlas_room: { map: { value: null }, lamp, cast: cast.uniforms, room: true },
    atlas_curtain: { map: { value: null }, lamp, cast: cast.uniforms, room: true },
    atlas_left: { map: { value: null }, lamp, cast: cast.uniforms },
    atlas_right: { map: { value: null }, lamp, cast: cast.uniforms },
    atlas_books: { map: { value: null }, lamp, cast: cast.uniforms },
  }
  city.wrapS = city.wrapT = MirroredRepeatWrapping

  const scene = new Scene()
  scene.add(model.scene)
  const hole = createHole()
  const owner = new Map<string, ItemId>(itemIds.flatMap((id) => items[id].meshes.map((m) => [m, id] as const)))
  const parts: Part[] = []
  const targets: Mesh[] = []
  const loose: Mesh[] = []
  let screenMesh: Mesh | null = null
  let glassMesh: Mesh | null = null
  const opening = createOpening(page, lamp, cast.uniforms)
  model.scene.updateMatrixWorld(true)
  model.scene.traverse((o: Object3D) => {
    if (!(o instanceof Mesh)) return
    targets.push(o)
    const item = owner.get(o.name) ?? null
    o.userData.item = item
    if (o.name === "glass") {
      glassMesh = o
      o.material = hole
      return
    }
    if (o.name === "screen") {
      screenMesh = o
      loose.push(o)
      o.material = opening
      return
    }
    const sheet = (o.material as MeshBasicMaterial).name
    if (sheet !== "atlas_room" && sheet !== "atlas_curtain") loose.push(o)
    const sunk = { value: 0 }
    o.userData.sunk = sunk
    o.material = graded(new MeshBasicMaterial({ map: atlas[sheet], toneMapped: false }), { on: { ...on[sheet], sunk } })
    parts.push({ mesh: o, item })
  })
  if (!screenMesh) throw new Error("desk.glb has no screen")
  if (!glassMesh) throw new Error("desk.glb has no glass")
  const quad = corners(screenMesh)
  const project = createProjection(quad, SCREEN)
  shapeScreen(screenMesh, quad)
  const underline = createUnderline(model.scene.getObjectByName("goals") as Mesh)
  scene.add(underline.stroke)
  const glass = createGlass({ canvas: pane, map: city, lamp, quad: corners(glassMesh) })
  const reach = targets.map((mesh) => ({ mesh, box: new Box3().setFromObject(mesh, true), entry: 0 }))

  const glow = glowTexture()
  const glowSprite = (color: number, at: Vector3, size: number) => {
    const sprite = new Sprite(
      new SpriteMaterial({ map: glow, color, opacity: 0, blending: CustomBlending, blendEquation: AddEquation, blendSrc: SrcAlphaFactor, blendDst: OneFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneFactor, depthWrite: false, depthTest: false }),
    )
    sprite.position.copy(at)
    sprite.scale.setScalar(size)
    scene.add(sprite)
    return sprite
  }
  const halo = glowSprite(0xff6a48, LAMP, 0.95)
  const screenGlow = glowSprite(0xffe9cc, quad[0].clone().add(quad[2]).multiplyScalar(0.5), 0.8)

  const camera = new PerspectiveCamera(HOME.fov, 1, NEAR, 12)
  const boxes = new Map<ItemId, Box3>()
  for (const id of itemIds) {
    const box = new Box3()
    for (const name of items[id].meshes) {
      const mesh = model.scene.getObjectByName(name)
      if (mesh) box.expandByObject(mesh, true)
    }
    if (id === "marginplace") box.expandByPoint(underline.centre)
    boxes.set(id, box)
  }

  const stack = createStack({
    scene,
    camera,
    cast: cast.uniforms,
    lamp,
    image,
    reducedMotion,
    onCover: (solid) => {
      floodSolid = solid
      onCover(solid)
    },
    shelved: (id) => ({
      mesh: parts.find((p) => p.item === `book-${id}`)!.mesh,
      centre: boxes.get(`book-${id}`)!.getCenter(new Vector3()),
    }),
  })

  const shotPose = (id: ShotId): StillPose => {
    const shot = shots[id]
    const from = new Vector3(...shot.at)
    const to = new Vector3(...shot.look)
    const turned = new Quaternion().setFromRotationMatrix(new Matrix4().lookAt(from, to, new Vector3(...shot.up)))
    return { at: from, look: to, turn: turned, tan: Math.tan(MathUtils.degToRad(shot.fov / 2)), near: shot.near }
  }
  const still = createStill(cast, {
    tier,
    subject: model.scene,
    loose,
    lamp,
    image,
    prepare: (t) => renderer.initTexture(t),
    from: camera.position,
    screen: quad,
    pose: shotPose,
    render: (subject, eye, target) => {
      const shown = subject.visible
      subject.visible = true
      renderer.setRenderTarget(target)
      renderer.clear()
      renderer.render(subject, eye)
      renderer.setRenderTarget(null)
      subject.visible = shown
    },
  })
  const base: Pose = { at: new Vector3(), turn: new Quaternion(), tan: 1, near: NEAR }
  let homeTan = 1
  let goalTan = 1
  const origin: StillPose = { at: new Vector3(), look: new Vector3(), turn: new Quaternion(), tan: 1, near: NEAR }
  const travel = { t: 1, time: 1, held: 0 }
  let framed: StillPose | null = null
  const smooth = (t: number) => t * t * t * (t * (t * 6 - 15) + 10)
  const frameTan = (tan: number, wide: number) =>
    Math.min(Math.max(tan, (tan * wide) / camera.aspect), Math.max(tan * STILL.spare * STILL.aspect * 0.95, tan * wide) / camera.aspect)

  let view: DeskView = { kind: "desk" }
  let hovered: ItemId | null = null
  let lampOn = false
  let onReady = false
  let away = 1
  let screenShown = false
  let placed = ""
  let displayed: boolean | null = null
  let moving = false
  let moved = -Infinity
  let probed = 0
  let floodSolid = false
  let lampShown = ""
  let softened = "0.0"
  let drag: Drag | null = null
  const heading = new Vector2()
  const look = new Vector2()
  const at = HOME.at.clone()
  const target = HOME.look.clone()
  const glowing = new Map<ItemId, number>()
  let width = 1
  let height = 1
  let ratio = Math.min(devicePixelRatio, MAX_RATIO)
  let turn = YAW
  let awake = performance.now() + 2000

  const wake = (ms = 900) => {
    awake = Math.max(awake, performance.now() + ms)
    ask()
  }

  const cardQuad = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([x, y]) => {
    const [a, b] = [(x * CARD.width) / 2, (y * CARD.height) / 2]
    const [cos, sin] = [Math.cos(CARD.turn), Math.sin(CARD.turn)]
    const [middleX, , middleZ] = shots.egg3.look
    return new Vector3(a * cos - b * sin + middleX, shots.egg3.at[1] - CARD.away, middleZ - a * sin - b * cos)
  })
  let pin: ReturnType<typeof createProjection> | null = null
  let written = 0
  const pinCard = () => {
    const s = smooth(travel.t)
    const reading = view.kind === "item" && view.id === "egg3"
    const before = written
    written = reading ? Math.max(written, MathUtils.smoothstep(s, 0.5, 0.75)) : Math.min(written, 1 - MathUtils.smoothstep(s, 0.2, 0.5))
    if (!pin || (!written && !before)) return
    const place = pin(camera, width, height)
    const stage = card.parentElement!.style
    stage.visibility = written && place ? "visible" : "hidden"
    stage.opacity = written.toFixed(3)
    if (place) card.style.transform = place
  }

  const resize = () => {
    width = canvas.clientWidth
    height = canvas.clientHeight
    renderer.setPixelRatio(moving ? Math.min(ratio, MOVING_RATIO) : ratio)
    renderer.setSize(width, height, false)
    glass.resize(width, Math.min(devicePixelRatio, MAX_RATIO))
    camera.aspect = width / height
    const wide = Math.tan(MathUtils.degToRad(HOME.fov / 2)) * HOME.aspect
    const fov = MathUtils.radToDeg(2 * Math.atan(wide / camera.aspect))
    homeTan = Math.tan(MathUtils.degToRad(MathUtils.clamp(fov, 34, 52) / 2))
    const seen = homeTan * camera.aspect
    turn = YAW + Math.max(0, Math.atan(wide) - Math.atan(seen))
    const cardTan = frameTan(Math.tan(MathUtils.degToRad(shots.egg3.fov / 2)), shots.egg3.wide)
    const across = Math.max(CARD.least, (CARD.width / CARD.away / 2 / cardTan) * height)
    canvas.parentElement?.style.setProperty("--postcard", `${across.toFixed(1)}px`)
    pin = createProjection(cardQuad, { width: across, height: (across * CARD.height) / CARD.width })
    wake()
  }

  const forward = new Vector3()
  const goalAt = new Vector3()
  const goalLook = new Vector3()
  const laptopEye = new Vector3(...shots.laptop.at)
  const aim = () => {
    const x = look.x
    const y = look.y
    goalAt.copy(HOME.at)
    goalLook.copy(HOME.look)
    goalTan = homeTan
    if (view.kind === "laptop") {
      const right_ = quad[1].clone().sub(quad[0])
      const down = quad[3].clone().sub(quad[0])
      const normal = down.clone().cross(right_).normalize()
      goalLook.copy(quad[0]).add(quad[2]).multiplyScalar(0.5)
      const reach = goalLook.distanceTo(laptopEye)
      goalAt.copy(goalLook).addScaledVector(normal, reach)
      goalTan = Math.max(down.length() / 2, right_.length() / 2 / camera.aspect) / reach / 0.86
      return
    }
    forward.copy(goalLook).sub(goalAt)
    const distance = forward.length()
    const yaw = Math.atan2(forward.x, -forward.z) + x * turn
    const pitch = Math.asin(forward.y / distance) + y * PITCH
    forward.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch))
    goalLook.copy(goalAt).addScaledVector(forward, distance)
  }

  const upright = new Matrix4()
  const crown = new Vector3()
  const gaze = new Vector3()
  let swung = false
  let stayed = false
  let settled = 0
  let scrolled = 0
  let scrolling = 0
  let lift = 0
  const frameCamera = (dt: number) => {
    base.at.copy(at)
    base.turn.setFromRotationMatrix(upright.lookAt(at, target, camera.up))
    travel.t = reducedMotion ? 1 : Math.min(1, travel.t + dt / travel.time)
    const s = smooth(travel.t)
    const goal = framed ?? base
    let tan = framed && view.kind === "item" ? frameTan(framed.tan, shots[view.id].wide) : goal.tan
    let near = goal.near
    const writing = view.kind === "item" && view.id === "egg3"
    camera.position.copy(goal.at)
    if (framed) {
      if (travel.t > 0.8 && !reducedMotion && !writing) travel.held += dt
      const p = Math.min(1, travel.held / DOLLY.pushTime)
      tan *= 1 - DOLLY.push * p * p * (3 - 2 * p)
    }
    camera.quaternion.copy(goal.turn)
    let seen = tan
    if (s < 1) {
      const halfway = (origin.at.z + goal.at.z) / 2
      const low = Math.min(origin.at.y, goal.at.y) < 0
      const bow = Math.max(framed && swung ? Math.max(0.2, SWING - halfway) : 0, low ? DETOUR - halfway : 0)
      camera.position.lerpVectors(origin.at, camera.position, s)
      camera.quaternion.slerpQuaternions(origin.turn, goal.turn, s)
      if (bow > 0) {
        camera.position.z += bow * 4 * s * (1 - s)
        crown.set(0, 1, 0).applyQuaternion(camera.quaternion)
        gaze.lerpVectors(origin.look, framed?.look ?? target, s)
        camera.quaternion.setFromRotationMatrix(upright.lookAt(camera.position, gaze, crown))
      }
      near = NEAR + (origin.near - NEAR) * (1 - s) ** 24 + (near - NEAR) * s ** 24
      seen = MathUtils.lerp(origin.tan, tan, s)
    }
    camera.near = near
    camera.fov = MathUtils.radToDeg(2 * Math.atan(seen))
    if (view.kind === "book") lift = camera.aspect < 1 ? Math.min(scrolled, height) : 0
    else lift = reducedMotion || lift < 0.5 ? 0 : lift * Math.exp(-dt * 14)
    if (lift > 0) camera.setViewOffset(width, height, 0, lift, width, height)
    else if (camera.view?.enabled) camera.clearViewOffset()
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
    settled = view.kind === "laptop" ? settled + dt : 0
    if (view.kind === "item") {
      if (stayed || reducedMotion || travel.t > 0.18) still.want(view.id)
    } else still.want(view.kind === "laptop" && (reducedMotion || settled > 0.35) ? "laptop" : null)
    still.update(dt, reducedMotion, camera.aspect < 1 ? 0.3 : 0.05)
    return framed ? (stayed ? 1 : s) : 1 - s
  }
  const cut = (next: DeskView) => {
    if (next.kind !== "item" && !framed) return
    origin.at.copy(camera.position)
    origin.turn.copy(camera.quaternion)
    origin.tan = Math.tan(MathUtils.degToRad(camera.fov / 2))
    origin.near = camera.near
    camera.getWorldDirection(origin.look).multiplyScalar(framed ? framed.look.distanceTo(camera.position) : 1).add(camera.position)
    const leaving = framed
    framed = next.kind === "item" ? shotPose(next.id) : null
    stayed = !!leaving && !!framed
    swung = !!leaving && !!framed && Math.max(leaving.near, framed.near) > 0.1
    if (next.kind === "item") still.warm(next.id)
    travel.t = travel.held = 0
    travel.time = framed ? DOLLY.in : DOLLY.out
  }

  const update = (dt: number) => {
    const ease = (speed: number) => (reducedMotion ? 1 : 1 - Math.exp(-dt * speed))
    const atLaptop = view.kind === "laptop"
    look.lerp(heading, ease(18))
    aim()
    const pace = ease(view.kind === "desk" ? (drag?.held && drag.moved ? 24 : 6) : 4.8)
    at.lerp(goalAt, pace)
    target.lerp(goalLook, pace)
    base.tan += (goalTan - base.tan) * pace
    const close = frameCamera(dt)

    const lit = lampOn && onReady ? 1 : 0
    lamp.value += (lit - lamp.value) * ease(lit ? 24 : 13)
    if (Math.abs(lit - lamp.value) < 0.002) lamp.value = lit
    away += ((atLaptop ? 0 : 1) - away) * ease(5)
    halo.material.opacity = 0.22 * lamp.value * (1 - close)
    screenGlow.material.opacity = 0.2 * (1 - lamp.value) * away * (1 - close)
    for (const { mesh, item } of parts) {
      if (!item) continue
      const goal = hovered === item && !(view.kind === "item" && view.id === item) ? 1 : 0
      let g = glowing.get(item) ?? 0
      g += (goal - g) * ease(12)
      glowing.set(item, g)
      mesh.material.color.setScalar(1 + (item === "laptop" ? HOVER_LIGHT.laptop : shotOf(item) ? MathUtils.lerp(HOVER_LIGHT.other, HOVER_LIGHT.shot, lamp.value) : HOVER_LIGHT.other) * g)
    }
    stack.update(dt, lamp.value)
    underline.update(dt, hovered === "marginplace", reducedMotion)

    const arrived = atLaptop && travel.t === 1 && at.distanceTo(goalAt) < 0.0012 && target.distanceTo(goalLook) < 0.0012
    if (arrived) {
      camera.position.copy(goalAt)
      camera.lookAt(goalLook)
      camera.updateMatrixWorld()
    }
    if (arrived !== screenShown) {
      screenShown = arrived
      onArrive(arrived)
    }
    model.scene.visible = !floodSolid
    halo.visible = halo.material.opacity > 0.001
    screenGlow.visible = screenGlow.material.opacity > 0.001
    const matrix = project(camera, width, height)
    const shown = matrix !== null && model.scene.visible && opening.uniforms.live.value === 1
    if (shown !== displayed) display.style.visibility = (displayed = shown) ? "" : "hidden"
    if (matrix && matrix !== placed) display.style.transform = placed = matrix
    const soft = (shown ? Math.round(still.soft() * SCREEN.width * 5) / 5 : 0).toFixed(1)
    if (soft !== softened) {
      softened = soft
      if (Number(soft)) display.style.setProperty("--soft", `blur(${soft}px)`)
      else display.style.removeProperty("--soft")
    }
    glass.place(camera, width, height)
    pinCard()
    const lamplight = lamp.value.toFixed(3)
    if (lamplight !== lampShown) display.style.setProperty("--lamp", (lampShown = lamplight))
  }

  let frame = 0
  let timer = 0
  let disposed = false
  let last = performance.now()
  let rained = 0
  let grained = 0
  let active = false
  let pointer: { x: number; y: number } | null = null
  const from = new Vector3()
  const facing = new Quaternion()
  const slow: number[] = []
  const pace = (gap: number) => {
    if (gap > 200) return
    slow.push(gap)
    if (slow.length < 24) return
    const typical = slow.sort((a, b) => a - b)[12]
    slow.length = 0
    if (typical > 21 && ratio > 1) {
      ratio = Math.max(1, ratio * 0.8)
      resize()
    }
  }
  const tick = (now: number) => {
    frame = 0
    if (pointer && now - probed > 30) {
      probed = now
      const { x, y } = pointer
      pointer = null
      setHover(hit(x, y))
      if (hovered) placeTip(x, y)
    }
    const busy = now < awake
    const resting = active && !moving && !drag && now > scrolling && now - last < GLOW_FRAME
    if (busy && resting) return ask()
    if (busy) {
      const gap = now - last
      if (active && moving) pace(gap)
      last = now
      from.copy(camera.position)
      facing.copy(camera.quaternion)
      update(Math.min(active ? gap / 1000 : 1 / 60, 0.1))
      if (from.distanceTo(camera.position) > 2e-4 || facing.angleTo(camera.quaternion) > 3e-4 || Math.abs(goalTan - base.tan) > 1e-3) {
        moved = now
        awake = Math.max(awake, now + SETTLE + 60)
      }
      const moves = !!drag?.held || now - moved < SETTLE
      if (moves !== moving) {
        moving = moves
        renderer.setPixelRatio(moving ? Math.min(ratio, MOVING_RATIO) : ratio)
      }
      renderer.render(scene, camera)
    }
    active = busy
    if (model.scene.visible && ((busy && moving) || (!reducedMotion && now - rained > (screenShown ? 250 : RAIN_FRAME) - 6))) {
      rained = now
      glass.draw(camera, reducedMotion ? 0 : now / 1000)
    }
    if (!reducedMotion) {
      if (now - grained > GRAIN_FRAME - 6) {
        grained = now
        grain.style.transform = `translate(${Math.round(Math.random() * 380 - 190)}px, ${Math.round(Math.random() * 380 - 190)}px)`
      }
    }
    if (busy || pointer) return ask()
    if (!reducedMotion) timer = window.setTimeout(ask, RAIN_FRAME - 8)
  }
  const ask = () => {
    window.clearTimeout(timer)
    if (!frame && !disposed) frame = requestAnimationFrame(tick)
  }

  const ray = new Raycaster()
  const ndc = new Vector2()
  const entry = new Vector3()
  const hit = (x: number, y: number): ItemId | null => {
    ndc.set((x / width) * 2 - 1, 1 - (y / height) * 2)
    ray.setFromCamera(ndc, camera)
    ray.near = camera.near
    if (view.kind === "book") return stack.mesh && ray.intersectObject(stack.mesh, false).length ? `book-${view.id}` : null
    let nearest = Infinity
    let item: ItemId | null = null
    for (const r of reach) r.entry = ray.ray.intersectBox(r.box, entry)?.distanceTo(ray.ray.origin) ?? Infinity
    for (const { mesh, entry: from } of reach.sort((a, b) => a.entry - b.entry)) {
      if (from >= nearest) break
      const first = mesh.visible ? ray.intersectObject(mesh, false)[0] : undefined
      if (!first || first.distance >= nearest) continue
      nearest = first.distance
      item = mesh.name === "goals" && underline.over(first.point) ? "marginplace" : mesh.userData.item
    }
    return item
  }
  const placeTip = (x: number, y: number) => {
    const wide = tip.offsetWidth || 220
    const tall = tip.offsetHeight || 40
    const left_ = Math.max(8, x + 18 + wide > width - 8 ? x - wide - 14 : x + 18)
    const top = Math.max(8, y + 20 + tall > height - 8 ? y - tall - 12 : y + 20)
    tip.style.transform = `translate(${Math.round(left_)}px, ${Math.round(top)}px)`
  }
  const setHover = (id: ItemId | null) => {
    if (id === hovered) return
    hovered = id
    const b = id && bookOf(id)
    if (b) void stack.warm(b)
    const s = id && shotOf(id)
    if (s) still.warm(s)
    onHover(id)
    wake(480)
  }
  const onMove = (e: PointerEvent) => {
    if (!drag?.held) {
      if (e.pointerType === "touch") return
      pointer = { x: e.clientX, y: e.clientY }
      return ask()
    }
    if (e.pointerId !== drag.pointer) return
    const dx = e.clientX - drag.x
    const dy = e.clientY - drag.y
    if (!drag.moved) {
      if (Math.hypot(dx, dy) < (e.pointerType === "touch" ? 8 : 4)) return
      drag.moved = true
      canvas.setPointerCapture(e.pointerId)
      canvas.dataset.dragging = ""
      setHover(null)
    }
    if (view.kind === "book") {
      stack.spin.set(limit(drag.fromX + (dx / width) * 2.2), limit(drag.fromY - (dy / height) * 2.2))
    } else if (view.kind === "desk") {
      const tall = MathUtils.degToRad(camera.fov)
      const wide = 2 * Math.atan(Math.tan(tall / 2) * camera.aspect)
      heading.set(limit(drag.fromX - ((dx / width) * wide) / turn), limit(drag.fromY + ((dy / height) * tall) / PITCH))
    }
    wake()
  }
  const onDown = (e: PointerEvent) => {
    if (e.button !== 0 || drag?.held) return
    const from = view.kind === "book" ? stack.spin : heading
    drag = { pointer: e.pointerId, x: e.clientX, y: e.clientY, fromX: from.x, fromY: from.y, moved: false, held: true }
    wake()
  }
  const onUp = (e: PointerEvent) => {
    if (!drag || e.pointerId !== drag.pointer) return
    drag.held = false
    delete canvas.dataset.dragging
    wake()
  }
  const onClick = (e: MouseEvent) => {
    const dragged = drag?.moved
    drag = null
    if (!dragged) onPick(hit(e.clientX, e.clientY))
  }
  const onLeave = () => {
    pointer = null
    setHover(null)
  }
  const observer = new ResizeObserver(resize)
  observer.observe(canvas)
  canvas.addEventListener("pointermove", onMove)
  canvas.addEventListener("pointerdown", onDown)
  canvas.addEventListener("pointerup", onUp)
  canvas.addEventListener("pointercancel", onUp)
  canvas.addEventListener("pointerleave", onLeave)
  canvas.addEventListener("click", onClick)
  resize()
  aim()
  at.copy(goalAt)
  base.tan = goalTan
  target.copy(goalLook)
  update(0)
  renderer.render(scene, camera)
  glass.draw(camera, 0)
  ask()

  void Promise.all([image(`room${tier}`), image(`curtain${tier}`), image(`left${tier}`), image(`right${tier}`), image(`books${tier}`)])
    .then(async (lit) => {
      ;[on.atlas_room.map.value, on.atlas_curtain.map.value, on.atlas_left.map.value, on.atlas_right.map.value, on.atlas_books.map.value] = lit
      for (const t of lit) {
        await new Promise((resolve) => setTimeout(resolve, 60))
        if (disposed) return lit.forEach((t) => t.dispose())
        renderer.initTexture(t)
      }
      onReady = true
      wake()
    })
    .catch((error) => console.error(error))

  return {
    show(next) {
      cut(next)
      view = next
      scrolled = 0
      stack.show(next.kind === "book" ? next.id : null)
      setHover(null)
      wake(next.kind === "item" ? (DOLLY.in + DOLLY.pushTime) * 1000 : 2500)
    },
    hover(id) {
      setHover(id)
      if (!id) return
      const centre = boxes.get(id)!.getCenter(new Vector3()).project(camera)
      placeTip(((centre.x + 1) / 2) * width, ((1 - centre.y) / 2) * height)
    },
    scroll(distance) {
      scrolled = Math.max(0, distance)
      scrolling = performance.now() + 200
      wake(200)
    },
    live(on) {
      opening.uniforms.live.value = on ? 1 : 0
      wake(100)
    },
    light(on) {
      lampOn = on
      wake(1500)
    },
    dispose() {
      disposed = true
      cancelAnimationFrame(frame)
      window.clearTimeout(timer)
      glass.dispose()
      observer.disconnect()
      canvas.removeEventListener("pointermove", onMove)
      canvas.removeEventListener("pointerdown", onDown)
      canvas.removeEventListener("pointerup", onUp)
      canvas.removeEventListener("pointercancel", onUp)
      canvas.removeEventListener("pointerleave", onLeave)
      canvas.removeEventListener("click", onClick)
      stack.dispose()
      still.dispose()
      scene.traverse((o) => {
        if (o instanceof Mesh) o.geometry.dispose()
      })
      for (const t of [room, curtain, left, right, stacked, page, glow, ...Object.values(on).map((o) => o.map.value)]) t?.dispose()
      renderer.dispose()
    },
  }
}

const limit = (v: number) => MathUtils.clamp(v, -1, 1)

function shapeScreen(mesh: Mesh, quad: Vector3[]) {
  const across = quad[1].clone().sub(quad[0])
  const down = quad[3].clone().sub(quad[0])
  const wide = SCREEN_CORNER / across.length()
  const tall = SCREEN_CORNER / down.length()
  const steps = 24
  const rim: [number, number][] = [[1, 1], [0, 1]]
  for (let i = 0; i <= steps; i++) {
    const a = ((Math.PI / 2) * i) / steps
    rim.push([wide * (1 - Math.cos(a)), tall * (1 - Math.sin(a))])
  }
  for (let i = 0; i <= steps; i++) {
    const a = ((Math.PI / 2) * i) / steps
    rim.push([1 - wide * (1 - Math.sin(a)), tall * (1 - Math.cos(a))])
  }
  const places = rim.flatMap(([u, v]) => mesh.worldToLocal(quad[0].clone().addScaledVector(across, u).addScaledVector(down, v)).toArray())
  const faces = rim.slice(2).flatMap((_, i) => [0, i + 2, i + 1])
  const geometry = new BufferGeometry()
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(places), 3))
  geometry.setAttribute("uv", new BufferAttribute(new Float32Array(rim.flat()), 2))
  geometry.setIndex(faces)
  mesh.geometry.dispose()
  mesh.geometry = geometry
}

function glowTexture() {
  const size = 256
  const c = document.createElement("canvas")
  c.width = c.height = size
  const g = c.getContext("2d")!
  const fill = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  for (let i = 0; i <= 12; i++) fill.addColorStop(i / 12, `rgba(255,255,255,${((1 - i / 12) ** 2.6).toFixed(4)})`)
  g.fillStyle = fill
  g.fillRect(0, 0, size, size)
  const t = new CanvasTexture(c)
  t.colorSpace = SRGBColorSpace
  return t
}
