import { Link } from 'react-router';
import Foot from '../components/Foot.jsx';
import { Jobs, Lists, Schools } from '../components/Record.jsx';
import Sheet from '../components/Sheet.jsx';
import Write from '../components/Write.jsx';
import { useCopy } from '../copy.jsx';

/** The first line of the page's name fills the block as the second does: the same setting as the stamps. */
const NAME = [['Remy', 10.5, 111.2], ['Post', 10.5, 129.5]];

/** `/`: the whole of it on one page: the best of the work, the places and dates, and the postcard. */
export default function Home() {
  const t = useCopy();
  const { home } = t;
  return (
    <main id="main" tabIndex={-1}>
      <title>{t.titles.home}</title>
      <Sheet
        id="projects"
        projects={t.projects.filter((p) => p.chosen)}
        name={NAME}
        text={
          <>
            <div className="title__text">
              <p>{home.lead}</p>
              <p>{home.availability}</p>
              <p className="title__go">
                <Link className="button" to="/work" viewTransition>
                  {home.all}
                </Link>
                <Link to="/resume" viewTransition>
                  {t.nav.resume}
                </Link>
                <Link to="/contact" viewTransition>
                  {t.nav.contact}
                </Link>
              </p>
            </div>
            <p className="title__how">{home.how}</p>
            <p className="title__how title__how--mouse">{home.howMouse}</p>
          </>
        }
      />
      <section className="record" id="record" tabIndex={-1} aria-labelledby="record-name">
        <h2 id="record-name">{t.nav.experience}</h2>
        <Jobs of={t.jobs} brief />
        <More to="/experience">{home.moreExperience}</More>
        <h2>{t.nav.education}</h2>
        <Schools />
        <More to="/education">{home.moreEducation}</More>
        <h2>{t.nav.skills}</h2>
        <Lists of={[...t.skills.map((s) => [<Link key={s.slug} to={`/skills/${s.slug}`} viewTransition>{s.name}</Link>, s.short]), ...t.tools]} />
        <More to="/skills">{home.moreSkills}</More>
      </section>
      <Write />
      <Foot />
    </main>
  );
}

function More({ to, children }) {
  return (
    <p className="more">
      <Link to={to} viewTransition>
        {children}
      </Link>
    </p>
  );
}
