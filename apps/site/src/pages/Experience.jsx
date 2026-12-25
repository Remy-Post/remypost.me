import Page from '../components/Page.jsx';
import { Onward } from '../components/Pill.jsx';
import { Jobs } from '../components/Record.jsx';
import { useCopy } from '../copy.jsx';

/** `/experience`: every job, newest first. */
export default function Experience() {
  const t = useCopy();
  return (
    <Page title={t.titles.experience} ground="sky" name={t.nav.experience} lead={t.experience.lead} onward={<Onward to="/education">{t.nav.education}</Onward>}>
      <Jobs of={t.jobs} heading="h2" />
    </Page>
  );
}
