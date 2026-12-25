import { useEffect, useReducer, useRef, useState } from 'react';
import { stageView, still, stillOnStage } from '../content/plates.js';
import { getPress, loop, onPressLost, reducedMotion } from '../press/index.js';
import { RATE, chase, clamp, jump, settled, spring } from '../press/motion.js';
import { fitCanvas, spacingAt } from './Picture.jsx';

const TURN = 0.008; // radians per pixel dragged
const TAP = 7; // px: a press that moves less than this is a click on the object
const KEY = Math.PI / 12;

/**
 * The object on its own page, engraved live and large: drag (or the arrow keys) to turn it, click (or Enter) to use it.
 * It rests in the stage, the space the page leaves free, but the picture is as tall as the window's field, so a lifted dome
 * or a raised page passes in front of the title. Until it is ready, and wherever WebGL is not, the printed still stands on
 * the stage. `children` is what to say once it is live.
 */
export default function Engraving({ project, children }) {
  const stage = useRef(null);
  const box = useRef(null);
  const canvasRef = useRef(null);
  const [live, setLive] = useState(false);
  const [turn, again] = useReducer((n) => n + 1, 0); // counts the presses this page has had: a lost one is replaced
  useEffect(() => {
    const el = box.current;
    const canvas = canvasRef.current;
    const yaw = spring(0);
    const tilt = spring(0);
    const goal = { yaw: 0, tilt: 0 };
    const view = stageView(project.stamp);
    let plate = null;
    let press = null;
    let dead = false;
    let seen = true; // nothing is drawn while the reader is further down the page
    let drag = null;
    let last = { x: 0, y: 0 };
    const { wake, stop } = loop((dt) => {
      if (!plate || !seen) return false;
      const step = reducedMotion() ? jump : (s, to) => chase(s, to, drag ? RATE.key : RATE.object, dt);
      step(yaw, goal.yaw);
      step(tilt, goal.tilt);
      const busy = plate.behaviour?.update(dt);
      const all = el.getBoundingClientRect();
      const free = stage.current.getBoundingClientRect();
      const size = fitCanvas(canvas, all);
      const room = { x: free.x - all.x, y: free.y - all.y, w: free.width, h: free.height };
      press.print(plate, canvas.getContext('2d'), { ...size, view, room, inks: project.stamp, yaw: yaw.x, tilt: tilt.x, spacing: clamp(spacingAt({}, Math.min(room.w, room.h * 0.8)), 2.6, 4) });
      return Boolean(busy) || !settled(yaw, goal.yaw) || !settled(tilt, goal.tilt);
    });
    const pick = (e) => {
      const b = el.getBoundingClientRect();
      return plate?.behaviour?.pick(press.rayAt((e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height)) ?? null;
    };
    const down = (e) => {
      if (!plate || e.button) return;
      const id = pick(e);
      drag = { id, x: e.clientX, y: e.clientY, yaw: goal.yaw, tilt: goal.tilt, moved: false };
      el.setPointerCapture(e.pointerId);
      if (id) plate.behaviour.down?.(id, e);
    };
    const move = (e) => {
      if (!plate) return;
      const dx = e.clientX - last.x;
      const dy = e.clientY - last.y;
      last = { x: e.clientX, y: e.clientY };
      if (!drag) {
        if (e.pointerType === 'mouse') plate.behaviour?.hover(pick(e));
        return;
      }
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > TAP) drag.moved = true;
      if (drag.id && plate.behaviour.move) plate.behaviour.move(e, drag.id);
      if (drag.id === 'grass') pick(e); // it lies down under a finger as it does under a mouse
      if (drag.id && ['tag', 'dome', 'sign'].includes(drag.id)) return void wake(); // these are held by their own handle
      goal.yaw = drag.yaw + (e.clientX - drag.x) * TURN;
      goal.tilt = clamp(drag.tilt + (e.clientY - drag.y) * TURN * 0.5, -0.25, 0.5);
      plate.behaviour?.drag?.(dx, dy);
      wake();
    };
    const up = (e) => {
      if (!drag) return;
      const { id, moved } = drag;
      drag = null;
      if (id) plate.behaviour.up?.(id, e);
      if (!moved && e.type === 'pointerup') id ? plate.behaviour.click?.(id, e) : plate.behaviour?.activate?.();
      wake();
    };
    const leave = () => plate?.behaviour?.hover(null);
    const key = (e) => {
      const turn = { ArrowLeft: -KEY, ArrowRight: KEY }[e.key];
      if (turn) goal.yaw += turn;
      else if (e.key === 'Enter' || e.key === ' ') plate?.behaviour?.activate?.();
      else return;
      e.preventDefault();
      wake();
    };
    const on = { pointerdown: down, pointermove: move, pointerup: up, pointercancel: up, pointerleave: leave, keydown: key };
    const resized = new ResizeObserver(() => wake());
    const watched = new IntersectionObserver(([x]) => (seen = x.isIntersecting) && wake());
    const forget = onPressLost(() => {
      setLive(false);
      again();
    });
    getPress()
      .then(async (p) => {
        press = p;
        const cut = await p?.plate(project.object);
        if (!cut || dead) return;
        plate = cut;
        plate.hooks.wake = wake;
        plate.hooks.cursor = (over) => (el.dataset.over = over ? '' : 'no');
        plate.behaviour?.reset?.();
        for (const [type, fn] of Object.entries(on)) el.addEventListener(type, fn);
        resized.observe(el);
        watched.observe(el);
        wake();
        setLive(true);
      })
      .catch(() => {}); // the still stays
    return () => {
      dead = true;
      stop();
      forget();
      resized.disconnect();
      watched.disconnect();
      for (const [type, fn] of Object.entries(on)) el.removeEventListener(type, fn);
      if (plate) {
        plate.behaviour?.reset?.();
        Object.assign(plate.hooks, { wake() {}, cursor() {} });
      }
    };
  }, [project, turn]);
  return (
    <>
      <div className="stage" ref={stage} data-live={live || undefined}>
        <img src={still(project.object)} alt="" style={stillOnStage(project)} />
      </div>
      <div className="engraving" ref={box} data-live={live || undefined} {...(live ? { tabIndex: 0, role: 'application', 'aria-label': `${project.name}, drawn in 3D. Arrow keys turn it, Enter uses it.` } : {})}>
        <canvas ref={canvasRef} />
      </div>
      {live && children}
    </>
  );
}
