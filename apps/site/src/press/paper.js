/**
 * A stamp in the hand: torn off the sheet, carried, stuck on the postcard or put back. The paper is a small mesh that
 * peels from the corner it is pulled by, comes free with a snap, then trails behind the pointer and flattens where it
 * lands. Drawn by the press, so there is still one WebGL context. Without a press the same flight is made by a flat picture.
 */
import { getPress, loop, reducedMotion } from './index.js';
import { RATE, chase, clamp, jump, settled, smoothstep, spring } from './motion.js';

const PULL = 120; // px the pointer travels before the last teeth give
const SPILL = 1.7; // the picture drawn is this much larger than the stamp, for the parts that lift out of its outline

const load = (src) =>
  new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });

/**
 * Start a flight. Calls `onStart` when the paper is drawn over the stamp, so that the stamp can go, and `onEnd(landed)` once,
 * when the paper is at rest again. Returns { move(x, y), release(drop) }, or null when `wanted()` says the pointer has let go
 * before the paper was there.
 */
export async function fly({ layer, source, src, from, wanted, onStart, onNear, onEnd }) {
  const box = source.getBoundingClientRect();
  const [press, img] = await Promise.all([getPress(), load(src)]);
  if (!wanted()) return null;
  const scroll = { x: scrollX, y: scrollY };
  const w = box.width;
  const h = box.height;
  const side = Math.ceil(Math.max(w, h) * SPILL);
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = side * dpr;
  canvas.style.width = canvas.style.height = `${side}px`;
  layer.append(canvas);
  const ctx = canvas.getContext('2d');
  const paper = press?.paper(img, w, h);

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
    if (paper) paper.draw(ctx, { side, dpr, corner, peel: s.peel.x, bend: [s.bendX.x, s.bendY.x] });
    else {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, side, side);
      ctx.drawImage(img, (side - w) / 2, (side - h) / 2, w, h);
    }
    const up = s.lift.x;
    canvas.style.filter = up > 0.01 ? `drop-shadow(${6 * up}px ${14 * up}px ${10 * up}px rgb(10 6 40 / ${0.42 * Math.min(1, up)}))` : '';
    canvas.style.transform = `translate(${s.x.x - side / 2}px, ${s.y.x - side / 2}px) rotate(${s.turn.x}rad) scale(${s.scale.x})`;
  };

  const { wake, stop } = loop((dt) => {
    const step = reducedMotion() ? (k, goal) => jump(k, goal) : (k, goal, rate) => chase(k, goal, rate, dt);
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
        paper?.dispose();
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
