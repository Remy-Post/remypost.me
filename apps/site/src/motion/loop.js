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
