import { Link } from 'react-router';
import Postmark from '../components/Postmark.jsx';
import { lostTitle } from '../content/site.js';

/** Any address that is not a page. */
export default function NotFound() {
  return (
    <main id="main" tabIndex={-1} className="lost">
      <title>{lostTitle}</title>
      <meta name="robots" content="noindex" />
      <Postmark mark={['REMYPOST.ME', 'NO', 'SUCH', 'PAGE']} />
      <h1 id="content" tabIndex={-1}>Return to sender</h1>
      <p>There is no page at this address.</p>
      <Link className="button" to="/">
        See the stamps
      </Link>
    </main>
  );
}
