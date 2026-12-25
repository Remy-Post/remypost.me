/**
 * The engraving press: draws a project's 3D object as a line engraving, in the inks of its stamp.
 *
 * Each frame has two passes. The first renders the object with ordinary physically based lighting, and at the same time
 * writes, per pixel, how far that pixel is from the nearest engraved line. The lines are slices through the object at its
 * rest pose, so they follow its form and stay fixed to it as it turns, and their spacing on screen stays constant because
 * the slices double or halve with distance. The second pass turns light into ink: the darker the picture, the wider the
 * line, with a second and a third direction of lines in the shadows. Contours are drawn where depth or facing jumps.
 *
 * One WebGL context serves the whole site. It draws into a canvas of its own and each stamp copies the result.
 */
import {
  BufferAttribute, Color, DirectionalLight, DoubleSide, EquirectangularReflectionMapping, GLSL3, Group, HalfFloatType, Mesh, MeshLambertMaterial, NearestFilter,
  NoToneMapping, OrthographicCamera, PCFShadowMap, PerspectiveCamera, PlaneGeometry, PMREMGenerator, Raycaster, Scene, ShaderMaterial, Texture, Vector2,
  Vector3, WebGLRenderer, WebGLRenderTarget,
} from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import studio from '../assets/env/studio.hdr?url';
import { normalise } from './common.js';
import { loadModel } from './models.js';

const rad = (d) => (d * Math.PI) / 180;
const FOV = 20;
/** The most pixels the press renders for one picture, however large it is shown. A hand-held device gets half: its memory is shared. */
const MAX_PIXELS = matchMedia('(pointer: coarse)').matches ? 2_500_000 : 5_000_000;
/** Objects kept ready. The one used longest ago is thrown out when another is cut. */
const KEPT = 3;
/** The materials of a lit screen and the glass over it, by name. */
const SCREENS = /^(Ui_|Glass$|W_Screen|W_Ui|W_Crystal)/;

// ── pass one: extra outputs every material writes beside its colour ───────────────────────────────────────────────

const VERTEX_HEAD = `#include <common>
attribute vec3 aRest;
varying vec3 vRest;
varying vec3 vEye;`;

const FRAGMENT_HEAD = `#include <common>
varying vec3 vRest;
varying vec3 vEye;
layout(location = 1) out highp vec4 gLines;
layout(location = 2) out highp vec4 gForm;
uniform float uSpacing;
uniform float uKind; // 0 the object, 0.25 a lit screen on it, 1 the floor
// Distance to the nearest line of the family 'u = n / f', 0 on a line and 1 half way between two. f is chosen so lines are
// one to two spacings apart on screen; the ones that only the denser half has grow in as the object comes closer.
float lineOf(float u, out float px) {
  float g = max(length(vec2(dFdx(u), dFdy(u))), 1e-6);
  float want = log2(1.0 / (g * uSpacing));
  float level = floor(want);
  float k = want - level;
  float f = exp2(level);
  float a = abs(fract(u * f) - 0.5) * 2.0;          // every line
  float b = abs(fract(u * f * 0.5 + 0.25) - 0.5) * 2.0; // every other line
  a = 1.0 - a;
  px = 2.0 * g * f;
  float odd = step(0.5, abs(fract(floor(u * f + 0.5) * 0.5)) * 2.0); // 1 on the lines the coarser family lacks
  return mix(a, a + (1.0 - k) * 0.9, odd);
}`;

