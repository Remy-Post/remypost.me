/** The frames of a film (tools/film.mjs says how they are packed), fetched once each and kept for the visit. */
const films = new Map();

export function getFilm(url) {
  if (!films.has(url)) {
    const film = fetch(url)
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`${url}: ${r.status}`))))
      .then((data) => {
        const count = new DataView(data).getUint32(0, true);
        const sizes = new Uint32Array(data, 4, count);
        let at = 4 + count * 4;
        return Promise.all(Array.from(sizes, (size) => {
          const img = new Image();
          img.src = URL.createObjectURL(new Blob([new Uint8Array(data, at, size)], { type: 'image/webp' }));
          at += size;
          return img.decode().then(() => img);
        }));
      })
      .then((pictures) => pictures.flatMap((picture, i) => (i % 2 ? [[pictures[i - 1], picture]] : []))); // shadow and object
    film.catch(() => films.delete(url)); // it may be asked for again
    films.set(url, film);
  }
  return films.get(url);
}

/** Has the visitor asked for less data? Then the stills are enough. */
export const sparing = () => Boolean(navigator.connection?.saveData);

export const TURN = 40; // degrees each way that were photographed
/** The frame of a turn film nearest to `yaw` degrees. */
export const turned = (film, yaw) => film[Math.round(((Math.max(-TURN, Math.min(TURN, yaw)) + TURN) / (2 * TURN)) * (film.length - 1))];

/** Draw a frame over the whole canvas, which is kept as large as its box. */
export function show(canvas, frame) {
  const side = Math.round(canvas.clientWidth * Math.min(devicePixelRatio || 1, 2));
  if (canvas.width !== side) canvas.width = canvas.height = side;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, side, side);
  for (const picture of frame) ctx.drawImage(picture, 0, 0, side, side);
}
