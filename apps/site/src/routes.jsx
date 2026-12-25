import { useEffect, useRef } from 'react';
import { Outlet, ScrollRestoration, redirect, useLocation } from 'react-router';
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
  const from = useRef(key);
  useEffect(() => {
    if (from.current === key) return;
    from.current = key;
    delete document.documentElement.dataset.glide;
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
