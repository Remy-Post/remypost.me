/**
 * Print the plates: the stills the sheet shows (assets/plates/<object>.webp, clear ground), the whole stamps, holes and
 * all (<object>-face.webp), the objects' sizes (extents.json), and the pictures that go with a shared link (public/og.jpg, public/og/<slug>.jpg), from the 3D
 * models and the stylesheet. Run it with the dev server up after changing a model, a view, an ink or a stamp's lettering:
 *
 *   npm run dev -- --port 5199     (in another terminal)
 *   npm run plates
 *
 * Uses the installed Google Chrome over its debugging port, so there is nothing to install.
 */
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const site = process.env.SITE ?? 'http://localhost:5199';
const app = join(dirname(fileURLToPath(import.meta.url)), '../apps/site');
const out = join(app, 'src/assets/plates');
const shared = join(app, 'public');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), 'plates-'));
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--hide-scrollbars', '--no-first-run', '--use-angle=metal', '--enable-gpu', 'about:blank'], { stdio: 'ignore' });

try {
  let page;
  for (let i = 0; !page && i < 60; i++) {
    await sleep(200);
    try {
      const port = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0];
      page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page');
    } catch {}
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0;
  const pending = new Map();
  setTimeout(() => (console.error('plates: gave up after 90 s'), chrome.kill(), process.exit(1)), 90_000).unref();
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    pending.get(m.id)?.(m);
    pending.delete(m.id);
  };
  const send = (method, params = {}) => new Promise((r) => (pending.set(++id, r), ws.send(JSON.stringify({ id, method, params }))));
  const run = async (expression) => {
    const { result } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
    return result.result.value;
  };
  const open = async (url, ready) => {
    await send('Page.navigate', { url });
    for (let i = 0; i < 300; i++) {
      await sleep(200);
      if (await run(ready).catch(() => false)) return;
    }
    throw new Error(`${url} was never ready`);
  };
  // Kept until a page is finished with: the dev server reloads the page as soon as a plate is written.
  let printed = [];
  const save = (name, dataUrl) => printed.push([name, Buffer.from(dataUrl.split(',')[1], 'base64')]);
  const write = () => {
    for (const [name, bytes] of printed) {
      writeFileSync(join(out, name), bytes);
      console.log(name.padEnd(24), `${(bytes.length / 1024).toFixed(0)} KB`);
    }
    printed = [];
  };

  await send('Page.enable');
  await open(`${site}/press.html`, `document.title === 'printed'`);
  const names = await run(`[...document.querySelectorAll('canvas')].map((c) => c.id)`);
  for (const n of names) save(`${n}.webp`, await run(`document.getElementById('${n}').toDataURL('image/webp', 0.72)`));

  printed.push(['extents.json', Buffer.from(`{\n${(await run(`[...document.querySelectorAll('canvas')].map((c) => '  "' + c.id + '": ' + c.dataset.extent)`)).join(',\n')}\n}\n`)]);
  write();

  // The faces are photographs of the stamps on the page itself, so lettering and holes match it exactly.
  await sleep(1500); // the dev server notices the new stills
  await send('Emulation.setDeviceMetricsOverride', { width: 1260, height: 900, deviceScaleFactor: 2, mobile: false });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await open(`${site}/`, `document.fonts.status === 'loaded' && document.querySelectorAll('.picture img').length === ${names.length}`);
  await run(`(async () => {
    document.head.insertAdjacentHTML('beforeend', '<style>html,body,.sheet{background:none!important}.title,.selvage,.sheet::before,.sheet::after,.stamp:not(.only),.record,.write{visibility:hidden!important}</style>');
    for (const i of document.querySelectorAll('.picture img')) { i.loading = 'eager'; await i.decode(); }
  })()`);
  const slugs = await run(`[...document.querySelectorAll('[data-stamp]')].map((s) => [s.dataset.stamp, s.querySelector('img').src.match(/plates\\/([\\w]+)/)[1]])`);
  for (const [slug, object] of slugs) {
    const clip = await run(`(() => {
      document.querySelector('.only')?.classList.remove('only');
      const s = document.querySelector('[data-stamp="${slug}"]');
      s.classList.add('only');
      const r = s.getBoundingClientRect();
      return { x: r.left, y: r.top + scrollY, width: r.width, height: r.height, scale: 1 };
    })()`);
    const shot = await send('Page.captureScreenshot', { format: 'png', clip, captureBeyondViewport: true });
    save(`${object}-face.webp`, await run(`(async () => {
      const i = new Image(); i.src = 'data:image/png;base64,${shot.result.data}'; await i.decode();
      const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; c.getContext('2d').drawImage(i, 0, 0);
      return c.toDataURL('image/webp', 0.8);
    })()`));
  }

  // Shared links: the top of the sheet, and each stamp's own page, without the parts that are only for use.
  await send('Emulation.setDefaultBackgroundColorOverride', {});
  await send('Emulation.setDeviceMetricsOverride', { width: 1200, height: 630, deviceScaleFactor: 1, mobile: false });
  const picture = async (path, css, ready) => {
    await open(site + path, `document.fonts.status === 'loaded' && !!document.querySelector('${ready}')`);
    await run(`document.head.insertAdjacentHTML('beforeend', '<style>${css}</style>')`);
    await run(`Promise.all([...document.querySelectorAll('.stamp img')].slice(0, 4).map((i) => i.decode()))`);
    await sleep(400);
    return Buffer.from((await send('Page.captureScreenshot', { format: 'jpeg', quality: 84 })).result.data, 'base64');
  };
  mkdirSync(join(shared, 'og'), { recursive: true });
  const cards = [['og.jpg', await picture('/', '.selvage nav{visibility:hidden}.title__how,.title .button{display:none!important}.sheet{--head:24px!important}.title__text{margin-top:2.5rem!important}', '.picture img')]];
  for (const [slug] of slugs) cards.push([`og/${slug}.jpg`, await picture(`/work/${slug}`, '.case__nav{visibility:hidden}.case__hint{display:none}', '.engraving[data-live]')]);
  write();
  for (const [name, bytes] of cards) {
    writeFileSync(join(shared, name), bytes);
    console.log(name.padEnd(24), `${(bytes.length / 1024).toFixed(0)} KB`);
  }
} finally {
  chrome.kill();
}
