import {
  BufferAttribute,
  BufferGeometry,
  Mesh,
  NoToneMapping,
  Scene,
  ShaderMaterial,
  Vector2,
  WebGLRenderer,
  type PerspectiveCamera,
  type Texture,
  type Vector3,
} from "three"
import { gradeFunction } from "./grade"
import { createProjection } from "./project"

const CITY = { x: -0.62, y: 0.444, z: -1.15, width: 1.34, height: 1.005 }

const vertexShader = `
  varying vec3 vWorld;
  void main() {
    vWorld = position;
    gl_Position = vec4(uv * 2. - 1., 0., 1.);
  }
`

const fragmentShader = `
  uniform sampler2D map;
  uniform float time;
  uniform float lamp;
  uniform vec2 cityAt;
  uniform vec2 citySize;
  varying vec3 vWorld;
  ${gradeFunction}

  vec3 hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973));
    q += dot(q, q.yxz + 33.33);
    return fract((q.xxy + q.yzz) * q.zyx);
  }

  vec3 beads(vec2 g, float cells, float share) {
    g *= cells;
    vec2 id = floor(g);
    vec3 h = hash(id);
    float life = fract(h.z * 9.0 + time * .035 * (.4 + h.x));
    float r = mix(.10, .36, h.y * h.y) * smoothstep(0., .12, life) * smoothstep(1., .85, life) * step(h.x, share);
    vec2 d = fract(g) - .5 - (h.yz - .5) * .3;
    float m = smoothstep(r, r * .55, length(d * vec2(1., .86)));
    return vec3(d / max(r, .01) * m, m);
  }

  vec3 runners(vec2 g, float width, float seed) {
    vec2 cell = vec2(width, width * 9.);
    float col = floor(g.x / cell.x);
    vec3 c = hash(vec2(col, seed));
    float slide = .035 + .05 * c.y;
    float y = g.y / cell.y + c.x * 7. + time * slide;
    vec3 h = hash(vec2(col, floor(y) + seed * 17.));
    if (h.z > .45) return vec3(0.);
    float t = fract(y);
    float x = (fract(g.x / cell.x) - .5) + (h.x - .5) * .4 + sin(g.y * 90. + h.y * 6.) * .05;
    float pulse = .7 + h.x;
    float at = .25 + .9 * slide / pulse * sin(time * pulse + h.y * 6.28);
    vec2 d = vec2(x, (t - at) * 9.);
    float r = .15 + .10 * h.y;
    float head = smoothstep(r, r * .5, length(d * vec2(1., .72)));
    float above = smoothstep(0., .02, t - at) * smoothstep(.75, .1, t - at);
    float trail = smoothstep(r * .55, r * .2, abs(x)) * above;
    vec2 b = vec2(x, fract(g.y / cell.x * 1.7) - .5);
    float bead = smoothstep(.09, .04, length(b)) * above * step(.4, hash(vec2(col, floor(g.y / cell.x * 1.7))).x);
    return vec3(d / r * head + b * 9. * bead, max(max(head, bead), trail * .35));
  }

  float falling(vec2 a, float scale, float speed) {
    a.x += a.y * .10;
    float col = floor(a.x * scale);
    vec3 h = hash(vec2(col, scale));
    float y = a.y * (2.2 + h.y) + time * speed * (.8 + .4 * h.x) + h.z * 9.;
    float on = step(.55, hash(vec2(col, floor(y))).x);
    float f = fract(y);
    float x = abs(fract(a.x * scale) - .5);
    return on * smoothstep(.16, .02, x) * smoothstep(0., .02, f) * smoothstep(.20, .04, f);
  }

  void main() {
    vec3 ray = normalize(vWorld - cameraPosition);
    vec2 g = vWorld.xy;
    vec3 drops = beads(g, 130., .55) + beads(g + 3.7, 62., .32) + runners(g, .024, 1.) + runners(g + .4, .037, 5.);
    float cover = clamp(drops.z, 0., 1.);

    float reach = (${CITY.z.toFixed(3)} - vWorld.z) / ray.z;
    vec2 uv = (vWorld.xy + ray.xy * reach - cityAt) / citySize + .5;
    uv -= drops.xy * .085;
    vec3 col = texture2D(map, uv, cover > .3 ? 1.5 : .6).rgb;
    vec3 haze = texture2D(map, uv, 5.5).rgb;
    col = mix(col, haze, .22 * (1. - cover));

    vec2 a = ray.xy / -ray.z;
    float rain = falling(a, 90., 2.6) * .55 + falling(a + 3., 55., 3.4) * .8 + falling(a + 7., 30., 4.4);
    col += rain * (.035 + haze * .55) * (1. - cover);

    float light = clamp(-drops.y * .6 + .2, 0., 1.) * cover;
    col += light * vec3(.17, .10, .05) * mix(.25, 1., lamp) + vec3(.012, .006, .002);
    gl_FragColor = vec4(col, 1.);
    #include <colorspace_fragment>
    gl_FragColor.rgb = grade(gl_FragColor.rgb, 1., lamp);
  }
`

type Options = { canvas: HTMLCanvasElement; map: Texture; lamp: { value: number }; quad: Vector3[] }

export function createGlass({ canvas, map, lamp, quad }: Options) {
  const renderer = new WebGLRenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: "low-power" })
  renderer.toneMapping = NoToneMapping
  const wide = quad[0].distanceTo(quad[1])
  const tall = quad[0].distanceTo(quad[3])
  const size = { width: 640, height: Math.round((640 * tall) / wide) }
  canvas.style.width = `${size.width}px`
  canvas.style.height = `${size.height}px`

  const material = new ShaderMaterial({
    vertexShader,
    fragmentShader,
    depthTest: false,
    depthWrite: false,
    uniforms: {
      map: { value: map },
      time: { value: 40 },
      lamp,
      cityAt: { value: new Vector2(CITY.x, CITY.y) },
      citySize: { value: new Vector2(CITY.width, CITY.height) },
    },
  })
  const geometry = new BufferGeometry()
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(quad.flatMap((p) => p.toArray())), 3))
  geometry.setAttribute("uv", new BufferAttribute(new Float32Array([0, 1, 1, 1, 1, 0, 0, 0]), 2))
  geometry.setIndex([0, 3, 1, 1, 3, 2])
  const pane = new Mesh(geometry, material)
  pane.frustumCulled = false
  const scene = new Scene()
  scene.add(pane)

  const project = createProjection(quad, size)
  let placed = ""
  let seen = false

  return {
    resize(width: number, ratio: number) {
      renderer.setPixelRatio((width / 1512) * Math.min(ratio, 1.5))
      renderer.setSize(size.width, size.height, false)
    },
    place(camera: PerspectiveCamera, width: number, height: number) {
      const matrix = project(camera, width, height)
      if ((matrix !== null) !== seen) canvas.style.visibility = (seen = matrix !== null) ? "visible" : "hidden"
      if (matrix && matrix !== placed) canvas.style.transform = placed = matrix
    },
    draw(camera: PerspectiveCamera, seconds: number) {
      if (!seen) return
      material.uniforms.time.value = 40 + (seconds % 3600)
      renderer.render(scene, camera)
    },
    dispose() {
      geometry.dispose()
      material.dispose()
      map.dispose()
      renderer.dispose()
    },
  }
}
