/**
 * The plate room: a development page (press.html, not part of the build) that prints every stamp's picture once.
 * tools/plates.mjs opens it and saves what it prints as the stills the site shows until an object is touched.
 *   press.html?only=watch&scale=2
 */
import { projects } from '../content/site.js';
import { createPress } from './engraver.js';
import { createBehaviour } from './objects.js';

const q = new URLSearchParams(location.search);
const dpr = Number(q.get('scale') ?? 2);
const spacing = Number(q.get('spacing') ?? 2.7);
const only = q.get('only')?.split(',');
const press = await createPress(createBehaviour);
document.body.style.cssText += ';display:flex;flex-wrap:wrap;gap:12px;padding:12px';
for (const p of projects) {
  if (only && !only.includes(p.object)) continue;
  const [w, h] = p.stamp.wide ? [600, 375] : [300, 375];
  const c = Object.assign(document.createElement('canvas'), { width: w * dpr, height: h * dpr, id: p.object });
  c.style.cssText = `width:${w}px;height:${h}px;background:${p.stamp.ground}`;
  document.body.append(c);
  const plate = await press.plate(p.object, { cap: 2048 });
  c.dataset.extent = JSON.stringify(press.extent(plate, p.stamp.view), (k, v) => (typeof v === 'number' ? Number(v.toFixed(4)) : v));
  press.print(plate, c.getContext('2d'), { w, h, dpr, view: p.stamp.view, inks: p.stamp, spacing });
}
document.title = 'printed';
