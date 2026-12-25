/** The installed Google Chrome over its debugging port, for the tools here that need a page drawn: nothing to install. */
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
/** Where the site is being served: `npm run dev -- --port 5199`, in another terminal. */
export const site = process.env.SITE ?? 'http://localhost:5199';

/** Calls `work({ send, run, open, size, shot })` with a blank page, and closes the browser after it, whatever happens. */
export async function withChrome(work, seconds = 180) {
  const profile = mkdtempSync(join(tmpdir(), 'print-'));
  const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--hide-scrollbars', '--no-first-run', '--use-angle=metal', '--enable-gpu', 'about:blank'], { stdio: 'ignore' });
  const late = setTimeout(() => (console.error(`gave up after ${seconds} s`), chrome.kill(), process.exit(1)), seconds * 1000);
  try {
    let page;
    for (let i = 0; !page && i < 100; i++) {
      await sleep(150);
      try {
        const port = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0];
        page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page');
      } catch {}
    }
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((r) => (ws.onopen = r));
    let id = 0;
    const pending = new Map();
    ws.onmessage = ({ data }) => {
      const m = JSON.parse(data);
      pending.get(m.id)?.(m);
      pending.delete(m.id);
    };
    const send = (method, params = {}) => new Promise((r) => (pending.set(++id, r), ws.send(JSON.stringify({ id, method, params }))));
    /** The value of an expression in the page, awaited. */
    const run = async (expression) => {
      const { result } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
      if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
      return result.result.value;
    };
    /** Go to an address, and wait until `ready`, an expression in the page, is true. */
    const open = async (url, ready = 'true') => {
      await send('Page.navigate', { url });
      for (let i = 0; i < 300; i++) {
        await sleep(150);
        if (await run(`document.readyState === 'complete' && document.fonts.status === 'loaded' && (${ready})`).catch(() => false)) return;
      }
      throw new Error(`${url} was never ready`);
    };
    const size = (width, height, scale = 1) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: scale, mobile: false });
    const media = (features) => send('Emulation.setEmulatedMedia', { features: Object.entries(features).map(([name, value]) => ({ name, value })) });
    const shot = async (params) => Buffer.from((await send('Page.captureScreenshot', params)).result.data, 'base64');
    await send('Page.enable');
    return await work({ send, run, open, size, media, shot, sleep });
  } finally {
    clearTimeout(late);
    chrome.kill();
    await sleep(300);
    rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
  }
}
