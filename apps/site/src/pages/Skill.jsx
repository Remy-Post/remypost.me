import { Link, useParams } from 'react-router';
import Page from '../components/Page.jsx';
import { Onward } from '../components/Pill.jsx';
import Postmark from '../components/Postmark.jsx';
import { Mini } from '../components/Stamp.jsx';
import { useCopy } from '../copy.jsx';
import NotFound from './NotFound.jsx';

/** `/skills/:slug`: one skill that is not software, and where it was used: each claim beside the thing it comes from. */
export default function Skill() {
  const { slug } = useParams();
  const t = useCopy();
  const i = t.skills.findIndex((s) => s.slug === slug);
  if (i < 0) return <NotFound />;
  const skill = t.skills[i];
  const next = t.skills[(i + 1) % t.skills.length];
  return (
    <Page key={slug} title={t.titles.skill(skill.name)} ground={skill.ground} name={skill.name} lead={skill.lead} onward={<Onward to={`/skills/${next.slug}`}>{next.name}</Onward>}>
      <ol className="proof">
        {skill.proof.map((x) => {
          const project = x.project && t.projects.find((p) => p.slug === x.project);
          const to = project ? `/work/${x.project}` : x.to;
          return (
            <li key={x.title}>
              <Link to={to} viewTransition aria-hidden="true" tabIndex={-1}>
                {project ? <Mini project={project} height="min(12rem, 52cqw)" /> : <Postmark mark={x.mark} bars={false} />}
              </Link>
              <div>
                <h2>{x.title}</h2>
                <p>{x.text}</p>
                <p>
                  <Link to={to} viewTransition>
                    {project ? t.skillsPage.seeWork(project.name) : to === '/education' ? t.skillsPage.seeSchool : t.skillsPage.seeJob}
                  </Link>
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </Page>
  );
}
