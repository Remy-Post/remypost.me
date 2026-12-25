import { useState } from 'react';
import { Link } from 'react-router';
import { Slot, useCarry, useDraft } from '../components/carry.jsx';
import Postmark from '../components/Postmark.jsx';
import Stamp, { Lockup } from '../components/Stamp.jsx';
import { face } from '../content/plates.js';
import { education, homeTitle, intro, jobs, links, person, projectBySlug, projects, running, skills } from '../content/site.js';

/** `/`: the sheet of stamps, the record of places and dates, and the postcard. */
export default function Home() {
  return (
    <main id="main" tabIndex={-1}>
      <title>{homeTitle}</title>
      <Sheet />
      <Record />
      <Write />
    </main>
  );
}

/** The first line of the page's name fills the block as the second does: the same setting as the stamps. */
const NAME = [['Remy', 10.5, 111.2], ['Post', 10.5, 129.5]];

function Sheet() {
  return (
    <section className="sheet" id="projects" aria-label="Projects">
      <header className="selvage">
        <nav aria-label="Main">
          <Link to="#record">Experience</Link>
          <Link to="#write">Write to me</Link>
          <a href={person.resumePdf} download>
            Résumé
          </a>
          <a href={person.github}>GitHub</a>
          <a href={person.linkedin}>LinkedIn</a>
        </nav>
      </header>
      <div className="title perf" id="content" tabIndex={-1}>
        <h1 className="title__name">
          <Lockup lines={NAME} />
        </h1>
        <div className="title__text">
          <p>{intro.lead}</p>
          <p>{intro.availability}</p>
          <a className="button" href={person.resumePdf} download>
            Download résumé
          </a>
        </div>
        <p className="title__how">Nine projects, nine stamps. Open one to read about it.</p>
        <p className="title__how title__how--mouse">Nine projects, nine stamps. Open one to read about it, or tear one off and write to me.</p>
      </div>
      <ul className="stamps">
        {projects.map((p, i) => (
          <Stamp key={p.slug} project={p} eager={i < 3} />
        ))}
        <li className="stamp">
          <Link className="stamp__face perf" to="#write">
            <span className="stamp__field stamp__field--blank">
              <strong className="stamp__name">
                <Lockup lines={[['Yours', 3.4, 134.5]]} />
              </strong>
              <span className="stamp__foot">Not printed yet. It is kept for a co-op or junior developer role.</span>
            </span>
          </Link>
        </li>
      </ul>
      <div className="selvage selvage--foot" aria-hidden="true" />
    </section>
  );
}

function Record() {
  return (
    <section className="record" id="record" tabIndex={-1} aria-labelledby="record-name">
      <h2 id="record-name">Experience</h2>
      <ol className="entries">
        {jobs.map((j) => (
          <li key={j.key} className="entry">
            <Postmark mark={j.mark} />
            <div className="entry__what">
              <p className="when">{j.when}</p>
              <h3>{j.org}</h3>
              <p>{j.role}</p>
            </div>
            <ul className="entry__points">
              {j.points.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
      <h2>Education</h2>
      <ol className="entries entries--schools">
        {education.map((e) => (
          <li key={e.key} className="entry entry--school">
            <Postmark mark={e.mark} bars={false} />
            <div className="entry__what">
              <p className="when">{e.when}</p>
              <h3 lang={e.lang}>{e.school}</h3>
              <p>{e.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <h2>Skills</h2>
      <dl className="skills">
        {skills.map(([name, list]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{list}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Write() {
  const { stuck, stick } = useCarry();
  const [message, setMessage] = useDraft();
  const [copied, setCopied] = useState(false);
  const project = stuck && projectBySlug(stuck);
  const mail = `mailto:${person.email}?subject=${encodeURIComponent(project ? `About ${project.name}` : 'Hello Remy')}${message && `&body=${encodeURIComponent(message.toWellFormed?.() ?? message)}`}`;
  const copy = () => navigator.clipboard.writeText(person.email).then(() => setCopied(true), () => setCopied(false));
  return (
    <section className="write" id="write" tabIndex={-1} aria-labelledby="write-name">
      <h2 id="write-name" className="write__name">
        Remy, post me
      </h2>
      <fieldset className="coil">
        <legend>Pick a stamp. It becomes the subject of your message.</legend>
        <div className="coil__strip">
          {projects.map((p) => (
            <button key={p.slug} type="button" aria-pressed={stuck === p.slug} aria-label={p.name} onClick={() => stick(stuck === p.slug ? null : p.slug)}>
              <img src={face(p.object)} alt="" loading="lazy" height="150" width={p.stamp.wide ? 240 : 120} />
            </button>
          ))}
        </div>
      </fieldset>
      <div className="card">
        <div className="card__message">
          <label htmlFor="message">Your message</label>
          <textarea id="message" rows="8" value={message} onChange={(e) => setMessage(e.target.value)} />
        </div>
        <div className="card__address">
          <Slot project={project} empty="Stamp" />
          <address>
            <span>{person.name}</span>
            <span>{person.email}</span>
            <span>{person.location}</span>
          </address>
          <div className="card__actions">
            <a className="button" href={mail}>
              Open in your mail app
            </a>
            <button type="button" className="quiet" aria-live="polite" onClick={copy}>
              {copied ? 'Address copied' : 'Copy the address'}
            </button>
          </div>
        </div>
      </div>
      <nav className="links" aria-label="Elsewhere">
        <Links of={links} />
        <h3 id="running">Also running</h3>
        <Links of={running} labelledby="running" />
      </nav>
    </section>
  );
}

function Links({ of, labelledby }) {
  return (
    <ul aria-labelledby={labelledby}>
      {of.map((l) => (
        <li key={l.label}>
          <a href={l.href} download={l.download || undefined}>
            <span>{l.label}</span> <span>{l.detail}</span>
          </a>
        </li>
      ))}
    </ul>
  );
}
