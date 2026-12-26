"""Part the frames of an object into the object and its shadow, for tools/film.mjs:

    python3 tools/layers.py <folder of renders> <folder for the layers>

Each act-*.png and turn-*.png gives <name>.over.png, the object on clear ground, and <name>.under.png, its shadow: black, soft
and a quarter of the size. Drawn one on the other they are the frame again. In one picture the soft shadow costs as much as
the object, or falls into steps. The stills, rest.png and done.png, stay one picture. In all of them a shadow that would run out
of the picture ends softly inside it instead. Needs Pillow and NumPy.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

PART = 4  # the shadow's pixels, in the frame's


def shrink(a):
    h, w = a.shape
    return a.reshape(h // PART, PART, w // PART, PART).mean((1, 3))


def resized(a, side):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((side, side), Image.BILINEAR))


def filled(value, weight):
    """`value` where it has weight, carried on smoothly to where it has none: from ever coarser copies of itself."""
    side = value.shape[0]
    if side < 4:
        return np.full_like(value, (value * weight).sum() / max(weight.sum(), 1e-6))
    half = (side + 1) // 2
    pad = ((0, half * 2 - side),) * 2
    v, w = (np.pad(x, pad, mode='edge').reshape(half, 2, half, 2) for x in (value * weight, weight))
    v, w = v.mean((1, 3)), w.mean((1, 3))
    coarse = filled(np.where(w > 0, v / np.maximum(w, 1e-6), 0), np.minimum(1, w * 4))
    return value * weight + resized(coarse, side) * (1 - weight)


def save(color, alpha, to):
    picture = np.dstack([color, alpha])
    Image.fromarray(np.rint(np.clip(picture, 0, 1) * 255).astype(np.uint8), 'RGBA').save(to, compress_level=1)


def ending(low):
    """What to leave of a shadow so that none reaches the edge: the darker it is along a side, the sooner it starts to go."""
    side = low.shape[0]
    away = (np.arange(side) + 0.5) / side
    at = round(side * 0.06)
    keep = []
    for edge, near in ((low[:, at], away), (low[:, -at - 1], away[::-1])):
        t = np.clip((near - 0.01) / (0.04 + 0.2 * min(1, edge.max() / 0.22)), 0, 1)
        keep.append(t * t * (3 - 2 * t))
    return keep[0] * keep[1]


def part(job):
    source, to = job
    frame = np.asarray(Image.open(source).convert('RGBA'), dtype=np.float32) / 255
    alpha = frame[..., 3]
    paint = frame[..., :3] * alpha[..., None]
    most = paint.max(-1)
    # Only shadow: black that can be seen through, two pixels clear of anything else.
    alone = Image.fromarray(((most < 0.03) & (alpha < 0.95)).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(5))
    alone = np.asarray(alone, dtype=np.float32) / 255
    share = shrink(alone)
    low = filled(np.where(share > 0, shrink(alpha * alone) / np.maximum(share, 1e-6), 0), np.minimum(1, share * 2))
    blur = np.array([1, 4, 6, 4, 1], np.float32) / 16
    for axis in (0, 1):
        padded = np.pad(low, [(2, 2) if a == axis else (0, 0) for a in (0, 1)], mode='edge')
        low = np.apply_along_axis(np.convolve, axis, padded, blur, 'valid')
    low = np.clip(np.rint(low * 255), 0, 250) / 255
    shadow = resized(low, alpha.shape[0])
    over = (alpha - shadow) / (1 - shadow)
    over = np.where(alone > 0, np.maximum(0, over - 0.012), over)  # the grain of the render
    over = np.clip(np.maximum(over, most), 0, 1)
    color = np.where(over[..., None] > 0, paint / np.maximum(over, 1e-6)[..., None], 0)
    name = Path(source).stem
    ends = low * ending(low) * ending(low.T)[:, None]
    if name in ('rest', 'done'):
        whole = over + resized(ends, alpha.shape[0]) * (1 - over)
        color = np.where(whole[..., None] > 0, color * over[..., None] / np.maximum(whole, 1e-6)[..., None], 0)
        save(color, whole, f'{to}/{name}.png')
    else:
        save(color, over, f'{to}/{name}.over.png')
        save(np.zeros((*low.shape, 3)), ends, f'{to}/{name}.under.png')
    # How far the two together are from covering what the frame covers: the mean and the worst, of 255.
    again = 1 - (1 - over) * (1 - shadow)
    return float(np.abs(again - alpha).mean() * 255), float(np.abs(again - alpha).max() * 255)


if __name__ == '__main__':
    source, to = map(Path, sys.argv[1:3])
    to.mkdir(parents=True, exist_ok=True)
    frames = sorted(p for p in source.glob('*.png') if p.name.startswith(('act-', 'turn-')) or p.stem in ('rest', 'done'))
    with ProcessPoolExecutor(6) as pool:
        off = list(pool.map(part, [(str(p), str(to)) for p in frames]))
    print(f'{len(off)} frames, off by {np.mean([m for m, _ in off]):.2f} of 255 on average, {max(w for _, w in off):.0f} at worst')
