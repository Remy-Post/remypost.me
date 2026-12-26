import Page from '../components/Page.jsx';
import { Onward } from '../components/Pill.jsx';
import { Lists } from '../components/Record.jsx';
import { useCopy } from '../copy.jsx';

/** `/about`: who this is, in a minute. */
export default function About() {
  const t = useCopy();
  const { about } = t;
  return (
    <Page title={t.titles.about} ground="peach" name={t.nav.about} onward={<Onward to="/contact">{t.nav.contact}</Onward>}>
      <div className="about">
        <div className="prose">
          {about.text.map((p) => (
            <p key={p}>{p}</p>
          ))}
        </div>
        <Lists of={about.facts} />
      </div>
    </Page>
  );
}
