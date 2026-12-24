import { Matrix4, Vector3, Vector4, type Mesh, type PerspectiveCamera } from "three"

export function corners(mesh: Mesh) {
  const position = mesh.geometry.getAttribute("position")
  const points = Array.from({ length: position.count }, (_, i) =>
    new Vector3().fromBufferAttribute(position, i).applyMatrix4(mesh.matrixWorld),
  )
  const middle = points.reduce((sum, p) => sum.add(p), new Vector3()).divideScalar(points.length)
  const corner = (sx: number, sy: number) => points.find((p) => (p.x - middle.x) * sx > 0 && (p.y - middle.y) * sy > 0)!.clone()
  return [corner(-1, 1), corner(1, 1), corner(1, -1), corner(-1, -1)]
}

export function createProjection(quad: Vector3[], size: { width: number; height: number }) {
  const middle = quad[0].clone().add(quad[2]).multiplyScalar(0.5)
  const grown = quad.map((corner) => corner.clone().sub(middle).multiplyScalar(1.002).add(middle))
  const p = new Vector4()
  const seen = new Matrix4()
  const [origin, across, down] = [grown[0], grown[1].clone().sub(grown[0]).divideScalar(size.width), grown[3].clone().sub(grown[0]).divideScalar(size.height)]

  return (camera: PerspectiveCamera, width: number, height: number) => {
    seen.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
    const flat = grown.map((corner) => p.set(corner.x, corner.y, corner.z, 1).applyMatrix4(seen).toArray())
    const outside = (side: (corner: number[]) => number) => flat.every((corner) => side(corner) > corner[3])
    if (flat.every((corner) => corner[3] <= 0)) return null
    if (outside(([x]) => x) || outside(([x]) => -x) || outside(([, y]) => y) || outside(([, y]) => -y)) return null
    const column = (v: Vector3, w: number) => {
      p.set(v.x, v.y, v.z, w).applyMatrix4(seen)
      return [((p.x + p.w) / 2) * width, ((p.w - p.y) / 2) * height, 0, p.w]
    }
    const m = [...column(across, 0), ...column(down, 0), 0, 0, 1, 0, ...column(origin, 1)]
    return `matrix3d(${m.map((v) => v.toFixed(9)).join(",")})`
  }
}
