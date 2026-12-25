import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { Link, useLocation } from 'react-router';
import { projectBySlug } from '../content/site.js';
import { face } from '../content/plates.js';
import Postmark from './Postmark.jsx';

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
  return [read, put, (f) => (listeners.add(f), () => listeners.delete(f))];
}
const [readSlug, stick, onStick] = kept('postcard');
const [readDraft, setDraft, onDraft] = kept('postcard-message');

/** The message on the postcard, as [text, setText]. */
export const useDraft = () => [useSyncExternalStore(onDraft, () => readDraft() ?? '', () => ''), setDraft];

/** Take the stamp off the postcard. The button that asked goes with it, so the keyboard is given the stamp, back on its sheet. */
function putBack(e) {
  const stamp = `[data-stamp="${readSlug()}"] .stamp__face`;
  const byKey = e.detail === 0;
  stick(null);
  requestAnimationFrame(() => (document.querySelector(stamp) ?? document.getElementById('main')).focus({ preventScroll: !byKey }));
}

/** Today as a postmark's lines, set on the visitor's machine only. */
export function today() {
  const d = new Date();
  return ['REMYPOST.ME', String(d.getDate()), d.toLocaleString('en-CA', { month: 'short' }).slice(0, 3).toUpperCase(), String(d.getFullYear())];
}

/** The stamp on the card, cancelled with today's date, or `empty` in the space where it goes. */
export function Slot({ project, empty }) {
  return (
    <div className="slot" data-slot data-filled={project ? '' : undefined}>
      {project ? (
        <>
          <img key={project.slug} src={face(project.object)} alt={`${project.name} stamp`} data-wide={project.stamp.wide || undefined} />
          <Postmark mark={today()} />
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
  const stuck = useSyncExternalStore(onStick, () => projectBySlug(readSlug())?.slug ?? null, () => null);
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
    new Image().src = face(project.object);
    const paper = import('../press/paper.js'); // on its way before the stamp has moved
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
              src: face(project.object),
              from,
              wanted: () => !over,
              onStart: () => setHeld(project.slug),
              onNear: setNear,
              onEnd: (landed) => {
                if (landed) {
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
  }, []);

  const value = useMemo(() => ({ held, stuck, grab, stick, putBack }), [held, stuck, grab]);
  const project = stuck && projectBySlug(stuck);

  useEffect(() => {
    if (!fresh) return;
    const timer = setTimeout(() => setFresh(false), ADMIRE);
    return () => clearTimeout(timer);
  }, [fresh]);

  // Said aloud by a screen reader, whichever way the stamp came or went.
  const [news, setNews] = useState('');
  const before = useRef(stuck);
  useEffect(() => {
    if (before.current === stuck) return;
    setNews(stuck ? `${projectBySlug(stuck).name} is on your postcard.` : `${projectBySlug(before.current).name} is back on the sheet.`);
    before.current = stuck;
  }, [stuck]);

  // The small card in the corner steps aside while the real one is on screen.
  const [away, setAway] = useState(false);
  useEffect(() => {
    const card = document.getElementById('write');
    if (!card) return void setAway(false);
    const seen = new IntersectionObserver(([x]) => setAway(x.isIntersecting), { rootMargin: '0px 0px -30% 0px' });
    seen.observe(card);
    return () => seen.disconnect();
  }, [pathname]);
  const open = held || (project && !away);

  return (
    <Carry value={value}>
      {children}
      <aside className="tray" data-open={open ? '' : undefined} data-folded={!held && !fresh ? '' : undefined} data-near={near || undefined} inert={!open || undefined} aria-label="Your postcard">
        <div className="tray__card">
          <Slot project={held ? null : project} empty="Drop it here" />
        </div>
        {project && !held && (
          <div className="tray__actions">
            <Link className="button" to={{ pathname: '/', hash: '#write' }}>
              Write the postcard
            </Link>
            <button type="button" className="quiet" onClick={putBack}>
              Put it back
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
