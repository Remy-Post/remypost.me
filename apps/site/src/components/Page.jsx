import Foot from './Foot.jsx';

/** About how many em the longest word takes in the page titles' letters: a title is set small enough to hold it on one line. */
const widest = (name) => Math.max(...name.split(/\s+/).map((w) => 0.72 * (w.length + 0.5 * (w.match(/m/gi)?.length ?? 0))));

/** A page of words on one colour: its name across the top, what it is in a line, and one thing to go on to. */
export default function Page({ title, ground, name, lead, onward, children, className = '' }) {
  return (
    <main id="main" tabIndex={-1} className={`page ${className}`} data-ground={ground}>
      <title>{title}</title>
      <header className="page__head">
        <h1 id="content" tabIndex={-1} style={{ '--fit': widest(name) }}>
          {name}
        </h1>
        {lead && <p>{lead}</p>}
      </header>
      {children}
      {onward}
      <Foot />
    </main>
  );
}
