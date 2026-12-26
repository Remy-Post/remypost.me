/**
 * Photographs of finished pages, by project: `[name, address, what to hide, which part a phone shows]`, the last from 0%
 * (its left edge, unless said) to 100%. Those with a public address are taken by tools/faces.mjs. An app without one is a
 * name alone: its picture is taken by hand, from a local copy with made-up data.
 */
const files = import.meta.glob('../assets/shots/*.webp', { eager: true, query: '?url', import: 'default' });
const list = {
  postscripts: [
    ['beyond-the-post', 'https://thebeyondpost.demo.postscripts.digital/', '.talk, #built'], // a portrait and a name, and the start of the next part
    ['ssd-entertainment', 'https://ssd.demo.postscripts.digital/', '.name'],
  ],
  thepmui: [['thepmui-week'], ['thepmui-today']],
  thefinanceui: [['finance-dashboard'], ['finance-transaction']],
  'course-hub': [['course-hub-today', , , '50%'], ['course-hub-facts', , , '50%']],
  crosspost: [['crosspost-overview'], ['crosspost-video', , , '66%']],
  'lawn-guy': [['lawn-guy', 'https://lawnguybradford.ca/']],
  earnings: [['earnings', 'https://earnings.academic.remypost.me/', , '50%']],
  'stem-marketplace': [['marketplace-listings'], ['marketplace-moderation', , , '61%']],
};
export const shots = (slug) => (list[slug] ?? []).map(([name, href, , x]) => ({ name, href, x, src: files[`../assets/shots/${name}.webp`] })).filter((s) => s.src);
