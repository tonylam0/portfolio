import type { Matrix4, MeshBasicMaterial, Texture } from "three"
import { castFunctions, type Cast } from "./still"

export type Shelf = { place: { value: Matrix4 }; kept: { value: number }; lamp: { value: number }; cast: Cast }

export type LampOn = { map: { value: Texture | null }; lamp: { value: number }; cast: Cast; sunk?: { value: number }; room?: boolean }

export const gradeFunction = `
  vec3 grade(vec3 c, float amount, float lit) {
    const vec3 weights = vec3(.2126, .7152, .0722);
    vec3 b = clamp(c * 1.06, 0., 1.);
    float l = dot(b, weights);
    vec3 x = mix(vec3(l), b, .62);
    float low = clamp(1. - l / .28, 0., 1.);
    float high = clamp((l - .35) / .5, 0., 1.);
    x *= low * vec3(1.20, .82, 1.02) + (1. - low - high) * vec3(1.16, .88, .92) + high * vec3(1.06, .94, .90);
    vec3 lift = vec3(.050, .022, .040);
    x = clamp(x * (1. - lift) + lift, 0., 1.);
    x = mix(vec3(dot(x, weights)), x, .80);
    x *= 1. - .13 * lit;
    return mix(c, x, amount);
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
        .replace("void main() {", `${on.room ? "#define ROOM\n" : ""}uniform sampler2D onMap;\nuniform float lamp;\n${castFunctions}\nvoid main() {`)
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
      .replace("#include <colorspace_fragment>", `#include <colorspace_fragment>\ngl_FragColor.rgb = grade(gl_FragColor.rgb, strength, ${on || shelf ? "lamp" : "0."});`)
  }
  material.customProgramCacheKey = () => (on ? (on.room ? "room" : "lamp") : shelf ? "shelf" : "plain")
  return material
}
