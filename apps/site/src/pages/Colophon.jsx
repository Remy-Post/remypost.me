import Page from '../components/Page.jsx';
import { Lists } from '../components/Record.jsx';
import { useCopy } from '../copy.jsx';

/** `/colophon`: how the site is made, and what it knows about a visitor. */
export default function Colophon() {
  const t = useCopy();
  const { colophon } = t;
  return (
    <Page title={t.titles.colophon} ground="paper" name={t.nav.colophon} lead={colophon.lead}>
      <Lists of={colophon.made} />
      <section>
        <h2>{colophon.privacy}</h2>
        <div className="prose">
          {colophon.privacyText.map((p) => (
            <p key={p}>{p}</p>
          ))}
        </div>
      </section>
      <p className="onward">
        <a href="https://github.com/Remy-Post/remypost.me">
          <strong>{colophon.source}</strong>
        </a>
      </p>
    </Page>
  );
}
