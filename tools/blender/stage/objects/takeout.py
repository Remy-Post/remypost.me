"""Meals App: an oyster pail of noodles. Pressed, the chopsticks close on a bite and lift it out, the strands draping from them and swinging to rest.

The noodles are worked out as real strands: they are dropped into the box and pushed apart until none passes through another (`settle`), and the bite
is then carried up through a small simulation of hanging strands (`lift`). Its 31 moments are kept, and act(t) only plays them.
"""
import math
import os
import random
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, hd, part

CAMERA = dict(yaw=22, pitch=17, lens=90)
KEY, FILL, RIM, WORLD = 1.04, 1.5, 0.9, 1.28

FONT = os.path.join(C.HERE, '..', 'fonts', 'Archivo-Wide-600.ttf')

BW, BD = 0.076, 0.060            # the bottom, across and deep
TW, TD = 0.104, 0.088            # the rim
H = 0.086
T = 0.0007                       # the board
RN = 0.00135                     # a noodle's radius
FRAMES = 31

S = {}


# ---------------------------------------------------------------- the box

def half(z):
    k = z / H
    return (BW + (TW - BW) * k) / 2, (BD + (TD - BD) * k) / 2


def bow(z):
    return 0.0011 * math.sin(math.pi * clamp(z / H)) ** 0.8


def front_y(x, z):
    """Where the front wall's face is. The walls belly out a little, as a full box does."""
    w, d = half(z)
    return -(d + bow(z) * max(0.0, math.cos(math.pi / 2 * clamp(abs(x) / w))) ** 0.8)


def side_x(y, z):
    w, d = half(z)
    return w + bow(z) * 0.7 * max(0.0, math.cos(math.pi / 2 * clamp(abs(y) / d))) ** 0.8


def from_grid(name, grid, parent, mats, thick=T, offset=-1.0, closed=False, holes=(), edge=35, even=True):
    """A sheet of board over a grid of points: its thickness, and its cut edge in the colour of the pulp."""
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in row] for row in grid]
    n = len(grid[0])
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for k in range(n if closed else n - 1):
            if (i, k) not in holes:
                j = (k + 1) % n
                bm.faces.new((a[k], a[j], b[j], b[k]))
    ob = C.mesh_object(name, bm, parent)
    m = ob.modifiers.new('Solidify', 'SOLIDIFY')
    m.thickness, m.offset, m.use_even_offset, m.material_offset_rim = thick, offset, even, 1
    ob.modifiers.new('Edges', 'EDGE_SPLIT').split_angle = math.radians(edge)
    for mat in mats:
        ob.data.materials.append(mat)
    return ob


def flap(name, side, theta, outline, parent, mats, curl=0.0, twist=0.0, tuck=None, slot=None):
    """A top flap: it leaves the rim in the wall's own direction, turns over a scored fold, and ends in its cut outline.

    outline(s) is half its width at s from the fold; theta is how far it is opened (90 = straight up); tuck = (s, degrees) is the tongue's own fold.
    """
    (w, d) = half(H)
    out = {'front': Vector((0, -1, 0)), 'back': Vector((0, 1, 0)), 'left': Vector((-1, 0, 0)), 'right': Vector((1, 0, 0))}[side]
    along = Vector((0, 0, 1)).cross(out)
    rim = out * (d if side in ('front', 'back') else w)
    length = outline.length
    ss = sorted({*[length * i / 60 for i in range(61)], *outline.cuts, *([slot[0], slot[0] + slot[1]] if slot else [])})
    us = sorted({*[i / 24 * 2 - 1 for i in range(25)], *([-slot[2], slot[2]] if slot else [])})
    lean = math.atan2(((TD - BD) if side in ('front', 'back') else (TW - BW)) / 2, H)
    a1 = math.radians(theta - 90)
    pos, last, turn, grid = Vector((0, 0)), 0.0, lean, []
    for s in ss:
        k = ease(clamp(s / 0.0032))
        a = lean + (a1 - lean) * k + curl * (s / length) ** 1.5
        if tuck and s > tuck[0]:
            a += math.radians(tuck[1]) * ease(clamp((s - tuck[0]) / 0.002))
        ds = s - last
        pos = pos + Vector((math.sin(a), math.cos(a))) * ds
        last = s
        nrm = Vector((math.cos(a), -math.sin(a)))
        hw = outline(s)
        row = []
        for u in us:
            sag = (0.0011 * (1 - u * u) + twist * u) * (s / length) ** 2
            p = pos + nrm * sag
            row.append(rim + along * (u * hw) + out * p.x + Vector((0, 0, H + p.y)))
        grid.append(row)
    holes = set()
    if slot:
        for i in range(len(ss) - 1):
            for k in range(len(us) - 1):
                if slot[0] - 1e-9 <= ss[i] < slot[0] + slot[1] - 1e-9 and -slot[2] - 1e-9 <= us[k] < slot[2] - 1e-9:
                    holes.add((i, k))
    return from_grid(name, grid, parent, mats, offset=1.0, holes=holes, even=False)


def outline(w0, w1, length, r=0.006, tongue=None):
    """Half widths of a flap: w0 at the fold to w1 at its end with rounded corners; tongue = (from s, half width, corner)."""
    def f(s):
        if tongue and s > tongue[0]:
            q, tw, tr = s - tongue[0], tongue[1], tongue[2]
            left = length - s
            base = w1 - r * 0.5 - (w1 - r * 0.5 - tw) * clamp(q / 0.0022) ** 0.6
            return base - (tr - math.sqrt(max(0, tr * tr - max(0, tr - left) ** 2)))
        end = tongue[0] if tongue else length
        w = w0 + (w1 - w0) * s / end
        left = end - s
        rr = r * 0.5 if tongue else r
        return w - (rr - math.sqrt(max(0, rr * rr - max(0, rr - left) ** 2)))
    f.length = length
    tr = tongue[2] if tongue else r
    f.cuts = [length - tr * (1 - math.sin(i / 24 * math.pi / 2)) for i in range(25)]
    if tongue:
        f.cuts += [tongue[0] + 0.0022 * (i / 16) ** 1.6 for i in range(17)] + [tongue[0] - r * 0.5 * (1 - math.sin(i / 16 * math.pi / 2)) for i in range(17)]
    return f


def gusset(name, s, d, lift, parent, mats):
    """The corner of the sheet, folded flat against the side: from the box's upright edge to a slanting free edge that ends past the middle of the rim."""
    grid = []
    for i in range(49):
        v = 0.012 + 0.980 * i / 48
        z = v * H
        w, dd = half(z)
        reach = 0.02 + 1.13 * v ** 0.92
        row = []
        for k in range(19):
            f = k / 18
            y = d * (dd * 0.988 - reach * dd * f)
            up = lift * ease(clamp(f / 0.10)) + 0.0009 * f ** 4 * math.sin(math.pi * clamp(v * 0.95)) + 0.00012
            row.append((s * (side_x(y, z) + up), y, z))
        grid.append(row)
    ob = from_grid(name, grid, parent, mats, thick=T * 0.9, offset=0.0)
    return ob


def on_front(name, shapes, parent, mat, lift):
    """Print: flat shapes, given in x and z, laid on the front wall."""
    bm = bmesh.new()
    for pts in shapes:
        bm.faces.new([bm.verts.new((x, z, 0)) for x, z in pts])
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return press(name, bm, parent, mat, lift)


def press(name, bm, parent, mat, lift, even=False):
    for _ in range(0 if even else 4):
        long = [e for e in bm.edges if e.calc_length() > 0.0022]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    for v in bm.verts:
        x, z = v.co.x, v.co.y
        v.co = (x, front_y(x, z) - lift, z)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    return C.assign(C.mesh_object(name, bm, parent), mat)


def stroke(pts, w):
    """A line of even width as a closed shape."""
    p = [Vector(q) for q in pts]
    left, right = [], []
    for i, q in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
        n = Vector((-t.y, t.x)) * w / 2
        left.append(tuple(q + n))
        right.append(tuple(q - n))
    cap = lambda q, t, a0: [tuple(q + Vector((math.cos(a0 + k * math.pi / 8), math.sin(a0 + k * math.pi / 8))) * w / 2) for k in range(1, 8)]
    t1 = (p[-1] - p[-2]).normalized()
    t0 = (p[0] - p[1]).normalized()
    end = cap(p[-1], t1, math.atan2(t1.y, t1.x) - math.pi / 2)
    start = cap(p[0], t0, math.atan2(t0.y, t0.x) - math.pi / 2)
    return right + end + left[::-1] + start


