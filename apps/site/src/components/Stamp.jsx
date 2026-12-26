import { Link } from 'react-router';
import { face, stand } from '../content/film.js';
import { useCopy } from '../copy.jsx';
import { useCarry } from './carry.jsx';
import Picture from './Picture.jsx';

/** A stamp's inks as custom properties. */
export const inks = ({ stamp }) => ({ '--ground': stamp.ground, '--type': stamp.type });

/** A name set as a block: every line fills the measure, by its size and by the width of the letters. */
export function Lockup({ lines }) {
  return lines.map(([text, size, width]) => (
    <span key={text} className="lockup" style={{ '--size': size, '--width': `${width}%` }}>
      {text}{' '}
    </span>
  ));
}

/** Where the object's picture goes on the stamp, in perforations: under the name, or beside it on a wide one. */
function place({ object, wide, lines }) {
  const under = 1.6 + lines.reduce((sum, [, size]) => sum + size * 0.94, 0);
  const { side, left, top } = stand(object, wide ? [18.4, 1.3, 36.8, 19.4] : [1, under, 17, 19.7]);
  const p = (n) => `calc(var(--p) * ${n.toFixed(3)})`;
  return { width: p(side), left: p(left), top: `calc(var(--p) * ${top.toFixed(3)} - var(--lift))` };
}

/**
 * One project on the sheet. It is a link to the project's page; with a mouse it can also be torn off (carry.jsx), which
 * leaves a hole that says where it went.
 */
export default function Stamp({ project, eager }) {
  const t = useCopy();
  const { held, stuck, grab, putBack } = useCarry();
  const gone = held === project.slug || stuck === project.slug;
  return (
    <li className="stamp" data-stamp={project.slug} data-object={project.object} data-wide={project.wide || undefined} data-gone={gone || undefined} style={inks(project)}>
      {stuck === project.slug && (
        <p className="stamp__gap">
          {t.postcard.on(project.name)}
          <Link to={`/work/${project.slug}`}>{t.postcard.read}</Link>
          <button type="button" onClick={putBack}>
            {t.postcard.putBack}
          </button>
        </p>
      )}
      <Link className="stamp__face perf" to={`/work/${project.slug}`} viewTransition draggable="false" onPointerDown={(e) => grab(e, project)} inert={gone || undefined}>
        <span className="stamp__field" style={{ viewTransitionName: `field-${project.slug}` }}>
          <Picture object={project.object} style={place(project)} sizes={project.wide ? '(max-width: 899px) 60vw, 32vw' : '(max-width: 899px) 50vw, 24vw'} eager={eager} />
          <strong className="stamp__name">
            <Lockup lines={project.lines} />
          </strong>
          <span className="stamp__foot">
            <span>{project.what}</span>
            <span className="stamp__value">{project.year.slice(-4)}</span>
          </span>
        </span>
      </Link>
    </li>
  );
}

/** The whole stamp as a small picture, `height` css pixels tall. */
export function Mini({ project, height, alt = '' }) {
  const t = useCopy();
  return (
    <span className="mini perf" data-wide={project.wide || undefined} style={{ '--p': `calc(${height} / 25)`, ...inks(project) }}>
      <img src={face(project.object, t.lang)} alt={alt} width={project.wide ? 380 : 180} height="230" loading="lazy" draggable="false" />
    </span>
  );
}
