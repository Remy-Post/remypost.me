import { Link } from 'react-router';
import Page from '../components/Page.jsx';
import { Onward } from '../components/Pill.jsx';
import Postmark from '../components/Postmark.jsx';
import { Mini } from '../components/Stamp.jsx';
import { useCopy } from '../copy.jsx';

/** `/skills`: three that are not software, each with a page of proof, then every tool and where it was used. */
export default function Skills() {
  const t = useCopy();
  /** Where a tool was used, as [address, name]. */
  const used = (tool) => [
    ...t.projects.filter((p) => [...p.stack, ...(p.also ?? [])].some((s) => s === tool || s.startsWith(`${tool} `))).map((p) => [`/work/${p.slug}`, p.name]),
    ...t.jobs.filter((j) => j.tools?.includes(tool)).map((j) => [`/experience#${j.key}`, j.short]),
    ...(t.skillsPage.taught.includes(tool) ? [['/education#courses', t.skillsPage.courses]] : []),
  ];
  return (
    <Page title={t.titles.skills} ground="lilac" name={t.nav.skills} lead={t.skillsPage.lead} onward={<Onward to="/work">{t.nav.work}</Onward>}>
      <ul className="trades">
        {t.skills.map((s) => (
          <li key={s.slug}>
            <Link to={`/skills/${s.slug}`} viewTransition>
              <h2>{s.name}</h2>
              <p>{s.short}</p>
              <span className="trades__proof">
                {s.proof.slice(0, 3).map((x) =>
                  x.project ? <Mini key={x.title} project={t.projects.find((p) => p.slug === x.project)} height="min(6.5rem, 25cqw)" /> : <Postmark key={x.title} mark={x.mark} bars={false} />,
                )}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <section>
        <h2>{t.skillsPage.tools}</h2>
        <p>{t.skillsPage.toolsText}</p>
        <dl className="tools">
          {t.tools.map(([group, list]) => (
            <div key={group}>
              <dt>{group}</dt>
              {list.split(', ').map((tool) => (
                <dd key={tool}>
                  <strong>{tool}</strong>
                  {used(tool).length > 0 && (
                    <span>
                      {used(tool).map(([to, name], i) => (
                        <span key={to}>
                          {i > 0 && ', '}
                          <Link to={to} viewTransition>
                            {name}
                          </Link>
                        </span>
                      ))}
                    </span>
                  )}
                </dd>
              ))}
            </div>
          ))}
        </dl>
      </section>
    </Page>
  );
}
