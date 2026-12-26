import { projectsIn } from '../projects.js';
import work from './work.json';

/**
 * Everything the site says in English. fr/index.js says the same in Canadian French, key for key. What is said about each
 * project is in work.json. Facts about jobs, schools and marks follow the résumé of December 2026.
 */
const projects = projectsIn(work);

export default {
  lang: 'en',
  place: 'Bradford, Ontario',
  percent: (n) => `${n}%`,
  projects,

  nav: {
    main: 'Main',
    menu: 'Menu',
    overview: 'Overview',
    work: 'Work',
    experience: 'Experience',
    education: 'Education',
    skills: 'Skills',
    about: 'About',
    contact: 'Contact',
    resume: 'Résumé',
    colophon: 'How this site is made',
    other: 'Français',
    dark: 'Dark theme',
    light: 'Light theme',
    skip: 'Skip to the content',
    next: 'Next',
  },

  titles: {
    home: 'Remy Post, developer',
    work: 'Work, Remy Post',
    project: (name) => `${name}, Remy Post`,
    experience: 'Experience, Remy Post',
    education: 'Education, Remy Post',
    skills: 'Skills, Remy Post',
    skill: (name) => `${name}, Remy Post`,
    about: 'About Remy Post',
    contact: 'Write to Remy Post',
    resume: 'Résumé, Remy Post',
    colophon: 'How this site is made, Remy Post',
    lost: 'No such address, Remy Post',
  },
  /** What a search result and a shared link say. A project's is its remark. */
  descriptions: {
    home: 'Developer and third-year computer science student in Bradford, Ontario. Web apps, the server they run on, and websites for small businesses.',
    work: 'Fifteen projects by Remy Post: two businesses, a co-op, personal apps and coursework, each with how it was made.',
    experience: 'Jobs and volunteer work: an IT co-op at CFB Borden, a web business of my own, a student council and three summers as a camp counsellor.',
    education: 'Honours BSc in Computer Science at Lakehead University with a Computer Programmer diploma at Georgian College, marks and courses included.',
    skills: 'Project management, leadership and entrepreneurship, each with proof, and the tools with the projects they were used for.',
    about: 'Remy Post is a bilingual computer science student and developer in Bradford, Ontario, looking for a co-op or developer role from May to August 2027.',
    contact: 'Pick a stamp, write a postcard and send it from your own mail app.',
    resume: 'The résumé of Remy Post, to read here or download as a PDF.',
    colophon: 'What this site is built with, and what it knows about you, which is nothing.',
    lost: 'There is no page at this address.',
  },
  social: { home: 'Remy Post, developer: a sheet of postage stamps, one for each project.', project: (name) => `Stamp: ${name}.` },
  job: 'Developer and computer science student',

  home: {
    lead: 'Developer and third-year computer science student in Bradford, Ontario. I build web apps, look after the server they run on, and make websites for small businesses.',
    availability: 'I am looking for a co-op or developer role from May to August 2027.',
    all: 'See all the work',
    how: 'Nine projects, nine stamps. Open one to read about it.',
    howMouse: 'Nine projects, nine stamps. Open one to read about it, or tear one off and write to me.',
    moreExperience: 'More about these jobs',
    moreEducation: 'Marks and courses',
    moreSkills: 'Proof of each, and the tools by project',
  },
  blank: { lines: [['Yours', 3.4, 134.5]], text: 'Not printed yet. It is kept for a co-op or junior developer role.' },

  work: {
    lines: [['Work', 10, 115]],
    lead: 'Two businesses of my own, a co-op, apps I built for myself, and coursework.',
    toList: 'Read it as a list',
    list: 'The same, as a list',
    columns: ['Project', 'What it is', 'Kind', 'Year', 'Made with'],
    running: 'Also running',
    more: [
      ['Tokens', 'https://tokens.personal.remypost.me', 'How much I use Claude Code, counted on my Mac.'],
      ['Specs', 'https://specs.personal.remypost.me', 'How busy my Mac and my server are: memory, processor and disk.'],
      ['Data Science Scripts', 'https://datascience.academic.remypost.me', 'Formulas from my data science course, worked out in scripts that run in the browser.'],
    ],
  },
  project: {
    stage: (name) => `Object: ${name}. Press to use it, arrow keys to turn it.`,
    again: 'Press again to put it back.',
    type: 'Type',
    builtWith: 'Built with',
    covers: 'Covers',
    brand: 'Brand strategy',
    links: 'Links',
    link: { live: 'Visit it', source: 'Source on GitHub', docs: 'Documentation', report: 'Read the report' },
    problem: 'The problem',
    did: 'What I did',
    result: 'How it turned out',
    parts: 'How it works',
    next: 'Next stamp',
    write: 'Write to me about this',
  },

  postcard: {
    title: 'Remy, post me',
    fit: 8.5,
    pick: 'Pick a stamp if you like. It becomes the subject of your message.',
    message: 'Your message',
    empty: 'Stamp',
    drop: 'Drop it here',
    yours: 'Your postcard',
    write: 'Write the postcard',
    putBack: 'Put it back',
    read: 'Read about it',
    send: 'Open in your mail app',
    copy: 'Copy the address',
    copied: 'Address copied',
    hello: 'Hello Remy',
    about: (name) => `About ${name}`,
    on: (name) => `${name} is on your postcard.`,
    back: (name) => `${name} is back on the sheet.`,
    stamp: (name) => `${name} stamp`,
  },

  experience: { lead: 'A business, a co-op term, a student council and three summers of camp.' },
  /** `mark` is the lettering of the postmark: the ring, then the lines in the middle. The two points that matter most come first. */
  jobs: [
    {
      key: 'postscripts',
      mark: ['BRADFORD', 'DEC', '2026', 'NOW'],
      org: 'PostScripts',
      role: 'Owner and web developer',
      when: 'December 2026 to present',
      points: [
        'I started a sole proprietorship that makes websites for small businesses in Bradford and Simcoe County, in English and French.',
        'I do all of it: the offer, the brand, the design, the code, and the server the sites run on.',
      ],
      more: ['/work/postscripts', 'About PostScripts'],
    },
    {
      key: 'dnd',
      mark: ['CFB BORDEN', 'JUN', 'AUG', '2026'],
      org: 'Department of National Defence, CFB Borden',
      role: 'IT co-op student, Canadian Forces Training Development Centre',
      when: 'June to August 2026',
      points: [
        'Modernized the unit’s SharePoint Online site over a 397.5-hour term: pages, sub-pages and brand visuals.',
        'Met each department about three times to gather requirements, built its pages, and reviewed them together before they went live.',
        'Set up a three-level permission system (owner, member, visitor) that follows DND information management standards.',
        'Wrote the standard operating procedure for department pages, library folders and Teams channels.',
        'Built a Power BI report for the commanding officer that brings together classroom and conference room data from many Excel sheets, and a Power Apps app for the Learning Support Centre.',
        'Helped staff with security key sign-in, Teams, SharePoint and Outlook.',
      ],
      more: ['/work/cftdc-sharepoint', 'About the SharePoint site'],
    },
    {
      key: 'council',
      mark: ['GEORGIAN', 'SEP', 'DEC', '2024'],
      org: 'Georgian College Residence Student Council, Barrie',
      role: 'Vice-president, communications (volunteer)',
      when: 'September to December 2024',
      points: ['Chaired the weekly council meetings.', 'Planned events for the students living in residence.'],
    },
    {
      key: 'camp',
      mark: ['BRADFORD', 'SUMMERS', '2023', '2025'],
      org: 'Town of Bradford West Gwillimbury',
      role: 'Camp counsellor',
      when: 'July and August, 2023 to 2025',
      points: ['Led groups of 30 or more campers aged 4 to 8, three summers in a row.', 'Gave parents an update every day.'],
    },
  ],

  schools: [
    {
      key: 'lakehead',
      mark: ['LAKEHEAD', 'SEP', '2024', '2028'],
      school: 'Lakehead University, Barrie',
      when: 'September 2024 to April 2028 (expected)',
      text: 'Honours BSc in Computer Science, now in third year.',
    },
    {
      key: 'georgian',
      mark: ['GEORGIAN', 'SEP', '2024', 'NOW'],
      school: 'Georgian College, Barrie',
      when: 'September 2024 to present',
      text: 'Computer Programmer diploma, taken at the same time as the degree.',
    },
    {
      key: 'renaissance',
      mark: ['AURORA', '2020', '2024'],
      school: 'École secondaire catholique Renaissance, Aurora',
      lang: 'fr',
      when: '2020 to 2024',
      text: 'Ontario Secondary School Diploma, in French.',
    },
  ],
  education: {
    lead: 'A degree and a diploma at the same time: Lakehead teaches the science, Georgian the trade.',
    marks: 'Marks',
    marksText: 'From the courses closest to the work I want to do.',
    grades: [
      ['Programming Fundamentals', 97],
      ['Relational Database', 92],
      ['ASP.NET Server-Side Scripting', 87],
      ['JavaScript Frameworks', 85],
      ['Networking Essentials', 85],
      ['Java', 84],
      ['Data Structures', 80],
    ],
    studied: 'Courses',
    courses: [
      ['Databases', 'MySQL, PostgreSQL and NoSQL'],
      ['Data structures', 'And the algorithms that go with them'],
      ['Object-oriented programming', 'C# and Java'],
      ['Web development', 'React, TypeScript, Express and the MERN stack'],
      ['Systems analysis', 'With project management'],
      ['This year', 'Software engineering, computer architecture, introduction to data science'],
    ],
    besides: 'Outside of school',
    others: [
      ['React, The Complete Guide 2025', 'A full Udemy course, completed'],
      ['AUTOHACK 2.0', 'Participant in the Honda hackathon at Georgian College, March 2026'],
    ],
  },

  skillsPage: {
    lead: 'Three that are not software come first. Each one has a page that says where I used it.',
    tools: 'Tools',
    toolsText: 'Each tool, with the projects here that I used it for.',
    seeWork: (name) => `See ${name}`,
    seeJob: 'See the job',
  },
  skills: [
    {
      slug: 'project-management',
      name: 'Project management',
      short: 'Asking what is needed, cutting it into pieces that can be finished, and finishing them.',
      lead: 'I ask what is needed, cut it into pieces that can be finished, and show each piece to the people it is for before it goes live.',
      ground: 'lemon',
      proof: [
        {
          project: 'cftdc-sharepoint',
          title: 'A site modernized with every department',
          text: 'At CFB Borden I met each department about three times to gather requirements, built its pages, and reviewed them together before they went live. The whole job had to fit in one 397.5-hour term.',
        },
        {
          project: 'thepmui',
          title: 'Twelve milestones',
          text: 'I took ThePMUI from a written brief through twelve milestones, with a list of risks and a log of every decision and of what I turned down.',
        },
        {
          project: 'stem-marketplace',
          title: 'Requirements before code',
          text: 'For a software engineering course, a team of five wrote the requirements and the project plan for a course-materials marketplace, then divided the build.',
        },
        {
          mark: ['BARRIE', '2024', '2028'],
          to: '/education',
          title: 'Studied, too',
          text: 'Systems analysis and project management are part of my degree and diploma.',
        },
      ],
    },
    {
      slug: 'leadership',
      name: 'Leadership',
      short: 'Running the meeting, looking after the group, and leaving instructions others can follow.',
      lead: 'I have run the meeting, looked after the group, and left behind instructions that people can follow without me.',
      ground: 'pink',
      proof: [
        {
          mark: ['GEORGIAN', 'SEP', 'DEC', '2024'],
          to: '/experience',
          title: 'Chairing a council every week',
          text: 'As vice-president of communications of the residence student council I chaired its weekly meetings and planned events for the students who live there.',
        },
        {
          mark: ['BRADFORD', 'SUMMERS', '2023', '2025'],
          to: '/experience',
          title: 'Thirty children and their parents',
          text: 'For three summers I led groups of 30 or more campers aged 4 to 8, and told their parents every day how it had gone.',
        },
        {
          project: 'cftdc-sharepoint',
          title: 'A procedure that stays after I leave',
          text: 'I wrote the standard operating procedure for the unit’s department pages, library folders and Teams channels, and helped staff with Teams, SharePoint and Outlook.',
        },
      ],
    },
    {
      slug: 'entrepreneurship',
      name: 'Entrepreneurship',
      short: 'Starting a business, putting a price on the work, and building what it needs.',
      lead: 'I have started two small businesses, put a price on the work, and built a site for each.',
      ground: 'peach',
      proof: [
        {
          project: 'postscripts',
          title: 'A business of my own',
          text: 'PostScripts makes websites for small businesses in Bradford and Simcoe County. I set the offer, designed the brand, and run the server the sites live on.',
        },
        {
          project: 'lawn-guy',
          title: 'Both the owner and the developer',
          text: 'The Lawn Guy is my own lawn care business in Bradford. I worked out the services, wrote the site, and take quote requests through it.',
        },
        {
          project: 'grocery-brand',
          title: 'A brand and a price list',
          text: 'With two collaborators I worked out who a grocery-savings app is for, what it promises and what it costs, with a student discount.',
        },
      ],
    },
  ],
  tools: [
    ['Languages', 'TypeScript, JavaScript, SQL, Java, C#, Python, Kotlin, HTML, CSS'],
    ['Web and desktop', 'React, Next.js, Node.js, Express, Electron, ASP.NET Core MVC'],
    ['Data', 'PostgreSQL, MySQL, MongoDB, Redis'],
    ['Servers', 'Docker, Ubuntu, Oracle Cloud, Caddy, n8n, Git'],
    ['AI tools', 'Claude Code, Cursor, Codex, MCP'],
    ['Microsoft 365', 'SharePoint Online, Power BI, Power Apps, Microsoft Teams, Outlook, Excel, Word'],
  ],

  about: {
    text: [
      'I am a third-year computer science student at Lakehead University and Georgian College in Barrie, and I live in Bradford, Ontario.',
      'Most of what I build starts with something I need: a planner that reads my course outlines, a finance dashboard on my own server, music on my watch without a phone.',
      'I work with Claude Code: I write the brief, set the design, direct the build and test what comes out.',
      'In 2026 I spent the summer at CFB Borden as an IT co-op student, modernizing a training centre’s SharePoint site with the people who use it. In December I started PostScripts, which makes websites for small businesses near me.',
      'I went to high school in French and work in both languages. This site is in both, too.',
    ],
    facts: [
      ['Looking for', 'A co-op or developer role, May to August 2027'],
      ['Where', 'Greater Toronto Area, Barrie, or remote'],
      ['Languages', 'English and French'],
      ['Security screening', 'Government of Canada Reliability Status'],
      ['Graduating', 'April 2028'],
    ],
  },

  resume: {
    role: 'Computer science student and developer. Available May to August 2027 in the Greater Toronto Area, Barrie or remote.',
    pdf: '/Remy-Post-Resume.pdf',
    download: 'Download as PDF',
    projects: 'Projects',
    chosen: ['thepmui', 'thefinanceui', 'theosui', 'course-hub'],
    marks: 'Programming Fundamentals 97%, Relational Database 92%, ASP.NET Server-Side Scripting 87%, JavaScript Frameworks 85%, Networking Essentials 85%, Java 84%, Data Structures 80%.',
    also: [
      ['IT support', 'Security key sign-in, Teams, SharePoint and Outlook troubleshooting, Windows and macOS'],
      ['Spoken languages', 'English and French'],
      ['Security screening', 'Government of Canada Reliability Status'],
    ],
  },

  colophon: {
    lead: 'Each project is an object, modelled in code and ray-traced, then printed on a postage stamp.',
    made: [
      ['The objects', 'Fifteen Blender scripts and one lighting studio. Each object is rendered 58 times, so that it can turn and move in your hand.'],
      ['The pages', 'React and Vite. Every page is printed to HTML ahead of time, in English and in French, so it can be read before any script runs.'],
      ['The torn paper', 'A small mesh and two shaders, written for this site.'],
      ['The type', 'Anybody for the names, Radio Canada for the text.'],
      ['The server', 'An Ubuntu machine on Oracle Cloud that I run myself, with Caddy in front. A push to the main branch publishes the site.'],
      ['The help', 'Built with Claude Code.'],
    ],
    privacy: 'Privacy',
    privacyText: [
      'There are no cookies here and nothing loaded from other companies.',
      'I count visits with a tool I wrote, on this same server: the pages seen, the site you came from, your region, your kind of device and browser, and presses on links. Your IP address is used for a moment and never stored, and nobody can be recognised from one day to the next. Records are deleted after 25 months. Turn on Global Privacy Control in your browser and you are not counted. Regions: IP Geolocation by DB-IP.',
      'Your browser remembers the theme you chose. It also keeps your postcard until you close the tab. Neither is sent to me: the postcard leaves only when you send it from your own mail app.',
    ],
    source: 'Read the source on GitHub',
  },

  lost: { mark: ['REMYPOST.ME', 'NO', 'SUCH', 'PAGE'], name: 'Return to sender', text: 'There is no page at this address.', go: 'See the stamps' },
};
