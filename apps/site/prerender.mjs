/**
 * The last step of the build: print every page to a file of its own, so the words are in the HTML before any script runs
 * and each address has its own title, description and share picture. The server finds /work/<slug> as /work/<slug>.html,
 * and sends 404.html (or fr/404.html) for an address that has no page.
 */
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';

const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, 'dist');
const server = join(here, 'node_modules/.prerender');
const site = 'https://remypost.me';

await build({ root: here, logLevel: 'warn', build: { ssr: 'src/entry-server.jsx', outDir: server, emptyOutDir: true, copyPublicDir: false } });
const { pages, render } = await import(join(server, 'entry-server.js'));

const template = readFileSync(join(dist, 'index.html'), 'utf8');
const escape = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');

/** The script that holds a language's words: fetched together with the main one, not after it. */
const manifest = JSON.parse(readFileSync(join(dist, '.vite/manifest.json'), 'utf8'));
const words = (lang) => `/${manifest[`src/content/${lang}/index.js`].file}`;

for (const page of pages) {
  const { address, other, lang, copy, title, description, image, alt, missing } = page;
  const body = await render(page);
  const [en, fr] = lang === 'en' ? [address, other] : [other, address];
  let html = template;
  /** Replace what stands between `before` and `after`. Stops the build if it is not there exactly once. */
  const set = (before, after, value) => {
    const parts = html.split(before);
    if (parts.length !== 2 || !parts[1].includes(after)) throw new Error(`prerender: expected one ${before} in index.html`);
    html = parts[0] + before + value + parts[1].slice(parts[1].indexOf(after));
  };
  set('<html lang="', '"', `${lang}-CA`);
  set('<title>', '</title>', escape(title));
  set('<link rel="canonical" href="', '"', site + address);
  set('hreflang="en-CA" href="', '"', site + en);
  set('hreflang="fr-CA" href="', '"', site + fr);
  set('hreflang="x-default" href="', '"', site + en);
  set('<meta property="og:locale" content="', '"', `${lang}_CA`);
  set('"jobTitle": "', '"', copy.job);
  set('"description": "', '"', copy.descriptions.home);
  set('<meta name="description" content="', '"', escape(description));
  set('<meta property="og:title" content="', '"', escape(title));
  set('<meta property="og:description" content="', '"', escape(description));
  set('<meta property="og:url" content="', '"', site + address);
  set('<meta property="og:image" content="', '"', site + image);
  set('<meta property="og:image:alt" content="', '"', escape(alt));
  set('<div id="root"', '</div>', ` data-page="${address}">${body}`);
  html = html.replace('</head>', `  <link rel="modulepreload" crossorigin href="${words(lang)}">\n  </head>`);
  if (missing) html = html.replace(/ *<link rel="(canonical|alternate)"[^>]*>\n/g, '').replace('</head>', '  <meta name="robots" content="noindex" />\n  </head>');
  const file = join(dist, address === '/' ? 'index.html' : `${address}.html`);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, html);
}
writeFileSync(
  join(dist, 'sitemap.xml'),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.filter((p) => !p.missing).map((p) => `  <url><loc>${site}${p.address}</loc></url>`).join('\n')}\n</urlset>\n`,
);
rmSync(join(dist, '.vite'), { recursive: true });
console.log(`prerender: ${pages.length} pages`);
