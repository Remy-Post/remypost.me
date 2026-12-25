/**
 * Everything the site says, in one place: who Remy is, education, work, the nine projects, the intro and the links.
 * The case studies' longer text (problem, what I did, how it turned out) is in cases.js.
 *
 * A project's `what` says in a few plain words what it is, on the stamp; `covers` marks one whose `stack` is not technology.
 * `object` names its 3D model (assets/models) and its printed plates (assets/plates). `hint` says what the visitor can do
 * to it, in words that hold for a mouse and a finger. `lines` sets its name on the stamp: [text, size, width], the size in perforations and the width
 * on the typeface's own axis (50 to 150), chosen so every line fills the same measure. `title` is the same for the name on
 * one line across the case study. `stamp` holds the inks (ground, tint, spot, ink, and `type`, the colour of the lettering)
 * and `view`, how the object sits in the picture (press/engraver.js).
 */

export const person = {
  name: 'Remy Post',
  email: 'remy.post.06@gmail.com',
  location: 'Bradford, Ontario',
  github: 'https://github.com/Remy-Post',
  linkedin: 'https://www.linkedin.com/in/remy-post-7b60b8279',
  resumePdf: '/Remy-Post-Resume.pdf',
};

export const intro = {
  lead: 'Developer and third-year computer science student in Bradford, Ontario. I build web apps, a watch app and the automation that runs my week.',
  availability: 'Open to co-op and junior developer roles.',
};

/** Education, in reading order. `mark` is the lettering of its postmark: the ring, then the lines in the middle. */
export const education = [
  {
    key: 'lakehead',
    mark: ['LAKEHEAD', 'SEP', '2024', 'NOW'],
    school: 'Lakehead University',
    when: 'September 2024 to present',
    text: 'Honours BSc in Computer Science, taken at the same time as the Computer Programmer diploma at Georgian College.',
  },
  {
    key: 'georgian',
    mark: ['GEORGIAN', 'SEP', '2024', 'NOW'],
    school: 'Georgian College',
    when: 'September 2024 to present',
    text: 'Computer Programmer diploma, concurrent with the Honours BSc at Lakehead University.',
  },
  {
    key: 'renaissance',
    mark: ['AURORA', '2020', '2024'],
    school: 'École secondaire catholique Renaissance, Aurora',
    lang: 'fr',
    when: '2020 to 2024',
    text: 'Ontario Secondary School Diploma in the French curriculum, with a Specialist High Skills Major in Health and Wellness.',
  },
];

/** Work, newest first. `mark` as in education. */
export const jobs = [
  {
    key: 'dnd',
    mark: ['CFB BORDEN', 'JUN', 'AUG', '2026'],
    org: 'Department of National Defence, CFB Borden',
    role: 'IT co-op student and Temporary Unit Information Management Officer',
    when: 'June to August 2026',
    points: [
      'Led the SharePoint modernization for 75+ staff across nearly ten departments as Temporary Unit IMO.',
      'Ran recurring requirements meetings with each department and turned them into redesigned pages and libraries.',
      'Implemented a Protection B folder architecture and set page- and folder-level permissions to DND standards.',
      'Built a Power BI classroom-utilization report and a Power Apps showcase for the learning support centre.',
      'Replaced a recurring manual process with a Power Automate flow, and wrote the SOPs staff now follow.',
    ],
  },
  {
    key: 'camp',
    mark: ['BRADFORD', 'SUMMERS', '2023', '2025'],
    org: 'Town of Bradford West Gwillimbury',
    role: 'Camp counsellor',
    when: 'Summers 2023 to 2025',
    points: [
      'Designed and ran daily activities for groups of 30+ campers aged 4 to 8.',
      'Mediated conflicts and gave parents clear daily updates, in English or French.',
      'Certified in Standard First Aid and CPR Level C.',
    ],
  },
  {
    key: 'foodbasics',
    mark: ['BRADFORD', 'JAN', 'JUN', '2023'],
    org: 'Food Basics, Bradford',
    role: 'Meat associate',
    when: 'January to June 2023',
    points: ['Served customers and kept the counter moving through peak hours.'],
  },
];

export const skills = [
  ['Languages', 'TypeScript, JavaScript, Java, C#, C++, Kotlin, PHP, SQL'],
  ['Front end', 'React 19, Next.js, Vite, Tailwind, React Native, Jetpack Compose'],
  ['Back end', 'Node, Express, ASP.NET MVC, Entity Framework, MongoDB, PostgreSQL'],
  ['Automation', 'n8n, Power Automate, Power Apps, Power BI, SharePoint Online, Claude Agent SDK'],
  ['Ops', 'Docker, Caddy, Nginx, Cloudflare Tunnel, Oracle Cloud, Linux, Git'],
];