const FRAGMENT_TAIL = `#include <opaque_fragment>
{
  vec3 rn = normalize(cross(dFdx(vRest), dFdy(vRest)) + 1e-9);
  vec3 an = abs(rn);
  // Three families: across the form, down the form, and a diagonal for the deepest shadow.
  vec3 d1 = an.y > 0.8 ? normalize(vec3(0.35, 0.0, 1.0)) : normalize(vec3(0.22, 1.0, 0.12));
  vec3 d2 = an.y > 0.8 ? normalize(vec3(1.0, 0.0, 0.25)) : an.x > an.z ? normalize(vec3(0.1, 0.55, 1.0)) : normalize(vec3(1.0, 0.55, 0.1));
  vec3 d3 = an.y > 0.8 ? normalize(vec3(1.0, 0.0, -1.0)) : an.x > an.z ? normalize(vec3(0.0, 0.9, -1.0)) : normalize(vec3(-1.0, 0.9, 0.0));
  float p1, p2, p3;
  float h1 = lineOf(dot(vRest, d1), p1);
  float h2 = lineOf(dot(vRest, d2), p2);
  float h3 = lineOf(dot(vRest, d3), p3);
  gLines = vec4(h1, h2, h3, p1);
  vec3 vn = normalize(cross(dFdx(vEye), dFdy(vEye)) + 1e-12);
  gForm = vec4(vn.xy, -vEye.z, uKind);
}`;

// ── pass two: ink ─────────────────────────────────────────────────────────────────────────────────────────────────

const INK = `
precision highp float;
uniform sampler2D tLight;
uniform sampler2D tLines;
uniform sampler2D tForm;
uniform vec2 uTexel;
uniform float uPx;       // render pixels per css pixel
uniform vec3 uTint;
uniform vec3 uSpot;
uniform vec3 uInk;
uniform float uExposure;
uniform float uGain;
in vec2 vUv;
out vec4 outColor;

float tone(vec2 uv) {
  vec3 c = texture(tLight, uv).rgb * uExposure;
  c = c / (1.0 + max(c.r, max(c.g, c.b)) * 0.35);
  return clamp(pow(dot(c, vec3(0.2627, 0.678, 0.0593)), 1.0 / 2.2), 0.0, 1.0);
}
float cover(float h, float width, float px) { // ink where the line is wider than this pixel's distance to it
  return smoothstep(-px, px, width - h) * step(0.004, width);
}
void main() {
  vec4 form = texture(tForm, vUv);
  vec4 lines = texture(tLines, vUv);
  if (form.z <= 0.0) { // nothing here, but a contour may still spill onto it
    form.w = -1.0;
  }
  // Contours: a jump in depth or in facing between this pixel and the ones around it.
  float edge = 0.0, crease = 0.0;
  float r = uPx * 0.75;
  for (int i = 0; i < 8; i++) {
    float a = float(i) * 0.7853982;
    vec4 o = texture(tForm, vUv + vec2(cos(a), sin(a)) * r * uTexel);
    float mine = form.w > 0.5 || form.w < 0.0 ? 0.0 : 1.0;
    float its = o.z <= 0.0 || o.w > 0.5 ? 0.0 : 1.0;
    edge += abs(mine - its);
    if (mine * its > 0.5) {
      edge += smoothstep(0.012, 0.03, abs(o.z - form.z));
      crease += smoothstep(0.35, 0.8, distance(o.xy, form.xy));
    }
  }
  edge = smoothstep(0.8, 2.4, edge);
  crease = smoothstep(1.4, 3.2, crease) * 0.85;

  if (form.w < 0.0) {
    outColor = vec4(uInk, 1.0) * edge;
    return;
  }
  float px = clamp(lines.w, 0.02, 0.6);
  if (form.w > 0.5) { // the floor: only its shadow is engraved, in level lines
    float light = tone(vUv);
    float s = smoothstep(0.93, 0.5, light);
    float ink = max(cover(lines.x, s * 0.62, px), edge);
    outColor = vec4(uInk, 1.0) * ink;
    return;
  }
  // The colour plate under the engraving: the stamp's tint, or its second ink where the object itself is strongly coloured.
  vec3 c = texture(tLight, vUv).rgb;
  float hi = max(c.r, max(c.g, c.b));
  float sat = (hi - min(c.r, min(c.g, c.b))) / max(hi, 1e-3);
  vec3 plate = mix(uTint, uSpot, smoothstep(0.52, 0.6, sat) * smoothstep(0.03, 0.06, hi));
  if (form.w > 0.1) { // a lit screen is small type: printed flat, without lines, so it can be read
    outColor = vec4(mix(mix(uInk, plate, smoothstep(0.08, 0.62, tone(vUv))), uInk, edge), 1.0);
    return;
  }
  // What the picture shows, with fine detail (print, hands, type) pulled away from its surroundings so it survives as ink.
  float t = tone(vUv);
  float around = 0.0;
  for (int i = 0; i < 12; i++) {
    float a = float(i) * 0.5235988;
    float rr = uPx * (i % 2 == 0 ? 3.0 : 6.0);
    around += tone(vUv + vec2(cos(a), sin(a)) * rr * uTexel);
  }
  around /= 12.0;
  float detail = t - around;
  float d = clamp((1.0 - clamp(t * uGain, 0.0, 1.0)) - detail * 1.1, 0.0, 1.0); // darkness wanted
  float w1 = smoothstep(0.08, 0.95, d) * 0.92;
  float w2 = smoothstep(0.42, 1.0, d) * 0.8;
  float w3 = smoothstep(0.7, 1.05, d) * 0.7;
  float ink = cover(lines.x, w1, px);
  ink = max(ink, cover(lines.y, w2, px));
  ink = max(ink, cover(lines.z, w3, px));
  ink = max(ink, smoothstep(0.10, 0.17, -detail) * smoothstep(0.35, 0.55, d)); // fine dark print is solid
  ink = max(ink, smoothstep(0.9, 0.97, d));
  ink *= 1.0 - smoothstep(0.17, 0.3, detail) * smoothstep(0.5, 0.72, t); // and fine light print is left clear
  ink = max(ink, max(edge, crease));
  outColor = vec4(mix(plate, uInk, ink), 1.0);
}`;

