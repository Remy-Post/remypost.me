/**
 * Pack the renders of an object (tools/blender/out/film/<object>/*.png, from tools/blender/stage/stage.py) for the site:
 *
 *   node tools/film.mjs [object ...]        all that were rendered, or those named
 *
 *   still-<width>.webp, done-<width>.webp   at rest, and at the end of its action, on clear ground
 *   turn.film, act.film                     the frames of a turn and of the action, one file each: a 32-bit count, that many
 *   turn-small.film, act-small.film         32-bit lengths, then the WebP pictures one after the other, two to a frame: the
 *                                           shadow, then the object that goes over it (layers.py parts them). The small ones
 *                                           are for a stamp and for a phone
 *   content/frames.json                     where the object stands in its picture: left, top, right, bottom, as fractions
 */
import { execFile } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const run = promisify(execFile);
const here = dirname(fileURLToPath(import.meta.url));
const renders = join(here, 'blender/out/film');
const site = join(here, '../apps/site/src');
const out = join(site, 'assets/film');
const frames = join(site, 'content/frames.json');
const WIDTHS = [480, 900, 1600];
const tmp = mkdtempSync(join(tmpdir(), 'film-'));
const kb = (n) => `${Math.round(n / 1024)} KB`;

const webp = async (from, to, width, quality, clear = 85) => {
  await run('cwebp', ['-quiet', '-m', '6', '-q', String(quality), '-alpha_q', String(clear), ...(width ? ['-resize', String(width), String(width)] : []), from, '-o', to]);
  return readFileSync(to);
};
/** Many at a time, but not all: the machine has other work. */
async function each(list, f, at = 6) {
  const results = [];
  let next = 0;
  await Promise.all(Array.from({ length: at }, async () => {
    for (let i = next++; i < list.length; i = next++) results[i] = await f(list[i], i);
  }));
  return results;
}
const pack = (pictures) => {
  const head = Buffer.alloc(4 + pictures.length * 4);
  head.writeUInt32LE(pictures.length, 0);
  pictures.forEach((p, i) => head.writeUInt32LE(p.length, 4 + i * 4));
  return Buffer.concat([head, ...pictures]);
};

const wanted = process.argv.slice(2);
const where = existsSync(frames) ? JSON.parse(readFileSync(frames, 'utf8')) : {};
for (const object of wanted.length ? wanted : readdirSync(renders)) {
  const from = join(renders, object);
  const files = readdirSync(from).filter((f) => f.endsWith('.png')).sort();
  const to = join(out, object);
  mkdirSync(to, { recursive: true });
  const said = [];
  const layers = join(tmp, object);
  await run('python3', [join(here, 'layers.py'), from, layers]);
  for (const [name, file] of [['still', 'rest.png'], ['done', 'done.png']]) {
    for (const w of WIDTHS) said.push(`${name} ${kb((await webp(join(layers, file), join(to, `${name}-${w}.webp`), w, w > 1000 ? 80 : 84)).length)}`);
  }
  // They are only seen moving, so they need less than the stills do; and all of them together have to stay under the 60 MB that
  // the server takes.
  const frame = files.filter((f) => /^(act|turn)-/.test(f)).map((f) => f.slice(0, -4));
  const under = Object.fromEntries(await each(frame, async (f) => [f, await webp(join(layers, `${f}.under.png`), join(layers, `${f}.webp`), 0, 50, 100)]));
  for (const [name, prefix, ...size] of [['turn', 'turn-', 900, 56, 70], ['turn-small', 'turn-', 576, 56, 70], ['act', 'act-', 900, 56, 70], ['act-small', 'act-', 576, 56, 70]]) {
    const film = pack((await each(frame.filter((f) => f.startsWith(prefix)), async (f) => [under[f], await webp(join(layers, `${f}.over.png`), join(layers, `${name}-${f}.webp`), ...size)])).flat());
    writeFileSync(join(to, `${name}.film`), film);
    said.push(`${name} ${kb(film.length)}`);
  }
  rmSync(layers, { recursive: true });
  where[object] = JSON.parse(readFileSync(join(from, 'frame.json'), 'utf8'));
  console.log(object.padEnd(12), said.join(', '));
}
writeFileSync(frames, `{\n${Object.entries(where).sort().map(([k, v]) => `  "${k}": ${JSON.stringify(v)}`).join(',\n')}\n}\n`);
rmSync(tmp, { recursive: true });
