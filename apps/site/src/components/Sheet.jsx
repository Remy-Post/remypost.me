import { Link } from 'react-router';
import { useCopy } from '../copy.jsx';
import Stamp, { Lockup } from './Stamp.jsx';

/** A pane of stamps with its title in the corner, and one stamp that is not printed yet. */
export default function Sheet({ id, projects, name, text, low }) {
  const t = useCopy();
  return (
    <section className="sheet" id={id} aria-label={t.nav.work}>
      <div className="selvage" />
      <div className="title perf" data-low={low || undefined} id="content" tabIndex={-1}>
        <h1 className="title__name">
          <Lockup lines={name} />
        </h1>
        {text}
      </div>
      <ul className="stamps">
        {projects.map((p, i) => (
          <Stamp key={p.slug} project={p} eager={i < 3} />
        ))}
        <li className="stamp">
          <Link className="stamp__face perf" to="/contact" viewTransition>
            <span className="stamp__field stamp__field--blank">
              <strong className="stamp__name">
                <Lockup lines={t.blank.lines} />
              </strong>
              <span className="stamp__foot">{t.blank.text}</span>
            </span>
          </Link>
        </li>
      </ul>
      <div className="selvage selvage--foot" />
    </section>
  );
}
