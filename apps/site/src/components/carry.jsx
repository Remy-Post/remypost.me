import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { Link, useLocation } from 'react-router';
import { face } from '../content/film.js';
import { useCopy } from '../copy.jsx';
import Postmark from './Postmark.jsx';
import { Mini } from './Stamp.jsx';

const Carry = createContext(null);
export const useCarry = () => useContext(Carry);

// ── what is on the postcard: one stamp and what has been written, kept for the visit ─────────────────────────────

/** A string kept in this tab under `key`, as [read, put, subscribe]. */
function kept(key) {
  const listeners = new Set();
  let value;
  const read = () => {
    if (value === undefined) {
      try {
        value = sessionStorage.getItem(key);
      } catch {
        value = null;
      }
    }
    return value;
  };
  const put = (next) => {
    value = next;
    try {
      if (next) sessionStorage.setItem(key, next);
      else sessionStorage.removeItem(key);
    } catch {
      // Private windows may refuse storage; it then lasts until the page is reloaded.
    }
    for (const f of listeners) f();
  };
  if (typeof window !== 'undefined') {
    window.addEventListener('pageshow', (e) => {
      if (!e.persisted) return; // a page kept whole by the browser: the other language may have changed it since
      value = undefined;
      for (const f of listeners) f();
    });
  }
  return [read, put, (f) => (listeners.add(f), () => listeners.delete(f))];
}
const [readSlug, stick, onStick] = kept('postcard');
const [readDraft, setDraft, onDraft] = kept('postcard-message');
const [readTorn, setTorn, onTorn] = kept('postcard-torn'); // the stamp, if it was torn off its sheet and not picked

/** Put a stamp on the postcard, or none, without tearing it off the sheet. */
const pick = (slug) => {
  setTorn(null);
  stick(slug);
};

/** The message on the postcard, as [text, setText]. */
export const useDraft = () => [useSyncExternalStore(onDraft, () => readDraft() ?? '', () => ''), setDraft];

/** Take the stamp off the postcard. The button that asked goes with it, so the keyboard is given the stamp, back on its sheet. */
function putBack(e) {
  const stamp = `[data-stamp="${readSlug()}"] .stamp__face`;
  const byKey = e.detail === 0;
  pick(null);
  requestAnimationFrame(() => (document.querySelector(stamp) ?? document.getElementById('main')).focus({ preventScroll: !byKey }));
}

/** Today as a postmark's lines, set on the visitor's machine only. */
function today(lang) {
  const d = new Date();
  return ['REMYPOST.ME', String(d.getDate()), d.toLocaleString(`${lang}-CA`, { month: 'short' }).replace('.', '').slice(0, 4).toUpperCase(), String(d.getFullYear())];
}

/** The stamp on the card, cancelled with today's date, or `empty` in the space where it goes. */
export function Slot({ project, empty }) {
  const t = useCopy();
  return (
    <div className="slot" data-slot data-filled={project ? '' : undefined}>
      {project ? (
        <>
          <Mini key={project.slug} project={project} height="var(--slot)" alt={t.postcard.stamp(project.name)} />
          <Postmark mark={today(t.lang)} />
        </>
      ) : (
        <span>{empty}</span>
      )}
    </div>
  );
}

const START = 6; // px of movement that turns a press into a tear
const ADMIRE = 3500; // ms the corner card stays whole once a stamp is on it, before it folds down to its buttons