/** Where else to find Remy. */
export const links = [
  { label: 'Résumé', detail: 'PDF', href: person.resumePdf, download: true },
  { label: 'GitHub', detail: 'Remy-Post', href: person.github },
  { label: 'LinkedIn', detail: 'remy-post', href: person.linkedin },
];

/** The small sites that run beside this one. */
export const running = [
  { label: 'Tokens', detail: 'A live meter of my Claude Code use', href: 'https://tokens.remypost.me' },
  { label: 'Specs', detail: 'Memory, CPU and disk of my MacBook, live', href: 'https://specs.remypost.me' },
  { label: 'Earnings', detail: 'A course project on how tech stocks move on earnings day', href: 'https://earnings.remypost.me' },
];

/** In the order they sit on the sheet. */
export const projects = [
  {
    slug: 'course-hub',
    name: 'Course Hub',
    what: 'Study planner',
    docs: 'https://remy-post.github.io/course-hub-docs/',
    kind: 'Personal project',
    year: '2026',
    stack: ['Next.js 16', 'React 19', 'n8n', 'Cloudflare Tunnel', 'zod', 'Docker'],
    repo: null,
    status: null,
    object: 'planner',
    lines: [['Course Hub', 3.2, 78]],
    title: [11, 105.7],
    stamp: { ground: '#f4b61f', tint: '#ffffff', spot: '#8fc7ea', ink: '#1a1446', type: '#1a1446', view: { yaw: 22, pitch: 13, fill: 0.82, y: -0.005 } },
    hint: 'Press the top page to tear it off. Drag to turn the planner.',
    remark: 'A study planner that reads my syllabi, plans my week and puts it on my calendar.',
  },
  {
    slug: 'watch-music',
    name: 'Music for Galaxy Watch',
    what: 'Wear OS music player',
    kind: 'Personal project',
    year: '2026',
    stack: ['Kotlin', 'Wear OS', 'Jetpack Compose', 'MediaStore'],
    repo: 'https://github.com/Remy-Post/WatchMusicOS',
    status: null,
    object: 'watch',
    lines: [['Music for', 2.5, 117.5], ['Galaxy Watch', 2.5, 83.7]],
    title: [9.24, 62],
    stamp: { ground: '#f0553a', tint: '#ffe3d2', spot: '#f4b61f', ink: '#3a0d14', type: '#3a0d14', view: { yaw: 24, pitch: 12, fill: 0.75, y: 0.035 } },
    hint: 'Press the screen to play and pause. Drag to turn the watch.',
    remark: 'A Wear OS music player with no phone, no cloud and no network permission.',
  },
  {
    slug: 'cftdc-sharepoint',
    name: 'CFTDC SharePoint',
    what: 'Intranet for a Canadian Forces training centre',
    kind: 'Public sector',
    year: '2026',
    stack: ['SharePoint Online', 'Power Automate', 'Power Apps', 'Power BI', 'Microsoft Lists'],
    repo: null,
    status: null,
    object: 'filebox',
    lines: [['CFTDC', 3.11, 150], ['SharePoint', 3.1, 81.7]],
    title: [11, 71.5],
    stamp: { wide: true, ground: '#1f7a55', tint: '#f7d9c4', spot: '#f4b61f', ink: '#0d2b25', type: '#fff1e6', view: { yaw: 30, pitch: 22, fill: 0.92, x: 0.15, y: 0.01 } },
    hint: 'Press a folder to pull its document up. Drag to turn the box.',
    remark: 'Rebuilt the intranet of the Canadian Forces Training Development Centre, a 75-person unit, during my co-op.',
  },
  {
    slug: 'lawn-guy',
    name: 'The Lawn Guy',
    what: 'Website for a lawn care business',
    kind: 'Client work',
    year: '2026',
    stack: ['Next.js 15', 'Express 5', 'MongoDB', 'Turborepo', 'Tailwind'],
    repo: 'https://github.com/Remy-Post/grass_v2',
    status: null,
    object: 'yardsign',
    lines: [['The Lawn', 3.3, 78.7], ['Guy', 4.28, 150]],
    title: [11, 92],
    stamp: { wide: true, ground: '#bfe3f2', tint: '#ffffff', spot: '#3aa05f', ink: '#0f3324', type: '#0f3324', view: { yaw: 20, pitch: 12, fill: 0.92, x: 0.09, y: 0.04, gain: 1.35 } },
    hint: 'Flick the sign. Drag the lawn to brush the grass and turn it.',
    remark: 'A website for a Bradford lawn-care business, with an admin panel for its content and leads.',
  },
  {
    slug: 'agentui',
    name: 'AgentUI',
    what: 'Client for Claude agents',
    kind: 'Personal project',
    year: '2026',
    stack: ['React 19', 'Electron', 'Express 5', 'MongoDB', 'SSE'],
    repo: 'https://github.com/Remy-Post/AgentUI',
    status: null,
    object: 'window',
    lines: [['AgentUI', 3.6, 100.7]],
    title: [11.23, 150],
    stamp: { ground: '#2d3fc4', tint: '#c9d4ff', spot: '#f3a9bf', ink: '#0d1140', type: '#e4e9ff', view: { yaw: 18, pitch: 8, fill: 0.92, y: 0.0, gain: 0.72 } },
    hint: 'Press the screen to send the next message. Drag to turn it.',
    remark: 'A desktop and browser client for Claude agents that keeps every run as a conversation.',
  },
  {
    slug: 'stem-marketplace',
    name: 'STEM Centre Marketplace',
    what: 'Team web app',
    kind: 'Team project',
    year: '2026',
    stack: ['Next.js 16', 'React 19', 'Vitest', 'Playwright'],
    repo: null,
    status: 'In progress',
    object: 'textbooks',
    lines: [['STEM Centre', 2.5, 90], ['Marketplace', 2.5, 88]],
    title: [8.51, 62],
    stamp: { ground: '#8fc7ea', tint: '#ffffff', spot: '#f0553a', ink: '#14234f', type: '#14234f', view: { yaw: 28, pitch: 16, fill: 0.82, y: 0.0 } },
    hint: 'Press the top book to nudge it. Drag to turn the pile and slosh the flask.',
    remark: 'A course-materials marketplace for Lakehead’s STEM Centre, built by a team of five.',
  },
  {
    slug: 'grocery-brand',
    name: 'Untitled grocery app',
    what: 'Brand strategy',
    covers: true,
    kind: 'Brand strategy',
    year: '2026',
    stack: ['Positioning', 'Pricing tiers', 'Brand core', 'Market research'],
    repo: null,
    status: 'In progress',
    object: 'pricetag',
    lines: [['Untitled', 2.7, 130.2], ['grocery app', 2.7, 83.7]],
    title: [10.59, 62],
    stamp: { ground: '#f3a9bf', tint: '#ffe9a8', spot: '#ffe9a8', ink: '#4a0f2a', type: '#4a0f2a', view: { yaw: 20, pitch: 10, fill: 0.8, x: -0.04, y: 0.02 } },
    hint: 'Drag the tag to rock it. Drag beside it to turn it.',
    remark: 'A grocery-savings app I branded before writing a line of it.',
  },
  {
    slug: 'restaurant-review',
    name: 'Restaurant Review App',
    what: 'ASP.NET MVC web app',
    kind: 'Coursework',
    year: '2025',
    stack: ['ASP.NET MVC', 'C#', 'EF Core', 'ASP.NET Identity'],
    repo: 'https://github.com/Remy-Post/Restaurant_Review_App',
    status: null,
    object: 'cloche',
    lines: [['Restaurant', 2.6, 93.7], ['Review App', 2.6, 96]],
    title: [9.4, 62],
    stamp: { ground: '#cfd6cf', tint: '#ffffff', spot: '#ffffff', ink: '#23262e', type: '#23262e', view: { yaw: 24, pitch: 14, fill: 0.96, y: 0.02 } },
    hint: 'Press the dome to lift it. Drag beside it to turn it.',
    remark: 'Restaurant ratings and reviews, with roles and sign-in through Google, GitHub or Discord.',
  },
  {
    slug: 'meals-app',
    name: 'Meals App',
    what: 'React ordering app',
    kind: 'Coursework',
    year: '2025',
    stack: ['React 19', 'Vite', 'GitHub Pages'],
    repo: 'https://github.com/Remy-Post/Meals-App',
    status: null,
    object: 'takeout',
    lines: [['Meals App', 3.2, 87.5]],
    title: [11, 120],
    stamp: { ground: '#f7c9a9', tint: '#ffffff', spot: '#f0553a', ink: '#5a1414', type: '#5a1414', view: { yaw: 24, pitch: 13, fill: 0.8, x: 0.04, y: 0.0 } },
    hint: 'Press the chopsticks to lift them. Drag to turn the box.',
    remark: 'A meal-ordering interface in React 19, with a cart and a checkout form.',
  },
];

/** What each page is called in a tab, a search result and a shared link. */
export const homeTitle = 'Remy Post, developer';
export const lostTitle = 'No such address, Remy Post';
export const projectTitle = (p) => `${p.name}, Remy Post`;

/** The project with this slug, or undefined. */
export const projectBySlug = (slug) => projects.find((p) => p.slug === slug);
