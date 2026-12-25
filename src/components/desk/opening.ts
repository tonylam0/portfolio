import { NoBlending, ShaderMaterial, type Texture } from "three"
import { gradeFunction } from "./grade"
import { castFunctions, type Cast } from "./still"

export function createOpening(page: Texture, lamp: { value: number }, cast: Cast) {
  return new ShaderMaterial({
    blending: NoBlending,
    uniforms: { page: { value: page }, live: { value: 0 }, lamp, ...cast },
    vertexShader: `
      varying vec2 vUv;
      varying vec3 vPlace;
      void main() {
        vUv = uv;
        vPlace = (modelMatrix * vec4(position, 1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D page;
      uniform float live;
      uniform float lamp;
      varying vec2 vUv;
      ${castFunctions}
      ${gradeFunction}
      void main() {
        clearView();
        vec3 c = texture2D(page, vUv).rgb;
        float reach = min(length(vec2(vUv.x, 1. - vUv.y) * vec2(1440., 954.)) / 1728., 1.);
        c = mix(c, vec3(dot(c, vec3(.3, .59, .11))), .4) * mix(vec3(.750, .685, .655), vec3(.805, .731, .704), lamp) * (1. - .16 * reach);
        gl_FragColor = vec4(c * (1. - live), 1. - live);
        vec4 close = stillOver(1., lamp);
        vec3 shown = grade(sRGBTransferOETF(vec4(close.rgb, 1.)).rgb, 1., lamp);
        gl_FragColor = mix(gl_FragColor, vec4(shown, 1.), close.a * (1. - live));
      }
    `,
  })
}

export function createHole() {
  return new ShaderMaterial({
    blending: NoBlending,
    vertexShader: "void main() { gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: "void main() { gl_FragColor = vec4(0.); }",
  })
}
