import { Link } from 'react-router';
import { useCarry } from './carry.jsx';
import Picture from './Picture.jsx';

/** A stamp's inks as custom properties. */
export const inks = ({ stamp }) => ({ '--ground': stamp.ground, '--tint': stamp.tint, '--line': stamp.ink, '--type': stamp.type });

/** A project's name set as a block: every line fills the measure, by its size and by the width of the letters. */
export function Lockup({ lines }) {
  return lines.map(([text, size, width]) => (
    <span key={text} className="lockup" style={{ '--size': size, '--width': `${width}%` }}>
      {text}{' '}
    </span>
  ));
}

/**
 * One project on the sheet. It is a link to the case study; with a mouse it can also be torn off (carry.jsx), which
 * leaves a hole that says where it went.
 */
export default function Stamp({ project, eager }) {
  const { held, stuck, grab, putBack } = useCarry();
  const gone = held === project.slug || stuck === project.slug;
  return (
    <li className="stamp" data-stamp={project.slug} data-wide={project.stamp.wide || undefined} data-gone={gone || undefined} style={inks(project)}>
      {stuck === project.slug && (
        <p className="stamp__gap">
          {project.name} is on your postcard.
          <Link to={`/work/${project.slug}`}>Read about it</Link>
          <button type="button" onClick={putBack}>
            Put it back
          </button>
        </p>
      )}
      <Link className="stamp__face perf" to={`/work/${project.slug}`} viewTransition draggable="false" onPointerDown={(e) => grab(e, project)} inert={gone || undefined}>
        <span className="stamp__field" style={{ viewTransitionName: `field-${project.slug}` }}>
          <Picture project={project} eager={eager} />
          <strong className="stamp__name">
            <Lockup lines={project.lines} />
          </strong>
          <span className="stamp__foot">
            <span>
              {project.what}
              {project.status && `, ${project.status.toLowerCase()}`}
            </span>
            <span className="stamp__value">{project.year}</span>
          </span>
        </span>
      </Link>
    </li>
  );
}
