/** Print /resume and /fr/resume to the PDFs they offer, with the dev server up on port 5199: node tools/resume.mjs */
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { site, withChrome } from './chrome.mjs';

const to = join(dirname(fileURLToPath(import.meta.url)), '../apps/site/public');
await withChrome(async ({ send, open, run }) => {
  for (const [path, file] of [['/resume', 'Remy-Post-Resume.pdf'], ['/fr/resume', 'Remy-Post-CV.pdf']]) {
    await open(site + path, `!!document.querySelector('.resume')`);
    await run(`document.querySelectorAll('a[href^="/"]').forEach((a) => a.setAttribute('href', 'https://remypost.me' + a.getAttribute('href')))`);
    const { result } = await send('Page.printToPDF', { paperWidth: 8.5, paperHeight: 11, preferCSSPageSize: false, marginTop: 0.55, marginBottom: 0.55, marginLeft: 0.65, marginRight: 0.65, printBackground: false, generateTaggedPDF: true, generateDocumentOutline: true });
    // Chrome signs it as the creator; the same number of bytes says whose it is, so that every offset in the file holds.
    const pdf = Buffer.from(Buffer.from(result.data, 'base64').toString('latin1').replace(/\/Creator \((?:\\.|[^\\)])*\)/, (was) => '/Creator (remypost.me)/Author (Remy Post)'.padEnd(was.length)), 'latin1');
    writeFileSync(join(to, file), pdf);
    console.log(file, `${Math.round(pdf.length / 1024)} KB, ${pdf.toString('latin1').match(/\/Type\s*\/Page\b/g).length} pages`);
  }
});
