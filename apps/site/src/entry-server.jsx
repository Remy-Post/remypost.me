import { StrictMode } from 'react';
import { renderToString } from 'react-dom/server';
import { StaticRouterProvider, createStaticHandler, createStaticRouter } from 'react-router';
import { addressIn, baseOf, languages, loadCopy } from './copy.jsx';
import { routes } from './routes.jsx';

const PLAIN = ['work', 'experience', 'education', 'skills', 'about', 'contact', 'resume', 'colophon'];

/** Every page that has an address of its own in one language, and what its head says. The last is what the server sends for any other address. */
async function pagesIn(lang) {
  const copy = await loadCopy(lang);
  const { titles, descriptions, social, projects, skills } = copy;
  const og = lang === 'en' ? '/og' : `/og/${lang}`;
  const home = { image: `${og}/home.jpg`, alt: social.home };
  return [
    { path: '/', title: titles.home, description: descriptions.home, ...home },
    ...PLAIN.map((name) => ({ path: `/${name}`, title: titles[name], description: descriptions[name], ...home })),
    ...skills.map((s) => ({ path: `/skills/${s.slug}`, title: titles.skill(s.name), description: s.lead, ...home })),
    ...projects.map((p) => ({ path: `/work/${p.slug}`, title: titles.project(p.name), description: p.remark, image: `${og}/${p.slug}.jpg`, alt: social.project(p.name) })),
    { path: '/404', title: titles.lost, description: descriptions.lost, ...home, missing: true },
  ].map((page) => ({ ...page, lang, copy, address: addressIn(lang, page.path), other: addressIn(lang === 'en' ? 'fr' : 'en', page.path) }));
}
export const pages = (await Promise.all(languages.map(pagesIn))).flat();

/** The markup of a page, as the browser will take it over. */
export async function render({ address, copy, lang }) {
  const { query, dataRoutes } = createStaticHandler(routes(copy), { basename: baseOf(lang) });
  const context = await query(new Request(`https://remypost.me${address}`));
  const html = renderToString(
    <StrictMode>
      <StaticRouterProvider router={createStaticRouter(dataRoutes, context)} context={context} hydrate={false} />
    </StrictMode>,
  );
  return html.replace(/<title>.*?<\/title>|<meta name="robots"[^>]*>/g, ''); // they go in the head, where React finds them again
}