export function CarryProvider({ children }) {
  const t = useCopy();
  const bySlug = (slug) => t.projects.find((p) => p.slug === slug);
  const stuck = useSyncExternalStore(onStick, () => bySlug(readSlug())?.slug ?? null, () => null);
  const torn = useSyncExternalStore(onTorn, () => readTorn(), () => null) === stuck && stuck;
  const [held, setHeld] = useState(null);
  const [near, setNear] = useState(false);
  const [fresh, setFresh] = useState(false);
  const layer = useRef(null);
  const { pathname } = useLocation();

  /** A press on a stamp. If the pointer then moves, the stamp comes off the sheet and follows it. */
  const grab = useCallback((e, project) => {
    if (e.pointerType !== 'mouse' || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault(); // no text selection or native link drag
    const from = { x: e.clientX, y: e.clientY };
    const source = e.currentTarget;
    source.focus({ preventScroll: true });
    const src = face(project.object, t.lang);
    new Image().src = src;
    const paper = import('../motion/paper.js'); // on its way before the stamp has moved
    paper.catch(() => {}); // said below, if it is needed at all
    let flight = null;
    let over = false;
    const move = (m) => {
      if (!flight && Math.hypot(m.clientX - from.x, m.clientY - from.y) > START) {
        const block = (c) => (c.preventDefault(), c.stopPropagation()); // letting go is not a click on the link
        window.addEventListener('click', block, { capture: true, once: true });
        setTimeout(() => window.removeEventListener('click', block, { capture: true }), 60_000);
        flight = paper
          .then(({ fly }) =>
            fly({
              layer: layer.current,
              source,
              src,
              across: project.wide ? 40 : 20,
              from,
              wanted: () => !over,
              onStart: () => setHeld(project.slug),
              onNear: setNear,
              onEnd: (landed) => {
                if (landed) {
                  setTorn(project.slug);
                  stick(project.slug);
                  setFresh(true);
                }
                setHeld((now) => (now === project.slug ? null : now)); // the next one may be in the hand already
                setNear(false);
              },
            }),
          )
          .catch(() => null); // its script or its picture did not come: the stamp stays on the sheet
      }
      flight?.then((f) => f?.move(m.clientX, m.clientY));
    };
    const end = (drop) => () => {
      over = true;
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', cancel);
      window.removeEventListener('keydown', escape);
      flight?.then((f) => f?.release(drop));
    };
    const up = end(true);
    const cancel = end(false);
    const escape = (k) => k.key === 'Escape' && cancel();
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', cancel);
    window.addEventListener('keydown', escape);
  }, [t]);

  const value = useMemo(() => ({ held, stuck, torn, grab, stick: pick, putBack }), [held, stuck, torn, grab]);
  const project = stuck && bySlug(stuck);

  useEffect(() => {
    if (!fresh) return;
    const timer = setTimeout(() => setFresh(false), ADMIRE);
    return () => clearTimeout(timer);
  }, [fresh]);

  // Said aloud by a screen reader, whichever way the stamp came or went.
  const [news, setNews] = useState('');
  const before = useRef(undefined);
  useEffect(() => {
    if (before.current === undefined) return void (before.current = bySlug(readSlug())?.slug ?? null); // on the card already: no news
    if (before.current === stuck) return;
    setNews(stuck ? t.postcard.on(bySlug(stuck).name) : t.postcard.back(bySlug(before.current).name));
    before.current = stuck;
  }, [stuck, t]);

  // The small card in the corner steps aside while the real one is on screen.
  const [away, setAway] = useState(false);
  useEffect(() => {
    const card = document.getElementById('write');
    if (!card) return void setAway(false);
    const seen = new IntersectionObserver(([x]) => setAway(x.isIntersecting), { rootMargin: '0px 0px -30% 0px' });
    seen.observe(card);
    return () => seen.disconnect();
  }, [pathname]);
  const open = held || (torn && !away);

  return (
    <Carry value={value}>
      {children}
      <aside className="tray" data-open={open ? '' : undefined} data-folded={!held && !fresh ? '' : undefined} data-near={near || undefined} inert={!open || undefined} aria-label={t.postcard.yours}>
        <div className="tray__card">
          <Slot project={held ? null : project} empty={t.postcard.drop} />
        </div>
        {project && !held && (
          <div className="tray__actions">
            <Link className="button" to={pathname === '/' ? '#write' : '/contact'}>
              {t.postcard.write}
            </Link>
            <button type="button" className="quiet" onClick={putBack}>
              {t.postcard.putBack}
            </button>
          </div>
        )}
      </aside>
      <p className="aloud" role="status">
        {news}
      </p>
      <div className="flight" ref={layer} aria-hidden="true" />
    </Carry>
  );
}
