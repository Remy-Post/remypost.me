import { useEffect, useRef } from 'react';
import { Outlet, ScrollRestoration, redirect, useLocation } from 'react-router';
import { CarryProvider } from './components/carry.jsx';
import Home from './pages/Home.jsx';
import NotFound from './pages/NotFound.jsx';
import Project from './pages/Project.jsx';

function Frame() {
  const { hash, key } = useLocation();
  const from = useRef(key);
  useEffect(() => {
    if (from.current === key) return;
    from.current = key;
    delete document.documentElement.dataset.glide;
    document.documentElement.dataset.arrived = ''; // the sheet is printed once a visit, not on every way back
    // The keyboard goes where the page goes: to the part that was asked for, or to the top.
    (document.getElementById(hash.slice(1)) ?? document.getElementById('main')).focus({ preventScroll: true });
  }, [hash, key]);
  useEffect(() => {
    const click = (e) => {
      const link = e.target.closest?.('a[href*="#"]');
      document.documentElement.toggleAttribute('data-glide', link?.pathname === window.location.pathname);
    };
    document.addEventListener('click', click, true);
    return () => document.removeEventListener('click', click, true);
  }, []);
  const skip = (e) => {
    e.preventDefault(); // it moves the reader, not the address
    document.getElementById('content').focus();
  };
  return (
    <CarryProvider>
      <a className="skip" href="#content" onClick={skip}>
        Skip to the content
      </a>
      <Outlet />
      <ScrollRestoration />
    </CarryProvider>
  );
}

/** Addresses of earlier versions of the site, and where they land now. */
const moved = { work: '/#projects', resume: '/#record', brand: '/', identity: '/', history: '/#record', writing: '/', 'writing/*': '/' };

export const routes = [
  {
    element: <Frame />,
    children: [
      { index: true, element: <Home /> },
      { path: 'work/:slug', element: <Project /> },
      ...Object.entries(moved).map(([path, to]) => ({ path, loader: () => redirect(to), element: null })),
      { path: '*', element: <NotFound /> },
    ],
  },
];
