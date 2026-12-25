import { useId } from 'react';

/** A circular date stamp: the place round the ring, the dates in the middle, and the wavy bars that cancel the stamp beside it. */
export default function Postmark({ mark: [place, ...dates], bars = true }) {
  const id = useId();
  return (
    <span className="postmark" data-bars={bars || undefined} aria-hidden="true">
      <svg className="postmark__ring" viewBox="-60 -60 120 120">
        <defs>
          <path id={id} d="M-41 0A41 41 0 0 1 41 0" />
          <path id={`${id}-foot`} d="M-49.5 0A49.5 49.5 0 0 0 49.5 0" />
        </defs>
        <circle r="56" />
        <circle r="35" />
        <text className="postmark__place">
          <textPath href={`#${id}`} startOffset="50%" textAnchor="middle">
            {place}
          </textPath>
          <textPath href={`#${id}-foot`} startOffset="50%" textAnchor="middle">
            ONTARIO
          </textPath>
        </text>
        {dates.map((d, i) => (
          <text key={d} className="postmark__date" y={(i - (dates.length - 1) / 2) * 17} data-long={d.length > 4 || undefined}>
            {d}
          </text>
        ))}
      </svg>
      {bars && <span className="postmark__bars" />}
    </span>
  );
}
