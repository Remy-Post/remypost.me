import { Link, useParams } from 'react-router';
import { useCarry } from '../components/carry.jsx';
import Foot from '../components/Foot.jsx';
import Stage from '../components/Stage.jsx';
import { Lockup, Mini, inks } from '../components/Stamp.jsx';
import { person } from '../content/projects.js';
import { shots } from '../content/shots.js';
import { useCopy } from '../copy.jsx';
import NotFound from './NotFound.jsx';

/** `/work/:slug`: one stamp, as large as the window, and the story behind it. An unknown slug is the 404. */
export default function Project() {
  const { slug } = useParams();
  const t = useCopy();
  const { stick } = useCarry();
  const i = t.projects.findIndex((p) => p.slug === slug);
  if (i < 0) return <NotFound />;
  const p = t.projects[i];
  const next = t.projects[(i + 1) % t.projects.length];
  const say = t.project;
  const pictures = shots(slug);
  return (
    <main id="main" tabIndex={-1} className="case" style={inks(p)} key={slug}>
      <title>{t.titles.project(p.name)}</title>
      <div className="case__field" style={{ viewTransitionName: `field-${slug}` }}>
        <h1 className="case__name" id="content" tabIndex={-1} aria-label={p.name}>
          <span className="case__line" style={{ '--size': p.title[0], '--width': `${p.title[1]}%` }}>
            {p.name}
          </span>
          <span className="case__block">
            <Lockup lines={p.lines} />
          </span>
        </h1>
        <Stage project={p} />
        <p className="case__remark">{p.remark}</p>
      </div>
      <div className="case__body">
        <dl className="facts">
          {p.links.length > 0 && (
            <div>
              <dt>{say.links}</dt>
              {p.links.map(([kind, href]) => (
                <dd key={href}>
                  <a className="facts__go" href={href}>{say.link[kind]}</a>
                </dd>
              ))}
            </div>
          )}
          <div>
            <dt>{say.type}</dt>
            <dd>
              {p.kind}, {p.year}
              {p.status && `, ${p.status.toLowerCase()}`}
            </dd>
          </div>
          <div>
            <dt>{p.kind === say.brand ? say.covers : say.builtWith}</dt>
            <dd>{p.stack.join(', ')}</dd>
          </div>
          <div>
            <dt>{say.of}</dt>
            <dd>
              <Link to="/" viewTransition>
                {person.name}
              </Link>
              , {t.job[0].toLowerCase() + t.job.slice(1)}
            </dd>
          </div>
        </dl>
        {pictures.length > 0 && (
          <section className="shots" aria-labelledby="shots">
            <h2 id="shots">{p.shots.title}</h2>
            {p.shots.text && <p>{p.shots.text}</p>}
            <ul>
              {pictures.map(({ name, src, href, x }) => {
                const [title, text, alt = ''] = p.shots.items[name];
                const shot = (
                  <>
                    <img src={src} alt={alt} width="1440" height="900" loading="lazy" style={{ '--x': x }} />
                    <strong>{title.split('.').flatMap((s, i) => (i ? ['.', <wbr key={i} />, s] : s))}</strong>
                    <span>{text}</span>
                  </>
                );
                return (
                  <li key={name}>
                    <a href={href ?? src} data-zoom={href ? undefined : ''}>
                      {shot}
                    </a>
                  </li>
                );
              })}
            </ul>
          </section>
        )}
        <div className="case__story">
          {['problem', 'did', 'result'].map((part) => (
            <section key={part}>
              <h2>{say[part]}</h2>
              <p>{p[part]}</p>
            </section>
          ))}
        </div>
        <section className="parts" aria-labelledby="parts">
          <h2 id="parts">{say.parts}</h2>
          <dl>
            {p.parts.map(({ name, text }) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{text}</dd>
              </div>
            ))}
          </dl>
        </section>
        <div className="case__on">
          <Link className="case__next" to={`/work/${next.slug}`} viewTransition>
            <Mini project={next} height="9rem" />
            <span>
              {say.next} <strong>{next.name}</strong>
              {next.what}
            </span>
          </Link>
          <div className="case__ask">
            <p>{t.home.availability}</p>
            <p>
              <Link className="button" to="/contact" onClick={() => stick(slug)} viewTransition>
                {say.write}
              </Link>
              <Link to="/work" viewTransition>
                {t.home.all}
              </Link>
            </p>
          </div>
        </div>
      </div>
      <Foot />
    </main>
  );
}
