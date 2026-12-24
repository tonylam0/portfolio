import { BufferAttribute, BufferGeometry, Color, DoubleSide, MathUtils, Mesh, MeshBasicMaterial, Vector3 } from "three"

const SHEET = { width: 1300, height: 1000 }
const WORD = { left: 262, right: 832, top: 728, bottom: 915 }
const STEPS = 72
const LIFT = 0.0012
const SECONDS = 0.38

export function createUnderline(sheet: Mesh) {
  const middle = new Vector3()
  const box = sheet.geometry.boundingBox ?? (sheet.geometry.computeBoundingBox(), sheet.geometry.boundingBox!)
  box.clone().applyMatrix4(sheet.matrixWorld).getCenter(middle)
  const size = { width: 0.129, height: 0.0992, tilt: MathUtils.degToRad(0.7) }
  const front = box.clone().applyMatrix4(sheet.matrixWorld).max.z

  const place = (x: number, y: number) => {
    const a = (x / SHEET.width - 0.5) * size.width
    const b = (0.5 - y / SHEET.height) * size.height
    return new Vector3(
      middle.x + a * Math.cos(size.tilt) - b * Math.sin(size.tilt),
      middle.y + a * Math.sin(size.tilt) + b * Math.cos(size.tilt),
      front + LIFT,
    )
  }
  const over = (point: Vector3) => {
    const dx = point.x - middle.x
    const dy = point.y - middle.y
    const a = dx * Math.cos(size.tilt) + dy * Math.sin(size.tilt)
    const b = dy * Math.cos(size.tilt) - dx * Math.sin(size.tilt)
    const x = (a / size.width + 0.5) * SHEET.width
    const y = (0.5 - b / size.height) * SHEET.height
    return x > WORD.left && x < WORD.right && y > WORD.top && y < WORD.bottom
  }

  const corners: number[] = []
  const faces: number[] = []
  for (let i = 0; i <= STEPS; i++) {
    const t = i / STEPS
    const x = 292 + 512 * t
    const y = 884 - 9 * Math.sin(t * 2.6) - 5 * t + 2.2 * Math.sin(t * 11)
    const half = (3.9 + 1.1 * Math.sin(t * 7 + 0.6)) * MathUtils.smoothstep(t, -0.03, 0.03) * (1 - 0.6 * MathUtils.smoothstep(t, 0.82, 1))
    corners.push(...place(x, y - half), ...place(x, y + half))
    if (i < STEPS) faces.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2)
  }
  const geometry = new BufferGeometry()
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(corners), 3))
  geometry.setIndex(faces)
  geometry.setDrawRange(0, 0)
  const material = new MeshBasicMaterial({ color: new Color(0x1c1714), side: DoubleSide, toneMapped: false })
  const stroke = new Mesh(geometry, material)
  stroke.visible = false
  let drawn = 0

  return {
    stroke,
    over,
    centre: place((WORD.left + WORD.right) / 2, (WORD.top + WORD.bottom) / 2),
    update(dt: number, wanted: boolean, instant: boolean) {
      const step = instant ? 1 : dt / SECONDS
      drawn = MathUtils.clamp(drawn + (wanted ? step : -step), 0, 1)
      stroke.visible = drawn > 0
      geometry.setDrawRange(0, Math.round(MathUtils.smoothstep(drawn, 0, 1) * STEPS) * 6)
    },
  }
}
