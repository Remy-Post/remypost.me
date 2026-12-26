import { useEffect, useRef, useState } from 'react';
import { clip, head, picture } from '../content/film.js';
import { useCopy } from '../copy.jsx';
import { TURN, getFilm, show, sparing, turned } from '../motion/film.js';
import { loop, reducedMotion } from '../motion/loop.js';
import { RATE, chase, clamp, jump, settled, spring } from '../motion/motion.js';

const PULL = 0.22; // degrees of turn per pixel dragged
const TAP = 7; // px: a press that moves less than this is a press on the object
const KEY = 10; // degrees
const LASTS = 1.3; // seconds the action takes, at the 24 pictures a second of a film; it goes back a little faster
const SMALL = 960; // device px: up to this width of stage (every phone) the small films are sharp enough

/**
 * The object on its own page, large: drag (or the arrow keys) to turn it, press it (or Enter) to use it, and again to put it
 * back. What is shown is always a photograph: the still where it rests, the film's frames while it moves.
 */
export default function Stage({ project }) {
  const t = useCopy();
  const { object } = project;
  const ref = useRef(null);
  const redraw = useRef(null);
  const [ready, setReady] = useState(false);
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (sparing()) return;
    const stage = ref.current;
    const canvas = stage.querySelector('canvas');
    const yaw = spring(0);
    let goal = 0;
    let used = false; // is the action asked for?
    let at = 0; // how far it is, 0 to 1
    let turn = null;
    let act = null;
    let drag = null;
    let gone = false;
    let shown = null;
    const draw = () => {
      const rest = at === 0 && Math.abs(yaw.x) < 0.8 && goal === 0 ? 'still' : at === 1 && stage.querySelector('.stage__done')?.naturalWidth ? 'done' : null;
      stage.dataset.shows = rest ?? 'film';
      const frame = rest ? null : at > 0 ? act?.[Math.round(at * (act.length - 1))] : turn && turned(turn, yaw.x);
      if (!rest && !frame) stage.dataset.shows = 'still'; // its film is still on the way
      if (frame && frame !== shown) show(canvas, frame);
      shown = frame;
    };
    const { wake, stop } = loop((dt) => {
      const still = reducedMotion();
      const facing = used || at > 0; // the action was photographed from the front
      const to = facing ? 0 : goal;
      if (still) jump(yaw, to);
      else chase(yaw, to, drag ? RATE.key : facing ? RATE.part : RATE.object, dt);
      const cut = still || !act; // from one photograph to the other
      if (!used) at = cut ? 0 : Math.max(0, at - (dt / LASTS) * 1.25);
      else if (Math.abs(yaw.x) < 1.7) at = cut ? 1 : Math.min(1, at + dt / LASTS);
      draw();
      return !settled(yaw, goal, 0.05) || at !== Number(used);
    });
    const use = () => {
      used = !used;
      goal = 0;
      setDone(used);
      wake();
    };
    const down = (e) => {
      if (e.button) return;
      drag = { x: e.clientX, y: e.clientY, from: goal, moved: false };
      stage.setPointerCapture(e.pointerId);
    };
    const move = (e) => {
      if (!drag) return;
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > TAP) drag.moved = true;
      if (!drag.moved) return;
      if (used) use(); // it is put back before it turns
      goal = clamp(drag.from + (e.clientX - drag.x) * PULL, -TURN, TURN);
      wake();
    };
    const up = (e) => {
      const tapped = drag && !drag.moved && e.type === 'pointerup';
      drag = null;
      if (tapped) use();
    };
    const key = (e) => {
      if (e.altKey || e.ctrlKey || e.metaKey) return; // the browser's own shortcuts
      const by = { ArrowLeft: -KEY, ArrowRight: KEY }[e.key];
      if (by) {
        if (used) use();
        goal = clamp(goal + by, -TURN, TURN);
        wake();
      } else if (e.key === 'Enter' || e.key === ' ') {
        if (!e.repeat) use();
      } else return;
      e.preventDefault();
    };
    const on = { pointerdown: down, pointermove: move, pointerup: up, pointercancel: up, keydown: key };
    const resized = new ResizeObserver(() => {
      shown = null;
      if (turn) draw();
    });
    const size = stage.clientWidth * Math.min(devicePixelRatio || 1, 2) <= SMALL ? '-small' : '';
    redraw.current = draw;
    for (const [type, f] of Object.entries(on)) stage.addEventListener(type, f);
    resized.observe(stage);
    setReady(true);
    // It can be pressed at once, from one photograph to the other; the films come after, the turn first.
    const film = (name) => getFilm(clip(object, name + size)).catch(() => null);
    film('turn')
      .then((frames) => {
        turn = frames;
        if (gone) return null;
        if (turn && !used && !drag && !reducedMotion()) yaw.v = 95; // it looks round once, so that it is seen to turn
        wake();
        return film('act');
      })
      .then((frames) => (act = frames));
    return () => {
      gone = true;
      stop();
      resized.disconnect();
      for (const [type, f] of Object.entries(on)) stage.removeEventListener(type, f);
    };
  }, [object]);
  const live = ready ? { tabIndex: 0, role: 'button', 'aria-pressed': done, 'aria-label': t.project.stage(project.name), 'aria-describedby': 'hint' } : {};
  return (
    <>
      <div className="stage" ref={ref} data-ready={ready || undefined} data-shows="still" style={{ '--head': head(object) }} {...live}>
        <img className="stage__still" {...picture(object)} sizes="(max-width: 899px) 100vw, 60vw" alt="" width="1600" height="1600" fetchPriority="high" draggable="false" />
        {ready && <img className="stage__done" {...picture(object, 'done')} sizes="(max-width: 899px) 100vw, 60vw" alt="" draggable="false" onLoad={() => redraw.current()} />}
        <canvas width="1" height="1" />
      </div>
      {ready && (
        <p className="case__hint" id="hint">
          {done ? t.project.again : project.hint}
        </p>
      )}
    </>
  );
}
