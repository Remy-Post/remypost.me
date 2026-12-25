# remypost.me

The portfolio of Remy Post, a computer science student and developer in Ontario. The address reads "Remy, post me", so the site is a sheet of postage stamps: nine projects, one stamp each, and one stamp left blank. Each project's 3D object is drawn as a line engraving in the inks of its stamp. A stamp opens its case study. With a mouse it can also be torn off the sheet and stuck on a postcard, which becomes an email to Remy.

Every page is printed to HTML at build time and reads in full without JavaScript. Without WebGL the engravings are still pictures; everything else is the same.

## Pages

| Address | What it is |
| --- | --- |
| `/` | the sheet, then experience, education and skills (`#record`), then the postcard (`#write`) |
| `/work/<slug>` | one stamp as large as the window, its object live, and the case study |
| anything else | the 404 (`404.html`, with status 404) |

Old addresses (`/work`, `/resume`, `/brand`, `/identity`, `/history`, `/writing`) redirect, both in `deploy/remypost.caddy` and in `apps/site/src/routes.jsx`. `privacy.html` and `terms.html` belong to the Google sign-in of Remy's n8n, not to this site: leave them.

## Design rules

- **One unit.** `--p` is the distance between two perforations. A stamp is 20p by 25p, a wide one 40p by 25p, and everything printed on it is sized in p, so the holes of neighbours always meet. `--p` is rounded to whole device pixels.
- **Two or three inks a stamp.** `ground` (paper), `ink` (lines), `tint` (the light parts), `spot` (one accent) and `type` (lettering). A case page is printed in its stamp's inks. The page itself has four: `--ink`, `--paper`, `--sky` (record), and yellow for the postcard.
- **One left edge.** The lettering of the leftmost stamps, the record and the postcard all start on it (`--wide` in the stylesheet).
- **A stamp says what it is.** Its foot has the project's `what`, two short lines at most on a phone, clear of the object.
- **Names fill the measure.** A name is set in Anybody and stretched, by size and by letter width, until each line is as wide as the stamp. Text is Radio Canada.
- **Postal marks carry facts.** A circular date stamp holds the place and dates of a job or school and its waves are the rule above the entry. There are no decorative marks.
- **Motion answers a hand.** The sheet is printed once, on arrival, and date stamps are struck as they scroll in. Everything else waits: objects respond to hover, drag and click; stamps peel from the corner they are pulled by. Reduced motion gets the same results without the travel.
- **Tearing is a bonus.** Whatever it does can be done by tap or keyboard: "Write to me about this" on a case page, or the strip of stamps above the postcard.

## Run, build, preview

```sh
npm install
npm run dev       # Vite dev server
npm run build     # production build into apps/site/dist, one HTML file per page
npm run preview   # serve the build
npm run plates    # reprint the stills and share pictures (see below)
```

The scripts at the root forward to the one workspace, `apps/site`. React 19, React Router 8, three.js, Vite 8, plain JavaScript and one plain CSS file.

## Layout

```
apps/site/
  index.html, prerender.mjs   the template, and the build step that prints every page into it (and the sitemap)
  public/                     favicon, share pictures (og.jpg, og/<slug>.jpg), résumé PDF, robots.txt
  src/
    main.jsx, routes.jsx      browser entry and routes; entry-server.jsx renders the same routes for prerender.mjs
    content/site.js           everything the site says, and each stamp's inks, lettering and camera
    content/cases.js          the case studies
    pages/                    Home, Project, NotFound
    components/               Stamp, Picture (a stamp's picture), Engraving (a case page's), Postmark,
                              carry.jsx (tearing, the postcard's stamp, the corner card)
    press/                    the engraving press; all of it loads on demand (see below)
    styles/site.css
    assets/models/            <object>.glb
    assets/plates/            <object>.webp (picture alone) and <object>-face.webp (whole stamp): printed, never edited
  press.html                  the plate room, a development page that tools/plates.mjs opens
deploy/                       Caddy config and VM setup script
tools/plates.mjs              prints the stills and share pictures
tools/blender/hd/             Blender scripts that make the models and the studio light
```

