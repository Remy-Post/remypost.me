import { useEffect, useRef, useState } from 'react';
import { person } from '../content/projects.js';
import { useCopy } from '../copy.jsx';
import { Slot, useCarry, useDraft } from './carry.jsx';
import { Mini } from './Stamp.jsx';

/** The postcard: pick a stamp, write, and it opens in the visitor's own mail app. Nothing is sent from here. */
export default function Write({ heading: Heading = 'h2' }) {
  const t = useCopy();
  const { stuck, stick } = useCarry();
  const [message, setMessage] = useDraft();
  const [copied, setCopied] = useState(false);
  const [asked, setAsked] = useState(false); // was the mail app called for? A browser does not say whether one came
  const strip = useRef(null);
  // The stamp that is picked is in sight, wherever in the strip it is.
  useEffect(() => {
    const box = strip.current;
    const on = box.querySelector('[aria-checked="true"]');
    if (!on) return;
    const [a, b] = [box.getBoundingClientRect(), on.getBoundingClientRect()];
    if (b.left < a.left || b.right > a.right) box.scrollLeft += (b.left + b.right - a.left - a.right) / 2;
  }, [stuck]);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2500);
    return () => clearTimeout(timer);
  }, [copied]);
  const project = stuck && t.projects.find((p) => p.slug === stuck);
  const subject = project ? t.postcard.about(project.name) : t.postcard.hello;
  const mail = `mailto:${person.email}?subject=${encodeURIComponent(subject)}${message && `&body=${encodeURIComponent(message.toWellFormed?.() ?? message)}`}`;
  const first = project ? project.slug : t.projects[0].slug; // the one stamp the Tab key stops at; the arrow keys go on from it
  const step = (e) => {
    const stamps = [...e.currentTarget.children];
    const at = stamps.indexOf(e.target);
    const to = { ArrowLeft: at - 1, ArrowUp: at - 1, ArrowRight: at + 1, ArrowDown: at + 1, Home: 0, End: stamps.length - 1 }[e.key];
    if (to === undefined || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    stamps.at(to % stamps.length).focus();
  };
  const copy = () =>
    navigator.clipboard.writeText(person.email).then(
      () => {
        setCopied(true);
        setAsked(false);
      },
      () => setCopied(false),
    );
  return (
    <section className="write" id="write" tabIndex={-1} aria-labelledby="write-name">
      <Heading id="write-name" className="write__name" style={{ '--fit': t.postcard.fit }}>
        <span id={Heading === 'h1' ? 'content' : undefined} tabIndex={-1}>
          {t.postcard.title}
        </span>
      </Heading>
      <fieldset className="coil">
        <legend id="pick">{t.postcard.pick}</legend>
        <div className="coil__strip" ref={strip} role="radiogroup" aria-labelledby="pick" onKeyDown={step}>
          {t.projects.map((p) => (
            <button key={p.slug} type="button" role="radio" aria-checked={stuck === p.slug} tabIndex={p.slug === first ? 0 : -1} aria-label={p.name} onClick={() => stick(stuck === p.slug ? null : p.slug)}>
              <Mini project={p} height="var(--h)" />
            </button>
          ))}
        </div>
      </fieldset>
      <div className="card">
        <div className="card__message">
          <label htmlFor="message">{t.postcard.message}</label>
          <textarea id="message" rows="8" value={message} onChange={(e) => setMessage(e.target.value)} />
        </div>
        <div className="card__address">
          <Slot project={project} empty={t.postcard.empty} />
          <address>
            <span>{person.name}</span>
            <a href={mail}>{person.email}</a>
            <span>{t.place}</span>
          </address>
          <div className="card__actions">
            <a className="button" href={mail} onClick={() => setAsked(true)}>
              {t.postcard.send}
            </a>
            <button type="button" className="quiet" aria-live="polite" onClick={copy}>
              {copied ? t.postcard.copied : asked ? t.postcard.copyInstead : t.postcard.copy}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
