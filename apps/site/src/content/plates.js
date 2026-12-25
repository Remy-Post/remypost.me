import extents from '../assets/plates/extents.json';

/** The printed plates, by object: `still` is the picture alone (clear ground), `face` the whole stamp with its perforations. */
const files = import.meta.glob('../assets/plates/*.webp', { eager: true, query: '?url', import: 'default' });
export const still = (object) => files[`../assets/plates/${object}.webp`];
export const face = (object) => files[`../assets/plates/${object}-face.webp`];

/** How the live engraving stands on a case page's stage: centred, a little low. */
export const stageView = ({ view }) => ({ ...view, x: 0, y: 0.02, fill: 0.86 });

/**
 * Lays the still over the place where the live engraving will be, at its size, so that one takes over from the other in
 * place. It is the camera's own sum (aim() in press/engraver.js) done for the still and for the stage: `--by-height` and
 * `--by-width` are the still's height as a share of the stage's height and width, and the smaller of the two holds.
 */
export function stillOnStage({ object, stamp }) {
  const { across, tall, deep } = extents[object];
  const { view, wide } = stamp;
  const on = stageView(stamp);
  const aspect = wide ? 1.6 : 0.8;
  const printed = Math.max(tall, across / aspect) / view.fill + deep;
  return {
    '--by-height': (printed / (tall / on.fill + deep * 0.75)).toFixed(3), // the stage is about 3/4 of the picture's height
    '--by-width': (printed / (across / on.fill + deep * 0.5)).toFixed(3),
    aspectRatio: aspect,
    translate: `${((on.x - (view.x ?? 0)) * 100 - 50).toFixed(1)}% ${(-(view.y ?? 0) * 100 - 50).toFixed(1)}%`,
    top: `${50 + on.y * 100}%`,
  };
}
