import {
  BoxGeometry,
  Color,
  Euler,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  PlaneGeometry,
  Quaternion,
  ShaderMaterial,
  Vector2,
  Vector3,
  type PerspectiveCamera,
  type Scene,
  type Texture,
} from "three"
import { graded } from "./grade"
import type { Cast } from "./still"
import { bookOrder, books, type BookId } from "./items"

const OPEN_SECONDS = 1.3
const CLOSE_SECONDS = 1.1
const CLEAR = 0.18
const OVER_READING = 0.041
const ASIDE: Record<BookId, number> = {
  vagabond: 0.042,
  goggins: 0.041,
  vinland: 0.028,
  "1984": 0.016,
  frankenstein: -0.01,
  kingdom: 0.004,
}
const GRAVITY = 2.6
const BOUNCE = 0.24
const POSE = [-0.496, 0.481, 0.148] as const
const SOLID = 0.92
const PAPER = new Color(0xcdb98f)
const WHITE = new Color(1, 1, 1)
const WHOLE = new Vector3(1, 1, 1)
const LYING = new Quaternion().setFromRotationMatrix(
  new Matrix4().makeBasis(new Vector3(0, 0, -1), new Vector3(-1, 0, 0), new Vector3(0, 1, 0)),
)

type Pulled = { id: BookId; mesh: Mesh<BoxGeometry, MeshBasicMaterial[]>; t: number; leaving: boolean }

type Options = {
  scene: Scene
  camera: PerspectiveCamera
  cast: Cast
  lamp: { value: number }
  shelved(id: BookId): { mesh: Mesh; centre: Vector3 }
  image(name: string, flipY: boolean): Promise<Texture>
  reducedMotion: boolean
  onCover(solid: boolean): void
}

