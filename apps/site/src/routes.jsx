import { useEffect, useLayoutEffect, useRef } from 'react';
import { Outlet, ScrollRestoration, redirect, useLocation, useNavigationType } from 'react-router';
import { CarryProvider } from './components/carry.jsx';
import Pill from './components/Pill.jsx';
import { CopyProvider } from './copy.jsx';
import About from './pages/About.jsx';
import Colophon from './pages/Colophon.jsx';
import Contact from './pages/Contact.jsx';
import Education from './pages/Education.jsx';
import Experience from './pages/Experience.jsx';
import Home from './pages/Home.jsx';
import NotFound from './pages/NotFound.jsx';
import Project from './pages/Project.jsx';
import Resume from './pages/Resume.jsx';
import Skill from './pages/Skill.jsx';
import Skills from './pages/Skills.jsx';
import Work from './pages/Work.jsx';

function Frame({ copy }) {
  const { hash, key } = useLocation();
  const back = useNavigationType() === 'POP';
  const from = useRef(key);
  const left = useRef(new Map()); // the link each page was left by
  useEffect(() => {
    if (from.current === key) return;
    from.current = key;
    delete document.documentElement.dataset.glide;
    // The keyboard goes where the page goes: back to the link it was left by, to the part that was asked for, or to the top.
    const main = document.getElementById('main');
    const link = back && left.current.has(key) && [...main.querySelectorAll('a')].find((a) => a.getAttribute('href') === left.current.get(key));
    (link || document.getElementById(hash.slice(1)) || document.getElementById('content') || main).focus({ preventScroll: true });
  }, [hash, key, back]);
  useEffect(() => {
    const click = (e) => {
      const link = e.target.closest?.('a[href]');
      if (link) left.current.set(from.current, link.getAttribute('href'));
      // The other language says the same in the same places: the page opens where this one was left (index.html).
      // Not counted: the two lines that only a script adds.
      if (link?.hreflang && !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)) {
        const all = [...document.querySelectorAll('main :is(h1, h2, h3, dt, li, p):not(.case__hint, .stamp__gap)')];
        const i = all.findLastIndex((el) => el.getBoundingClientRect().top < 80);
        try {
          sessionStorage.removeItem('place');
          if (scrollY > 80 && i >= 0) sessionStorage.setItem('place', JSON.stringify([i, all[i].getBoundingClientRect().top]));
        } catch {
          // Private windows may refuse storage: the other page then opens at its top.
        }
      }
      document.documentElement.toggleAttribute('data-glide', Boolean(link?.hash) && link.pathname === window.location.pathname);
    };
    const by = (e) => document.documentElement.toggleAttribute('data-pointer', e.type === 'pointerdown');
    document.addEventListener('click', click, true);
    document.addEventListener('pointerdown', by, true);
    document.addEventListener('keydown', by, true);
    return () => {
      document.removeEventListener('click', click, true);
      document.removeEventListener('pointerdown', by, true);
      document.removeEventListener('keydown', by, true);
    };
  }, []);
  useLayoutEffect(() => {
    window.toPlace?.(); // ScrollRestoration, which runs first, starts a new address at its top
    try {
      sessionStorage.removeItem('place');
    } catch {
      // Nothing was kept, then.
    }
  }, []);
  const skip = (e) => {
    e.preventDefault(); // it moves the reader, not the address
    document.getElementById('content').focus();
  };
  return (
    <CopyProvider value={copy}>
      <CarryProvider>
        <a className="skip" href="#content" onClick={skip}>
          {copy.nav.skip}
        </a>
        <Pill />
        <Outlet />
        <ScrollRestoration />
      </CarryProvider>
    </CopyProvider>
  );
}

/** Addresses of earlier versions of the site, and where they land now. */
const moved = { history: '/experience', brand: '/', identity: '/', writing: '/', 'writing/*': '/' };

/** The site in one language, under that language's own base address. */
export const routes = (copy) => [
  {
    element: <Frame copy={copy} />,
    children: [
      { index: true, element: <Home /> },
      { path: 'work', element: <Work /> },
      { path: 'work/:slug', element: <Project /> },
      { path: 'experience', element: <Experience /> },
      { path: 'education', element: <Education /> },
      { path: 'skills', element: <Skills /> },
      { path: 'skills/:slug', element: <Skill /> },
      { path: 'about', element: <About /> },
      { path: 'contact', element: <Contact /> },
      { path: 'resume', element: <Resume /> },
      { path: 'colophon', element: <Colophon /> },
      ...Object.entries(moved).map(([path, to]) => ({ path, loader: () => redirect(to), element: null })),
      { path: '*', element: <NotFound /> },
    ],
  },
];
