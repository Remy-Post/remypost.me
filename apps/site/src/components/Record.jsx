import { Link } from 'react-router';
import { useCopy } from '../copy.jsx';
import Postmark from './Postmark.jsx';

/** Places and dates: each job under its own postmark. `brief` leaves out the points marked as detail. */
export function Jobs({ of, brief, heading: Heading = 'h3' }) {
  const t = useCopy();
  return (
    <ol className="entries">
      {of.map((j) => (
        <li key={j.key} id={j.key} tabIndex={-1} className="entry">
          <Postmark mark={j.mark} />
          <div className="entry__what">
            <p className="when">{j.when}</p>
            <Heading>{j.org}</Heading>
            <p>{j.role}</p>
          </div>
          <div className="entry__points">
            <ul>
              {j.points.slice(0, brief ? 2 : undefined).map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
            {!brief && j.more && (
              <p>
                <Link to={j.more[0]} viewTransition>
                  {j.more[1]}
                </Link>
              </p>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

/** Schools, side by side. */
export function Schools({ heading: Heading = 'h3' }) {
  const t = useCopy();
  return (
    <ol className="entries entries--schools">
      {t.schools.map((s) => (
        <li key={s.key} id={s.key} tabIndex={-1} className="entry entry--school">
          <Postmark mark={s.mark} bars={false} />
          <div className="entry__what">
            <p className="when">{s.when}</p>
            <Heading lang={s.lang}>{s.school}</Heading>
            <p>{s.text}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

/** Names and what belongs to each, in columns. */
export function Lists({ of }) {
  return (
    <dl className="lists">
      {of.map(([name, list], i) => (
        <div key={i}>
          <dt>{name}</dt>
          <dd>{list}</dd>
        </div>
      ))}
    </dl>
  );
}
