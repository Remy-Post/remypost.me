import { Link } from 'react-router';
import Page from '../components/Page.jsx';
import { Onward } from '../components/Pill.jsx';
import { Mini } from '../components/Stamp.jsx';
import { useCopy } from '../copy.jsx';

/** `/skills`: three that are not software, each with a page of proof, then every tool and the projects it was used for. */
export default function Skills() {
  const t = useCopy();
  const used = (tool) => t.projects.filter((p) => [...p.stack, ...(p.also ?? [])].some((s) => s === tool || s.startsWith(`${tool} `)));
  return (
    <Page title={t.titles.skills} ground="lilac" name={t.nav.skills} lead={t.skillsPage.lead} onward={<Onward to="/work">{t.nav.work}</Onward>}>
      <ul className="trades">
        {t.skills.map((s) => (
          <li key={s.slug}>
            <Link to={`/skills/${s.slug}`} viewTransition>
              <h2>{s.name}</h2>
              <p>{s.short}</p>
              <span className="trades__proof">
                {s.proof.filter((x) => x.project).slice(0, 3).map((x) => (
                  <Mini key={x.project} project={t.projects.find((p) => p.slug === x.project)} height="min(6.5rem, 25cqw)" />
                ))}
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
                      {used(tool).map((p, i) => (
                        <span key={p.slug}>
                          {i > 0 && ', '}
                          <Link to={`/work/${p.slug}`} viewTransition>
                            {p.name}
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
