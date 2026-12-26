import frames from './frames.json';

/** The pictures of each object, packed by tools/film.mjs. */
const files = import.meta.glob('../assets/film/*/*', { eager: true, query: '?url', import: 'default' });
const faces = import.meta.glob('../assets/faces/*/*.webp', { eager: true, query: '?url', import: 'default' });
const file = (object, name) => files[`../assets/film/${object}/${name}`];

/** An object at rest (`still`) or at the end of its action (`done`), for an <img>. */
export const picture = (object, moment = 'still') => ({
  src: file(object, `${moment}-900.webp`),
  srcSet: [480, 900, 1600].map((w) => `${file(object, `${moment}-${w}.webp`)} ${w}w`).join(', '),
});
/** How much of its picture is empty above it at rest. The file box counts with its document up: a white sheet over a white name. */
export const head = (object) => frames[object][object === 'filebox' ? 'done' : 'rest'][1];
/** The address of its frames: `turn` or `act`, or either with `-small`. */
export const clip = (object, name) => file(object, `${name}.film`);
/** The printed part of its stamp, lettering and all, as a picture. */
export const face = (object, lang) => faces[`../assets/faces/${lang}/${object}.webp`];

/**
 * Where the (square) picture goes for the object to fill a box and stand on its floor: `box` is [left, top, right, bottom] in
 * the units the answer is wanted in. Returns { side, left, top }.
 */
export function stand(object, [l, t, r, b]) {
  const [x0, y0, x1, y1] = frames[object].rest;
  const side = Math.min((r - l) / (x1 - x0), (b - t) / (y1 - y0));
  return { side, left: (l + r) / 2 - (side * (x0 + x1)) / 2, top: b - side * y1 };
}
