import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router';
import { addressIn, useCopy } from '../copy.jsx';
import { switchTheme, useTheme } from '../theme.js';

const LINGER = 280; // ms it stays open after the pointer has left, for a hand that slips off the edge
const SETTLE = 350; // ms it takes to open. A press before that was meant for the pill, not for the link that slid under the pointer
const PAGES = [['/', 'overview'], ['/work', 'work'], ['/experience', 'experience'], ['/skills', 'skills'], ['/about', 'about'], ['/resume', 'resume'], ['/contact', 'contact']];

/**
 * The way round the site: a pill at the top of every page that says where you are, and opens under a pointer, a finger or the
 * keyboard to say where you can go, in which language, and by day or by night.
 */
export default function Pill() {
  const t = useCopy();
  const { pathname } = useLocation();
  const theme = useTheme();
  const [open, setOpen] = useState(false);
  const pill = useRef(null);
  const hovered = useRef(false); // is a pointer holding it open?
  const opened = useRef(-SETTLE);

  // A link followed closes it, unless a pointer rests on it and it is in nobody's way; so does a press anywhere else, and the
  // pointer that opened it going away.
  useEffect(() => {
    if (!hovered.current || innerWidth < 900) setOpen(false);
  }, [pathname]);
  useEffect(() => {
    if (!open) return;
    const root = document.documentElement;
    let leaving = 0;
    const stay = () => (leaving = clearTimeout(leaving));
    const go = () => (leaving ||= setTimeout(() => setOpen(false), LINGER));
    const away = (e) => !pill.current.contains(e.target) && setOpen(false);
    // By where the pointer is, not by what is under it: while the theme changes, a picture of the page lies over everything.
    const move = (e) => {
      if (!hovered.current || e.pointerType !== 'mouse') return;
      const b = pill.current.getBoundingClientRect();
      (e.clientX > b.left && e.clientX < b.right && e.clientY < b.bottom ? stay : go)();
    };
    const out = () => hovered.current && go();
    document.addEventListener('pointerdown', away);
    document.addEventListener('pointermove', move);
    root.addEventListener('mouseleave', out);
    return () => {
      stay();
      hovered.current = false;
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('pointermove', move);
      root.removeEventListener('mouseleave', out);
    };
  }, [open]);

  const enter = (e) => {
    if (e.pointerType !== 'mouse') return;
    if (!open) opened.current = e.timeStamp;
    hovered.current = true;
    setOpen(true);
  };
  const blur = (e) => e.relatedTarget && !pill.current.contains(e.relatedTarget) && setOpen(false);
  const key = (e) => {
    if (e.key !== 'Escape' || !open) return;
    setOpen(false);
    pill.current.querySelector('.pill__tab').focus();
  };
  const early = (e) => {
    if (e.timeStamp - opened.current > SETTLE) return;
    e.preventDefault();
    e.stopPropagation();
  };

  const now = t.nav[pathname.split('/')[1] || 'overview'] ?? t.nav.menu;
  return (
    <header className="pill" ref={pill} data-open={open || undefined} onPointerEnter={enter} onBlur={blur} onKeyDown={key} onClickCapture={early}>
      <button type="button" className="pill__tab" aria-expanded={open} aria-controls="pill" aria-label={`${t.nav.menu}, ${now}`} onClick={() => setOpen(!open)}>
        <svg viewBox="0 0 20 14" aria-hidden="true">
          <path d="M1 2h18" />
          <path d="M1 12h18" />
        </svg>
        <span>{now}</span>
      </button>
      <div className="pill__more" id="pill" inert={!open || undefined}>
        <div className="pill__in">
          <nav aria-label={t.nav.main}>
            <ul>
              {PAGES.map(([path, name]) => (
                <li key={path}>
                  <NavLink to={path} end={path === '/'} viewTransition>
                    {t.nav[name]}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="pill__set">
            {['en', 'fr'].map((lang) => (
              <a key={lang} href={addressIn(lang, pathname)} hrefLang={`${lang}-CA`} lang={lang} aria-current={lang === t.lang || undefined} aria-label={{ en: 'EN, English', fr: 'FR, Français' }[lang]} title={{ en: 'English', fr: 'Français' }[lang]}>
                {lang.toUpperCase()}
              </a>
            ))}
            <button type="button" className="pill__theme" aria-label={theme === 'dark' ? t.nav.light : t.nav.dark} title={theme === 'dark' ? t.nav.light : t.nav.dark} onClick={(e) => switchTheme(e.currentTarget)}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle className="sun" cx="12" cy="12" r="5" />
                <path className="rays" d="M12 1v3M12 20v3M1 12h3M20 12h3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" />
                <path className="moon" d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z" />
              </svg>
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}

/** A plain way on, at the end of a page. */
export function Onward({ to, children }) {
  const t = useCopy();
  return (
    <p className="onward">
      <Link to={to} viewTransition>
        {t.nav.next} <strong>{children}</strong>
      </Link>
    </p>
  );
}
