import type { Matrix4, MeshBasicMaterial, Texture } from "three"
import { castFunctions, type Cast } from "./still"

export type Shelf = { place: { value: Matrix4 }; kept: { value: number }; lamp: { value: number }; cast: Cast }

export type LampOn = { map: { value: Texture | null }; lamp: { value: number }; cast: Cast; sunk?: { value: number } }

export const gradeFunction = `
  vec3 grade(vec3 c, float amount) {
    float l = dot(c, vec3(.2126, .7152, .0722));
    float red = smoothstep(.02, .30, c.r - max(c.g, c.b) - .10 * c.r);
    float high = smoothstep(.45, .95, l);
    vec3 x = mix(vec3(l), c, .50 + .62 * red) * (.50 + .46 * smoothstep(.30, .95, l));
    x *= mix(vec3(1.13, .945, .80), vec3(1.05, .97, .84), high);
    vec3 lift = vec3(.085, .066, .050);
    return clamp(mix(c, x * (1. - lift) + lift, amount), 0., 1.);
  }
`

export function graded(material: MeshBasicMaterial, { on, shelf, strength = { value: 1 } }: { on?: LampOn; shelf?: Shelf; strength?: { value: number } } = {}) {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.strength = strength
    if (on) {
      shader.uniforms.onMap = on.map
      shader.uniforms.lamp = on.lamp
      shader.uniforms.sunk = on.sunk ?? { value: 0 }
      Object.assign(shader.uniforms, on.cast)
      shader.vertexShader = shader.vertexShader
        .replace("void main() {", "uniform float sunk;\nvarying vec3 vPlace;\nvoid main() {")
        .replace("#include <project_vertex>", "#include <project_vertex>\nvPlace = (modelMatrix * vec4(transformed, 1.)).xyz;\nvPlace.y -= sunk;")
      shader.fragmentShader = shader.fragmentShader
        .replace("void main() {", `uniform sampler2D onMap;\nuniform float lamp;\n${castFunctions}\nvoid main() {`)
        .replace("#include <map_fragment>", `
          clearView();
          vec2 dx = dFdx(vMapUv);
          vec2 dy = dFdy(vMapUv);
          vec3 lit = vec3(0.);
          if (lamp < 1.) lit += textureGrad(map, vMapUv, dx, dy).rgb * (1. - lamp);
          if (lamp > 0.) lit += textureGrad(onMap, vMapUv, dx, dy).rgb * lamp;
          lit = expose(lit, rise);
          vec4 close = stillOver(0., lamp);
          lit = mix(lit, close.rgb, close.a);
          diffuseColor.rgb *= lit;`)
    }
    if (shelf) {
      shader.uniforms.shelfPlace = shelf.place
      shader.uniforms.shelfKept = shelf.kept
      shader.uniforms.lamp = shelf.lamp
      Object.assign(shader.uniforms, shelf.cast)
      shader.vertexShader = shader.vertexShader
        .replace("void main() {", "uniform mat4 shelfPlace;\nvarying vec3 vPlace;\nvoid main() {")
        .replace("#include <project_vertex>", "#include <project_vertex>\nvPlace = (shelfPlace * vec4(transformed, 1.)).xyz;")
      shader.fragmentShader = shader.fragmentShader
        .replace("void main() {", `uniform float lamp;\nuniform float shelfKept;\n#define SLACK 6.\n${castFunctions}\nvoid main() {`)
        .replace("#include <map_fragment>", `
          float soft = shelfKept * max(stillAmount0 * stillPanel0, stillAmount1 * stillPanel1);
          #ifdef USE_MAP
            vec2 dx = dFdx(vMapUv);
            vec2 dy = dFdy(vMapUv);
            vec3 blurred = vec3(0.);
            for (int i = 0; i < 16; i++) {
              float turn = float(i) * 2.39996;
              vec2 nudge = sqrt((float(i) + .5) / 16.) * vec2(cos(turn), sin(turn)) * soft * 9.;
              blurred += textureGrad(map, vMapUv + dx * nudge.x + dy * nudge.y, dx * (1. + soft * 3.), dy * (1. + soft * 3.)).rgb;
            }
            diffuseColor.rgb *= blurred / 16.;
          #endif
          vec4 close = stillOver(0., lamp);
          diffuseColor.rgb = mix(diffuseColor.rgb, close.rgb, close.a * shelfKept);`)
    }
    shader.fragmentShader = shader.fragmentShader
      .replace("void main() {", `${gradeFunction}\nuniform float strength;\nvoid main() {`)
      .replace("#include <colorspace_fragment>", "#include <colorspace_fragment>\ngl_FragColor.rgb = grade(gl_FragColor.rgb, strength);")
  }
  material.customProgramCacheKey = () => (on ? "lamp" : shelf ? "shelf" : "plain")
  return material
}