def printed(root, ink, white):
    cz, r = 0.0445, 0.0205
    disc = [(r * math.cos(a), cz + r * math.sin(a)) for a in [math.tau * i / 128 for i in range(128)]]
    for name, radii in (('MarkDisc', [r * i / 20 for i in range(1, 21)]), ('MarkRing', [r + 0.0014, r + 0.0022])):
        bm = bmesh.new()
        rings = [[bm.verts.new((q * x / r, cz + q * (z - cz) / r, 0)) for x, z in disc] for q in radii]
        for a, b in zip(rings, rings[1:]):
            for k in range(128):
                bm.faces.new((a[k], a[(k + 1) % 128], b[(k + 1) % 128], b[k]))
        if name == 'MarkDisc':
            c = bm.verts.new((0, cz, 0))
            for k in range(128):
                bm.faces.new((c, rings[0][k], rings[0][(k + 1) % 128]))
        press(name, bm, root, ink, 0.00008, even=True)
    b = 0.0118
    bowl = [(-b, cz - 0.0012), (-b, cz - 0.0024)] + [(b * math.cos(a), cz - 0.0024 + b * 0.92 * math.sin(a)) for a in [math.pi + math.pi * i / 48 for i in range(1, 48)]] + [(b, cz - 0.0024), (b, cz - 0.0012)]
    foot = [(-0.0048, cz - 0.0141), (0.0048, cz - 0.0141), (0.0042, cz - 0.0126), (-0.0042, cz - 0.0126)]
    steam = [stroke([(x + 0.00125 * math.sin(v * math.tau * 0.9), cz + 0.0022 + 0.0098 * v) for v in [i / 24 for i in range(25)]], 0.0015) for x in (-0.0048, 0, 0.0048)]
    on_front('MarkBowl', [bowl], root, white, 0.00016)
    on_front('MarkFoot', [foot], root, white, 0.00016)
    on_front('MarkSteam', steam, root, white, 0.00016)
    cu = C.text_mesh('Word', 'MEALS', 0.0088, FONT)
    cu.data.space_character = 1.12
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(cu.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(cu)
    bm = bmesh.new()
    bm.from_mesh(me)
    for v in bm.verts:
        v.co.y += 0.0125
    bmesh.ops.triangulate(bm, faces=bm.faces)
    press('MarkWord', bm, root, ink, 0.00008)


def box(root, m):
    paper, core, inner = m['paper'], m['core'], m['inner']
    # One sheet, folded: the wall's ring at each height, with a small radius where the board is creased.
    def ring(z, inset=0.0):
        w, d = half(z)
        r, out = 0.0013, []
        for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
            for k in range(5):
                a = (a0 + k / 4) * math.pi / 2
                out.append([sx * (w - inset - r) + r * math.cos(a), sy * (d - inset - r) + r * math.sin(a)])
            nx = (-1, 1) if a0 == 0 else (-1, -1) if a0 == 1 else (1, -1) if a0 == 2 else (1, 1)
            here, there = Vector(out[-1]), Vector((nx[0] * (w - inset - (0 if a0 in (1, 3) else r)), nx[1] * (d - inset - (0 if a0 in (0, 2) else r))))
            for k in range(1, 20):
                p = here.lerp(there, k / 20)
                out.append([p.x, p.y])
        pts = []
        for x, y in out:
            if abs(y) > d - inset - 1e-6:
                y = math.copysign(-front_y(x, z) - inset, y)
            elif abs(x) > w - inset - 1e-6:
                x = math.copysign(side_x(y, z) - inset, x)
            pts.append((x, y, z))
        return pts
    rows = [ring(0.0014, 0.012), ring(0.0010, 0.0022), ring(0.0, 0.0009), ring(0.0004, 0.0002), ring(0.0012)] + [ring(0.0012 + (H - 0.0012) * i / 40) for i in range(1, 41)]
    from_grid('Body', rows, root, [paper, core], closed=True, offset=-1.0)
    for s in (-1, 1):
        gusset(f'Gusset{s}a', s, 1, 0.0008, root, [paper, core])
        gusset(f'Gusset{s}b', s, -1, 0.0017, root, [paper, core])
    w, d = half(H)
    flap('FlapFront', 'front', 171, outline(w - 0.0015, w - 0.0065, 0.036, 0.005, (0.026, 0.025, 0.006)), root, [paper, core], curl=0.06, twist=0.0006, tuck=(0.0285, 16))
    flap('FlapBack', 'back', 101, outline(w - 0.0015, w - 0.0075, 0.038, 0.007), root, [paper, core], curl=0.12, twist=-0.0010, slot=(0.0245, 0.0011, 0.56))
    flap('FlapLeft', 'left', 90, outline(d - 0.0015, d - 0.0085, 0.026, 0.007), root, [paper, core], curl=0.02, twist=0.0008)
    flap('FlapRight', 'right', 89, outline(d - 0.0015, d - 0.0085, 0.026, 0.007), root, [paper, core], curl=0.02, twist=-0.0008)


def handle(root, m):
    """The wire: hooked through both sides, bowed over the top, leaning back."""
    z0 = H * 0.80
    w = half(z0)[0] + 0.0010
    reach, wide = 0.090, w + 0.0070
    lean = math.radians(24)
    pts = [(-w + 0.0075, 0.0040), (-w + 0.0068, 0.0006), (-w + 0.0035, 0.0), (-w - 0.0026, 0.0), (-w - 0.0046, 0.0016)]
    for k in range(25):
        a = math.pi * k / 24
        c, sn = math.cos(a), math.sin(a)
        pts.append((-math.copysign(abs(c) ** 0.72, c) * wide, 0.006 + reach * sn ** 0.86))
    pts += [(-x, z) for x, z in pts[:5][::-1]]
    cu = bpy.data.curves.new('Handle', 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('NURBS')
    sp.points.add(len(pts) - 1)
    for i, (p, (x, z)) in enumerate(zip(sp.points, pts)):
        up = max(0.0, z) if 3 < i < len(pts) - 4 else 0.0
        p.co = (x, math.sin(lean) * up, z0 + (math.cos(lean) * up if up else z), 1)
    sp.use_endpoint_u, sp.order_u = True, 4
    cu.resolution_u, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = 12, 0.00110, 6, True
    C.link(bpy.data.objects.new('Handle', cu), root).data.materials.append(m['wire'])
    for s in (-1, 1):
        hole = C.lathe(f'Hole{s}', [(0, 0), (0.0019, 0), (0.0021, -0.0004)], 32, root)
        hole.rotation_euler = (0, s * math.pi / 2, 0)
        hole.location = (s * (side_x(0, z0) + 0.0037), 0, z0)
        C.assign(hole, m['hole'])


# ---------------------------------------------------------------- the noodles

def pairs(p, reach):
    """Which points are nearer to each other than reach (each pair once)."""
    cell = np.floor(p / reach).astype(np.int64) + 512
    key = (cell[:, 0] << 22) | (cell[:, 1] << 11) | cell[:, 2]
    order = np.argsort(key)
    sk = key[order]
    out_i, out_j = [], []
    for dx in (0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                step = (dx << 22) + (dy << 11) + dz
                if step < 0:
                    continue
                lo, hi = np.searchsorted(sk, key + step, 'left'), np.searchsorted(sk, key + step, 'right')
                n = hi - lo
                i = np.repeat(np.arange(len(p)), n)
                j = order[np.repeat(lo - np.concatenate([[0], np.cumsum(n)[:-1]]), n) + np.arange(n.sum())]
                if step == 0:
                    keep = i < j
                    i, j = i[keep], j[keep]
                out_i.append(i)
                out_j.append(j)
    i, j = np.concatenate(out_i), np.concatenate(out_j)
    keep = ((p[i] - p[j]) ** 2).sum(1) < reach * reach
    return i[keep], j[keep]


def push(move, idx, d):
    for k in range(3):
        move[:, k] += np.bincount(idx, d[:, k], len(move))


def keep_length(x, ls, times=2, pin=None):
    """Neighbours on a strand stay ls apart; pinned points do not move."""
    w = np.ones(x.shape[:2]) if pin is None else np.where(pin, 0.0, 1.0)
    ls = np.broadcast_to(ls if ls.ndim == 2 else ls[:, None], (x.shape[0], x.shape[1] - 1))
    for _ in range(times):
        for odd in (0, 1):
            a, b = x[:, odd:-1:2], x[:, odd + 1::2]
            wa, wb = w[:, odd:-1:2], w[:, odd + 1::2]
            d = b - a
            ln = np.linalg.norm(d, axis=2)
            c = d * ((ln - ls[:, odd::2]) / np.maximum(ln, 1e-9) / np.maximum(wa + wb, 1e-9))[..., None]
            a += c * wa[..., None]
            b -= c * wb[..., None]


def straighten(x, k, pin=None):
    d = (x[:, :-2] + x[:, 2:]) / 2 - x[:, 1:-1]
    if pin is not None:
        d = d * (~pin[:, 1:-1])[..., None]
    x[:, 1:-1] += d * k


def stiffen(x, ls):
    """A strand bends no tighter than a noodle does: points a few apart are held off each other, so it bows and never crumples."""
    for span, least in ((2, 0.985), (3, 0.965), (5, 0.90), (8, 0.74)):
        d = x[:, span:] - x[:, :-span]
        ln = np.linalg.norm(d, axis=2)
        c = d * (np.clip(least * span * ls[:, None] - ln, 0, None) / np.maximum(ln, 1e-9) * 0.22)[..., None]
        x[:, span:] += c
        x[:, :-span] -= c


def bed(x, y):
    """What the strands lie on: the noodles further down, heaped to the middle."""
    r2 = np.clip((x / 0.050) ** 2 + (y / 0.042) ** 2, 0, 1)
    return H - 0.0125 + 0.023 * (1 - r2) ** 0.8


def inside(x):
    """Keep points off the box's walls while they are below the rim, and over the box above it."""
    z = np.clip(x[..., 2], 0, H)
    w = (BW + (TW - BW) * z / H) / 2 - T - RN - 0.0003
    d = (BD + (TD - BD) * z / H) / 2 - T - RN - 0.0003
    x[..., 0] = np.clip(x[..., 0], -w, w)
    x[..., 1] = np.clip(x[..., 1], -d, d)
    low = bed(x[..., 0], x[..., 1]) + RN
    x[..., 2] = np.maximum(x[..., 2], low)


def off_sticks(x, sticks, r=RN):
    """Push points out of the chopsticks (each a line from tip to end, with a radius)."""
    hit = np.zeros(x.shape[:-1], bool)
    for a, b, rs in sticks:
        d = b - a
        u = np.clip(((x - a) @ d) / (d @ d), 0, 1)
        v = x - (a + u[..., None] * d)
        ln = np.linalg.norm(v, axis=-1)
        need = rs + 0.0010 * u + r
        deep = ln < need
        x += np.where(deep, (need - ln) / np.maximum(ln, 1e-9), 0)[..., None] * v
        hit |= deep
    return hit


def wander(rng, start, heading, n, step, tight=70.0):
    """A strand's first path, seen from above: loops that wander and turn back at the walls."""
    x, y = start
    curl, out = rng.uniform(-tight, tight), []
    for _ in range(n):
        out.append((x, y))
        curl += rng.gauss(0, tight * 0.16) - curl * 0.02
        q = (x / 0.043) ** 2 + (y / 0.035) ** 2
        if q > 0.75:                                       # steer home
            home = math.atan2(-y, -x)
            diff = (home - heading + math.pi) % math.tau - math.pi
            curl += math.copysign(60 * (q - 0.75), diff)
        curl = max(-150, min(150, curl))
        heading += curl * step
        x += math.cos(heading) * step
        y += math.sin(heading) * step
    return out


def settle(sticks, held):
    """Drop the strands into the box in small bundles, and let them push each other apart."""
    rng = random.Random(11)
    n, lines, ls = 58, [], []
    count = 0
    while count < 168:
        size = rng.choice((2, 3, 3, 4, 5))
        step = rng.uniform(0.0019, 0.0027)
        a, q = rng.uniform(0, math.tau), rng.uniform(0, 0.9) ** 0.5
        path = wander(rng, (0.040 * q * math.cos(a), 0.032 * q * math.sin(a)), rng.uniform(0, math.tau), n, step)
        p = np.array(path)
        tan = np.gradient(p, axis=0)
        tan /= np.linalg.norm(tan, axis=1)[:, None]
        side = np.stack([-tan[:, 1], tan[:, 0]], 1)
        for k in range(size):
            shift = (k - (size - 1) / 2) * 2.15 * RN * (1 + 0.5 * np.sin(np.arange(n) * rng.uniform(0.06, 0.16) + rng.uniform(0, 6)))
            xy = p + side * shift[:, None]
            z = np.full(n, H + 0.007 + 0.00022 * count) + 0.0012 * np.sin(np.arange(n) * 0.35 + rng.uniform(0, 6))
            lines.append(np.column_stack([xy, z]))
            ls.append(step)
            count += 1
    x, ls = np.array(lines), np.array(ls)
    s, n, _ = x.shape
    flat = x.reshape(-1, 3)
    ids = np.arange(s * n)
    extra = len(held)
    for it in range(180):
        x[..., 2] -= 0.00030 if it < 135 else 0.00012
        if it % 4 == 0:
            every = np.concatenate([flat, held])
            i, j = pairs(every, 2 * RN + 0.0009)
            near = (i < s * n) & (j < s * n) & (i // n == j // n) & (np.abs(i - j) < 3)
            keep = ~near & ((i < s * n) | (j < s * n))
            i, j = i[keep], j[keep]
        for _ in range(2):
            every = np.concatenate([flat, held])
            d = every[j] - every[i]
            ln = np.linalg.norm(d, axis=1)
            c = d * (np.clip(2 * RN - ln, 0, None) / np.maximum(ln, 1e-9) * 0.36)[:, None]
            move = np.zeros((s * n + extra, 3))
            push(move, j, c)
            push(move, i, -c)
            flat += np.clip(move[:s * n], -0.0008, 0.0008)
        stiffen(x, ls)
        keep_length(x, ls, 2)
        off_sticks(x, sticks)
        inside(x)
    return x


# The chopsticks. `grip` is where they are at a moment of the action: the pinch point, their two directions, and how far open they are.
TIP = Vector((-0.0125, -0.0135, H + 0.0245))
AZ = Vector((0.80, -0.60, 0)).normalized()             # toward the hand, which is the visitor's own: to the right and forward
LIFT = Vector((-0.002, 0.001, 0.043))
LENGTH = 0.090
SHUT = 0.0033                                              # from the pinch to a chopstick's own middle, closed on two layers of noodle
RS = 0.0017


def grip(t):
    dip = math.sin(math.pi * part(t, 0.0, 0.22)) * -0.0022
    up = ease(part(t, 0.17, 0.66))
    late = part(t, 0.60, 1.0)
    up += 0.030 * math.sin(math.tau * 1.0 * late) * (1 - late) ** 2
    e = math.radians(48 - 27 * up)
    aim = AZ * math.cos(e) + Vector((0, 0, math.sin(e)))
    side = AZ.cross(Vector((0, 0, 1))).normalized()
    top = side.cross(aim).normalized()
    p = TIP + LIFT * up + Vector((0, 0, dip)) + AZ * 0.004 * math.sin(math.pi * up)
    wide = 0.0040 * (1 - ease(part(t, 0.03, 0.17)))
    return p, aim, side, top, wide


def sticks_at(t):
    """Both chopsticks as (tip, end): they hinge near the hand, so only the tips part."""
    p, aim, side, top, wide = grip(t)
    out = []
    for s in (-1, 1):
        tip = p - aim * 0.0080 + top * s * (SHUT + wide)
        end = p + aim * (LENGTH - 0.0080) + top * s * 0.0052
        out.append((tip, end))
    return out


def as_lines(pair):
    return [(np.array(a), np.array(b), RS) for a, b in pair]


BITE = 11
BN, TAIL = 80, 6                                         # points on a strand of the bite, and how many at each end stay down in the heap


def held_at(t, slots):
    p, aim, side, top, _ = grip(t)
    out = np.empty((BITE, 5, 3))
    for k, (a, c) in enumerate(slots):
        for q in range(5):
            b = (q - 2) * S['bite_step'][k]
            out[k, q] = p + aim * a + top * (c - 0.10 * abs(q - 2) * RN) + side * b
    return out


def contact(x, static, rad, pin):
    """How strands x meet what does not move (points with radii) and each other: near() finds who is close, collide(found) pushes them apart."""
    n = x.shape[1]
    big = rad.max()
    key_of = lambda c: (c[..., 0] << 22) | (c[..., 1] << 11) | c[..., 2]
    cell = RN + big + 0.0012
    ck = key_of(np.floor(static / cell).astype(np.int64) + 512)
    order = np.argsort(ck)
    sk = ck[order]
    around = np.array([(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)])
    flat = x.reshape(-1, 3)
    m = len(flat)
    tri_i, tri_j = np.triu_indices(m, 3)
    same = (tri_i // n == tri_j // n) & (tri_j - tri_i < 3)
    tri_i, tri_j = tri_i[~same], tri_j[~same]
    fp = pin.reshape(-1)

    def near():
        c = np.floor(flat / cell).astype(np.int64) + 512
        k = key_of(c[:, None] + around[None]).ravel()
        lo, hi = np.searchsorted(sk, k, 'left'), np.searchsorted(sk, k, 'right')
        cnt = hi - lo
        i = np.repeat(np.repeat(np.arange(m), 27), cnt)
        j = order[np.repeat(lo - np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt) + np.arange(cnt.sum())]
        ok = np.linalg.norm(flat[i] - static[j], axis=1) < rad[j] + RN + 0.0010
        d = flat[tri_i] - flat[tri_j]
        ok2 = (d * d).sum(1) < (2 * RN + 0.0010) ** 2
        return i[ok], j[ok], tri_i[ok2], tri_j[ok2]

    def collide(found, relax):
        si, sj, bi, bj = found
        move, hits = np.zeros((m, 3)), np.zeros(m)
        d = flat[si] - static[sj]
        ln = np.linalg.norm(d, axis=1)
        deep = np.clip(rad[sj] + RN - ln, 0, None)
        push(move, si, d * (deep / np.maximum(ln, 1e-9) * relax)[:, None])
        hits += np.bincount(si, deep > 0, m)
        d = flat[bj] - flat[bi]
        ln = np.linalg.norm(d, axis=1)
        c = d * (np.clip(2 * RN - ln, 0, None) / np.maximum(ln, 1e-9) * 0.5 * relax)[:, None]
        push(move, bj, c)
        push(move, bi, -c)
        move[fp] = 0
        flat[:] += np.clip(move, -0.0009, 0.0009)
        return hits > 0
    return near, collide


def solid(heap):
    """The heap and its toppings as points with radii."""
    p, r = [heap.reshape(-1, 3)], [np.full(heap.shape[0] * heap.shape[1], RN)]
    if len(S['lumps']):
        p.append(S['lumps'][:, :3])
        r.append(S['lumps'][:, 3])
    return np.concatenate(p), np.concatenate(r)


def drape(heap, over):
    """A few strands lie over the shrimp and tuck them into the heap. over: (x, y, heading, length) of each."""
    rng = random.Random(21)
    n = 34
    x, step = np.empty((len(over), n, 3)), np.array([o[3] / (n - 1) for o in over])
    for k, (cx, cy, head, length) in enumerate(over):
        u = np.linspace(-0.5, 0.5, n) * length
        a = math.radians(head)
        bend = 0.0040 * np.sin(u / length * rng.uniform(4, 7) + rng.uniform(0, 6))
        x[k] = np.column_stack([cx + u * math.cos(a) - bend * math.sin(a), cy + u * math.sin(a) + bend * math.cos(a), np.full(n, H + 0.032 + 0.0032 * k)])
    pin = np.zeros((len(over), n), bool)
    near, collide = contact(x, *solid(heap), pin)
    lines = as_lines(sticks_at(0))
    for it in range(230):
        x[..., 2] -= 0.00030
        if it % 4 == 0:
            found = near()
        for _ in range(2):
            collide(found, 0.5)
        stiffen(x, step)
        keep_length(x, step, 3)
        off_sticks(x, lines)
        inside(x)
    return x


def roots(heap, slots):
    """Where each half of the bite goes down into the heap: its last points, and how long the half is between the pinch and there."""
    rng = random.Random(14)
    pts = heap.reshape(-1, 3)
    p0, p1 = held_at(0, slots), held_at(1, slots)
    tails, longs = np.empty((BITE, 2, TAIL, 3)), np.empty((BITE, 2))
    taken = []
    for k in range(BITE):
        for e, way in enumerate((-1, 1)):
            c = p0[k, 4 if e else 0]
            d = (p0[k, 4] - p0[k, 0]) * way
            for tries in range(400):
                a = math.atan2(d[1], d[0]) + rng.uniform(-1.25, 1.25)
                q = rng.uniform(0.004, 0.017) if (k + e) % 2 else rng.uniform(0.014, 0.033)
                x, y = c[0] + q * math.cos(a), c[1] + q * math.sin(a)
                if (x / 0.041) ** 2 + (y / 0.033) ** 2 > 1:
                    continue
                if any(math.hypot(x - l[0], y - l[1]) < l[3] + 0.0030 for l in S['lumps']):
                    continue
                if tries > 250 or all(math.hypot(x - o[0], y - o[1]) > 0.0052 for o in taken):
                    break
            taken.append((x, y))
            near = pts[np.hypot(pts[:, 0] - x, pts[:, 1] - y) < 0.0030]
            top = near[:, 2].max() if len(near) else H
            out = a + rng.uniform(-1.2, 1.2)
            for i in range(TAIL):                                   # down through the surface, bending under
                f = i / (TAIL - 1)
                tails[k, e, i] = (x + 0.0045 * f * math.cos(out), y + 0.0045 * f * math.sin(out), top + RN * 0.6 - 0.0085 * math.sin(f * math.pi / 2))
            longs[k, e] = np.linalg.norm(p1[k, 4 if e else 0] - tails[k, e, 0]) * rng.choice((1.03, 1.07, 1.12, 1.18, 1.26, 1.36))
    return tails, longs


def lift(heap):
    """Lay the bite over the heap, held at its middle and rooted in it at both ends, then carry it up and keep every frame."""
    rng = random.Random(5)
    slots, mid = S['slots'], BN // 2
    tails, longs = roots(heap, slots)
    step = np.empty((BITE, BN - 1))
    pin = np.zeros((BITE, BN), bool)
    pin[:, mid - 2:mid + 3] = pin[:, :TAIL] = pin[:, -TAIL:] = True
    count = BN - TAIL - (mid + 2)
    x = np.empty((BITE, BN, 3))
    ends = {}
    for k in range(BITE):
        step[k] = S['bite_step'][k]
        for e, way in enumerate((-1, 1)):
            root = tails[k, e] if way > 0 else tails[k, e][::-1]
            at = slice(BN - TAIL, BN) if way > 0 else slice(0, TAIL)
            x[k, at] = ends[k, e] = root
            num = count if way > 0 else mid - 2 - TAIL + 1
            seg = slice(mid + 2, mid + 2 + num) if way > 0 else slice(TAIL - 1, TAIL - 1 + num)
            step[k, seg] = longs[k, e] / num
            c, goal = held_at(0, slots)[k, 4 if e else 0], tails[k, e, 0]
            f = np.linspace(0, 1, num + 1)[:, None]
            line = goal - c
            across = np.array([-line[1], line[0], 0]) / max(1e-6, math.hypot(line[0], line[1])) * rng.choice((-1, 1))
            lo, hi = 0.0, 0.06
            for _ in range(24):                                     # as much of a bow as uses up its length
                amp = (lo + hi) / 2
                way_ = c + line * f + across * amp * np.sin(f * math.pi * 2) * (1 - 0.3 * f) + np.array([0, 0, 0.006 + 0.0007 * k]) * np.sin(f * math.pi)
                if np.linalg.norm(np.diff(way_, axis=0), axis=1).sum() < longs[k, e]:
                    lo = amp
                else:
                    hi = amp
            for q in range(1, num):
                x[k, mid + way * (2 + q)] = way_[q]
    hold = lambda t: held_at(t, slots)

    def fix(x, t):
        x[:, mid - 2:mid + 3] = hold(t)
        for (k, e), root in ends.items():
            x[k, slice(BN - TAIL, BN) if e else slice(0, TAIL)] = root
    fix(x, 0)
    near, collide = contact(x, *solid(heap), pin)

    # lay it down
    lines = as_lines(sticks_at(0))
    for it in range(200):
        x[..., 2] -= 0.00028
        if it % 4 == 0:
            found = near()
        fix(x, 0)
        for _ in range(2):
            collide(found, 0.5)
        straighten(x, 0.10, pin)
        keep_length(x, step, 3, pin)
        off_sticks(x, lines)
        inside(x)
        fix(x, 0)
    # and carry it
    sub, warm = 14, 10
    dt = 1 / 30 / sub
    v = np.zeros_like(x)
    frames = []
    for f in range(-warm, FRAMES + 12):
        if f == 0:
            frames.append(x.copy())
        for q in range(sub):
            t = min(1.0, max(0.0, (f + (q + 1) / sub) / (FRAMES - 1)))
            before = x.copy()
            drag = 26 if f < 0 else 2.0 + 3.5 * ease(part(t, 0.72, 1.0)) if f < FRAMES - 1 else 14
            v *= math.exp(-drag * dt)
            v[..., 2] -= 9.8 * dt
            x += v * dt
            fix(x, t)
            if q % 3 == 0:
                found = near()
            touch = collide(found, 0.6)
            straighten(x, 0.055, pin)
            keep_length(x, step, 5, pin)
            hit = off_sticks(x, as_lines(sticks_at(t)))
            inside(x)
            fix(x, t)
            v = (x - before) / dt
            v[touch.reshape(BITE, BN) | hit] *= 0.72
            speed = np.linalg.norm(v, axis=2, keepdims=True)
            v *= np.minimum(1, 1.6 / np.maximum(speed, 1e-9))
        if f >= 0:
            frames.append(x.copy())
    # Where it all comes to rest, a little later, is where it is at t = 1: the last third of the swing dies into it.
    calm = frames[-1]
    out = []
    for f in range(FRAMES):
        k = ease(part(f / (FRAMES - 1), 0.62, 1.0))
        out.append(frames[f] * (1 - k) + calm * k)
    S['still'] = float(np.linalg.norm(out[-1] - out[-2], axis=2).max())
    return np.array(out)


# ---------------------------------------------------------------- strands to meshes

SIDES, FINE = 10, 3


def smooth_paths(x):
    """Points between the points, on a smooth curve (Catmull-Rom)."""
    p = np.concatenate([2 * x[:, :1] - x[:, 1:2], x, 2 * x[:, -1:] - x[:, -2:-1]], axis=1)
    p0, p1, p2, p3 = p[:, :-3], p[:, 1:-2], p[:, 2:-1], p[:, 3:]
    out = []
    for k in range(FINE):
        t = k / FINE
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    s, n, _ = p1.shape
    q = np.stack(out, 2).reshape(s, n * FINE, 3)
    return np.concatenate([q, x[:, -1:]], axis=1)


def skins(x, thick):
    """Round tubes about the strands: (strands, points, SIDES, 3). thick is each strand's own radius along itself."""
    p = smooth_paths(x)
    s, n, _ = p.shape
    tan = np.gradient(p, axis=1)
    tan /= np.maximum(np.linalg.norm(tan, axis=2, keepdims=True), 1e-9)
    nrm = np.empty_like(p)
    up = np.where(np.abs(tan[:, 0, 2:3]) > 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    nrm[:, 0] = up
    for i in range(n):
        v = nrm[:, max(i - 1, 0)]
        v = v - tan[:, i] * (v * tan[:, i]).sum(1, keepdims=True)
        nrm[:, i] = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    side = np.cross(tan, nrm)
    a = np.arange(SIDES) * math.tau / SIDES
    return p[:, :, None] + (nrm[:, :, None] * np.cos(a)[None, None, :, None] + side[:, :, None] * np.sin(a)[None, None, :, None]) * thick[:, :, None, None]


def thickness(s, n, seed):
    rng = np.random.default_rng(seed)
    q = np.arange((n - 1) * FINE + 1)
    base = RN * rng.uniform(0.93, 1.05, (s, 1)) * (1 + 0.035 * np.sin(q[None] * rng.uniform(0.05, 0.12, (s, 1)) + rng.uniform(0, 6, (s, 1))))
    ends = np.minimum(q, q[::-1]) / 2.0
    return base * np.sqrt(np.clip(1 - (1 - np.clip(ends, 0, 1)) ** 2, 0.03, 1))[None]


def strands(name, x, seed, parent, mat):
    """All strands as one mesh, each with a tint of its own."""
    thick = thickness(x.shape[0], x.shape[1], seed)
    v = skins(x, thick)
    s, n, k, _ = v.shape
    idx = np.arange(s * n * k).reshape(s, n, k)
    a, b = idx[:, :-1], idx[:, 1:]
    faces = np.stack([a, np.roll(a, -1, 2), np.roll(b, -1, 2), b], axis=-1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(s * n * k)
    me.vertices.foreach_set('co', v.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(len(faces)) * 4)
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    me.update(calc_edges=True)
    tint = me.attributes.new('tint', 'FLOAT', 'POINT')
    tint.data.foreach_set('value', np.repeat(np.random.default_rng(seed + 1).uniform(0, 1, s), n * k))
    flow = np.zeros((s, n, k, 3), np.float32)                # its own place along the strand, so that sauce runs on it and not through the air
    flow[..., 0] = np.arange(s)[:, None, None] * 0.137
    flow[..., 1] = (np.arange(n) * 0.0021 / FINE)[None, :, None]
    flow[..., 2] = (np.sin(np.arange(k) * math.tau / k) * RN)[None, None]
    me.attributes.new('flow', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', flow.ravel())
    me.materials.append(mat)
    return C.link(bpy.data.objects.new(name, me), parent), thick


# ---------------------------------------------------------------- materials

def nodes(mat):
    nt = mat.node_tree
    new = lambda kind: nt.nodes.new('ShaderNode' + kind)
    return nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), new


def board():
    """White board with a wax finish: a clear coat whose reflection wavers with the sheet."""
    mat = C.principled('Board', (0.80, 0.785, 0.75), 0.45, Coat_Weight=1.0, Coat_Roughness=0.16, Coat_IOR=1.55, Subsurface_Weight=0.08, Subsurface_Scale=0.002)
    nt, bsdf, new = nodes(mat)
    coord = new('TexCoord')
    wave, fibre, add, bump, rough = new('TexNoise'), new('TexNoise'), new('Math'), new('Bump'), new('MapRange')
    wave.inputs['Scale'].default_value, wave.inputs['Detail'].default_value = 38, 2
    fibre.inputs['Scale'].default_value, fibre.inputs['Detail'].default_value = 900, 6
    add.operation = 'MULTIPLY_ADD'
    add.inputs[1].default_value = 0.035
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.22, 0.0011
    rough.inputs['To Min'].default_value, rough.inputs['To Max'].default_value = 0.13, 0.27
    for n in (wave, fibre):
        nt.links.new(coord.outputs['Object'], n.inputs['Vector'])
    nt.links.new(fibre.outputs['Fac'], add.inputs[0])
    nt.links.new(wave.outputs['Fac'], add.inputs[2])
    nt.links.new(add.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Coat Normal'])
    nt.links.new(wave.outputs['Fac'], rough.inputs['Value'])
    nt.links.new(rough.outputs['Result'], bsdf.inputs['Coat Roughness'])
    return mat


def steel():
    """The handle's wire. Its underside would mirror the paper in the paper's own colour and vanish against it, so it is darker there."""
    mat = C.principled('Wire', (0.74, 0.74, 0.76), 0.22, 1.0)
    nt, bsdf, new = nodes(mat)
    sep, down, ramp = new('SeparateXYZ'), new('MapRange'), new('ValToRGB')
    nt.links.new(new('NewGeometry').outputs['Normal'], sep.inputs[0])
    down.inputs['From Min'].default_value, down.inputs['From Max'].default_value = -0.55, 0.25
    nt.links.new(sep.outputs['Z'], down.inputs['Value'])
    a, b = ramp.color_ramp.elements
    a.color, b.color = (0.15, 0.14, 0.15, 1), (0.74, 0.74, 0.76, 1)
    nt.links.new(down.outputs['Result'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def noodle(name='Noodle', dark=0.62, own=False):
    """Egg noodles in soy and oil: each strand its own shade, sauce gathered in patches, a wet coat over all."""
    mat = C.principled(name, (0.78, 0.42, 0.10), 0.34, Coat_Weight=1.0, Coat_Roughness=0.06, Coat_IOR=1.5, Subsurface_Weight=0.35, Subsurface_Scale=0.0022)
    bsdf_r = (1.0, 0.45, 0.15)
    nt, bsdf, new = nodes(mat)
    bsdf.inputs['Subsurface Radius'].default_value = bsdf_r
    tint, coord, patch, shade, sauce, mix, small, bump = new('Attribute'), new('TexCoord'), new('TexNoise'), new('ValToRGB'), new('ValToRGB'), new('Mix'), new('TexNoise'), new('Bump')
    tint.attribute_name = 'tint'
    patch.inputs['Scale'].default_value, patch.inputs['Detail'].default_value = 110, 4
    small.inputs['Scale'].default_value, small.inputs['Detail'].default_value = 700, 3
    a, b = shade.color_ramp.elements
    a.color, b.color = (0.52, 0.200, 0.024, 1), (0.80, 0.410, 0.080, 1)
    a, b = sauce.color_ramp.elements
    a.position, a.color, b.position, b.color = 0.50, (0, 0, 0, 1), 0.74, (dark, dark, dark, 1)
    mix.data_type = 'RGBA'
    mix.inputs['B'].default_value = (0.30, 0.095, 0.014, 1)
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.10, 0.0003
    nt.links.new(tint.outputs['Fac'], shade.inputs['Fac'])
    where = coord.outputs['Object']
    if own:
        flow = new('Attribute')
        flow.attribute_name = 'flow'
        where = flow.outputs['Vector']
    nt.links.new(where, patch.inputs['Vector'])
    nt.links.new(coord.outputs['Object'], small.inputs['Vector'])
    nt.links.new(patch.outputs['Fac'], sauce.inputs['Fac'])
    nt.links.new(sauce.outputs['Color'], mix.inputs['Factor'])
    color = lambda n, name: next(s for s in n if s.name == name and s.type == 'RGBA')
    mix.inputs['Factor'].default_value = 0
    nt.links.new(shade.outputs['Color'], color(mix.inputs, 'A'))
    color(mix.inputs, 'B').default_value = (0.30, 0.095, 0.014, 1)
    nt.links.new(color(mix.outputs, 'Result'), bsdf.inputs['Base Color'])
    nt.links.new(small.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def ringed(name, skin, flesh, at=0.80):
    """A cut ring of something green or red: skin outside, pale inside, by distance from its middle (object space, radius 1)."""
    mat = C.principled(name, flesh, 0.3, Coat_Weight=0.8, Coat_Roughness=0.08, Subsurface_Weight=0.3, Subsurface_Scale=0.0008)
    nt, bsdf, new = nodes(mat)
    coord, flatten, ln, ramp = new('TexCoord'), new('VectorMath'), new('VectorMath'), new('ValToRGB')
    flatten.operation, ln.operation = 'MULTIPLY', 'LENGTH'
    flatten.inputs[1].default_value = (1, 1, 0)
    a, b = ramp.color_ramp.elements
    a.position, a.color, b.position, b.color = at, (*flesh, 1), 0.97, (*skin, 1)
    nt.links.new(coord.outputs['Object'], flatten.inputs[0])
    nt.links.new(flatten.outputs[0], ln.inputs[0])
    nt.links.new(ln.outputs['Value'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def shrimp_mat():
    """Cooked shrimp: pearl white flesh that shows through, orange bands broken up into mottles, a fine grain, and soy glaze gathered here and there."""
    mat = C.principled('Shrimp', (0.9, 0.5, 0.3), 0.34, Coat_Weight=1.0, Coat_Roughness=0.10, Coat_IOR=1.5, Subsurface_Weight=0.45, Subsurface_Scale=0.0022)
    nt, bsdf, new = nodes(mat)
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.42, 0.22)
    at, coord, ramp = new('Attribute'), new('TexCoord'), new('ValToRGB')
    at.attribute_name = 'band'

    def noise(scale, detail, lo, hi, a, b):
        n, r = new('TexNoise'), new('MapRange')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, detail
        for key, v in zip(('From Min', 'From Max', 'To Min', 'To Max'), (lo, hi, a, b)):
            r.inputs[key].default_value = v
        nt.links.new(coord.outputs['Object'], n.inputs['Vector'])
        nt.links.new(n.outputs['Fac'], r.inputs['Value'])
        return r.outputs['Result']

    def maths(kind, a, b):
        n = new('Math')
        n.operation = kind
        for sock, v in zip(n.inputs, (a, b)):
            nt.links.new(v, sock) if hasattr(v, 'links') else setattr(sock, 'default_value', v)
        return n.outputs[0]
    mottle = maths('ADD', noise(420, 5, 0.3, 0.7, -0.34, 0.34), noise(1500, 3, 0.35, 0.65, -0.13, 0.13))
    stops = ((0.10, (0.92, 0.74, 0.56)), (0.34, (0.91, 0.52, 0.29)), (0.60, (0.86, 0.24, 0.065)), (0.95, (0.60, 0.060, 0.014)))
    for _ in range(2):
        ramp.color_ramp.elements.new(0.5)
    for el, (x, c) in zip(ramp.color_ramp.elements, stops):
        el.position, el.color = x, (*c, 1)
    nt.links.new(maths('ADD', at.outputs['Fac'], mottle), ramp.inputs['Fac'])
    glaze = new('Mix')
    glaze.data_type = 'RGBA'
    sock = lambda side, name: next(q for q in side if q.name == name and q.type == 'RGBA')
    nt.links.new(noise(190, 3, 0.52, 0.72, 0.0, 0.62), glaze.inputs['Factor'])
    nt.links.new(ramp.outputs['Color'], sock(glaze.inputs, 'A'))
    sock(glaze.inputs, 'B').default_value = (0.42, 0.135, 0.022, 1)
    nt.links.new(sock(glaze.outputs, 'Result'), bsdf.inputs['Base Color'])
    bump = new('Bump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.45, 0.0004
    nt.links.new(maths('ADD', noise(900, 4, 0, 1, 0, 0.8), noise(260, 2, 0, 1, 0, 0.9)), bump.inputs['Height'])
    for name in ('Normal', 'Coat Normal'):
        nt.links.new(bump.outputs['Normal'], bsdf.inputs[name])
    nt.links.new(noise(300, 3, 0.3, 0.7, 0.05, 0.24), bsdf.inputs['Coat Roughness'])
    return mat


# ---------------------------------------------------------------- toppings

def shrimp(name, parent, mat, turn=1):
    """A cooked shrimp: a curled body of overlapping plates, thick at the head end, and a tail fan. About 24 mm across, lying in its own XY plane."""
    n, k = 210, 36
    rng = random.Random(name)
    verts, band, faces = [], [], []
    cuts = [0.0]                                    # its plates grow shorter toward the tail, and none is quite like the next
    for i in range(6):
        cuts.append(cuts[-1] + (0.205 - 0.015 * i) * rng.uniform(0.86, 1.14))
    cuts = [c / cuts[-1] for c in cuts]
    high = [rng.uniform(0.7, 1.25) for _ in cuts]
    skew = [rng.uniform(-0.05, 0.05) for _ in cuts]
    for i in range(n + 1):
        t = i / n
        a = math.radians(-35 + 268 * t)
        r = 0.0088 - 0.0014 * t
        c = Vector((r * math.cos(a), r * math.sin(a), 0))
        out = Vector((math.cos(a), math.sin(a), 0))
        body = 0.0046 * (1 - 0.62 * t ** 1.4) * math.sqrt(min(1.0, 1 - (1 - min(1, t / 0.07)) ** 2) + 0.004)
        for q in range(k):
            b = math.tau * q / k
            o, z = math.cos(b), math.sin(b)
            back = 0.5 + 0.5 * o                        # 1 on the back, 0 on the belly
            u = clamp(t + 0.020 * (1 - back) + 0.012 * z * math.sin(i * 0.05))
            j = max(0, min(5, sum(u >= c for c in cuts) - 1))
            seg = (u - cuts[j]) / (cuts[j + 1] - cuts[j])
            soft = ease(clamp(back * 1.6 - 0.1))
            # each plate swells behind its front edge and slips softly under the one before it
            plate = 1 + soft * high[j] * (0.085 * math.sin(math.pi * seg ** 0.55) - 0.060 * math.exp(-(seg / 0.07) ** 2) - 0.045 * math.exp(-((1 - seg) / 0.06) ** 2))
            wobble = 1 + 0.022 * math.sin(3 * b + 9 * t + high[1] * 5) + 0.018 * math.sin(2 * b - 14 * t)
            rad = body * plate * wobble * (1 + 0.10 * back) * (1 - 0.10 * math.exp(-(back / 0.10) ** 2))
            verts.append(c + out * rad * o * 1.05 + Vector((0, 0, 1)) * rad * z * 0.94)
            stripe = math.exp(-((seg - 0.16) / 0.15) ** 2) + 0.7 * math.exp(-((seg - 1.0) / 0.10) ** 2)
            band.append(clamp(0.06 + 0.26 * back + 0.46 * stripe * (0.2 + 0.8 * back) + 0.38 * t ** 4 + skew[j]))
        if i:
            faces += [((i - 1) * k + q, (i - 1) * k + (q + 1) % k, i * k + (q + 1) % k, i * k + q) for q in range(k)]
    faces += [tuple(range(k))[::-1], tuple(range(n * k, (n + 1) * k))]
    # the fan
    a = math.radians(-35 + 268)
    root, fwd, out = Vector((0.0074 * math.cos(a), 0.0074 * math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)), Vector((math.cos(a), math.sin(a), 0))
    for blade, (ang, size, lift_) in enumerate(((-0.58, 0.92, 0.0004), (0.55, 0.95, -0.0003), (-0.27, 1.06, -0.0006), (0.25, 1.0, 0.0008), (-0.01, 0.80, 0.0002))):
        base, m_, w_ = len(verts), 22, 21
        for i in range(m_ + 1):
            t = i / m_
            a2 = ang * (1 + 0.22 * t) + 0.05 * math.sin(blade * 2.1)
            d = fwd * math.cos(a2) + out * math.sin(a2)
            s = Vector((0, 0, 1)).cross(d)
            w = 0.00185 * size * (math.sin(math.pi * min(1, 0.13 + 0.80 * t ** 0.9)) ** 0.62) + 0.00015
            for q in range(w_):
                g = q / (w_ - 1) * 2 - 1
                ragged = 1 + 0.05 * math.sin(q * 2.3 + blade) * t ** 4 - 0.10 * g * g * t ** 3
                rib = 0.00030 * math.exp(-(g / 0.13) ** 2) + 0.00005 * math.cos(g * 21)     # a stiff middle, and rays
                cup = 0.00065 * g * g * math.sin(math.pi * t)
                p = root - d * 0.0016 + d * 0.0102 * size * t * ragged + s * w * g
                verts.append(p + Vector((0, 0, 1)) * (lift_ * t + (rib + cup) * (1 - 0.6 * t) + 0.0014 * ang * t * t))
                band.append(clamp(0.92 - 0.42 * t + 0.30 * t ** 6 + 0.12 * abs(g)))
            if i:
                faces += [(base + (i - 1) * w_ + q, base + (i - 1) * w_ + q + 1, base + i * w_ + q + 1, base + i * w_ + q) for q in range(w_ - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.attributes.new('band', 'FLOAT', 'POINT').data.foreach_set('value', band)
    me.materials.append(mat)
    ob = C.link(bpy.data.objects.new(name, me), parent)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return ob


def ground(heap, x, y, r):
    """The heap's top about a place, and how it slopes."""
    p = heap.reshape(-1, 3)
    d = np.hypot(p[:, 0] - x, p[:, 1] - y)
    near = p[d < r]
    tops = []
    for dx, dy in ((r * 0.6, 0), (-r * 0.6, 0), (0, r * 0.6), (0, -r * 0.6)):
        q = near[np.hypot(near[:, 0] - x - dx, near[:, 1] - y - dy) < r * 0.6]
        tops.append(np.sort(q[:, 2])[-3:].mean() if len(q) > 3 else H)
    slope = Vector((-(tops[0] - tops[1]) / (1.2 * r), -(tops[2] - tops[3]) / (1.2 * r), 1)).normalized()
    return float(np.mean(tops)) + RN, slope


def toppings(root, heap, m):
    rng = random.Random(3)
    lumps = []

    def place(ob, x, y, r, rise, spin, lean=0.0, scale=None, face=None):
        z, nrm = ground(heap, x, y, r)
        q = nrm.to_track_quat('Z', 'Y') @ Matrix.Rotation(spin, 3, 'Z').to_quaternion() @ Matrix.Rotation(lean, 3, 'X').to_quaternion()
        if face is not None:                              # stood up in the heap, to be seen from the front
            q = Matrix.Rotation(face[1], 3, 'Z').to_quaternion() @ Matrix.Rotation(face[0], 3, 'X').to_quaternion() @ Matrix.Rotation(spin, 3, 'Z').to_quaternion()
        ob.rotation_mode = 'QUATERNION'
        ob.rotation_quaternion = q
        ob.location = (x, y, z + rise)
        if scale:
            ob.scale = scale
        return z + rise
    for i, (x, y, spin, tip, yaw, rise) in enumerate(((0.0285, -0.0120, -112, 48, -8, -0.0010), (-0.0310, 0.0110, -140, 50, -28, -0.0006), (0.0215, 0.0220, 20, 42, 10, -0.0040))):
        ob = shrimp(f'Shrimp{i}', root, m['shrimp'])
        z = place(ob, x, y, 0.010, rise, math.radians(spin), scale=(1.18, 1.18, 1.18), face=(math.radians(tip), math.radians(yaw)))
        for a in range(12):
            p = ob.rotation_quaternion @ Vector((0.0098 * math.cos(math.radians(-35 + 268 * a / 11)), 0.0098 * math.sin(math.radians(-35 + 268 * a / 11)), 0))
            lumps.append((x + p.x, y + p.y, z + p.z, 0.0050 - 0.0022 * a / 11))
    spots = [(0.008, -0.024), (0.012, -0.0205), (0.0045, -0.0195), (-0.030, -0.012), (-0.034, -0.006), (0.004, 0.018), (-0.008, 0.024), (0.0395, 0.0015), (0.012, 0.026), (0.0175, -0.0030), (-0.018, 0.021), (-0.028, -0.021), (0.0330, -0.0290)]
    for i, (x, y) in enumerate(spots):                   # scallion, cut across and on the slant
        tall = rng.choice((0.5, 0.7, 1.0, 1.6))
        r = rng.uniform(0.0024, 0.0033)
        ob = C.lathe(f'Scallion{i}', [(0.70, -tall / 2), (0.76, -tall / 2 - 0.04), (0.95, -tall / 2 - 0.04), (1.0, -tall / 2 + 0.03), (1.0, tall / 2 - 0.03), (0.95, tall / 2 + 0.04), (0.76, tall / 2 + 0.04), (0.70, tall / 2), (0.70, -tall / 2)], 40, root)
        for v in ob.data.vertices:                       # never quite round
            v.co.x *= 1 + 0.05 * math.sin(3 * math.atan2(v.co.y, v.co.x) + i)
            v.co.z += 0.22 * v.co.x * (tall > 0.9)
        C.assign(ob, m['scallion' if i % 3 else 'scallion_pale'])
        z = place(ob, x, y, 0.004, 0.0008 + tall * r * 0.25, rng.uniform(0, 6), rng.uniform(-0.7, 0.7), (r, r * rng.uniform(0.78, 1), r))
        lumps.append((x, y, z, 0.0026))
    for i, (x, y) in enumerate(((0.0155, -0.0275), (-0.0235, -0.0265), (0.0015, 0.0085), (0.0405, -0.0260), (-0.0385, 0.0030))):   # red chilli
        r = rng.uniform(0.0027, 0.0034)
        ob = C.lathe(f'Chilli{i}', [(0.74, -0.22), (0.80, -0.27), (0.94, -0.27), (1.0, -0.20), (1.0, 0.20), (0.94, 0.27), (0.80, 0.27), (0.74, 0.22), (0.74, -0.22)], 40, root)
        C.assign(ob, m['chilli'])
        z = place(ob, x, y, 0.004, 0.0010, rng.uniform(0, 6), rng.uniform(-0.6, 0.6), (r, r * 0.86, r))
        lumps.append((x, y, z, 0.0026))
    # sesame
    bm = bmesh.new()
    p = heap.reshape(-1, 3)
    for _ in range(95):
        a, q = rng.uniform(0, math.tau), rng.uniform(0, 0.92) ** 0.5
        x, y = 0.043 * q * math.cos(a), 0.035 * q * math.sin(a)
        d = np.hypot(p[:, 0] - x, p[:, 1] - y)
        near = p[d < 0.0018]
        if not len(near):
            continue
        top = near[near[:, 2].argmax()]
        at = Vector(top) + Vector((rng.uniform(-0.3, 0.3) * RN, rng.uniform(-0.3, 0.3) * RN, RN * 1.12))
        turn = Matrix.Translation(at) @ Matrix.Rotation(rng.uniform(0, 6), 4, 'Z') @ Matrix.Rotation(rng.uniform(-0.4, 0.4), 4, 'X')
        made = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        for v in made['verts']:
            k = 1 - 0.34 * v.co.x
            v.co = turn @ Vector((v.co.x * 0.00150, v.co.y * 0.00088 * k, v.co.z * 0.00050 * k))
    C.assign(C.mesh_object('Sesame', bm, root), m['sesame'])
    return np.array(lumps)


# ---------------------------------------------------------------- build and act

def build(scene):
    S.clear()
    old = hd('takeout')
    root = C.link(bpy.data.objects.new('takeout', None))
    m = dict(paper=board())
    m['core'] = C.principled('BoardCore', (0.62, 0.585, 0.52), 0.85)
    m['inner'] = m['paper']
    m['ink'] = C.principled('Ink', (0.62, 0.020, 0.018), 0.36, Coat_Weight=0.7, Coat_Roughness=0.16)
    m['white'] = C.principled('Unprinted', (0.80, 0.785, 0.75), 0.45, Coat_Weight=1.0, Coat_Roughness=0.18, Coat_IOR=1.55)
    m['wire'] = steel()
    m['hole'] = C.principled('Hole', (0.02, 0.018, 0.016), 0.9)
    m['noodle'] = noodle()
    m['deep'] = C.principled('NoodleDeep', (0.16, 0.065, 0.014), 0.5)
    m['scallion'] = ringed('Scallion', (0.030, 0.19, 0.022), (0.36, 0.56, 0.13), 0.72)
    m['scallion_pale'] = ringed('ScallionPale', (0.16, 0.42, 0.06), (0.62, 0.74, 0.36), 0.72)
    m['chilli'] = ringed('Chilli', (0.55, 0.008, 0.006), (0.78, 0.09, 0.03), 0.76)
    m['sesame'] = C.principled('Sesame', (0.86, 0.70, 0.44), 0.42, Coat_Weight=0.4)
    m['shrimp'] = shrimp_mat()

    box(root, m)
    printed(root, m['ink'], m['white'])
    handle(root, m)

    # the bed under the strands
    bm = bmesh.new()
    rings = []
    for j in range(16):
        q = j / 15
        ring = []
        for k in range(64):
            a = math.tau * k / 64
            c, s = math.cos(a), math.sin(a)
            e = (abs(c) ** 5 + abs(s) ** 5) ** -0.2
            x, y = 0.0478 * q * c * e, 0.0398 * q * s * e
            ring.append(bm.verts.new((x, y, float(bed(x, y)) - 0.0004)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(64):
            bm.faces.new((a[k], a[(k + 1) % 64], b[(k + 1) % 64], b[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    C.assign(C.mesh_object('Bed', bm, root), m['deep'])

    rng = random.Random(8)
    S['bite_step'] = np.array([rng.uniform(0.00165, 0.00225) for _ in range(BITE)])
    S['slots'] = [(-0.0050 + 0.00285 * (k // 2) + 0.0009 * (k % 2), (-1 if k % 2 else 1) * RN * 0.98) for k in range(BITE)]
    held = held_at(0, S['slots']).reshape(-1, 3)
    heap = settle(as_lines(sticks_at(0)), held)
    strands('Noodles', heap, 1, root, m['noodle'])
    S['lumps'] = toppings(root, heap, m)
    over = [(0.0300, -0.0185, 14, 0.040), (0.0250, -0.0150, 62, 0.034), (0.0350, -0.0110, -58, 0.030), (-0.0300, 0.0050, 24, 0.036), (-0.0345, 0.0100, -50, 0.030), (0.0220, 0.0170, 8, 0.034)]
    top = drape(heap, over)
    strands('Drape', top, 3, root, m['noodle'])
    S['lumps'] = np.concatenate([S['lumps'], np.column_stack([top.reshape(-1, 3), np.full(top.shape[0] * top.shape[1], RN)])])
    S['frames'] = lift(heap)
    print('[takeout] last frame moves', round(S['still'] * 1000, 3), 'mm; heap top', round(float(heap[..., 2].max()) - H, 4))
    S['bite'], S['thick'] = strands('Bite', S['frames'][0], 7, root, noodle('NoodleBite', 0.30, True))

    wood = old.wood('Walnut')
    ramp = next(n for n in wood.node_tree.nodes if n.type == 'VALTORGB').color_ramp.elements
    ramp[0].color, ramp[1].color = (0.075, 0.026, 0.010, 1), (0.26, 0.105, 0.038, 1)
    b = next(n for n in wood.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Coat Weight'].default_value, b.inputs['Coat Roughness'].default_value = 0.3, 0.26
    S['sticks'] = [old.chopstick(f'Chopstick{i}', LENGTH, root, wood) for i in range(2)]
    for ob in S['sticks']:
        ob.rotation_mode = 'QUATERNION'
    act(0)
    return root


def act(t):
    p, aim, side, top, _ = grip(t)
    for ob, (tip, end) in zip(S['sticks'], sticks_at(t)):
        z = (end - tip).normalized()
        x = side
        y = z.cross(x).normalized()
        ob.location = tip
        ob.rotation_quaternion = Matrix((x, y, z)).transposed().to_quaternion()
    at = clamp(t) * (FRAMES - 1)
    i = min(int(at), FRAMES - 2)
    x = S['frames'][i] + (S['frames'][i + 1] - S['frames'][i]) * (at - i)
    me = S['bite'].data
    me.vertices.foreach_set('co', skins(x, S['thick']).ravel())
    me.update()


def spokes(r):
    """Light lying on the ground that only a shine can see: the box's walls lean out, so what the wax on them mirrors is the floor about it."""
    paper = tuple(bpy.data.materials['MatPaper'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3])
    mat = C.principled('MatSheen', paper, 0.9)
    nt, bsdf, new = nodes(mat)
    link = nt.links.new

    def vec(kind, a, b=None):
        n = new('VectorMath')
        n.operation = kind
        link(a, n.inputs[0])
        if b is not None:
            n.inputs[1].default_value = b
        return n
    flat = vec('MULTIPLY', new('TexCoord').outputs['Object'], (1, 1, 0)).outputs[0]
    way = vec('NORMALIZE', flat).outputs[0]
    total = None
    for angle, half, soft, much in SPOKES:                  # degrees from the camera, to its right
        q = math.radians(angle)
        on = new('MapRange')
        on.interpolation_type = 'SMOOTHSTEP'
        for key, v in zip(('From Min', 'From Max', 'To Max'), (math.cos(math.radians(half + soft)), math.cos(math.radians(half)), much)):
            on.inputs[key].default_value = v
        link(vec('DOT_PRODUCT', way, (math.sin(q), -math.cos(q), 0)).outputs['Value'], on.inputs['Value'])
        if total is None:
            total = on.outputs[0]
        else:
            add = new('Math')
            link(total, add.inputs[0])
            link(on.outputs[0], add.inputs[1])
            total = add.outputs[0]
    begin, times = new('MapRange'), new('Math')
    begin.interpolation_type, times.operation = 'SMOOTHSTEP', 'MULTIPLY'
    begin.inputs['From Min'].default_value, begin.inputs['From Max'].default_value = 0.055, 0.160
    link(vec('LENGTH', flat).outputs['Value'], begin.inputs['Value'])
    link(total, times.inputs[0])
    link(begin.outputs[0], times.inputs[1])
    bsdf.inputs['Emission Color'].default_value = (1.0, 0.985, 0.96, 1)
    link(times.outputs[0], bsdf.inputs['Emission Strength'])
    n = 128
    bm = bmesh.new()
    rings = [[bm.verts.new((q * math.cos(k * math.tau / n), q * math.sin(k * math.tau / n), -0.0002)) for k in range(n)] for q in (0.05, 0.2, 14 * r)]
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    ob = C.assign(C.mesh_object('Sheen', bm, smooth=False), mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = ob.visible_transmission = False


SPOKES = ((40, 14, 24, 3.2), (-138, 12, 24, 5.0), (-50, 8, 18, 3.5), (118, 12, 22, 4.5))


def lights(scene, r):
    # The key stands higher and is wider than the studio's: the shadow gathers at the foot of the box, and nothing thin throws a hard line on the noodles.
    f = Vector((0, 0, 0.09))
    key = bpy.data.objects['Key']
    key.location = f + Vector((-1.2 * r, -2.9 * r, 8.7 * r))
    key.rotation_euler = (f - key.location).to_track_quat('-Z', 'Y').to_euler()
    key.data.size = 5.6 * r
    bpy.data.objects['Fill'].data.size = 12 * r
    spokes(r)
    # The wire is too thin to carry the sheen's glare without breaking up at its edge.
    spared = bpy.data.collections.new('NotBySheen')
    spared.objects.link(bpy.data.objects['Handle'])
    bpy.data.objects['Sheen'].light_linking.receiver_collection = spared
    spared.collection_objects[0].light_linking.link_state = 'EXCLUDE'
