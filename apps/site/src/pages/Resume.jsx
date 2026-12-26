import { Link } from 'react-router';
import Foot from '../components/Foot.jsx';
import { person } from '../content/projects.js';
import { useCopy } from '../copy.jsx';

const bare = (href) => href.replace(/^https:\/\/(www\.)?|\/$/g, '');

/** `/resume`: the résumé as a page. It prints as the PDF that can be downloaded from it (tools/resume.mjs). */
export default function Resume() {
  const t = useCopy();
  const { resume } = t;
  return (
    <main id="main" tabIndex={-1} className="page resume" data-ground="paper">
      <title>{t.titles.resume}</title>
      <article>
        <header>
          <h1 id="content" tabIndex={-1}>
            {person.name}
          </h1>
          <p>{resume.role}</p>
          <p className="resume__reach">
            <span>{t.place}</span>
            <a href={`mailto:${person.email}`}>{person.email}</a>
            <a href="https://remypost.me">remypost.me</a>
            <a href={person.github}>{bare(person.github)}</a>
            <a href={person.linkedin}>{bare(person.linkedin)}</a>
          </p>
          <p className="resume__get">
            <a className="button" href={resume.pdf} download>
              {resume.download}
            </a>
          </p>
        </header>
        <section>
          <h2>{t.nav.experience}</h2>
          {t.jobs.map((j) => (
            <div key={j.key} className="resume__item">
              <h3>{j.role}</h3>
              <p>
                {j.org}, {j.when}
              </p>
              <ul>
                {j.points.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </div>
          ))}
        </section>
        <section>
          <h2>{resume.projects}</h2>
          {resume.chosen.map((slug) => t.projects.find((p) => p.slug === slug)).map((p) => (
            <div key={p.slug} className="resume__item">
              <h3>
                <Link to={`/work/${p.slug}`}>{p.name}</Link>
              </h3>
              <p>{[p.year, p.status?.toLowerCase(), ...p.stack].filter(Boolean).join(', ')}</p>
              <ul>
                <li>{p.remark}</li>
                <li>{p.did}</li>
              </ul>
            </div>
          ))}
        </section>
        <section>
          <h2>{t.nav.education}</h2>
          {t.schools.map((s) => (
            <div key={s.key} className="resume__item">
              <h3 lang={s.lang}>{s.school}</h3>
              <p className="when">{s.when}</p>
              <p>{s.text}</p>
            </div>
          ))}
          <p>{resume.marks}</p>
        </section>
        <section>
          <h2>{t.nav.skills}</h2>
          <dl>
            {[...t.skills.map((s) => [s.name, s.short]), ...t.tools, ...resume.also].map(([name, list]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{list}</dd>
              </div>
            ))}
          </dl>
        </section>
      </article>
      <Foot />
    </main>
  );
}
