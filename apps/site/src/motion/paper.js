/**
 * A stamp in the hand: torn off the sheet, carried, stuck on the postcard or put back. The paper is a small mesh that
 * peels from the corner it is pulled by, comes free with a snap, then trails behind the pointer and flattens where it
 * lands. Without WebGL the same flight is made by a flat picture.
 */
import { loop, reducedMotion } from './loop.js';
import { RATE, chase, clamp, jump, settled, smoothstep, spring } from './motion.js';

const PULL = 120; // px the pointer travels before the last teeth give
const SPILL = 1.7; // the picture drawn is this much larger than the stamp, for the parts that lift out of its outline
const GRID = 48; // squares along each side of the mesh

const VERTEX = `#version 300 es
in vec2 aUv;
uniform vec2 uSize;
uniform vec2 uCorner;
uniform vec2 uBend;
uniform float uPeel;
uniform float uSide;
out vec2 vUv;
out vec3 vAt;
void main() {
  vUv = aUv;
  vec3 p = vec3((aUv - 0.5) * uSize, 0.0);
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
  float away = uSide * 2.8356; // a 20 degree lens, as far off as makes the picture's height
  gl_Position = vec4(p.xy * 2.0 / uSide, -p.z / away, 1.0 - p.z / away);
}`;
const FRAGMENT = `#version 300 es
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

/** The mesh and its shader on this canvas, as a function that draws it, or null where that cannot be had. */
function press(canvas, face, w, h, side) {
  const gl = canvas.getContext('webgl2', { premultipliedAlpha: true, antialias: true, failIfMajorPerformanceCaveat: true });
  if (!gl) return null;
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  const uv = [];
  const at = (x, y) => uv.push(x / GRID, y / GRID);
  for (let y = 0; y < GRID; y++) for (let x = 0; x < GRID; x++) for (const [i, j] of [[0, 0], [1, 0], [0, 1], [1, 0], [1, 1], [0, 1]]) at(x + i, y + j);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(uv), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(gl.getAttribLocation(program, 'aUv'));
  gl.vertexAttribPointer(gl.getAttribLocation(program, 'aUv'), 2, gl.FLOAT, false, 0, 0);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, face);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.enable(gl.DEPTH_TEST);
  const uniform = (name) => gl.getUniformLocation(program, name);
  const [corner, bend, peel] = [uniform('uCorner'), uniform('uBend'), uniform('uPeel')];
  gl.uniform2f(uniform('uSize'), w, h);
  gl.uniform1f(uniform('uSide'), side);
  return (s, c) => {
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniform2f(corner, c.x, -c.y);
    gl.uniform2f(bend, s.bendX.x, -s.bendY.x);
    gl.uniform1f(peel, s.peel.x);
    gl.drawArrays(gl.TRIANGLES, 0, uv.length / 2);
  };
}

/** A whole stamp, holes and all, from the picture of its printed part. `across` is its width in perforations. */
async function wholeStamp(src, across, w, h, paper) {
  const img = new Image();
  img.src = src;
  await img.decode();
  const c = document.createElement('canvas');
  c.width = w * 2;
  c.height = h * 2;
  const p = c.width / across;
  const ctx = c.getContext('2d');
  ctx.fillStyle = paper;
  ctx.fillRect(0, 0, c.width, c.height);
  ctx.drawImage(img, p, p, c.width - 2 * p, c.height - 2 * p);
  ctx.globalCompositeOperation = 'destination-out';
  ctx.beginPath();
  const hole = (x, y) => (ctx.moveTo(x, y), ctx.arc(x, y, p * 0.29, 0, 7));
  for (let x = p / 2; x < c.width; x += p) hole(x, 0), hole(x, c.height);
  for (let y = p / 2; y < c.height; y += p) hole(0, y), hole(c.width, y);
  ctx.fill();
  return c;
}

/**
 * Start a flight. Calls `onStart` when the paper is drawn over the stamp, so that the stamp can go, and `onEnd(landed)` once,
 * when the paper is at rest again. Returns { move(x, y), release(drop) }, or null when `wanted()` says the pointer has let go
 * before the paper was there.
 */
export async function fly({ layer, source, src, across, from, wanted, onStart, onNear, onEnd }) {
  const box = source.getBoundingClientRect();
  const w = box.width;
  const h = box.height;
  const face = await wholeStamp(src, across, w, h, getComputedStyle(source).backgroundColor);
  if (!wanted()) return null;
  const scroll = { x: scrollX, y: scrollY };
  const side = Math.ceil(Math.max(w, h) * SPILL);
  const dpr = Math.min(devicePixelRatio || 1, 2);
  let canvas = document.createElement('canvas');
  const size = (c) => {
    c.width = c.height = side * dpr;
    c.style.width = c.style.height = `${side}px`;
  };
  size(canvas);
  let print = press(canvas, face, w, h, side);
  if (!print) {
    canvas = document.createElement('canvas'); // the first one may be promised to WebGL
    size(canvas);
    const ctx = canvas.getContext('2d');
    print = () => {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, side, side);
      ctx.drawImage(face, (side - w) / 2, (side - h) / 2, w, h);
    };
  }
  layer.append(canvas);

  const grabbed = { x: from.x - (box.left + w / 2), y: from.y - (box.top + h / 2) }; // where on the stamp it is held
  const corner = { x: grabbed.x < 0 ? -1 : 1, y: grabbed.y < 0 ? -1 : 1 };
  const home = () => ({ x: box.left + w / 2 + scroll.x - scrollX, y: box.top + h / 2 + scroll.y - scrollY });
  const start = home();
  const s = { x: spring(start.x), y: spring(start.y), peel: spring(0), turn: spring(0), bendX: spring(0), bendY: spring(0), scale: spring(1), lift: spring(0) };
  const pointer = { x: from.x, y: from.y };
  let state = 'attached'; // then 'free', and 'landing' or 'returning'
  let near = null;

  const slotUnder = () => {
    for (const el of document.querySelectorAll('[data-slot]')) {
      const r = (el.closest('.tray__card, .card') ?? el).getBoundingClientRect();
      if (r.width && pointer.x > r.left - 24 && pointer.x < r.right + 24 && pointer.y > r.top - 24 && pointer.y < r.bottom + 24) return el;
    }
    return null;
  };

  const draw = () => {
    print(s, corner);
    const up = s.lift.x;
    canvas.style.filter = up > 0.01 ? `drop-shadow(${6 * up}px ${14 * up}px ${10 * up}px rgb(10 6 40 / ${0.42 * Math.min(1, up)}))` : '';
    canvas.style.transform = `translate(${s.x.x - side / 2}px, ${s.y.x - side / 2}px) rotate(${s.turn.x}rad) scale(${s.scale.x})`;
  };

  const { wake, stop } = loop((dt) => {
    const step = reducedMotion() ? jump : (k, goal, rate) => chase(k, goal, rate, dt);
    const goal = { peel: 0, turn: 0, bendX: 0, bendY: 0, scale: 1, lift: 0 };
    let rate = 24;
    if (state === 'attached') {
      const dx = pointer.x - from.x;
      const dy = pointer.y - from.y;
      const far = Math.hypot(dx, dy) / PULL;
      goal.peel = 0.9 * smoothstep(0, 1, far);
      goal.lift = 0.5 * clamp(far, 0, 1);
      // The teeth hold: the stamp gives only a little before they go.
      const give = 0.16 * clamp(far, 0, 1);
      goal.x = home().x + dx * give;
      goal.y = home().y + dy * give;
      if (far >= 1) {
        state = 'free';
        s.turn.v += corner.x * corner.y * 2.4;
      }
    }
    if (state === 'free') {
      rate = 26;
      goal.x = pointer.x - grabbed.x * 0.9;
      goal.y = pointer.y - grabbed.y * 0.9;
      goal.lift = 1;
      goal.peel = 0.1;
      goal.bendX = clamp(-s.x.v / 2600, -1, 1);
      goal.bendY = clamp(-s.y.v / 2600, -1, 1);
      goal.turn = clamp(s.x.v / 9000, -0.22, 0.22);
      goal.scale = near ? 0.72 : 1;
    }
    if (state === 'landing') {
      const r = near.getBoundingClientRect();
      rate = 16;
      goal.x = r.left + r.width / 2;
      goal.y = r.top + r.height / 2;
      goal.scale = Math.min(r.width / w, r.height / h);
      goal.turn = -0.035;
    }
    if (state === 'returning') {
      rate = 13;
      Object.assign(goal, home());
    }
    step(s.x, goal.x, rate);
    step(s.y, goal.y, rate);
    step(s.peel, goal.peel, state === 'attached' ? 30 : RATE.part);
    for (const k of ['turn', 'bendX', 'bendY', 'scale']) step(s[k], goal[k], RATE.part);
    step(s.lift, goal.lift, RATE.part);
    draw();
    const still = ['x', 'y'].every((k) => settled(s[k], goal[k], 0.4)) && settled(s.scale, goal.scale, 4e-3) && settled(s.peel, goal.peel, 6e-3) && settled(s.lift, goal.lift, 0.02);
    if (still && (state === 'landing' || state === 'returning')) {
      onEnd(state === 'landing');
      requestAnimationFrame(() => {
        // One frame later, when the page has drawn the stamp where the paper was.
        canvas.remove();
        canvas.getContext('webgl2')?.getExtension('WEBGL_lose_context')?.loseContext(); // a browser allows a few at a time
      });
      stop();
      return false;
    }
    return !still;
  });
  draw();
  onStart();
  wake();

  return {
    move(x, y) {
      if (state === 'landing' || state === 'returning') return;
      pointer.x = x;
      pointer.y = y;
      near = state === 'free' ? slotUnder() : null;
      onNear(Boolean(near));
      wake();
    },
    release(drop) {
      if (state === 'landing' || state === 'returning') return;
      near = drop && state === 'free' ? slotUnder() : null;
      state = near ? 'landing' : 'returning';
      wake();
    },
  };
}
