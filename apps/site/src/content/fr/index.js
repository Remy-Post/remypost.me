import { projectsIn } from '../projects.js';
import work from './work.json';

/**
 * Everything the site says in Canadian French, key for key with en/index.js. What is said about each project is in
 * work.json. Facts about jobs, schools and marks follow the résumé of December 2026.
 */
const projects = projectsIn(work);

export default {
  lang: 'fr',
  place: 'Bradford, Ontario',
  percent: (n) => `${n}\u00a0%`,
  projects,

  nav: {
    main: 'Principale',
    menu: 'Menu',
    overview: 'Aperçu',
    work: 'Projets',
    experience: 'Expérience',
    education: 'Formation',
    skills: 'Compétences',
    about: 'À propos',
    contact: 'Contact',
    resume: 'CV',
    colophon: 'Comment ce site est fait',
    other: 'English',
    dark: 'Thème sombre',
    light: 'Thème clair',
    skip: 'Passer au contenu',
    next: 'Ensuite',
  },

  titles: {
    home: 'Remy Post, développement informatique',
    work: 'Projets, Remy Post',
    project: (name) => `${name}, Remy Post`,
    experience: 'Expérience, Remy Post',
    education: 'Formation, Remy Post',
    skills: 'Compétences, Remy Post',
    skill: (name) => `${name}, Remy Post`,
    about: 'À propos de Remy Post',
    contact: 'Écrire à Remy Post',
    resume: 'CV, Remy Post',
    colophon: 'Comment ce site est fait, Remy Post',
    lost: 'Adresse introuvable, Remy Post',
  },
  /** What a search result and a shared link say. A project's is its remark. */
  descriptions: {
    home: 'En troisième année d’informatique, Remy Post fait du développement logiciel à Bradford, en Ontario : applications Web, leur serveur et sites de petites entreprises.',
    work: 'Quinze projets de Remy Post, et comment chacun a été fait : deux entreprises, un stage coopératif, des applications personnelles et des travaux de cours.',
    experience: 'Emplois et bénévolat : un stage coopératif en TI à la BFC Borden, ma propre entreprise Web, un conseil étudiant et trois étés d’animation de camp de jour.',
    education: 'Baccalauréat spécialisé en informatique à l’Université Lakehead et diplôme en programmation informatique au Collège Georgian, avec les notes et les cours.',
    skills: 'Gestion de projet, leadership et entrepreneuriat, preuves à l’appui, et chaque outil avec les projets où il a servi.',
    about: 'Remy Post, de Bradford, en Ontario, étudie en informatique, est bilingue et cherche un stage coopératif ou un poste en développement logiciel, de mai à août 2027.',
    contact: 'Choisissez un timbre, écrivez une carte postale et envoyez-la avec votre propre appli de courriel.',
    resume: 'Le CV de Remy Post, à lire ici ou à télécharger en PDF.',
    colophon: 'Avec quoi ce site est fait, et ce qu’il sait de vous : rien.',
    lost: 'Il n’y a aucune page à cette adresse.',
  },
  social: { home: 'Remy Post, développement informatique : une feuille de timbres-poste, un pour chaque projet.', project: (name) => `Le timbre ${name}.` },
  job: 'Développement Web et logiciel',

  home: {
    lead: 'Je fais du développement logiciel à Bradford, en Ontario, et je suis en troisième année d’informatique. Je crée des applications Web, je m’occupe du serveur qui les héberge et je fais des sites Web pour de petites entreprises.',
    availability: 'Je cherche un stage coopératif ou un poste en développement logiciel, de mai à août 2027.',
    all: 'Voir tous les projets',
    how: 'Neuf projets, neuf timbres. Ouvrez-en un pour en savoir plus.',
    howMouse: 'Neuf projets, neuf timbres. Ouvrez-en un pour en savoir plus, ou détachez-en un et écrivez-moi.',
    moreExperience: 'En savoir plus sur ces emplois',
    moreEducation: 'Notes et cours',
    moreSkills: 'Des exemples pour chacune, et les outils par projet',
  },
  blank: { lines: [['À vous', 3.4, 124.5]], text: 'Pas encore imprimé. Réservé à un stage coopératif ou à un poste de niveau débutant en développement logiciel.' },

  work: {
    lines: [['Projets', 8, 104]],
    lead: 'Deux entreprises à moi, un stage coopératif, des applications que j’ai créées pour mon usage et des travaux de cours.',
    toList: 'Lire sous forme de liste',
    list: 'Les mêmes, sous forme de liste',
    columns: ['Projet', 'Ce que c’est', 'Type', 'Année', 'Réalisé avec'],
    running: 'Aussi en ligne',
    more: [
      ['Tokens', 'https://tokens.personal.remypost.me', 'Mon utilisation de Claude Code, comptée sur mon Mac (en anglais).'],
      ['Specs', 'https://specs.personal.remypost.me', 'L’activité de mon Mac et de mon serveur : mémoire, processeur et disque (en anglais).'],
      ['Data Science Scripts', 'https://datascience.academic.remypost.me', 'Des formules de mon cours de science des données, dans des scripts qui s’exécutent dans le navigateur (en anglais).'],
    ],
  },
  project: {
    stage: (name) => `Objet : ${name}. Appuyez pour l’utiliser et servez-vous des touches fléchées pour le faire tourner.`,
    again: 'Appuyez encore pour le remettre en place.',
    type: 'Type',
    builtWith: 'Réalisé avec',
    covers: 'Comprend',
    brand: 'Stratégie de marque',
    links: 'Liens',
    link: { live: 'Visiter le site', source: 'Code source sur GitHub', docs: 'Documentation', report: 'Lire le rapport' },
    problem: 'Le problème',
    did: 'Ce que j’ai fait',
    result: 'Le résultat',
    parts: 'Comment ça fonctionne',
    next: 'Timbre suivant',
    write: 'M’écrire à ce sujet',
  },

  postcard: {
    title: 'Écrivez à Remy',
    fit: 8.8,
    pick: 'Choisissez un timbre, si vous voulez. Il devient l’objet de votre message.',
    message: 'Votre message',
    empty: 'Timbre',
    drop: 'Déposez-le ici',
    yours: 'Votre carte postale',
    write: 'Écrire la carte postale',
    putBack: 'Le remettre en place',
    read: 'En savoir plus',
    send: 'Ouvrir dans votre appli de courriel',
    copy: 'Copier l’adresse',
    copied: 'Adresse copiée',
    hello: 'Bonjour Remy',
    about: (name) => `Au sujet du projet ${name}`,
    on: (name) => `Le timbre ${name} est sur votre carte postale.`,
    back: (name) => `Le timbre ${name} est de retour sur la feuille.`,
    stamp: (name) => `Timbre ${name}`,
  },

  experience: { lead: 'Une entreprise, un stage coopératif, un conseil étudiant et trois étés en camp de jour.' },
  /** `mark` is the lettering of the postmark: the ring, then the lines in the middle. The two points that matter most come first. */
  jobs: [
    {
      key: 'postscripts',
      mark: ['BRADFORD', 'DEPUIS', 'DÉC', '2026'],
      org: 'PostScripts',
      role: 'Propriétaire et responsable du développement Web',
      when: 'depuis décembre 2026',
      points: [
        'J’ai lancé une entreprise individuelle qui crée des sites Web pour les petites entreprises de Bradford et du comté de Simcoe, en français et en anglais.',
        'Je m’occupe de tout : l’offre, la marque, le design, le code et le serveur qui héberge les sites.',
      ],
      more: ['/work/postscripts', 'À propos de PostScripts'],
    },
    {
      key: 'dnd',
      mark: ['BFC BORDEN', 'JUIN', 'AOÛT', '2026'],
      org: 'Ministère de la Défense nationale, BFC Borden',
      role: 'Stage coopératif en TI, Centre de développement de l’instruction des Forces canadiennes',
      when: 'juin à août 2026',
      points: [
        'Modernisation du site SharePoint Online de l’unité pendant un stage de 397,5 heures : pages, sous-pages et visuels de marque.',
        'Environ trois rencontres avec chaque service : recueil des exigences, création des pages, puis révision commune avant la mise en ligne.',
        'Mise en place d’un système d’autorisations à trois niveaux (propriétaire, membre, visiteur) conforme aux normes de gestion de l’information du MDN.',
        'Rédaction de la procédure opérationnelle normalisée pour les pages des services, les dossiers de bibliothèque et les canaux Teams.',
        'Création d’un rapport Power BI qui réunit, pour le commandement de l’unité, les données de nombreuses feuilles Excel sur les salles de classe et de conférence, et d’une application Power Apps pour le Centre de soutien à l’apprentissage.',
        'Aide au personnel pour la connexion par clé de sécurité, Teams, SharePoint et Outlook.',
      ],
      more: ['/work/cftdc-sharepoint', 'À propos du site SharePoint'],
    },
    {
      key: 'council',
      mark: ['GEORGIAN', 'SEPT', 'DÉC', '2024'],
      org: 'Conseil étudiant de la résidence du Collège Georgian, Barrie',
      role: 'Vice-présidence aux communications (bénévolat)',
      when: 'septembre à décembre 2024',
      points: ['Présidence des réunions hebdomadaires du conseil.', 'Organisation d’activités pour les étudiantes et étudiants en résidence.'],
    },
    {
      key: 'camp',
      mark: ['BRADFORD', 'ÉTÉS', '2023', '2025'],
      org: 'Ville de Bradford West Gwillimbury',
      role: 'Animation de camp de jour',
      when: 'juillet et août, de 2023 à 2025',
      points: ['Animation de groupes de 30 enfants ou plus, âgés de 4 à 8 ans, trois étés de suite.', 'Compte rendu quotidien aux parents.'],
    },
  ],

  schools: [
    {
      key: 'lakehead',
      mark: ['LAKEHEAD', 'SEPT', '2024', '2028'],
      school: 'Université Lakehead, Barrie',
      when: 'septembre 2024 à avril 2028 (prévu)',
      text: 'Baccalauréat spécialisé en informatique, troisième année en cours.',
    },
    {
      key: 'georgian',
      mark: ['GEORGIAN', 'DEPUIS', 'SEPT', '2024'],
      school: 'Collège Georgian, Barrie',
      when: 'depuis septembre 2024',
      text: 'Diplôme collégial en programmation informatique, mené de front avec le baccalauréat.',
    },
    {
      key: 'renaissance',
      mark: ['AURORA', '2020', '2024'],
      school: 'École secondaire catholique Renaissance, Aurora',
      lang: 'fr',
      when: '2020 à 2024',
      text: 'Diplôme d’études secondaires de l’Ontario, en français.',
    },
  ],
  education: {
    lead: 'Un baccalauréat et un diplôme collégial en même temps : à Lakehead, la science; à Georgian, le métier.',
    marks: 'Notes',
    marksText: 'Dans les cours les plus proches du travail que je veux faire.',
    grades: [
      ['Fondements de la programmation', 97],
      ['Bases de données relationnelles', 92],
      ['Programmation côté serveur avec ASP.NET', 87],
      ['Cadriciels JavaScript', 85],
      ['Notions de base en réseautique', 85],
      ['Java', 84],
      ['Structures de données', 80],
    ],
    studied: 'Cours',
    courses: [
      ['Bases de données', 'MySQL, PostgreSQL et NoSQL'],
      ['Structures de données', 'Et les algorithmes qui vont avec'],
      ['Programmation orientée objet', 'C# et Java'],
      ['Développement Web', 'React, TypeScript, Express et la pile MERN'],
      ['Analyse de systèmes', 'Avec la gestion de projet'],
      ['Cette année', 'Génie logiciel, architecture des ordinateurs, introduction à la science des données'],
    ],
    besides: 'En dehors des études',
    others: [
      ['React, The Complete Guide 2025', 'Un cours Udemy complet, terminé'],
      ['AUTOHACK 2.0', 'Participation au hackathon de Honda au Collège Georgian, mars 2026'],
    ],
  },

  skillsPage: {
    lead: 'D’abord, trois compétences qui ne relèvent pas du logiciel. Chacune a sa page, qui montre où je l’ai mise en pratique.',
    tools: 'Outils',
    toolsText: 'Les outils, avec les projets de ce site où je les ai utilisés.',
    seeWork: (name) => `Voir ${name}`,
    seeJob: 'Voir mon parcours',
  },
  skills: [
    {
      slug: 'project-management',
      name: 'Gestion de projet',
      short: 'Demander ce qu’il faut, diviser le travail en parties qu’on peut finir, et les finir.',
      lead: 'Je demande ce qu’il faut, je divise le travail en parties qu’on peut finir et je montre chacune, avant sa mise en ligne, aux personnes à qui elle est destinée.',
      ground: 'lemon',
      proof: [
        {
          project: 'cftdc-sharepoint',
          title: 'Un site modernisé avec chaque service',
          text: 'À la BFC Borden, j’ai rencontré chaque service environ trois fois pour recueillir ses exigences, j’ai créé ses pages, puis nous les avons révisées ensemble avant leur mise en ligne. Tout le travail devait tenir dans un seul stage de 397,5 heures.',
        },
        {
          project: 'thepmui',
          title: 'Douze jalons',
          text: 'J’ai mené ThePMUI d’un cahier des charges jusqu’au douzième jalon. J’ai tenu une liste des risques et un registre de chaque décision et de ce que j’ai écarté.',
        },
        {
          project: 'stem-marketplace',
          title: 'Les exigences avant le code',
          text: 'Dans un cours de génie logiciel, une équipe de cinq personnes a rédigé les exigences et le plan de projet d’un marché en ligne de matériel de cours, puis s’est réparti la réalisation.',
        },
        {
          mark: ['BARRIE', '2024', '2028'],
          to: '/education',
          title: 'Dans mes études aussi',
          text: 'L’analyse de systèmes et la gestion de projet font partie de mon baccalauréat et de mon diplôme collégial.',
        },
      ],
    },
    {
      slug: 'leadership',
      name: 'Leadership',
      short: 'Animer la réunion, veiller sur le groupe et laisser des consignes que d’autres peuvent suivre.',
      lead: 'J’ai animé des réunions, veillé sur des groupes et laissé des consignes qu’on peut suivre sans moi.',
      ground: 'pink',
      proof: [
        {
          mark: ['GEORGIAN', 'SEPT', 'DÉC', '2024'],
          to: '/experience',
          title: 'Présider un conseil chaque semaine',
          text: 'À la vice-présidence aux communications du conseil étudiant de la résidence, j’ai présidé les réunions hebdomadaires et organisé des activités pour les étudiantes et étudiants qui y vivent.',
        },
        {
          mark: ['BRADFORD', 'ÉTÉS', '2023', '2025'],
          to: '/experience',
          title: 'Trente enfants et leurs parents',
          text: 'Pendant trois étés, j’ai animé des groupes de 30 enfants ou plus, âgés de 4 à 8 ans, et j’ai raconté aux parents, chaque jour, comment ça s’était passé.',
        },
        {
          project: 'cftdc-sharepoint',
          title: 'Une procédure qui reste après mon départ',
          text: 'J’ai rédigé la procédure opérationnelle normalisée pour les pages des services, les dossiers de bibliothèque et les canaux Teams de l’unité, et j’ai aidé le personnel avec Teams, SharePoint et Outlook.',
        },
      ],
    },
    {
      slug: 'entrepreneurship',
      name: 'Entrepreneuriat',
      short: 'Lancer une entreprise, établir ses prix et bâtir ce dont elle a besoin.',
      lead: 'J’ai lancé deux petites entreprises, établi leurs prix et créé un site pour chacune.',
      ground: 'peach',
      proof: [
        {
          project: 'postscripts',
          title: 'Une entreprise à moi',
          text: 'PostScripts crée des sites Web pour les petites entreprises de Bradford et du comté de Simcoe. J’ai défini l’offre et conçu la marque, et je gère le serveur qui héberge les sites.',
        },
        {
          project: 'lawn-guy',
          title: 'Propriétaire et responsable du développement',
          text: 'The Lawn Guy est ma propre entreprise d’entretien de pelouse à Bradford. J’ai défini les services et programmé le site, par lequel je reçois les demandes de soumission.',
        },
        {
          project: 'grocery-brand',
          title: 'Une marque et une grille de prix',
          text: 'Avec deux autres personnes, j’ai déterminé à qui s’adresse une application pour économiser à l’épicerie, ce qu’elle promet et ce qu’elle coûte, avec un rabais étudiant.',
        },
      ],
    },
  ],
  tools: [
    ['Langages', 'TypeScript, JavaScript, SQL, Java, C#, Python, Kotlin, HTML, CSS'],
    ['Web et bureau', 'React, Next.js, Node.js, Express, Electron, ASP.NET Core MVC'],
    ['Données', 'PostgreSQL, MySQL, MongoDB, Redis'],
    ['Serveurs', 'Docker, Ubuntu, Oracle Cloud, Caddy, n8n, Git'],
    ['Outils d’IA', 'Claude Code, Cursor, Codex, MCP'],
    ['Microsoft 365', 'SharePoint Online, Power BI, Power Apps, Microsoft Teams, Outlook, Excel, Word'],
  ],

  about: {
    text: [
      'Je suis en troisième année d’informatique à l’Université Lakehead et au Collège Georgian, à Barrie, et j’habite à Bradford, en Ontario.',
      'La plupart de mes projets partent d’un besoin personnel : un planificateur qui lit mes plans de cours, un tableau de bord financier sur mon propre serveur, de la musique sur ma montre, sans téléphone.',
      'Je travaille avec Claude Code : je rédige le cahier des charges, je définis le design, je dirige la réalisation et je teste le résultat.',
      'À l’été 2026, pendant un stage coopératif en TI à la BFC Borden, j’ai modernisé le site SharePoint d’un centre de formation avec les gens qui l’utilisent. En décembre, j’ai lancé PostScripts, qui crée des sites Web pour les petites entreprises près de chez moi.',
      'J’ai fait mes études secondaires en français et je travaille dans les deux langues. Ce site aussi existe dans les deux.',
    ],
    facts: [
      ['Je cherche', 'Un stage coopératif ou un poste en développement logiciel, de mai à août 2027'],
      ['Où', 'Région du Grand Toronto, Barrie ou à distance'],
      ['Langues', 'Français et anglais'],
      ['Filtrage de sécurité', 'Cote de fiabilité du gouvernement du Canada'],
      ['Fin des études', 'Avril 2028'],
    ],
  },

  resume: {
    role: 'En troisième année du baccalauréat en informatique, développement Web et logiciel. Disponible de mai à août 2027 dans la région du Grand Toronto, à Barrie ou à distance.',
    pdf: '/Remy-Post-CV.pdf',
    download: 'Télécharger en PDF',
    projects: 'Projets',
    chosen: ['thepmui', 'thefinanceui', 'theosui', 'course-hub'],
    marks: 'Fondements de la programmation 97 %, Bases de données relationnelles 92 %, Programmation côté serveur avec ASP.NET 87 %, Cadriciels JavaScript 85 %, Notions de base en réseautique 85 %, Java 84 %, Structures de données 80 %.',
    also: [
      ['Soutien informatique', 'Connexion par clé de sécurité, dépannage de Teams, de SharePoint et d’Outlook, Windows et macOS'],
      ['Langues', 'Français et anglais'],
      ['Filtrage de sécurité', 'Cote de fiabilité du gouvernement du Canada'],
    ],
  },

  colophon: {
    lead: 'Chaque projet est un objet modélisé par du code, rendu par lancer de rayons, puis imprimé sur un timbre-poste.',
    made: [
      ['Les objets', 'Quinze scripts Blender et un studio d’éclairage. Chaque objet est rendu 58 fois, pour qu’il puisse tourner et bouger dans votre main.'],
      ['Les pages', 'React et Vite. Chaque page est produite d’avance en HTML, en français et en anglais, pour qu’on puisse la lire avant qu’un script s’exécute.'],
      ['Le papier déchiré', 'Un petit maillage et deux nuanceurs, écrits pour ce site.'],
      ['Les polices', 'Anybody pour les noms, Radio Canada pour le texte.'],
      ['Le serveur', 'Une machine Ubuntu sur Oracle Cloud que je gère moi-même, avec Caddy devant. Chaque envoi (push) sur la branche principale publie le site.'],
      ['L’aide', 'Réalisé avec Claude Code.'],
    ],
    privacy: 'Vie privée',
    privacyText: [
      'Il n’y a ici aucun témoin de connexion et aucun contenu chargé depuis les serveurs d’autres entreprises.',
      'Je compte les visites avec un outil que j’ai écrit, sur ce même serveur : les pages vues, le site d’où vous venez, votre région, votre type d’appareil et de navigateur, et les clics sur les liens. Votre adresse IP sert un instant et n’est jamais conservée, et personne ne peut être reconnu d’un jour à l’autre. Les données sont supprimées après 25 mois. Activez Global Privacy Control dans votre navigateur et vous ne serez pas compté. Régions : IP Geolocation by DB-IP.',
      'Votre navigateur retient le thème que vous avez choisi. Il garde aussi votre carte postale jusqu’à ce que vous fermiez l’onglet. Rien de cela ne m’est envoyé : la carte postale part seulement quand vous l’envoyez avec votre propre appli de courriel.',
    ],
    source: 'Lire le code source sur GitHub',
  },

  lost: { mark: ['REMYPOST.ME', 'AUCUNE', 'PAGE', 'ICI'], name: 'Retour à l’expéditeur', text: 'Il n’y a aucune page à cette adresse.', go: 'Voir les timbres' },
};
