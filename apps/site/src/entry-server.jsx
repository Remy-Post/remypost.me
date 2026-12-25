import { StrictMode } from 'react';
import { renderToString } from 'react-dom/server';
import { StaticRouterProvider, createStaticHandler, createStaticRouter } from 'react-router';
import { homeTitle, intro, lostTitle, projectTitle, projects } from './content/site.js';
import { routes } from './routes.jsx';

/** Every page that has an address of its own, and what its head says. The last is what the server sends for any other address. */
export const pages = [
  { path: '/', title: homeTitle, description: `${intro.lead} ${intro.availability}`, image: '/og.jpg', alt: 'Remy Post, developer. Nine projects, each engraved on a postage stamp.' },
  ...projects.map((p) => ({ path: `/work/${p.slug}`, title: projectTitle(p), description: p.remark, image: `/og/${p.slug}.jpg`, alt: `The ${p.name} stamp.` })),
  { path: '/404', title: lostTitle, description: 'There is no page at this address.', image: '/og.jpg', alt: '', missing: true },
];

/** The markup of the page at `path`, as the browser will take it over. */
export async function render(path) {
  const { query, dataRoutes } = createStaticHandler(routes);
  const context = await query(new Request(`https://remypost.me${path}`));
  const html = renderToString(
    <StrictMode>
      <StaticRouterProvider router={createStaticRouter(dataRoutes, context)} context={context} hydrate={false} />
    </StrictMode>,
  );
  return html.replace(/<title>.*?<\/title>|<meta name="robots"[^>]*>/g, ''); // they go in the head, where React finds them again
}
