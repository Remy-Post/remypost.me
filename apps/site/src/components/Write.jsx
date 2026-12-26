import { useState } from 'react';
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
  const copy = () => navigator.clipboard.writeText(person.email).then(() => setCopied(true), () => setCopied(false));
  return (
    <section className="write" id="write" tabIndex={-1} aria-labelledby="write-name">
      <Heading id="write-name" className="write__name" style={{ '--fit': t.postcard.fit }}>
        {t.postcard.title}
      </Heading>
      <fieldset className="coil">
        <legend id="pick">{t.postcard.pick}</legend>
        <div className="coil__strip" role="radiogroup" aria-labelledby="pick" onKeyDown={step}>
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
            <span>{person.email}</span>
            <span>{t.place}</span>
          </address>
          <div className="card__actions">
            <a className="button" href={mail}>
              {t.postcard.send}
            </a>
            <button type="button" className="quiet" aria-live="polite" onClick={copy}>
              {copied ? t.postcard.copied : t.postcard.copy}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
