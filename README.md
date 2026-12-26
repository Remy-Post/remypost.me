# remypost.me

The portfolio of Remy Post, a computer science student and developer in Ontario. The address reads "Remy, post me", so the site is a sheet of postage stamps, one for each project. Each project is an object, modelled in Blender and ray-traced on its stamp's own paper. A stamp opens its case study. With a mouse it can also be torn off the sheet and stuck on a postcard, which becomes an email to Remy.

The site is in English and in Canadian French, in a light and a dark theme. Every page is printed to HTML at build time and reads in full without JavaScript. There is no live 3D: objects that turn and move are frames of a film. The only WebGL is the torn paper, and without it a plain picture is carried instead.

## Pages

| Address | What it is |
| --- | --- |
| `/` | the overview: ten stamps, then experience, education and skills in short, then the postcard |
| `/work` | all fourteen stamps, then the same as a table |
| `/work/<slug>` | one project: its object, large, to turn and press, and the case study |
| `/experience`, `/education` | each job in full; schools, marks and courses |
| `/skills`, `/skills/<slug>` | project management, leadership and entrepreneurship with where each was used, then every tool with where it was used |
| `/about`, `/contact` | who, where and what for; the postcard |
| `/resume` | the résumé, which prints to the PDF beside it |
| `/colophon` | how the site is made, and privacy |
| `/fr`, `/fr/work` ... | the same pages in French |
| anything else | the 404 (`404.html` or `fr/404.html`, with status 404) |

Addresses of earlier versions (`/history`, `/brand`, `/identity`, `/writing`) redirect, both in `deploy/remypost.caddy` and in `apps/site/src/routes.jsx`. `privacy.html` and `terms.html` belong to the Google sign-in of Remy's n8n, not to this site: leave them, and never make a page at `/privacy` or `/terms`.

## Design rules

- **One unit.** `--p` is the distance between two perforations. A stamp is 20p by 25p, a wide one 40p by 25p, and everything printed on it is sized in p, so the holes of neighbours always meet. `--p` is rounded to whole device pixels.
- **A stamp is one colour of paper.** `ground` is the paper and `type` the lettering (`content/stamps.json`). The object is lit on that paper, so its shadow and reflections belong to it. Stamps keep their colours in the dark theme; the page around them changes.
- **A page is one colour too.** Each has its own ground, light and dark, in the tokens at the top of the stylesheet (`light-dark()`).
- **Names fill the measure.** A name is set in Anybody and stretched, by size and by letter width, until each line is as wide as the stamp. Text is Radio Canada.
- **Postal marks carry facts.** A circular date stamp holds the place and dates of a job or school and its waves are the rule above the entry. There are no decorative marks.
- **Motion answers a hand.** The sheet is printed once, on arrival, and date stamps are struck as they scroll in. Everything else waits for a hover, a drag or a press. Reduced motion gets the same results without the travel.
- **Tearing is a bonus.** Whatever it does can be done by tap or keyboard: "Write to me about this" on a case page, or the strip of stamps above the postcard.

## Run, build, preview

```sh
npm install
npm run dev       # Vite dev server
npm run build     # production build into apps/site/dist, one HTML file per page and language
npm run preview   # serve the build
```

The scripts at the root forward to the one workspace, `apps/site`. React 19, React Router 8, Vite 8, plain JavaScript and one plain CSS file. No other runtime dependencies.

## Layout

```
apps/site/
  index.html, prerender.mjs   the template, and the build step that prints every page into it (and the sitemap)
  public/                     favicon, share pictures (og/), résumé PDFs, robots.txt
  src/
    main.jsx, routes.jsx      browser entry and routes; entry-server.jsx renders the same routes for prerender.mjs
    copy.jsx, theme.js        the two languages; the theme switch
    content/en, content/fr    everything the site says: index.js for the pages, work.json for the projects
    content/projects.js       the projects, in order: slug, object, years, links, tools, and how each name is set
    content/stamps.json       each object's paper and ink (the Blender studio reads it too)
    content/frames.json       where each object stands in its picture: written by tools/film.mjs
    pages/, components/       Stamp, Picture (a stamp's object), Stage (a case page's), Pill (the navigation), Write (the postcard),
                              carry.jsx (tearing, the postcard's stamp, the corner card)
    motion/                   springs, the frame loop, films, and the torn paper
    styles/site.css
    assets/film/<object>/     its stills and films; assets/faces/ whole stamps as pictures; assets/shots/ public pages, and screens of apps. All printed, never edited
deploy/                       Caddy config and VM setup script
tools/                        what prints the pictures (below)
```

## Printing the pictures

The objects are Blender 5.2 scripts in `tools/blender/stage/objects/`, photographed by `stage/stage.py`; its docstring says what an object must provide. A film takes about four minutes of a Mac's GPU for each object. `tools/film.mjs` then packs the pictures; it needs `cwebp` (Homebrew, `webp`) and Python with Pillow and NumPy (`tools/layers.py`).

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
$B --background --python tools/blender/stage/stage.py -- <object> proof    # one picture, to look at
$B --background --python tools/blender/stage/stage.py -- <object> strip    # ten small ones: turning, and its action
$B --background --python tools/blender/stage/stage.py -- <object> film     # every frame the site shows
npm run film -- <object>                                                   # pack them into assets/film
```

What is photographed from the finished pages needs the dev server on port 5199 and the installed Chrome:

```sh
npm run dev -- --port 5199
npm run faces     # the postcard's stamps, the share pictures and the shots of public pages; or: npm run faces -- og
npm run resume    # both résumé PDFs
```

The apps without a public address (`content/shots.js`) are not retaken by `faces`: run a local copy with made-up data, and photograph it at 1440 by 900 in its light theme, as WebP at quality 80.

Run `faces` after changing an object, an ink, a name or a line on a stamp, and `resume` after changing a job, a school or a skill. `tools/blender/hd/` has the parts the objects are built from; `tools/blender/build_models.py`, `optimize.sh` and the README there belong to earlier designs.

## Adding a project

1. Add it to `content/projects.js`, and its words to `work.json` in both languages, under the same slug.
2. Fit its name: `node tools/lettering.mjs stamp "Name" 3.2 title "Name" 11` prints the letter width that fills the measure at that size.
3. Give its object a paper and an ink in `content/stamps.json`, write `tools/blender/stage/objects/<object>.py`, and print it as above.

The overview shows the projects in `chosen`. Both sheets are four stamps wide on a desktop and two on a phone, and their last row must be full on each. On the overview the title takes a block of four, then ten stamps (one of them wide) and the blank one fill it. On `/work` the title takes two, then fourteen stamps (two of them wide) and a wide blank one. A wide stamp must start on an odd place in both.

## Deployment

Every push to `main` runs `.github/workflows/deploy.yml`: `npm ci`, `npm run build`, then it sends `apps/site/dist` to the VM over SSH (a forced command there unpacks it into a new release and switches to it) and runs a smoke test. `deploy/remypost.caddy` is the Caddy block: it serves each page from its own file, caches `/assets/*` for a year, redirects old addresses, and answers anything else with a 404 page in the right language. A push does not install it: run `deploy/vm-setup.sh` after changing it. When a change needs both, push first, wait for the deploy to finish, then run the script. The deploy secrets are repository secrets and are not in the repo.
