/**
 * The way in to the press, three-free: everything that needs WebGL is fetched the first time a stamp is touched, so a
 * visitor who only reads never downloads it. When it cannot run, the printed stills stay and nothing else changes.
 */
let press = null;
let losses = 0;
const listeners = new Set();

/** Call `f` when the browser takes the graphics chip away (it was reset, or a phone needed the memory). Returns the way to stop. */
export const onPressLost = (f) => (listeners.add(f), () => listeners.delete(f));
function lost() {
  press = null; // the next one to ask gets a new press
  losses++;
  for (const f of [...listeners]) f();
}

/** WebGL 2 on a real graphics chip that has not failed twice, and a visitor who has not asked to save data. */
function wanted() {
  if (navigator.connection?.saveData || losses > 1) return false;
  const gl = document.createElement('canvas').getContext('webgl2', { failIfMajorPerformanceCaveat: true });
  gl?.getExtension('WEBGL_lose_context')?.loseContext();
  return Boolean(gl);
}

/** Resolves to the press, or null when this browser (or this visitor's data plan) does not want one. */
export function getPress() {
  press ??= wanted()
    ? Promise.all([import('./engraver.js'), import('./objects.js')]).then(([e, o]) => e.createPress(o.createBehaviour, lost)).catch((error) => (console.warn('press: stills only', error), null))
    : Promise.resolve(null);
  return press;
}

export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/** One frame loop for whatever is moving. `step(dt)` returns true to be called again. Returns { wake, stop }. */
export function loop(step) {
  let raf = 0;
  let last = 0;
  const tick = (now) => {
    raf = 0;
    const dt = Math.min(0.05, last ? (now - last) / 1000 : 1 / 60);
    last = now;
    if (step(dt)) raf = requestAnimationFrame(tick);
    else last = 0;
  };
  return {
    wake: () => (raf ||= requestAnimationFrame(tick)),
    stop: () => (cancelAnimationFrame(raf), (raf = last = 0)),
  };
}
