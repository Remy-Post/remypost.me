/**
 * Print what is made of the finished pages, with the dev server up on port 5199:
 *
 *   node tools/faces.mjs [faces] [og] [shots]        all three, or those named
 *
 *   assets/faces/<language>/<object>.webp    the printed part of each stamp, lettering and all: the postcard's stamps
 *   public/og/…                              the pictures that go with a shared link
 *   assets/shots/<name>.webp                 the public pages in content/shots.js, as they stand today; one without an address is left alone
 *
 * Run it after changing an object, an ink, a name or a line on a stamp.
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { site, withChrome } from './chrome.mjs';

const app = join(dirname(fileURLToPath(import.meta.url)), '../apps/site');
const wanted = process.argv.slice(2);
const doing = (what) => !wanted.length || wanted.includes(what);
const languages = { en: '', fr: '/fr' };
const written = [];
const save = (path, bytes) => written.push([path, bytes]); // at the end: the dev server reloads the page for each new file
const pictures = `[...document.images].filter((i) => i.loading !== 'lazy' || i.getBoundingClientRect().top < innerHeight).every((i) => i.complete)`;

await withChrome(async ({ send, run, open, size, media, shot, sleep }) => {
  await media({ 'prefers-reduced-motion': 'reduce', 'prefers-color-scheme': 'light' });

  if (doing('faces')) {
    await size(1480, 900, 2);
    for (const [lang, base] of Object.entries(languages)) {
      await open(`${site}${base}/work`, `!!document.querySelector('[data-stamp]')`);
      await run(`Promise.all([...document.querySelectorAll('.picture img')].map((i) => ((i.loading = 'eager'), i.decode())))`);
      const stamps = await run(`[...document.querySelectorAll('[data-stamp]')].map((s) => {
        const r = s.querySelector('.stamp__field').getBoundingClientRect();
        return { object: s.dataset.object, clip: { x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height, scale: 1 } };
      })`);
      await run(`document.head.insertAdjacentHTML('beforeend', '<style>.pill,.tray{display:none!important}</style>')`);
      for (const { object, clip } of stamps) save(join(app, 'src/assets/faces', lang, `${object}.webp`), await shot({ format: 'webp', quality: 82, clip, captureBeyondViewport: true }));
    }
  }

  if (doing('og')) {
    await size(1200, 630);
    const without = (css) => run(`document.head.insertAdjacentHTML('beforeend', '<style>.pill,.tray{display:none!important}${css}</style>')`);
    for (const [lang, base] of Object.entries(languages)) {
      const to = join(app, 'public/og', lang === 'en' ? '' : lang);
      await open(`${site}${base}/`, pictures);
      await without('.title__how,.title__go{display:none!important}.sheet{--head:24px!important}.title__text{margin-top:2.5rem!important}');
      const slugs = await run(`[...document.querySelectorAll('.coil button')].length && [...new Set([...document.querySelectorAll('[data-stamp]')].map((s) => s.dataset.stamp))]`);
      await sleep(300);
      save(join(to, 'home.jpg'), await shot({ format: 'jpeg', quality: 84 }));
      await open(`${site}${base}/work`, `!!document.querySelector('[data-stamp]')`);
      const all = await run(`[...document.querySelectorAll('[data-stamp]')].map((s) => s.dataset.stamp)`);
      for (const slug of all.length ? all : slugs) {
        await open(`${site}${base}/work/${slug}`, `document.querySelector('.stage__still')?.complete`);
        await without('.case__hint{display:none}.case__field{padding-top:1.5rem!important}.stage{width:31rem!important}');
        await sleep(150);
        save(join(to, `${slug}.jpg`), await shot({ format: 'jpeg', quality: 84 }));
      }
    }
  }

  if (doing('shots')) {
    await size(1440, 900, 1);
    await media({ 'prefers-reduced-motion': 'no-preference', 'prefers-color-scheme': 'light' });
    const list = [...readFileSync(join(app, 'src/content/shots.js'), 'utf8').matchAll(/\['([\w-]+)', '(https:[^']+)'(?:, (?:'([^']+)')?)?(?:, '[^']*')?\]/g)];
    for (const [, name, url, hidden] of list) { // only those with an address
      await open(url);
      await sleep(4000); // its own entrance
      if (hidden) await run(`document.querySelectorAll('${hidden}').forEach((e) => (e.style.visibility = 'hidden'))`);
      save(join(app, 'src/assets/shots', `${name}.webp`), await shot({ format: 'webp', quality: 80 }));
    }
  }
}, 240);

for (const [path, bytes] of written) {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, bytes);
}
console.log(`${written.length} pictures, ${Math.round(written.reduce((sum, [, b]) => sum + b.length, 0) / 1024)} KB`);