## The press

`press/index.js` is the way in and has no three.js in it. The first time a mouse rests on a stamp, or a case page opens, it loads the press (about 175 KB compressed) and that one model. The last three objects used are kept. If the browser takes the graphics chip away, the stills come back and a new press is made, once. It stays with the stills when there is no WebGL 2 on a real graphics chip or the visitor asks to save data. Stamps do not go live on hover under reduced motion.

`engraver.js` draws in two passes. The first lights the object normally and also writes, per pixel, the distance to the nearest engraved line. Lines are slices through the object at rest, so they follow its form and turn with it. The second pass turns light into line width, adds crossed lines in the shadows and contours at edges, and keeps small lettering solid. Lit screens (`SCREENS`, by material name) are printed flat, without lines, so they can be read. One WebGL context serves the whole site and each canvas on the page is a copy of what it drew.

`objects.js` holds each object's own interaction, `paper.js` the torn stamp. Everything draws only while something moves and is in the window.

### Printing the stills

After changing a model, a camera, an ink or a stamp's lettering, start the dev server on port 5199 and print again (about 13 seconds, uses the installed Chrome):

```sh
npm run dev -- --port 5199
npm run plates
```

### Models

Each model has a Blender 5.2 script in `tools/blender/hd/`; the docstring at the top lists its flags.

```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --python tools/blender/hd/<object>.py -- --export
```

An export goes through `gltf-transform optimize` into `apps/site/src/assets/models/<object>.glb`. `studio_env.py` makes `assets/env/studio.hdr`; the site's copy is reduced to 512 x 256. The badge, patches, pennants and keys scripts made objects for an earlier design. `tools/blender/README.md` and `optimize.sh` describe an older set still.

The code finds parts by node name (a missing node is skipped):

- Every model: one root node named after the file, in metres, Y up, front toward +Z, base on the floor.
- `planner`: `sheet_top`. `filebox`: `document`, `folder_1` to `folder_7` (and `folder_N_glass`). `pricetag`: `card`, `card_paper`. `textbooks`: `book_3`, `flask`, `liquid`. `yardsign`: `Sign`, `Grass`. `window`: `screen_base`, `bubble_*`, `tool_card`, `caret`, `Mask`. `watch`: `icon_play`, `icon_pause`, `ring_progress` (uv x runs along the arc), `Crystal`, `Button0`. `cloche`: `DomePivot`. `takeout`: `Chopsticks` and a `lifted` morph target on the noodle meshes.

## Adding a project

1. Add it to `projects` in `content/site.js` and its story to `cases` in `content/cases.js`, under the same slug. `what` is the plain description on the stamp. `lines` is the name on the stamp, one `[text, size in p, letter width in %]` per line: adjust the two numbers until the line is 15.8p wide. `title` is the same for the one-line name on the case page.
2. Add `assets/models/<object>.glb`, and an interaction in `press/objects.js` if it should have one.
3. Print the plates.

The sheet is four stamps wide on a desktop: the title takes a block of four, then nine stamps (two of them wide) and the blank one fill it. A tenth means making another stamp wide or narrow so the last row is full.

## Deployment

Every push to `main` runs `.github/workflows/deploy.yml`: `npm ci`, `npm run build`, then it sends `apps/site/dist` to the VM over SSH (a forced command there unpacks it into a new release and switches to it) and runs a smoke test. `deploy/remypost.caddy` is the Caddy block: it serves `/work/<slug>` from `<slug>.html`, caches `/assets/*` for a year, redirects old addresses, and answers anything else with `404.html`. A push does not install it: run `deploy/vm-setup.sh` after changing it. The deploy secrets are repository secrets and are not in the repo.
