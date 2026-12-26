import stamps from './stamps.json';

/**
 * The projects, in the order they sit on the sheet, as far as language does not come into it. What is said about each is in
 * en/work.json and fr/work.json, by slug.
 *
 * `object` names its 3D object (tools/blender/stage/objects) and its colours (stamps.json). `lines` sets the name on the
 * stamp: [text, size, width], the size in perforations and the width on the typeface's own axis (50 to 150), chosen so that
 * every line fills the same measure; `title` is the same for the name on one line across its own page (tools/lettering.mjs
 * works them out). `chosen` puts it on the front page. `links` are [kind, address]; the kinds are named in the copy. `also` are
 * tools that its page speaks of but does not list, for /skills.
 */
const list = [
  {
    slug: 'postscripts',
    name: 'PostScripts',
    object: 'letter',
    wide: true,
    chosen: true,
    lines: [['PostScripts', 3.1, 76]],
    title: [11, 100.5],
    also: ['Oracle Cloud', 'Git'],
    links: [['live', 'https://postscripts.digital']],
  },
  {
    slug: 'thepmui',
    name: 'ThePMUI',
    object: 'penknife',
    chosen: true,
    lines: [['ThePMUI', 3.4, 99.2]],
    title: [11, 144.5],
    also: ['Claude Code', 'Ubuntu', 'Oracle Cloud', 'Git'],
    links: [],
  },
  {
    slug: 'thefinanceui',
    name: 'TheFinanceUI',
    object: 'safe',
    chosen: true,
    lines: [['TheFinanceUI', 2.6, 84.2]],
    title: [11, 94],
    links: [],
  },
  {
    slug: 'course-hub',
    name: 'Course Hub',
    object: 'planner',
    chosen: true,
    lines: [['Course Hub', 3.2, 78]],
    title: [11, 105.7],
    also: ['Oracle Cloud'],
    links: [['docs', 'https://remy-post.github.io/course-hub-docs/']],
  },
  {
    slug: 'crosspost',
    name: 'Crosspost',
    object: 'clapper',
    chosen: true,
    lines: [['Crosspost', 3.2, 83.2]],
    title: [11, 113.2],
    links: [],
  },
  {
    slug: 'cftdc-sharepoint',
    name: 'CFTDC SharePoint',
    object: 'filebox',
    wide: true,
    chosen: true,
    lines: [['CFTDC', 3.11, 150], ['SharePoint', 3.1, 81.7]],
    title: [11, 71.5],
    links: [],
  },
  {
    slug: 'earnings',
    name: 'Earnings',
    object: 'crystal',
    chosen: true,
    lines: [['Earnings', 3.2, 99.2]],
    title: [11, 135.2],
    links: [['live', 'https://earnings.academic.remypost.me'], ['report', 'https://report.academic.remypost.me'], ['source', 'https://github.com/Remy-Post/data-science']],
  },
  {
    slug: 'watch-music',
    name: 'Music for Galaxy Watch',
    object: 'watch',
    chosen: true,
    lines: [['Music for', 2.5, 117.5], ['Galaxy Watch', 2.5, 83.7]],
    title: [9.24, 62],
    links: [['source', 'https://github.com/Remy-Post/WatchMusicOS']],
  },
  {
    slug: 'lawn-guy',
    name: 'The Lawn Guy',
    object: 'yardsign',
    chosen: true,
    lines: [['The Lawn', 2.7, 113.2], ['Guy', 4.28, 150]],
    title: [11, 92],
    links: [['live', 'https://lawnguybradford.ca'], ['source', 'https://github.com/Remy-Post/grass_v2']],
  },
  {
    slug: 'theosui',
    name: 'TheOSUI',
    object: 'microphone',
    lines: [['TheOSUI', 3.4, 103.5]],
    title: [11, 148.2],
    links: [],
  },
  {
    slug: 'agentui',
    name: 'AgentUI',
    object: 'window',
    lines: [['AgentUI', 3.6, 100.7]],
    title: [11.23, 150],
    links: [['source', 'https://github.com/Remy-Post/AgentUI']],
  },
  {
    slug: 'stem-marketplace',
    name: 'STEM Centre Marketplace',
    object: 'textbooks',
    lines: [['STEM Centre', 2.5, 90], ['Marketplace', 2.5, 88]],
    title: [8.51, 62],
    links: [],
  },
  {
    slug: 'grocery-brand',
    name: 'Untitled grocery app',
    object: 'pricetag',
    lines: [['Untitled', 2.7, 130.2], ['grocery app', 2.7, 83.7]],
    title: [10.59, 62],
    links: [],
  },
  {
    slug: 'restaurant-review',
    name: 'Restaurant Review App',
    object: 'cloche',
    lines: [['Restaurant', 2.6, 93.7], ['Review App', 2.6, 96]],
    title: [9.4, 62],
    links: [],
  },
  {
    slug: 'meals-app',
    name: 'Meals App',
    object: 'takeout',
    lines: [['Meals App', 3.2, 87.5]],
    title: [11, 120],
    links: [],
  },
];

/** The projects with the words of one language (`work`: en/work.json or fr/work.json, by slug). */
export const projectsIn = (work) => list.map((p) => ({ ...p, stamp: stamps[p.object], ...work[p.slug] }));

export const person = {
  name: 'Remy Post',
  email: 'remy.post.06@gmail.com',
  github: 'https://github.com/Remy-Post',
  linkedin: 'https://www.linkedin.com/in/remy-post-7b60b8279',
};
