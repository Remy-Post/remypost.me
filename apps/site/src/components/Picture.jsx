import { useEffect, useRef } from 'react';
import { clip, picture } from '../content/film.js';
import { getFilm, show, sparing, turned } from '../motion/film.js';
import { loop, reducedMotion } from '../motion/loop.js';
import { RATE, chase, clamp, settled, spring } from '../motion/motion.js';

const REACH = 32; // degrees the object turns to look at a pointer on the stamp's edge
const REST = 120; // ms a pointer stays before the frames are fetched: one that only crosses the sheet costs nothing

/** A stamp's object. It is a still until a mouse comes over the stamp; then it turns to face the pointer, and back when it leaves. */
export default function Picture({ object, style, sizes, eager }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const stamp = canvas.closest('[data-stamp]');
    const yaw = spring(0);
    let goal = 0;
    let film = null;
    let shown = null;
    let gone = false;
    let resting = 0;
    const { wake, stop } = loop((dt) => {
      if (!film) return false;
      chase(yaw, goal, RATE.object, dt);
      const home = goal === 0 && Math.abs(yaw.x) < 0.8;
      const frame = turned(film, yaw.x);
      if (!home && frame !== shown) show(canvas, (shown = frame));
      if (home) shown = null;
      canvas.toggleAttribute('data-live', !home);
      return !settled(yaw, goal, 0.05);
    });
    const enter = (e) => {
      if (e.pointerType !== 'mouse' || reducedMotion() || sparing()) return;
      clearTimeout(resting);
      resting = setTimeout(() => {
        getFilm(clip(object, 'turn-small')).then((f) => {
          if (gone) return;
          film = f;
          wake();
        }, () => {}); // the still stays
      }, film ? 0 : REST);
    };
    const move = (e) => {
      if (e.pointerType !== 'mouse') return;
      const b = stamp.getBoundingClientRect();
      goal = clamp(((e.clientX - b.left) / b.width - 0.5) * 2 * REACH, -REACH, REACH);
      if (film) wake();
    };
    const leave = () => {
      clearTimeout(resting);
      goal = 0;
      if (film) wake();
    };
    stamp.addEventListener('pointerenter', enter);
    stamp.addEventListener('pointermove', move);
    stamp.addEventListener('pointerleave', leave);
    return () => {
      gone = true;
      stop();
      clearTimeout(resting);
      stamp.removeEventListener('pointerenter', enter);
      stamp.removeEventListener('pointermove', move);
      stamp.removeEventListener('pointerleave', leave);
    };
  }, [object]);
  return (
    <span className="picture" style={style} aria-hidden="true">
      <img {...picture(object)} sizes={sizes} alt="" width="900" height="900" draggable="false" loading={eager ? 'eager' : 'lazy'} fetchPriority={eager ? 'high' : undefined} />
      <canvas ref={ref} width="1" height="1" />
    </span>
  );
}
