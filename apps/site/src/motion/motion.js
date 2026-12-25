/** Motion maths. Everything chases a target: one that moves mid-flight is followed from wherever the value is. */
export const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
export const smoothstep = (a, b, x) => {
  const k = clamp((x - a) / (b - a), 0, 1);
  return k * k * (3 - 2 * k);
};

/** Natural frequencies in rad/s (about 4 / omega seconds to settle): a whole object is heavier than a part of one. */
export const RATE = { object: 7, part: 12, key: 26 };

/** A critically damped spring's state: position `x`, velocity `v` (per second). */
export const spring = (x = 0) => ({ x, v: 0 });

/** Step a spring toward `target` by `dt` seconds. It never overshoots, and is solved exactly: the frame rate does not matter. */
export function chase(s, target, omega, dt) {
  const e = Math.exp(-omega * dt);
  const d = s.x - target;
  const k = (s.v + omega * d) * dt;
  s.x = target + (d + k) * e;
  s.v = (s.v - omega * k) * e;
  return s.x;
}

/** Is the spring at rest on `target`? Used to stop drawing frames. The speed allowed is looser than the distance. */
export const settled = (s, target, eps = 2e-3) => Math.abs(s.x - target) < eps && Math.abs(s.v) < eps * 6;

/** Put a spring on `target` with no motion. */
export function jump(s, target) {
  s.x = target;
  s.v = 0;
}
