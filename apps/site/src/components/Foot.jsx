import { Link, useLocation } from 'react-router';
import { person } from '../content/projects.js';
import { addressIn, useCopy } from '../copy.jsx';

/** The end of every page: where else to find Remy, and the pages that are not in the pill. */
export default function Foot() {
  const t = useCopy();
  const { pathname } = useLocation();
  const other = t.lang === 'en' ? 'fr' : 'en';
  return (
    <footer className="foot">
      <ul>
        <li>
          <Link to="/resume" viewTransition>
            {t.nav.resume}
          </Link>
        </li>
        <li>
          <a href={person.github}>GitHub</a>
        </li>
        <li>
          <a href={person.linkedin}>LinkedIn</a>
        </li>
        <li>
          <a href={`mailto:${person.email}`}>{person.email}</a>
        </li>
      </ul>
      <ul>
        <li>
          <Link to="/colophon" viewTransition>
            {t.nav.colophon}
          </Link>
        </li>
        <li>
          <a href={addressIn(other, pathname)} hrefLang={`${other}-CA`} lang={other}>
            {t.nav.other}
          </a>
        </li>
      </ul>
    </footer>
  );
}
