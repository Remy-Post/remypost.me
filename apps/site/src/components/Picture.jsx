import { useEffect, useRef } from 'react';
import { still } from '../content/plates.js';
import { getPress, loop, onPressLost, reducedMotion } from '../press/index.js';
import { RATE, chase, clamp, settled, spring } from '../press/motion.js';

const NO_TURN = { yaw: 0, tilt: 0 };
const REST = 120; // ms a pointer stays before the object is fetched: one that only crosses the sheet costs nothing

/** The width a still was printed at, in css pixels: the line spacing scales from it, so a live print sits exactly over it. */
const PRINTED = { wide: 600, tall: 300 };
export const spacingAt = (stamp, w) => (2.7 * w) / (stamp.wide ? PRINTED.wide : PRINTED.tall);

/** Size a canvas for the box it fills. */
export function fitCanvas(canvas, box) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = Math.round(box.width * dpr);
  const h = Math.round(box.height * dpr);
  if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
  return { w: box.width, h: box.height, dpr };
}

/**
 * A stamp's picture. It is a printed still until a mouse comes over the stamp; then the object is engraved live and
 * turns to face the pointer, and turns back when the pointer leaves.
 */
export default function Picture({ project, eager }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const stamp = canvas.closest('[data-stamp]');
    const yaw = spring(0);
    const tilt = spring(0);
    let goal = NO_TURN;
    let plate = null;
    let press = null;
    let dead = false;
    let resting = 0;
    const { wake, stop } = loop((dt) => {
      if (!plate) return false;
      chase(yaw, goal.yaw, RATE.object, dt);
      chase(tilt, goal.tilt, RATE.object, dt);
      const size = fitCanvas(canvas, canvas.getBoundingClientRect());
      if (!press.print(plate, canvas.getContext('2d'), { ...size, view: project.stamp.view, inks: project.stamp, yaw: yaw.x, tilt: tilt.x, spacing: spacingAt(project.stamp, size.w) })) return void toStill();
      canvas.dataset.live = '';
      return !(settled(yaw, goal.yaw) && settled(tilt, goal.tilt));
    });
    const toStill = () => {
      stop();
      press = plate = null;
      delete canvas.dataset.live;
    };
    const ready = async () => {
      const p = await getPress();
      const cut = await p?.plate(project.object).catch(() => null);
      if (dead || !cut) return;
      press = p;
      plate = cut;
      wake();
    };
    const enter = (e) => {
      if (e.pointerType !== 'mouse' || reducedMotion()) return;
      clearTimeout(resting);
      resting = setTimeout(ready, plate ? 0 : REST);
    };
    const move = (e) => {
      if (e.pointerType !== 'mouse') return;
      const b = stamp.getBoundingClientRect();
      goal = { yaw: clamp(((e.clientX - b.left) / b.width - 0.5) * 1.3, -0.65, 0.65), tilt: clamp(((e.clientY - b.top) / b.height - 0.5) * 0.36, -0.18, 0.18) };
      if (plate) wake();
    };
    const leave = () => {
      clearTimeout(resting);
      goal = NO_TURN;
      if (plate) wake();
    };
    stamp.addEventListener('pointerenter', enter);
    stamp.addEventListener('pointermove', move);
    stamp.addEventListener('pointerleave', leave);
    const forget = onPressLost(toStill);
    return () => {
      dead = true;
      stop();
      clearTimeout(resting);
      forget();
      stamp.removeEventListener('pointerenter', enter);
      stamp.removeEventListener('pointermove', move);
      stamp.removeEventListener('pointerleave', leave);
    };
  }, [project]);
  return (
    <span className="picture" aria-hidden="true">
      <img src={still(project.object)} alt="" width={project.stamp.wide ? 1200 : 600} height="750" draggable="false" loading={eager ? 'eager' : 'lazy'} />
      <canvas ref={ref} />
    </span>
  );
}
