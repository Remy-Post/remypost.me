import { Link, useParams } from 'react-router';
import { useCarry } from '../components/carry.jsx';
import Engraving from '../components/Engraving.jsx';
import { Lockup, inks } from '../components/Stamp.jsx';
import { cases } from '../content/cases.js';
import { face } from '../content/plates.js';
import { projectTitle, projects } from '../content/site.js';
import NotFound from './NotFound.jsx';

/** `/work/:slug`: one stamp, as large as the window, and the story behind it. An unknown slug is the 404. */
export default function Project() {
  const { slug } = useParams();
  const { stick } = useCarry();
  const i = projects.findIndex((p) => p.slug === slug);
  if (i < 0) return <NotFound />;
  const p = projects[i];
  const next = projects[(i + 1) % projects.length];
  const { problem, did, result } = cases[slug];
  return (
    <main id="main" tabIndex={-1} className="case" style={inks(p)} key={slug}>
      <title>{projectTitle(p)}</title>
      <div className="case__field" style={{ viewTransitionName: `field-${slug}` }}>
        <nav className="case__nav" aria-label="Main">
          <Link to="/" viewTransition>
            All stamps
          </Link>
          <Link to={{ pathname: '/', hash: '#write' }} onClick={() => stick(slug)}>
            Write to me about this
          </Link>
        </nav>
        <h1 className="case__name" id="content" tabIndex={-1} aria-label={p.name}>
          <span className="case__line" style={{ '--size': p.title[0], '--width': `${p.title[1]}%` }}>
            {p.name}
          </span>
          <span className="case__block">
            <Lockup lines={p.lines} />
          </span>
        </h1>
        <Engraving project={p}>
          <p className="case__hint">{p.hint}</p>
        </Engraving>
        <p className="case__remark">{p.remark}</p>
      </div>
      <dl className="case__facts">
        <div>
          <dt>Type</dt>
          <dd>
            {p.kind}, {p.year}
            {p.status && `, ${p.status.toLowerCase()}`}
          </dd>
        </div>
        <div>
          <dt>{p.covers ? 'Covers' : 'Built with'}</dt>
          <dd>{p.stack.join(', ')}</dd>
        </div>
        {(p.repo ?? p.docs) && (
          <div>
            <dt>{p.repo ? 'Source' : 'Documentation'}</dt>
            <dd>
              <a href={p.repo ?? p.docs}>{(p.repo ?? p.docs).replace(/^https:\/\/|\/$/g, '')}</a>
            </dd>
          </div>
        )}
      </dl>
      <div className="case__story">
        <section>
          <h2>The problem</h2>
          <p>{problem}</p>
        </section>
        <section>
          <h2>What I did</h2>
          <p>{did}</p>
        </section>
        <section>
          <h2>How it turned out</h2>
          <p>{result}</p>
        </section>
      </div>
      <Link className="case__next" to={`/work/${next.slug}`} viewTransition>
        <img src={face(next.object)} alt="" loading="lazy" />
        <span>
          Next stamp <strong>{next.name}</strong>
        </span>
      </Link>
    </main>
  );
}
