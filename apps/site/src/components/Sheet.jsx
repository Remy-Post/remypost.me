import { Link } from 'react-router';
import { useCopy } from '../copy.jsx';
import { useCarry } from './carry.jsx';
import Stamp, { Lockup } from './Stamp.jsx';

/** A pane of stamps with its title in the corner, and one stamp that is not printed yet, which fills the last row (`low`: a title one stamp high). */
export default function Sheet({ id, projects, name, text, low }) {
  const t = useCopy();
  const { stick } = useCarry();
  return (
    <section className="sheet" id={id} aria-label={t.nav.work}>
      <div className="selvage" />
      <div className="title perf" data-low={low || undefined}>
        <h1 className="title__name" id="content" tabIndex={-1}>
          <Lockup lines={name} />
        </h1>
        {text}
      </div>
      {!low && <h2 className="aloud">{t.nav.work}</h2>}
      <ul className="stamps">
        {projects.map((p, i) => (
          <Stamp key={p.slug} project={p} eager={i < 3} />
        ))}
        <li className="stamp" data-wide={low || undefined}>
          <Link className="stamp__face perf" to="/contact" onClick={() => stick(null)} viewTransition>
            <span className="stamp__field stamp__field--blank">
              <strong className="stamp__name">
                <Lockup lines={t.blank.lines} />
              </strong>
              <span className="stamp__foot">
                <span>{t.blank.text}</span>
              </span>
            </span>
          </Link>
        </li>
      </ul>
      <div className="selvage selvage--foot" />
    </section>
  );
}
