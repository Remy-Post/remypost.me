import Foot from '../components/Foot.jsx';
import Write from '../components/Write.jsx';
import { useCopy } from '../copy.jsx';

/** `/contact`: the postcard, on its own. */
export default function Contact() {
  const t = useCopy();
  return (
    <main id="main" tabIndex={-1} className="contact">
      <title>{t.titles.contact}</title>
      <Write heading="h1" />
      <Foot />
    </main>
  );
}
