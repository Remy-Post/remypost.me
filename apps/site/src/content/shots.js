/** Photographs of finished pages, by project: public addresses only, taken by tools/faces.mjs, which leaves out what the third entry names. */
const files = import.meta.glob('../assets/shots/*.webp', { eager: true, query: '?url', import: 'default' });
const list = {
  postscripts: [
    ['beyond-the-post', 'https://thebeyondpost.demo.postscripts.digital/', '.talk, #built'], // a portrait and a name, and the start of the next part
    ['ssd-entertainment', 'https://ssd.demo.postscripts.digital/', '.name'],
  ],
  'lawn-guy': [['lawn-guy', 'https://lawnguybradford.ca/']],
  earnings: [['earnings', 'https://earnings.academic.remypost.me/']],
};
export const shots = (slug) => (list[slug] ?? []).map(([name, href]) => ({ name, href, src: files[`../assets/shots/${name}.webp`] })).filter((s) => s.src);
