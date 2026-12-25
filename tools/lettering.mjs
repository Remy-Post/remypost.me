/**
 * How wide to set a name so that it fills its measure (content/projects.js). With the dev server up on port 5199:
 *
 *   node tools/lettering.mjs stamp "PostScripts" 3.1      a line of a stamp, at a size in perforations
 *   node tools/lettering.mjs title "PostScripts" 11       the name across its own page
 *   node tools/lettering.mjs pane "Work" 9                the title of a sheet
 *   node tools/lettering.mjs card "Remy, post me"         the postcard's name: the number is its `fit`
 *
 * Several may follow each other. Prints the width on the typeface's axis, 50 to 150; a name that does not fit between them
 * is given the size at which it would.
 */
import { site, withChrome } from './chrome.mjs';

const MEASURE = { stamp: 15.8, pane: 35.2, title: 75 };
const jobs = [];
const args = process.argv.slice(2);
while (args.length) {
  const kind = args.shift();
  jobs.push({ kind, text: args.shift(), size: kind === 'card' ? 1 : Number(args.shift()) });
}
await withChrome(async ({ run, open }) => {
  await open(site, `!!document.querySelector('.title')`);
  await run(`(() => {
    const s = document.createElement('span');
    s.style.cssText = 'position:absolute;white-space:nowrap;visibility:hidden;font:800 200px "Anybody Variable";letter-spacing:-0.01em';
    document.body.append(s);
    window.wide = (text, w) => { s.textContent = text; s.style.fontStretch = w + '%'; return s.getBoundingClientRect().width / 200; };
  })()`);
  for (const { kind, text, size } of jobs) {
    const wide = (w) => run(`wide(${JSON.stringify(text)}, ${w})`);
    if (kind === 'card') {
      console.log(`${text}: fit ${((await wide(105)) * 1.005).toFixed(2)}`);
      continue;
    }
    const goal = MEASURE[kind] / size;
    let [lo, hi] = [50, 150];
    if ((await wide(lo)) > goal) console.log(`${text}: too long at ${size}; ${(MEASURE[kind] / (await wide(62))).toFixed(2)} fits at 62`);
    else if ((await wide(hi)) < goal) console.log(`${text}: too short at ${size}; ${(MEASURE[kind] / (await wide(150))).toFixed(2)} fits at 150`);
    else {
      for (let i = 0; i < 12; i++) {
        const w = (lo + hi) / 2;
        if ((await wide(w)) < goal) lo = w;
        else hi = w;
      }
      console.log(`${text}: ['${text}', ${size}, ${lo.toFixed(1)}]`);
    }
  }
});
