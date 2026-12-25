/**
 * The last step of the build: print every page to a file of its own, so the words are in the HTML before any script runs
 * and each address has its own title, description and share picture. The server finds /work/<slug> as /work/<slug>.html,
 * and sends 404.html for an address that has no page.
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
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

for (const { path, title, description, image, alt, missing } of pages) {
  const body = await render(path);
  let html = template;
  /** Replace what stands between `before` and `after`. Stops the build if it is not there exactly once. */
  const set = (before, after, value) => {
    const parts = html.split(before);
    if (parts.length !== 2 || !parts[1].includes(after)) throw new Error(`prerender: expected one ${before} in index.html`);
    html = parts[0] + before + value + parts[1].slice(parts[1].indexOf(after));
  };
  set('<title>', '</title>', escape(title));
  set('<link rel="canonical" href="', '"', site + path);
  set('<meta name="description" content="', '"', escape(description));
  set('<meta property="og:title" content="', '"', escape(title));
  set('<meta property="og:description" content="', '"', escape(description));
  set('<meta property="og:url" content="', '"', site + path);
  set('<meta property="og:image" content="', '"', site + image);
  set('<meta property="og:image:alt" content="', '"', escape(alt));
  set('<div id="root"', '</div>', ` data-page="${path}">${body}`);
  if (missing) html = html.replace(/ *<link rel="canonical"[^>]*>\n/, '    <meta name="robots" content="noindex" />\n');
  const file = join(dist, path === '/' ? 'index.html' : `${path}.html`);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, html);
}
writeFileSync(
  join(dist, 'sitemap.xml'),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.filter((p) => !p.missing).map((p) => `  <url><loc>${site}${p.path}</loc></url>`).join('\n')}\n</urlset>\n`,
);
console.log(`prerender: ${pages.length} pages`);
