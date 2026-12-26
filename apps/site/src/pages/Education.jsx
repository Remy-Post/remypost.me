import Page from '../components/Page.jsx';
import { Onward } from '../components/Pill.jsx';
import { Lists, Schools } from '../components/Record.jsx';
import { useCopy } from '../copy.jsx';

/** `/education`: the schools, the marks, and what was learned outside of them. */
export default function Education() {
  const t = useCopy();
  const { education } = t;
  return (
    <Page title={t.titles.education} ground="mint" name={t.nav.education} lead={education.lead} onward={<Onward to="/skills">{t.nav.skills}</Onward>}>
      <Schools heading="h2" />
      <section>
        <h2>{education.marks}</h2>
        <p>{education.marksText}</p>
        <ul className="marks">
          {education.grades.map(([course, mark]) => (
            <li key={course} style={{ '--mark': mark }}>
              <span>{course}</span> <strong>{t.percent(mark)}</strong>
            </li>
          ))}
        </ul>
      </section>
      <section id="courses" tabIndex={-1}>
        <h2>{education.studied}</h2>
        <Lists of={education.courses} />
      </section>
      <section>
        <h2>{education.besides}</h2>
        <Lists of={education.others} />
      </section>
    </Page>
  );
}
