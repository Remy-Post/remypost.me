import { useSyncExternalStore } from 'react';

/**
 * Light or dark. The script in index.html settles it before the first paint: what the visitor chose, otherwise what their
 * system says, and it follows the system for as long as nothing is chosen. Choosing what the system says already is no
 * choice, and is forgotten.
 */
const root = () => document.documentElement;
const subscribe = (f) => {
  const seen = new MutationObserver(f);
  seen.observe(root(), { attributeFilter: ['data-theme'] });
  return () => seen.disconnect();
};
export const useTheme = () => useSyncExternalStore(subscribe, () => root().dataset.theme, () => 'light');

/** Change to the other one, spreading from the button that was pressed. */
export function switchTheme(button) {
  const next = root().dataset.theme === 'dark' ? 'light' : 'dark';
  const apply = () => window.setTheme(next);
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return apply();
  const b = button.getBoundingClientRect();
  const x = b.left + b.width / 2;
  const y = b.top + b.height / 2;
  const far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  root().dataset.theming = '';
  const change = document.startViewTransition(apply);
  change.ready
    .then(() => root().animate({ clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${far}px at ${x}px ${y}px)`] }, { duration: 400, easing: 'cubic-bezier(0.3, 0, 0.2, 1)', pseudoElement: '::view-transition-new(root)' }))
    .catch(() => {});
  // While it spreads, a picture of the page lies over the button: a second press on it ends the change and turns it back.
  const again = (e) => {
    if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) return;
    change.skipTransition();
    change.finished.finally(() => switchTheme(button));
  };
  document.addEventListener('pointerdown', again, true);
  change.finished.finally(() => {
    delete root().dataset.theming;
    document.removeEventListener('pointerdown', again, true);
  });
}