export function createStack({ scene, camera, cast, lamp: lamplight, shelved: find, image, reducedMotion, onCover }: Options) {
  const spin = new Vector2()
  const turned = new Vector2()
  const shelved = Object.fromEntries(bookOrder.map((id) => [id, find(id)])) as Record<BookId, ReturnType<typeof find>>
  const falls = bookOrder.map((id) => ({ id, mesh: shelved[id].mesh, home: shelved[id].mesh.position.y, y: 0, speed: 0 }))
  const strength = { value: 1 }
  const shelf = { place: { value: new Matrix4() }, kept: { value: 1 }, lamp: lamplight, cast }
  const covers = new Map<BookId, Promise<[Texture, Texture]>>()
  let wanted: BookId | null = null
  let pulled: Pulled | null = null
  let solid = false

  const flood = new Mesh(
    new PlaneGeometry(2, 2),
    new ShaderMaterial({
      transparent: true,
      depthTest: false,
      depthWrite: false,
      uniforms: { color: { value: new Vector3() }, opacity: { value: 0 } },
      vertexShader: "void main() { gl_Position = vec4(position.xy, 0., 1.); }",
      fragmentShader: "uniform vec3 color; uniform float opacity; void main() { gl_FragColor = vec4(color, opacity); }",
    }),
  )
  flood.frustumCulled = false
  flood.renderOrder = 1
  flood.visible = false
  scene.add(flood)

  const warm = (id: BookId) => {
    let pair = covers.get(id)
    if (!pair) {
      pair = Promise.all([image(`cover_${id}`, true), image(`spine_${id}`, true)])
      covers.set(id, pair)
    }
    return pair
  }

  const side = (map: Texture | null, shade: number, color = WHITE) => {
    const base = color.clone().multiplyScalar(shade)
    const material = graded(new MeshBasicMaterial({ map, color: base, toneMapped: false, transparent: true }), { strength, shelf })
    material.userData.base = base
    return material
  }

  const drop = () => {
    if (!pulled) return
    scene.remove(pulled.mesh)
    pulled.mesh.geometry.dispose()
    pulled.mesh.material.forEach((m) => m.dispose())
    shelved[pulled.id].mesh.visible = true
    pulled = null
    flood.visible = false
  }

  const take = async (id: BookId) => {
    const [cover, spine] = await warm(id)
    if (wanted !== id) return
    if (pulled?.id === id) {
      pulled.leaving = false
      return
    }
    drop()
    spin.set(0, 0)
    turned.set(0, 0)
    spine.center.set(0.5, 0.5)
    spine.rotation = -Math.PI / 2
    const [w, h, t] = books[id].size
    const mesh = new Mesh(new BoxGeometry(w, h, t), [
      side(null, 0.8, PAPER),
      side(spine, 0.86),
      side(null, 1, PAPER),
      side(null, 0.5, PAPER),
      side(cover, 1),
      side(null, 0.1),
    ])
    mesh.renderOrder = 2
    scene.add(mesh)
    shelved[id].mesh.visible = false
    const [r, g, b] = books[id].wash
    flood.material.uniforms.color.value.set(r / 255, g / 255, b / 255)
    flood.visible = true
    pulled = { id, mesh, t: 0, leaving: false }
  }

  const slot = new Vector3()
  const clear = new Vector3()
  const held = new Vector3()
  const axis = new Vector3()
  const ahead = new Vector3()
  const pose = new Euler()
  const lying = new Quaternion()
  const toward = new Quaternion()
  const facing = new Quaternion()
  const place = (book: Pulled, lamp: number) => {
    const { size, yaw } = books[book.id]
    const [w, h] = size
    const { t, mesh } = book
    const half = Math.tan(MathUtils.degToRad(camera.fov / 2))
    const upright = camera.aspect < 1
    const [fillX, fillY] = upright ? [0.6, 0.34] : [0.34, 0.66]
    const far = Math.max((h * 0.56) / half / fillY, (w * 0.62) / half / camera.aspect / fillX)
    held.copy(camera.position)
    held.addScaledVector(axis.set(0, 0, -1).applyQuaternion(camera.quaternion), far)
    held.addScaledVector(axis.set(1, 0, 0).applyQuaternion(camera.quaternion), (upright ? 0 : -0.42) * half * camera.aspect * far)
    held.addScaledVector(axis.set(0, 1, 0).applyQuaternion(camera.quaternion), (upright ? 0.5 : 0) * half * far)
    slot.copy(shelved[book.id].centre)
    clear.copy(slot)
    clear.z += CLEAR
    clear.x -= ASIDE[book.id]

    const out = slide(t)
    const swing = MathUtils.smootherstep(t, 0.3, 0.96)
    const roll = MathUtils.smootherstep(t, 0.44, 1)
    mesh.position.lerpVectors(slot, clear, out).lerp(held, swing)
    mesh.position.y += (climb(book) + MathUtils.smoothstep(t, 0.3, 0.46) * 0.1) * (1 - swing)
    lying.setFromAxisAngle(axis.set(0, 1, 0), MathUtils.degToRad(yaw)).multiply(LYING)
    ahead.set(0, 0, -1).applyQuaternion(camera.quaternion)
    toward.setFromUnitVectors(ahead, axis.copy(held).sub(camera.position).normalize()).multiply(camera.quaternion)
    facing.setFromEuler(pose.set(POSE[0] - turned.y * 0.5, POSE[1] + turned.x * 0.9, POSE[2])).premultiply(toward)
    mesh.quaternion.slerpQuaternions(lying, facing, roll)

    const shade = MathUtils.lerp(MathUtils.lerp(0.17, 0.85, lamp), 1, MathUtils.smoothstep(t, 0.08, 0.7))
    for (const m of mesh.material) m.color.copy(m.userData.base).multiplyScalar(shade)
    strength.value = 1 - roll
    shelf.place.value.compose(slot, lying, WHOLE)
    shelf.kept.value = book.leaving ? 0 : 1 - MathUtils.smoothstep(t, 0.04, 0.5)
    flood.material.uniforms.opacity.value = MathUtils.smoothstep(t, 0.5, SOLID)
  }

  const slide = (t: number) => MathUtils.smoothstep(t, 0, 0.32)
  const climb = (book: Pulled) => {
    const under = shelved[book.id].centre.y - books[book.id].size[2] / 2
    return Math.max(0, OVER_READING - under) * MathUtils.smoothstep(slide(book.t) * CLEAR, 0.004, 0.056)
  }

  const settle = (dt: number) => {
    const gone = pulled ? bookOrder.indexOf(pulled.id) : -1
    const open = pulled !== null && pulled.t > (pulled.leaving ? 0.46 : 0.29)
    const carried = pulled && !open ? climb(pulled) : 0
    falls.forEach((f, i) => {
      const floor = open && i > gone ? -(books[bookOrder[gone]].size[2] + 0.0004) : i > gone ? carried : 0
      if (reducedMotion) f.y = floor
      else if (f.y > floor) {
        f.speed -= GRAVITY * dt
        f.y += f.speed * dt
        if (f.y <= floor) {
          f.y = floor
          f.speed = f.speed < -0.12 ? -f.speed * BOUNCE : 0
        }
      } else if (f.speed > 0) {
        f.y += f.speed * dt
      } else if (f.y < floor) {
        f.speed = 0
        f.y = Math.min(floor, Math.max(pulled?.leaving ? f.y + (floor - f.y) * (1 - Math.exp(-dt * 20)) + 0.0002 : floor, f.y))
      }
      f.mesh.position.y = f.home + f.y
      f.mesh.userData.sunk.value = f.y
    })
  }

  return {
    spin,
    warm,
    get mesh() {
      return pulled?.mesh ?? null
    },
    show(id: BookId | null) {
      wanted = id
      if (id) void take(id)
      else if (pulled) {
        pulled.leaving = true
        spin.set(0, 0)
      }
    },
    update(dt: number, lamp: number) {
      if (pulled) {
        const step = reducedMotion ? 1 : dt / (pulled.leaving ? CLOSE_SECONDS : OPEN_SECONDS)
        pulled.t = MathUtils.clamp(pulled.t + (pulled.leaving ? -step : step), 0, 1)
        turned.lerp(spin, reducedMotion ? 1 : 1 - Math.exp(-dt * 14))
        if (pulled.leaving && pulled.t === 0) drop()
        else place(pulled, lamp)
      }
      settle(dt)
      const covered = pulled !== null && !pulled.leaving && pulled.t >= SOLID
      if (covered !== solid) onCover((solid = covered))
    },
    dispose() {
      drop()
      flood.geometry.dispose()
      flood.material.dispose()
      for (const pair of covers.values()) void pair.then((textures) => textures.forEach((t) => t.dispose()))
    },
  }
}