const VERTEX_QUAD = `uniform vec2 uPart; // how much of the target the picture takes up
out vec2 vUv;
void main() { vUv = uv * uPart; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

// ── a sheet of paper, for the stamp in the hand (paper.js) ───────────────────────────────────────────────────────

const PAPER_VERTEX = `
uniform vec2 uSize;
uniform vec2 uCorner;
uniform float uPeel;
uniform vec2 uBend;
out vec2 vUv;
out vec3 vAt;
void main() {
  vUv = uv;
  vec3 p = vec3(position.xy * uSize, 0.0);
  // From the pulled corner the paper rolls up round a wide cylinder, as far in as it has peeled.
  vec2 from = uCorner * uSize * 0.5;
  vec2 dir = normalize(-from);
  float whole = length(uSize);
  float s = dot(p.xy - from, dir);
  float line = uPeel * whole;
  if (s < line) {
    float r = whole * 0.3;
    float th = min((line - s) / r, 2.4);
    float along = line - r * sin(th);
    p.xy += dir * (along - s);
    p.z += r * (1.0 - cos(th));
  }
  // Carried, its edges trail behind the way it moves.
  vec2 k = p.xy / whole;
  p.z += whole * (abs(uBend.x) * k.x * k.x + abs(uBend.y) * k.y * k.y) * 0.9;
  p.xy += uBend * dot(k, k) * whole * 0.10;
  vAt = p;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
}`;

const PAPER_FRAGMENT = `
precision highp float;
uniform sampler2D tFace;
in vec2 vUv;
in vec3 vAt;
out vec4 outColor;
void main() {
  vec4 face = texture(tFace, vUv);
  if (face.a < 0.35) discard;
  vec3 n = normalize(cross(dFdx(vAt), dFdy(vAt)));
  if (n.z < 0.0) n = -n;
  float light = 0.62 + 0.38 * smoothstep(0.1, 0.92, dot(n, normalize(vec3(-0.45, 0.55, 0.85))));
  light = min(1.0, light + 0.02) / 0.985;
  float gum = pow(max(dot(reflect(vec3(0.0, 0.0, -1.0), n), normalize(vec3(-0.4, 0.6, 0.7))), 0.0), 24.0);
  vec3 c = gl_FrontFacing ? face.rgb * min(light, 1.0) : vec3(0.93, 0.93, 0.90) * light + 0.12 * gum;
  float a = smoothstep(0.35, 0.65, face.a);
  outColor = vec4(c * a, a);
}`;

/** Every vertex remembers where it is at rest, in the model's own space: the lines are measured there. */
function rememberRest(model) {
  model.updateMatrixWorld(true);
  const into = model.matrixWorld.clone().invert();
  const v = new Vector3();
  model.traverse((m) => {
    if (!m.isMesh) return;
    m.geometry = m.geometry.clone(); // a shape used twice rests in two places
    const pos = m.geometry.attributes.position;
    const out = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld).applyMatrix4(into).toArray(out, i * 3);
    m.geometry.setAttribute('aRest', new BufferAttribute(out, 3));
  });
}

/** Teach a material to write the extra outputs, after `extend` (the object's own vertex motion) has had its say. */
function teach(material, mesh, uniforms, extend) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    extend?.(shader, material, mesh);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', VERTEX_HEAD).replace('#include <project_vertex>', '#include <project_vertex>\nvRest = aRest;\nvEye = mvPosition.xyz;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', FRAGMENT_HEAD).replace('#include <opaque_fragment>', FRAGMENT_TAIL);
  };
  material.customProgramCacheKey = () => `engraved:${extend ? mesh.name : ''}`;
}

/** Free what a model holds on the graphics chip. */
function discard(model) {
  model.traverse((m) => {
    m.geometry?.dispose();
    for (const x of [m.material].flat()) {
      for (const v of Object.values(x ?? {})) if (v?.isTexture) v.dispose();
      x?.dispose();
    }
  });
}

/** `onLost` is called when the browser takes the graphics chip away; this press prints nothing after that. */
export async function createPress(behave, onLost) {
  const canvas = document.createElement('canvas');
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: false, powerPreference: 'high-performance', failIfMajorPerformanceCaveat: true });
  canvas.addEventListener('webglcontextlost', onLost, { once: true });
  renderer.toneMapping = NoToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  renderer.setClearColor(0x000000, 0);

  const scene = new Scene();
  const camera = new PerspectiveCamera(FOV, 1, 0.5, 40);
  const key = new DirectionalLight(0xffffff, 2.6);
  key.castShadow = true;
  key.shadow.mapSize.setScalar(2048);
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.01;
  key.shadow.radius = 2;
  Object.assign(key.shadow.camera, { left: -1.6, right: 1.6, top: 1.6, bottom: -1.6, near: 0.5, far: 9 });
  key.position.set(-2.1, 3.4, 2.6);
  const rim = new DirectionalLight(0xffffff, 0.7);
  rim.position.set(3, 1.2, -2.4);
  scene.add(key, rim);
  scene.environmentIntensity = 0.75;

  const uniforms = { uSpacing: { value: 4 }, uKind: { value: 0 } };
  const screenUniforms = { ...uniforms, uKind: { value: 0.25 } };
  const floorUniforms = { ...uniforms, uKind: { value: 1 } };
  const floorGeometry = new PlaneGeometry(7, 7).rotateX(-Math.PI / 2);
  floorGeometry.setAttribute('aRest', floorGeometry.attributes.position.clone());
  const floor = new Mesh(floorGeometry, new MeshLambertMaterial({ color: 0xffffff }));
  teach(floor.material, floor, floorUniforms);
  floor.receiveShadow = true;
  scene.add(floor);

  const pmrem = new PMREMGenerator(renderer);
  const hdr = await new HDRLoader().loadAsync(studio);
  hdr.mapping = EquirectangularReflectionMapping;
  scene.environment = pmrem.fromEquirectangular(hdr).texture;
  hdr.dispose();
  pmrem.dispose();

  const target = new WebGLRenderTarget(4, 4, { count: 3, type: HalfFloatType, minFilter: NearestFilter, magFilter: NearestFilter });
  const quad = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({
    glslVersion: GLSL3,
    vertexShader: VERTEX_QUAD,
    fragmentShader: INK,
    depthTest: false,
    depthWrite: false,
    uniforms: {
      tLight: { value: target.textures[0] }, tLines: { value: target.textures[1] }, tForm: { value: target.textures[2] },
      uTexel: { value: new Vector2() }, uPart: { value: new Vector2(1, 1) }, uPx: { value: 1 }, uExposure: { value: 1 }, uGain: { value: 1 },
      uTint: { value: new Color() }, uSpot: { value: new Color() }, uInk: { value: new Color() },
    },
  }));
  const flat = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const u = quad.material.uniforms;
  const plain = (into, hex) => into.set(hex).convertLinearToSRGB(); // the ink pass writes screen values itself

  const plates = new Map(); // name -> promise of a plate, the one used last at the end

  /** Make room for a picture W x H. The buffers grow to the largest one asked for, and shrink only for a much smaller one. */
  function fit(W, H) {
    const { width, height } = canvas;
    if (W > width || H > height || W * H < width * height * 0.3) renderer.setSize(W, H, false);
    renderer.setViewport(0, 0, W, H);
  }
  /** The picture just drawn is in the lower left corner of the canvas: copy it onto `ctx`. */
  function copy(ctx, W, H) {
    const c = ctx.canvas;
    ctx.imageSmoothingQuality = 'high';
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.drawImage(canvas, 0, canvas.height - H, W, H, 0, 0, c.width, c.height);
  }

  /** An object, ready to print: `turn` is its group, `size` its size with the largest side 1. */
  function plate(name, options) {
    const ready = plates.get(name) ?? cut(name, options).catch((error) => (plates.delete(name), Promise.reject(error)));
    plates.delete(name);
    plates.set(name, ready);
    if (plates.size > KEPT) {
      const [oldest, old] = plates.entries().next().value;
      plates.delete(oldest);
      old.then((p) => (p.turn.removeFromParent(), discard(p.model)), () => {});
    }
    return ready;
  }

  async function cut(name, { cap, on = {} } = {}) {
    const model = await loadModel(name, cap);
    rememberRest(model);
    const fit = new Group();
    const turn = new Group();
    const size = normalise(model, fit);
    const hooks = { cursor() {}, wake() {}, reduced: () => matchMedia('(prefers-reduced-motion: reduce)').matches, ...on };
    const behaviour = behave(name, model, { cursor: (x) => hooks.cursor(x), wake: () => hooks.wake(), reduced: () => hooks.reduced() });
    model.traverse((m) => {
      if (!m.isMesh || m.userData.hit) return;
      const mats = [m.material].flat();
      m.castShadow = !mats.some((x) => x.transmission > 0 || x.transparent);
      m.receiveShadow = true;
      m.frustumCulled = false;
      for (const x of mats) teach(x, m, SCREENS.test(x.name) ? screenUniforms : uniforms, behaviour?.extend);
    });
    fit.add(model);
    turn.add(fit);
    turn.visible = false;
    scene.add(turn);
    return { name, model, turn, size, behaviour, hooks };
  }

  /** How wide and tall plate `p` stands before the camera at a view's pitch, and how much its depth adds to its distance. */
  function extent({ size: { x, y, z } }, { pitch }) {
    return {
      across: Math.max(x, Math.hypot(x, z) * 0.86),
      tall: y * Math.cos(rad(pitch)) + Math.max(x, z) * Math.sin(rad(pitch)),
      deep: z * Math.tan(rad(FOV / 2)),
    };
  }

  /**
   * Point the camera at a plate for a picture `w` x `h`. `view`: yaw, pitch (deg), and fill, x, y, which are fractions of
   * `room`: the part of the picture the object has to itself at rest (all of it, unless told otherwise).
   */
  function aim(p, view, w, h, room = { x: 0, y: 0, w, h }) {
    const aspect = w / h;
    const tan = Math.tan(rad(FOV / 2));
    const { y, z } = p.size;
    const { across, tall } = extent(p, view);
    const dist = (Math.max(tall / room.h, across / room.w) * h) / (2 * tan * view.fill) + z / 2;
    const cy = y * 0.5;
    camera.aspect = aspect;
    camera.position.set(0, cy + Math.sin(rad(view.pitch)) * dist, Math.cos(rad(view.pitch)) * dist);
    camera.lookAt(0, cy, 0);
    const right = room.x + room.w * (0.5 + (view.x ?? 0)) - w / 2;
    const down = room.y + room.h * (0.5 + (view.y ?? 0)) - h / 2;
    camera.setViewOffset(w, h, -right, -down, w, h);
    camera.updateProjectionMatrix();
  }

  /**
   * Print plate `p` into `ctx` (a 2D context) at `w` x `h` css pixels and `dpr`. `inks`: { tint, spot, ink }.
   * `yaw` and `tilt` (radians) turn the object from the view's own angle. False when the plate has been thrown out: ask for it again.
   */
  function print(p, ctx, { w, h, dpr, view, room, inks, yaw = 0, tilt = 0, spacing = 2.7 }) {
    if (!p.turn.parent) return false;
    const over = Math.min(2, Math.sqrt(MAX_PIXELS / (w * h * dpr * dpr)));
    const px = dpr * over;
    const W = Math.round(w * px);
    const H = Math.round(h * px);
    fit(W, H);
    if (target.width !== canvas.width || target.height !== canvas.height) target.setSize(canvas.width, canvas.height);
    target.viewport.set(0, 0, W, H);
    p.turn.visible = true;
    p.turn.rotation.set(tilt, rad(view.yaw) + yaw, 0);
    aim(p, view, w, h, room);
    uniforms.uSpacing.value = (spacing * px) / 1.4;
    u.uTexel.value.set(1 / canvas.width, 1 / canvas.height);
    u.uPart.value.set(W / canvas.width, H / canvas.height);
    u.uPx.value = px;
    u.uExposure.value = view.exposure ?? 1;
    u.uGain.value = view.gain ?? 1;
    plain(u.uTint.value, inks.tint);
    plain(u.uSpot.value, inks.spot ?? inks.tint);
    plain(u.uInk.value, inks.ink);
    renderer.setRenderTarget(target);
    renderer.render(scene, camera);
    renderer.setRenderTarget(null);
    renderer.render(quad, flat);
    p.turn.visible = false;
    copy(ctx, W, H);
    return true;
  }

  let paperKit = null;
  /** A sheet of paper `w` x `h` css pixels with `img` printed on it. draw() puts it into a square 2D canvas `side` pixels wide. */
  function paper(img, w, h) {
    paperKit ??= (() => {
      const material = new ShaderMaterial({
        glslVersion: GLSL3, vertexShader: PAPER_VERTEX, fragmentShader: PAPER_FRAGMENT, side: DoubleSide, transparent: true, premultipliedAlpha: true,
        uniforms: { tFace: { value: null }, uSize: { value: new Vector2() }, uCorner: { value: new Vector2() }, uPeel: { value: 0 }, uBend: { value: new Vector2() } },
      });
      const mesh = new Mesh(new PlaneGeometry(1, 1, 48, 48), material);
      mesh.frustumCulled = false;
      return { material, mesh, camera: new PerspectiveCamera(20, 1, 10, 20000) };
    })();
    const { material, mesh, camera: eye } = paperKit;
    const texture = new Texture(img);
    texture.generateMipmaps = true;
    texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
    texture.needsUpdate = true;
    return {
      draw(ctx, { side, dpr, corner, peel, bend }) {
        const n = Math.round(side * dpr);
        fit(n, n);
        eye.position.set(0, 0, side / 2 / Math.tan(rad(10)));
        eye.updateProjectionMatrix();
        material.uniforms.tFace.value = texture;
        material.uniforms.uSize.value.set(w, h);
        material.uniforms.uCorner.value.set(corner.x, -corner.y);
        material.uniforms.uPeel.value = peel;
        material.uniforms.uBend.value.set(bend[0], -bend[1]);
        renderer.setRenderTarget(null);
        renderer.render(mesh, eye);
        copy(ctx, n, n);
      },
      dispose: () => texture.dispose(),
    };
  }

  const ray = new Raycaster();
  /** A ray into the picture last aimed at, from a point given as fractions of its width and height. */
  function rayAt(fx, fy) {
    ray.setFromCamera(new Vector2(fx * 2 - 1, 1 - fy * 2), camera);
    return ray;
  }

  return { plate, extent, print, paper, rayAt };
}
