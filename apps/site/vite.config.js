import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

/** Worth having before first paint: the latin faces the sheet is lettered in. */
const PRELOAD_FONTS = [/^anybody-latin-wdth-normal-[\w-]+\.woff2$/, /^radio-canada-latin-wght-normal-[\w-]+\.woff2$/];

/** Preloads them. Vite hashes the files, so find the emitted names in the bundle. */
function preloadFonts() {
  let base = '/';
  return {
    name: 'preload-fonts',
    configResolved(config) {
      base = config.base;
    },
    transformIndexHtml(html, ctx) {
      if (!ctx.bundle) return; // dev server: fonts are served unhashed, nothing to preload
      const files = Object.keys(ctx.bundle).filter((f) => f.startsWith('assets/'));
      return PRELOAD_FONTS.map((pattern) => {
        const file = files.find((f) => pattern.test(f.slice('assets/'.length)));
        if (!file) throw new Error(`preload-fonts: no emitted asset matches ${pattern}`);
        return {
          tag: 'link',
          attrs: { rel: 'preload', as: 'font', type: 'font/woff2', href: base + file, crossorigin: '' },
          injectTo: 'head',
        };
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), preloadFonts()],
  build: { target: 'es2022', assetsInlineLimit: 0, manifest: true },
  assetsInclude: ['**/*.film'],
});
