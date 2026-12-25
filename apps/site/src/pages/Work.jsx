import { Link } from 'react-router';
import Foot from '../components/Foot.jsx';
import Sheet from '../components/Sheet.jsx';
import { useCopy } from '../copy.jsx';

/** `/work`: every project, as stamps and then as a list that can be read down for a tool or a year. */
export default function Work() {
  const t = useCopy();
  const { work } = t;
  return (
    <main id="main" tabIndex={-1}>
      <title>{t.titles.work}</title>
      <Sheet
        projects={t.projects}
        low
        name={work.lines}
        text={
          <div className="title__text">
            <p>{work.lead}</p>
            <p>
              <a href="#list">{work.toList}</a>
            </p>
          </div>
        }
      />
      <section className="page page--flat" id="list" tabIndex={-1}>
        <h2 id="list-name">{work.list}</h2>
        <div className="index" role="region" aria-labelledby="list-name" tabIndex={0}>
          <table>
            <thead>
              <tr>
                {work.columns.map((c) => (
                  <th key={c} scope="col">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {t.projects.map((p) => (
                <tr key={p.slug}>
                  <th scope="row">
                    <Link to={`/work/${p.slug}`} viewTransition>
                      {p.name}
                    </Link>
                  </th>
                  <td>{p.what}</td>
                  <td>{p.kind}</td>
                  <td>{p.year}</td>
                  <td>{p.stack.join(', ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h2>{work.running}</h2>
        <ul className="running">
          {work.more.map(([name, href, what]) => (
            <li key={name}>
              <a href={href}>{name}</a>
              <p>{what}</p>
            </li>
          ))}
        </ul>
      </section>
      <Foot />
    </main>
  );
}
