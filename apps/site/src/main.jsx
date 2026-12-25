import { StrictMode } from 'react';
import { createRoot, hydrateRoot } from 'react-dom/client';
import { RouterProvider } from 'react-router/dom';
import { createBrowserRouter } from 'react-router';
import '@fontsource-variable/anybody/wdth.css';
import '@fontsource-variable/radio-canada/wght.css';
import './styles/site.css';
import { baseOf, langOf, loadCopy } from './copy.jsx';
import { routes } from './routes.jsx';

// Every entry in the tab's history gets a key of its own, the first one too: scroll positions are kept by it, so going back
// or reloading returns to the place, and an address opened anew starts at its top or its #part.
if (!history.state?.key) history.replaceState({ ...history.state, key: Math.random().toString(36).slice(2, 10) }, '');

const lang = langOf(location.pathname);
const copy = await loadCopy(lang);
const root = document.getElementById('root');
const app = (
  <StrictMode>
    <RouterProvider router={createBrowserRouter(routes(copy), { basename: baseOf(lang) })} />
  </StrictMode>
);
// Each page is printed ahead of time (prerender.mjs). An address without a page of its own is served another page's file, so
// what is there is only taken over when it was printed for this address.
if (root.dataset.page === location.pathname.replace(/(.)\/$/, '$1')) hydrateRoot(root, app);
else {
  document.documentElement.lang = `${lang}-CA`;
  root.replaceChildren();
  document.querySelector('title').remove(); // each page brings its own
  createRoot(root).render(app);
}
