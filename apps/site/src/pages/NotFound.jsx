import { Link } from 'react-router';
import Postmark from '../components/Postmark.jsx';
import { useCopy } from '../copy.jsx';

/** Any address that is not a page. */
export default function NotFound() {
  const { titles, lost } = useCopy();
  return (
    <main id="main" tabIndex={-1} className="lost">
      <title>{titles.lost}</title>
      <meta name="robots" content="noindex" />
      <Postmark mark={lost.mark} />
      <h1 id="content" tabIndex={-1}>
        {lost.name}
      </h1>
      <p>{lost.text}</p>
      <Link className="button" to="/">
        {lost.go}
      </Link>
    </main>
  );
}
