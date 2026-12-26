"""STEM Centre Marketplace: three used course books, priced to sell, and an Erlenmeyer flask on top.
Pressed, the pile fans round like a spiral stair; the flask rides on it, its liquid swirls and settles, and bubbles rise.
"""
import math, random
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from filebox import MM, REG, WIDE, Nodes, Sheet, card, cloth, empty, fade, ground_shadow, only, srgb
from kit import clamp, ease, part, swing

CAMERA = dict(yaw=20, pitch=25, lens=90)
FILL = 1.25

AXIS = (0.052, 0.034)    # the newel of the stair: the flask stands on it
BOOKS = [  # name, length, width, thickness, cloth, yaw at rest, yaw fanned
    ('Calculus', 0.272, 0.212, 0.047, '#1a3479', 3, 15),
    ('Chemistry', 0.254, 0.196, 0.037, '#b3202c', -6, -10),
    ('DataStructures', 0.238, 0.180, 0.030, '#0f5a3c', 7, -35)]
BOARD = 3.0 * MM


# ---------------------------------------------------------------- foil and stickers, drawn flat

class Print(Sheet):
    """A Sheet that can also set type."""

    def text(self, body, size, x, y, font, color, align='CENTER', angle=0.0):
        cu = bpy.data.curves.new('Type', 'FONT')
        cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = body, size, align, 'CENTER', 8
        cu.font = bpy.data.fonts.load(font, check_existing=True)
        ob = C.link(bpy.data.objects.new('Type', cu))
        bpy.context.view_layer.update()
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        ss = 3
        k = self.k * ss
        ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        co = np.array([(v.co.x, v.co.y) for v in me.vertices])
        pts = np.stack([(co[:, 0] * ca - co[:, 1] * sa + x) * k, (y - co[:, 0] * sa - co[:, 1] * ca) * k], 1)
        tri = np.array([t.vertices[:] for t in me.loop_triangles])
        bpy.data.objects.remove(ob)
        x0, y0 = (np.floor(pts.min(0) / ss).astype(int) - 1)
        x1, y1 = (np.ceil(pts.max(0) / ss).astype(int) + 1)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, self.w), min(y1, self.h)
        big = np.zeros(((y1 - y0) * ss, (x1 - x0) * ss), bool)
        for a, b, c in pts[tri] - (x0 * ss, y0 * ss):
            lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
            hi = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1
            yy, xx = np.mgrid[lo[1]:min(hi[1], big.shape[0]), lo[0]:min(hi[0], big.shape[1])] + 0.5
            if not yy.size:
                continue
            e = [(q[0] - p[0]) * (yy - p[1]) - (q[1] - p[1]) * (xx - p[0]) for p, q in ((a, b), (b, c), (c, a))]
            inside = ((e[0] >= -0.01) & (e[1] >= -0.01) & (e[2] >= -0.01)) | ((e[0] <= 0.01) & (e[1] <= 0.01) & (e[2] <= 0.01))
            big[lo[1]:lo[1] + yy.shape[0], lo[0]:lo[0] + yy.shape[1]] |= inside
        a = big.reshape(y1 - y0, ss, x1 - x0, ss).mean((1, 3))[..., None].astype(np.float32)
        c = np.array([int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
        self.px[y0:y1, x0:x1, :3] = self.px[y0:y1, x0:x1, :3] * (1 - a) + c * a

    def mask(self, name):
        """Red: where the foil is. Green: the same, softened, for the depth of the stamping."""
        m = self.px[..., 0]
        soft = m.copy()
        for _ in range(2):
            for ax in (0, 1):
                soft = (np.roll(soft, 1, ax) + soft * 2 + np.roll(soft, -1, ax)) / 4
        out = np.stack([m, soft, m, np.ones_like(m)], 2)
        im = bpy.data.images.new(name, self.w, self.h, alpha=False, float_buffer=True, is_data=True)
        im.pixels.foreach_set(out[::-1].ravel())
        im.pack()
        return im


INK = '#ffffff'


def blank(w, h, ppm=11):
    return Print(w, h, ppm, '#000000')


def hexagon(s, cx, cy, r, line):
    """A benzene ring."""
    pt = lambda q, i: (cx + q * math.sin(math.tau * i / 6), cy - q * math.cos(math.tau * i / 6))
    s.path([pt(r, i) for i in range(7)], line, INK)
    for i in (0, 2, 4):
        s.path([pt(r * 0.76, i + 0.09), pt(r * 0.76, i + 0.91)], line, INK)


def tree(s, cx, cy, w, h, line, dot):
    """A binary tree."""
    rows = [[(cx, cy)], [(cx - w / 4, cy + h / 2), (cx + w / 4, cy + h / 2)], [(cx + (i - 1.5) * w / 4, cy + h) for i in range(4)]]
    for a, b in zip(rows, rows[1:]):
        for i, p in enumerate(b):
            s.path([a[i // 2], p], line, INK)
    for i, row in enumerate(rows):
        for x, y in row:
            s.disc(x, y, dot, INK)
            if i == 1 or dot > 3:
                s.disc(x, y, dot - line, '#000000')
    if dot > 3:
        s.disc(cx, cy, dot * 0.45, INK)


def spine_print(name, L, arc, title, sign):
    """Foil for a spine, L mm long and arc mm round: double bands, the title, its sign at the far end."""
    s = blank(L, arc)
    m = arc / 2
    for x in (12, L - 14.4):
        s.rect(x, 2, 2.4, arc - 4, INK)
        s.rect(x + (4.4 if x < 20 else -3.2), 2, 0.8, arc - 4, INK)
    size = min((arc - 13) * 0.62, 0.60 * L / (len(title) * 0.86))
    s.text(title, size, 25, m, WIDE, INK, 'LEFT')
    x = L - 34
    if sign == 'int':
        s.path([(x + 4.2, m - 10.2), (x + 3.0, m - 11.6), (x + 1.4, m - 11.0), (x + 0.4, m - 8), (x - 0.4, m + 8), (x - 1.4, m + 11.0), (x - 3.0, m + 11.6), (x - 4.2, m + 10.2)], 1.8, INK)
        s.disc(x + 4.0, m - 9.8, 1.5, INK)
        s.disc(x - 4.0, m + 9.8, 1.5, INK)
    elif sign == 'hex':
        hexagon(s, x, m, 8.4, 1.25)
    else:
        tree(s, x, m - 6.6, 17, 13, 1.0, 1.9)
    return s.mask(name + 'SpineFoil')


def cover_print(L, W):
    """The top cover, seen with the spine toward the reader: frame, tree, title."""
    s = blank(L, W)
    s.rect(9, 9, L - 18, W - 27, INK, 2.0, 1.5)
    s.rect(12.2, 12.2, L - 24.4, W - 33.4, INK, 0.8, 0.55)
    tree(s, 62, 30, 78, 48, 1.5, 6.2)
    s.text('DATA', 23, 23, 107, WIDE, INK, 'LEFT')
    s.text('STRUCTURES', 17.2, 23, 132, WIDE, INK, 'LEFT')
    return s.mask('CoverFoil')


def stamped(name, color, foil, uvname):
    """Book cloth with a drawing pressed into it in gold foil, a little rubbed away."""
    faded = tuple(min(1, c * 0.62 + 0.16) for c in color)
    mat = cloth(name, color, 0.66 * MM, worn=faded, contrast=1.05, wear=0.45, wear_radius=1.5 * MM)
    g = Nodes(mat)
    was = {k: g.bsdf.inputs[k].links[0].from_socket for k in ('Base Color', 'Roughness', 'Normal')}
    weave = was['Normal'].node
    # Rubbed cloth: first the dye goes, thread tops before thread hollows; then, at the points, the grey board shows.
    corner = g.node('Attribute', {'attribute_name': 'corner'}).outputs['Fac']
    obj = g.coord()
    patch = g.range(g.noise(obj, 120.0, 5.0, 0.62), 0.34, 0.66, -0.30, 0.30)
    crown = g.range(weave.inputs['Height'].links[0].from_socket, 0.2, 1.0, -0.16, 0.10)
    grit = g.range(g.noise(obj, 900.0, 4.0, 0.7), 0.3, 0.7, -0.12, 0.12)
    rub = g.math('ADD', g.math('ADD', corner, g.math('MULTIPLY', patch, g.range(corner, 0.0, 0.25))), g.math('ADD', crown, grit))
    col = g.mix(g.math('MULTIPLY', g.range(rub, 0.22, 0.62), 0.85), was['Base Color'], faded)
    col = g.mix(g.math('MULTIPLY', g.range(rub, 0.78, 0.98), 0.9), col, srgb('#a08f74'))
    normal = was['Normal']
    if foil:
        tex = g.node('TexImage', {'image': foil, 'interpolation': 'Cubic', 'extension': 'CLIP'}, Vector=g.node('UVMap', {'uv_map': uvname}).outputs[0])
        sep = g.node('SeparateColor', Color=tex.outputs[0])
        rub = g.range(g.noise(obj, 150.0, 8.0, 0.72), 0.30, 0.40, 0.25, 1.0)
        fac = g.math('MULTIPLY', sep.outputs[0], rub)
        g.put(weave.inputs['Strength'], g.range(sep.outputs[1], 0, 1, 0.75, 0.22))
        normal = g.bump(g.math('SUBTRACT', 1.0, sep.outputs[1]), 0.9, 0.35 * MM, normal)
        col = g.mix(fac, col, (0.98, 0.72, 0.32))
        g.out(Metallic=fac, Roughness=g.math('ADD', g.math('MULTIPLY', was['Roughness'], g.math('SUBTRACT', 1.0, fac)), g.math('MULTIPLY', fac, 0.30)))
    g.out(Base_Color=col, Normal=normal, Specular_IOR_Level=0.18)
    return mat


# ---------------------------------------------------------------- a book

def path_of(W, T):
    """The case in section, outside, from the lower fore-edge round the spine to the upper: (y, z, is it spine)."""
    ys, yh = -W / 2 + 7 * MM, -W / 2 + 11.5 * MM
    low = [(W / 2 - 1 * MM - (W - 17.5 * MM) * i / 34, 0.0) for i in range(35)]
    low += [(yh + 4 * MM * math.cos(math.pi * i / 14), 1.5 * MM * 0.5 * (1 - math.cos(math.tau * i / 14))) for i in range(1, 14)]
    arc = []
    n = 44
    for i in range(n + 1):
        a = math.pi * i / n
        c = math.cos(a)
        arc.append((ys - 9 * MM * max(0.0, math.sin(a)) ** 0.62, T / 2 - T / 2 * math.copysign(abs(c) ** 0.86, c)))
    up = [(y, T - z) for y, z in low[::-1]]
    return [(y, z, 0) for y, z in low] + [(y, z, 1) for y, z in arc] + [(y, z, 0) for y, z in up]


def case(name, L, W, T, parent, mats, seed):
    """Boards, French grooves and rounded spine in one cloth. Material 0 is plain, 1 the spine, 2 the upper board."""
    rnd = random.Random(seed)
    outer = path_of(W, T)
    n = len(outer)
    inner = []
    for i, (y, z, sp) in enumerate(outer):
        if not sp:
            inner.append((y, BOARD if z < T / 2 else T - BOARD))
        else:
            (ya, za, _), (yb, zb, _) = outer[max(i - 1, 0)], outer[min(i + 1, n - 1)]
            d = math.hypot(yb - ya, zb - za)
            mid = math.sin(math.pi * clamp(z / T)) ** 0.7
            th = BOARD * (1 - mid) + 1.8 * MM * mid
            inner.append((y + th * (zb - za) / d, z - th * (yb - ya) / d))
    r = 1.0 * MM
    nose = lambda zc, s: [(W / 2 - r + r * math.sin(a), zc - s * r * math.cos(a)) for a in [math.pi / 2 * i / 4 for i in range(1, 5)]]
    lower = nose(r, 1) + [(y, z) for y, z in nose(BOARD - r, -1)][::-1]
    upper = [(y, T - z) for y, z in lower]
    # one closed loop: outside, over the upper fore-edge, back along the inside, round the lower fore-edge
    loop = [(y, z) for y, z, _ in outer] + upper + inner[::-1] + lower[::-1]
    N = len(loop)
    arr = np.array(loop)
    tan = np.roll(arr, -1, 0) - np.roll(arr, 1, 0)
    nor = np.stack([tan[:, 1], -tan[:, 0]], 1) / np.maximum(np.linalg.norm(tan, axis=1), 1e-9)[:, None]
    centre_out = nor[10]  # the lower board's outside must point down
    if centre_out[1] > 0:
        nor = -nor
    s_len = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(arr, axis=0), axis=1))])

    xs = [(L / 2 - r + r * math.sin(a), r * (1 - math.cos(a))) for a in [math.pi / 2 * i / 4 for i in range(5)]][::-1]
    xs += [(L / 2 - r - 0.75 * MM * i, 0) for i in range(1, 10)]
    inside = 46
    x_in = xs[-1][0]
    rows = xs + [(x_in - 2 * x_in * i / inside, 0) for i in range(1, inside)] + [(-x, o) for x, o in xs[::-1]]
    R = 5.5 * MM
    bends = {(sx, up): rnd.uniform(0.5, 1.5) * MM for sx in (-1, 1) for up in (0, 1)}
    worn = {(sx, k): rnd.uniform(0.55, 1.15) if k < 2 else rnd.uniform(0.35, 0.85) for sx in (-1, 1) for k in (0, 1, 2)}
    phase = {sx: rnd.uniform(0, 6) for sx in (-1, 1)}
    bm = bmesh.new()
    weave, stamp = bm.loops.layers.uv.new('UVMap'), bm.loops.layers.uv.new('Stamp')
    layer = bm.verts.layers.float.new('corner')
    grid = []
    for x, off in rows:
        ring = []
        for (y, z), nn in zip(loop, nor):
            y, z, xx = y - nn[0] * off, z - nn[1] * off, x
            dx, dy = abs(x) - (L / 2 - R), y - (W / 2 - R)
            if dx > 0 and dy > 0:
                k = max(dx, dy) / math.hypot(dx, dy)
                xx, y = math.copysign(L / 2 - R + dx * k, x), W / 2 - R + dy * k
                up = z > T / 2
                z += (-1 if up else 1) * bends[(1 if x > 0 else -1, int(up))] * ((dx + dy) / (2 * R)) ** 2
            far = math.hypot(max(0, L / 2 - abs(x)), max(0, W / 2 - y))
            hurt = worn[(1 if x > 0 else -1, int(z > T / 2))]
            soft = hurt * clamp(1 - far / (9 * MM)) ** 1.3
            if y < -W / 2 + 12 * MM:  # head and tail of the spine rub too, here and there, most where the joint folds
                end, a = 1 if x > 0 else -1, z * 1000
                here = 0.5 + 0.32 * math.sin(a * 0.31 + phase[end]) + 0.24 * math.sin(a * 0.83 + 2.1 * phase[end])
                here = here * worn[(end, 2)] + 0.35 * clamp(1 - abs(y + W / 2 - 8 * MM) / (3 * MM)) * worn[(end, 2)]
                soft = max(soft, here * clamp(1 - (L / 2 - abs(x)) / (3.4 * MM)) ** 0.8)
            v = bm.verts.new((xx, y, z))
            v[layer] = soft
            ring.append(v)
        grid.append(ring)
    first, last = len([1 for o in outer if not o[2]]) // 2, len([1 for o in outer if not o[2]]) // 2 + sum(o[2] for o in outer)
    arc0, arc1 = s_len[first], s_len[last - 1]
    for a, (p, q) in enumerate(zip(grid, grid[1:])):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new((p[i], p[j], q[j], q[i]))
            f.smooth = True
            f.material_index = 1 if first <= i < last - 1 else 2 if last <= i < n - 1 else 0
            for lp, (row, col) in zip(f.loops, ((a, i), (a, j), (a + 1, j), (a + 1, i))):
                s = s_len[col] if not (i == N - 1 and col == 0) else s_len[-1] + 1 * MM
                x = rows[row][0]
                lp[weave].uv = (x, s)
                co = lp.vert.co
                lp[stamp].uv = (x / L + 0.5, (s - arc0) / (arc1 - arc0)) if f.material_index != 2 else (co.x / L + 0.5, co.y / W + 0.5)
    for ring, sgn in ((grid[0], 1), (grid[-1], -1)):
        m = n + len(upper)
        within = lambda i: ring[m + n - 1 - i]
        ends = [(ring[i], ring[i + 1], within(i + 1), within(i)) for i in range(n - 1)]
        ends += [(ring[n - 1], *ring[n:m], within(n - 1)), (within(0), *ring[m + n:], ring[0])]
        for q in ends:
            f = bm.faces.new(q if sgn < 0 else q[::-1])
            f.smooth = False
            for lp in f.loops:
                lp[weave].uv = (lp.vert.co.y, lp.vert.co.z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name + 'Case', bm, parent, smooth=False)
    for m in mats:
        ob.data.materials.append(m)
    return ob, (outer, s_len, first, last)


def frays(name, L, W, T, parent, color, seed):
    """A few loose threads where the cloth has given way: at some corners, and at the ends of the spine."""
    rnd = random.Random(seed * 7)
    bm = bmesh.new()
    spots = [(sx * (L / 2 - 1.5 * MM), W / 2 - 1.5 * MM, z, sx, 1) for sx in (-1, 1) for z in (BOARD * 0.5, T - BOARD * 0.5)]
    spots += [(sx * (L / 2 - 0.6 * MM), -W / 2 + 1.2 * MM, T * rnd.choice((0.2, 0.35, 0.7, 0.82)), sx, -0.2) for sx in (-1, 1)]
    for x, y, z, ux, uy in spots:
        for _ in range(rnd.choice((2, 3, 5, 7))):
            p = Vector((x + rnd.uniform(-1.2, 0.2) * ux * MM, y + rnd.uniform(-1.4, 0.2) * uy * MM, z + rnd.uniform(-1.1, 1.1) * MM))
            d = Vector((ux * rnd.uniform(0.3, 1), uy * rnd.uniform(0.2, 1) + rnd.uniform(-0.5, 0.5), rnd.uniform(-0.3, 0.2))).normalized()
            bend = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.9, 0.2))) * 0.30
            n, step, rad = 8, rnd.uniform(1.8, 4.6) * MM / 8, rnd.uniform(0.07, 0.12) * MM
            rings = []
            for i in range(n + 1):
                side = d.cross(Vector((0.3, 0.2, 1))).normalized()
                up = side.cross(d)
                q = rad * (1 - 0.6 * i / n)
                rings.append([bm.verts.new(p + (side * math.cos(math.tau * j / 5) + up * math.sin(math.tau * j / 5)) * q) for j in range(5)])
                p = p + d * step
                d = (d + bend * 0.5).normalized()
            for a, b in zip(rings, rings[1:]):
                for j in range(5):
                    bm.faces.new((a[j], a[(j + 1) % 5], b[(j + 1) % 5], b[j]))
    ob = C.mesh_object(name + 'Frays', bm, parent)
    ob.data.materials.append(C.principled(name + 'Thread', tuple(min(1, c * 0.7 + 0.14) for c in color), 0.85))
    return ob


def pages(name, L, W, T, parent, mat, seed):
    """The block of leaves: every edge a stack of separate, slightly uneven sheets, waved a little where hands have been."""
    rnd = random.Random(seed)
    x0, y0, y1 = L / 2 - 3.6 * MM, -W / 2 + 9 * MM, W / 2 - 3.6 * MM
    z0, z1 = BOARD - 0.05 * MM, T - BOARD + 0.05 * MM
    leaves, z = [], z0
    while z < z1 - 0.2 * MM:
        h = min(rnd.choice((0.34, 0.40, 0.46, 0.58)) * MM, z1 - z)
        leaves.append((z, h, rnd.uniform(0, 0.20) * MM + (0.45 * MM if rnd.random() < 0.05 else 0), rnd.uniform(0, 6)))
        z += h
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    ph = [rnd.uniform(0, 6) for _ in range(4)]
    for face, length in (('tail', y1 - y0), ('fore', 2 * x0), ('head', y1 - y0)):
        nu = int(length / (2.6 * MM))
        grid, vv = [], []
        for k, (z, h, out, p) in enumerate(leaves):
            for frac, push in ((0.03, -0.26), (0.30, 0.0), (0.72, 0.0)):
                row = []
                zz = z + h * frac
                w = 4 * (zz - z0) * (z1 - zz) / (z1 - z0) ** 2
                for i in range(nu + 1):
                    u = i / nu
                    s = u * length
                    wave = w * (0.55 * math.sin(s * 38 + ph[0]) + 0.30 * math.sin(s * 91 + ph[1] + zz * 160) + 0.16 * math.sin(s * 210 + ph[2] - zz * 300)) * MM
                    o = out + push * MM + 0.07 * MM * math.sin(s * 120 + p)
                    hollow = 2.8 * MM * w
                    if face == 'fore':
                        co = (-x0 + s, y1 + o - hollow, zz + wave * math.sin(math.pi * u) ** 0.4)
                    else:
                        sx = -1 if face == 'tail' else 1
                        yy = y0 + s
                        co = (sx * (x0 + o), yy - hollow * u ** 6, zz + wave * math.sin(math.pi * min(1, u * 1.02)) ** 0.4)
                    row.append(bm.verts.new(co))
                grid.append(row)
                vv.append(k + frac)
        for a in range(len(grid) - 1):
            for i in range(nu):
                q = (grid[a][i], grid[a][i + 1], grid[a + 1][i + 1], grid[a + 1][i])
                f = bm.faces.new(q if face != 'tail' else q[::-1])
                for lp, (r, c) in zip(f.loops, ((a, i), (a, i + 1), (a + 1, i + 1), (a + 1, i)) if face != 'tail' else ((a + 1, i), (a + 1, i + 1), (a, i + 1), (a, i))):
                    lp[uv].uv = (c / nu, vv[r])
    ob = C.mesh_object(name + 'Pages', bm, parent, smooth=False)
    ob.data.materials.append(mat)
    return ob


def pages_mat():
    mat = C.principled('PageEdges', (0.84, 0.77, 0.62), 0.86, Specular_IOR_Level=0.2)
    g = Nodes(mat)
    sep = g.node('SeparateXYZ', Vector=g.node('UVMap').outputs[0])
    leaf = g.node('TexWhiteNoise', {'noise_dimensions': '1D'}, W=g.math('FLOOR', sep.outputs[1])).outputs[0]
    sig = g.node('TexWhiteNoise', {'noise_dimensions': '1D'}, W=g.math('FLOOR', g.math('DIVIDE', sep.outputs[1], 9.0))).outputs[0]
    deep = g.range(g.math('PINGPONG', g.math('SUBTRACT', g.math('FRACT', sep.outputs[1]), 0.03), 0.5), 0.0, 0.24)
    obj = g.coord()
    thumb = g.math('MULTIPLY', g.range(g.math('ABSOLUTE', g.math('SUBTRACT', sep.outputs[0], 0.5)), 0.42, 0.10), g.range(g.noise(obj, 45.0, 7.0, 0.65), 0.40, 0.70))
    col = g.mix(leaf, srgb('#dccda9'), srgb('#f6ecd2'))
    col = g.mix(g.math('MULTIPLY', sig, 0.22), col, srgb('#cbb68b'))
    col = g.mix(g.math('MULTIPLY', thumb, 0.35), col, srgb('#8d7858'))
    col = g.mix(g.math('SUBTRACT', 1.0, deep), col, g.mix(0.85, col, srgb('#5a4527')))
    g.out(Base_Color=col)
    return mat


def book(root, spec, z0, foil_top=None):
    name, L, W, T, hexc, *_ = spec
    turn = empty('Turn' + name, root, (*AXIS, z0))
    b = empty(name, turn)
    color = srgb(hexc)
    title, sign = {'Calculus': ('CALCULUS', 'int'), 'Chemistry': ('ORGANIC CHEMISTRY', 'hex'), 'DataStructures': ('DATA STRUCTURES', 'tree')}[name]
    section = path_of(W, T)
    arc = [p for p in section if p[2]]
    round_ = sum(math.dist(p[:2], q[:2]) for p, q in zip(arc, arc[1:])) / MM
    plain = stamped(name + 'Cloth', color, None, None)
    spine = stamped(name + 'SpineCloth', color, spine_print(name, L / MM, round_, title, sign), 'Stamp')
    top = stamped(name + 'TopCloth', color, foil_top, 'Stamp') if foil_top else plain
    seed = sum(map(ord, name))
    ob, sec = case(name, L, W, T, b, (plain, spine, top), seed)
    frays(name, L, W, T, b, color, seed)
    pages(name, L, W, T, b, bpy.data.materials.get('PageEdges') or pages_mat(), seed)
    # Headbands: silk wound in two colours over a cord, at both ends of the spine.
    hb = C.principled('Headband', (0.8, 0.75, 0.6), 0.55)
    if not hb.get('done'):
        g = Nodes(hb)
        sep = g.node('SeparateXYZ', Vector=g.coord())
        g.out(Base_Color=g.mix(g.math('GREATER_THAN', g.math('FRACT', g.math('MULTIPLY', sep.outputs[2], 1 / (1.7 * MM))), 0.5), srgb('#c8322a'), srgb('#f3e4c0')))
        hb['done'] = 1
    for sx in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=1.7 * MM, radius2=1.7 * MM, depth=T - 2 * BOARD, segments=20)
        h = C.mesh_object(name + 'Headband', bm, b)
        h.location = (sx * (L / 2 - 3.0 * MM), -W / 2 + 7.6 * MM, T / 2)
        h.data.materials.append(hb)
    # Written about the axis of the stair, so that a turn of `turn` swings the book around it.
    b.location = (-AXIS[0], -AXIS[1], 0)
    return b, sec


def on_spine(sec, s, lift):
    """A point and the outward direction on the round of a spine, s metres along it from the middle."""
    outer, s_len, first, last = sec
    pts = [(outer[i][0], outer[i][1], s_len[i]) for i in range(first, last)]
    at = (pts[0][2] + pts[-1][2]) / 2 + s
    for (ya, za, a), (yb, zb, b) in zip(pts, pts[1:]):
        if a <= at <= b:
            k = (at - a) / (b - a)
            d = math.hypot(yb - ya, zb - za)
            n = (-(zb - za) / d, (yb - ya) / d)
            return ya + (yb - ya) * k + n[0] * lift, za + (zb - za) * k + n[1] * lift


def sticker(name, parent, price, R, place, paper, ink, turn=0.0):
    """A round price sticker: printed paper laid on a surface by place(x, y, lift) -> point."""
    s = Print(2 * R / MM, 2 * R / MM, 26, paper)
    c = R / MM
    s.disc(c, c, c * 0.90, ink)
    s.disc(c, c, c * 0.865, paper)
    s.text('$' + price, c * 0.96, c, c * 1.08, WIDE, ink)
    for dx in (-0.006, 0.006):  # a little bolder than the font
        s.text('STEM Centre', c * 0.235, c * (1 + dx), c * 0.485, REG, ink)
    for i in range(3):
        s.disc(c + (i - 1) * c * 0.16, c * 1.64, c * 0.046, ink)
    im = s.image(name + 'Print')
    mat = C.principled(name + 'Paper', (1, 1, 1), 0.72, Specular_IOR_Level=0.12)
    g = Nodes(mat)
    fib = g.noise(g.coord(), 500.0, 5.0, 0.7)
    g.out(Base_Color=g.node('TexImage', {'image': im, 'interpolation': 'Cubic'}, Vector=g.node('UVMap').outputs[0]).outputs[0], Normal=g.bump(fib, 0.08, 0.08 * MM))
    back = C.principled('StickerBack', (0.85, 0.84, 0.8), 0.7)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    nr, na = 14, 96
    ca, sa = math.cos(turn), math.sin(turn)

    def at(r, a):
        x, y = r * math.cos(a), r * math.sin(a)
        curl = max(0.0, (x * 0.72 - y * 0.69) / R - 0.55)  # one edge has started to lift
        px, py, pz = place(x * ca - y * sa, x * sa + y * ca, 0.14 * MM + 5.0 * MM * curl ** 2)
        return bm.verts.new((px, py, pz)), (0.5 + x / R / 2, 0.5 + y / R / 2)
    mid = at(0, 0)
    rings = [[at(R * (i + 1) / nr, math.tau * j / na) for j in range(na)] for i in range(nr)]
    for j in range(na):
        k = (j + 1) % na
        faces = [(mid, rings[0][j], rings[0][k])] + [(p[j], q[j], q[k], p[k]) for p, q in zip(rings, rings[1:])]
        for f in faces:
            face = bm.faces.new([v for v, _ in f])
            for lp, (_, t) in zip(face.loops, f):
                lp[uv].uv = t
    ob = C.mesh_object(name, bm, parent)
    ob.data.materials.append(mat)
    ob.data.materials.append(back)
    m = ob.modifiers.new('Solid', 'SOLIDIFY')
    m.thickness, m.offset, m.material_offset, m.material_offset_rim = 0.12 * MM, -1, 1, 1
    return ob


def ribbon(parent, L, W, T):
    """The page marker: a silk ribbon out of the end of the book, over the board and along the paper."""
    x0 = -L / 2
    keys = [(x0 + 30 * MM, -0.030, T * 0.52), (x0 + 6 * MM, -0.031, T * 0.52), (x0 - 5 * MM, -0.033, T * 0.47), (x0 - 12 * MM, -0.036, T * 0.24),
            (x0 - 17 * MM, -0.041, 2.6 * MM), (x0 - 26 * MM, -0.050, 0.35 * MM), (x0 - 36 * MM, -0.063, 0.30 * MM), (x0 - 42 * MM, -0.080, 0.25 * MM), (x0 - 40 * MM, -0.098, 0.25 * MM)]
    P = [Vector(k) for k in keys]

    def spline(t):
        i = min(int(t), len(P) - 2)
        u = t - i
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
    n, nw, half = 120, 8, 3.6 * MM
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    rows = []
    s = 0.0
    prev = spline(0)
    for i in range(n + 1):
        t = i / n * (len(P) - 1)
        p, q = spline(t), spline(min(t + 0.01, len(P) - 1)) - spline(max(t - 0.01, 0))
        s += (p - prev).length
        prev = p
        side = q.cross(Vector((0, 0, 1)))
        flat = Vector((0, 1, 0))
        side = (side.normalized() if side.length > 1e-9 else flat)
        w = clamp((t - 2.0) / 2.5)
        side = (flat * -(1 - w) + side * w).normalized()
        if side.dot(flat) > 0 and w < 0.5:
            side = -side
        end = max(0.0, (i - (n - 7)) / 7)
        rows.append([(bm.verts.new(p + side * half * (2 * j / nw - 1) + q.normalized() * (abs(2 * j / nw - 1) * 4.5 * MM * end)), (half * (2 * j / nw - 1), s)) for j in range(nw + 1)])
    for a, b in zip(rows, rows[1:]):
        for j in range(nw):
            quad = (a[j], a[j + 1], b[j + 1], b[j])
            f = bm.faces.new([v for v, _ in quad])
            for lp, (_, c) in zip(f.loops, quad):
                lp[uv].uv = c
    ob = C.mesh_object('Ribbon', bm, parent)
    m = ob.modifiers.new('Solid', 'SOLIDIFY')
    m.thickness, m.offset = 0.25 * MM, 0
    # Woven silk: no rubbed edge, fine ribs from side to side.
    mat = cloth('RibbonSilk', srgb('#b5141a'), 0.40 * MM, contrast=1.2, wear=0.0, sheen=0.05)
    g = Nodes(mat)
    sep = g.node('SeparateXYZ', Vector=g.node('UVMap').outputs[0])
    rib = g.math('SINE', g.math('MULTIPLY', sep.outputs[1], math.tau / (0.95 * MM)))
    was = g.bsdf.inputs['Base Color'].links[0].from_socket
    k = g.range(rib, -1, 1, 0.72, 1.08)
    g.out(Base_Color=g.mix(1.0, was, g.node('CombineColor', Red=k, Green=k, Blue=k).outputs[0], 'MULTIPLY'),
          Normal=g.bump(rib, 0.6, 0.12 * MM), Roughness=0.55)
    ob.data.materials.append(mat)
    return ob


def flags(parent, L, W, T):
    """Sticky page flags left in by the last student."""
    for i, (c, y, z) in enumerate((('#ffd31a', 0.030, 0.62), ('#19b6d8', 0.063, 0.40), ('#ff6aa0', 0.004, 0.52))):
        bm = bmesh.new()
        n, out, half = 10, 13 * MM, 5.2 * MM
        rows = [[bm.verts.new((-L / 2 + 8 * MM - (out + 4 * MM) * j / n, y + s * half, T * z - 2.2 * MM * (j / n) ** 2.4 * (1 + 0.3 * i))) for s in (-1, 1)] for j in range(n + 1)]
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[0], a[1], b[1], b[0]))
        ob = C.mesh_object('Flag', bm, parent)
        m = ob.modifiers.new('Solid', 'SOLIDIFY')
        m.thickness = 0.16 * MM
        ob.data.materials.append(C.principled(f'Flag{i}', srgb(c), 0.35, Transmission_Weight=0.15))


# ---------------------------------------------------------------- the flask

WALLT = 1.7
LEVEL = 33.0           # height of the liquid, in millimetres
INNER = [(0, 2.9), (20, 2.7), (27.5, 2.9), (31.0, 4.3), (32.3, 7.0), (31.7, 10.0)]      # the glass inside, up to where the cone runs straight
CONE = (31.7, 10.0, 11.0, 80.0)
LIQ = dict(rings=30, tops=30, steps=128)


def inside(z):
    if z >= CONE[1]:
        return CONE[0] + (CONE[2] - CONE[0]) * (z - CONE[1]) / (CONE[3] - CONE[1])
    for (ra, za), (rb, zb) in zip(INNER[2:], INNER[3:]):
        if za <= z <= zb:
            return ra + (rb - ra) * (z - za) / (zb - za)
    return INNER[2][0]


def surface(x, y, sx, sy, ripple, phase):
    """How high the liquid stands at a place (mm), tilted by the swing and creeping up the glass at its edge."""
    r = math.hypot(x, y)
    edge = max(0.0, 1 - (inside(LEVEL) - r) / 4.2)
    return LEVEL + sx * x + sy * y + ripple * math.cos(r * 0.32 - phase) * (r / 25) + 2.3 * edge ** 2.6


def liquid_points(sx, sy, ripple, phase):
    pts = []
    n = LIQ['steps']
    floor = [(0.01, INNER[0][1]), (10, 2.8), (20, 2.7), (27.5, 2.9)]
    for r, z in floor:
        pts += [((r + 0.0) * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n), z - 0.35) for i in range(n)]
    for j in range(1, LIQ['rings'] + 1):
        for i in range(n):
            c, s = math.cos(math.tau * i / n), math.sin(math.tau * i / n)
            r = inside(LEVEL)
            top = surface(r * c, r * s, sx, sy, ripple, phase)
            z = 2.9 + (top - 2.9) * j / LIQ['rings']
            q = inside(z) + 0.35   # the liquid wets the glass: it starts a hair inside the wall
            pts.append((q * c, q * s, z))
    for j in range(1, LIQ['tops'] + 1):
        f = 1 - (j / LIQ['tops']) ** 1.7 if j < LIQ['tops'] else 0.0004      # close together near the glass, where it creeps up
        for i in range(n):
            c, s = math.cos(math.tau * i / n), math.sin(math.tau * i / n)
            z = surface(inside(LEVEL) * c * f, inside(LEVEL) * s * f, sx, sy, ripple, phase)
            q = inside(z) * f
            pts.append((q * c, q * s, z))
    return np.array(pts, np.float32) * MM


BUBBLES = []


def trapped(mat, color, limit):
    """Light that has crossed or struck more walls than this ends here, in the colour it would have on average:
    followed further it only turns to black grains in the foot of the flask."""
    g = Nodes(mat)
    deep = g.math('GREATER_THAN', g.node('LightPath').outputs['Ray Depth'], float(limit))
    mix = g.nt.nodes.new('ShaderNodeMixShader')
    g.put(mix.inputs[0], deep)
    g.nt.links.new(g.bsdf.outputs[0], mix.inputs[1])
    g.nt.links.new(g.node('Emission', Color=color).outputs[0], mix.inputs[2])
    g.nt.links.new(mix.outputs[0], next(n for n in g.nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])


def flask(parent, loc):
    f = empty('Flask', parent, loc)
    glass = C.principled('FlaskGlass', (1, 1, 1), 0.0, 0.0, Transmission_Weight=1.0, IOR=1.48)
    g = Nodes(glass)
    out = next(n for n in g.nt.nodes if n.type == 'OUTPUT_MATERIAL')
    g.put(out.inputs['Volume'], g.node('VolumeAbsorption', Color=(0.45, 0.80, 0.80), Density=80.0).outputs[0])
    wet = C.principled('Liquid', (1, 1, 1), 0.0, 0.0, Transmission_Weight=1.0, IOR=1.33, Specular_IOR_Level=0.5)
    g = Nodes(wet)
    out = next(n for n in g.nt.nodes if n.type == 'OUTPUT_MATERIAL')
    g.put(out.inputs['Volume'], g.node('VolumeAbsorption', Color=(0.985, 0.03, 0.36), Density=38.0).outputs[0])
    # the thin lip of the meniscus gathers light all round the glass
    lip = g.node('Attribute', {'attribute_name': 'lip'}).outputs['Fac']
    g.out(Emission_Color=(1.0, 0.42, 0.62), Emission_Strength=g.math('MULTIPLY', lip, 0.42))
    air = C.principled('BubbleSkin', (1, 1, 1), 0.0, 0.0, Transmission_Weight=1.0, IOR=1.33)
    trapped(glass, (0.42, 0.22, 0.36), 10)
    trapped(wet, (0.78, 0.09, 0.29), 8)
    trapped(air, (0.78, 0.09, 0.29), 8)
    paint = C.principled('Enamel', (0.95, 0.95, 0.93), 0.45)

    outer = [(0, 0.9), (22, 0.7), (27, 0.0), (30.5, 0.1), (33.0, 1.6), (34.2, 4.6), (34.1, 7.4), (33.45, 10.2)]
    outer += [(33.45 + (12.75 - 33.45) * k, 10.2 + 69.0 * k) for k in (0.25, 0.5, 0.75, 0.95)]
    outer += [(12.55, 81.5), (12.35, 86), (12.35, 101), (12.7, 104.2), (14.2, 106.2), (15.9, 107.3), (16.6, 108.8), (16.1, 110.3), (14.6, 110.9), (12.8, 110.2)]
    inner = [(11.3, 107.6), (10.65, 104), (10.6, 86), (10.75, 83)] + [(11.0 + (31.7 - 11.0) * k, 80.0 - 70.0 * k) for k in (0.05, 0.3, 0.6, 0.85, 1.0)] + INNER[::-1][1:]
    prof = [Vector((r, z)) for r, z in outer + inner]
    fine = []
    for i in range(len(prof) - 1):  # a smooth run through the points
        a, b, c, d = prof[max(i - 1, 0)], prof[i], prof[i + 1], prof[min(i + 2, len(prof) - 1)]
        for k in range(6):
            u = k / 6
            m1, m2 = (c - a) / 2, (d - b) / 2
            lim = (c - b).length
            m1, m2 = (m.normalized() * min(m.length, lim) if m.length else m for m in (m1, m2))
            p = b * (2 * u ** 3 - 3 * u * u + 1) + m1 * (u ** 3 - 2 * u * u + u) + c * (3 * u * u - 2 * u ** 3) + m2 * (u ** 3 - u * u)
            fine.append((max(p.x, 0), p.y))
    fine.append(tuple(prof[-1]))
    C.assign(C.lathe('FlaskBody', [(r * MM, z * MM) for r, z in fine], 160, f), glass)

    pts = liquid_points(0, 0, 0, 0)
    n = LIQ['steps']
    rings = len(pts) // n
    quads = [(a * n + i, a * n + (i + 1) % n, (a + 1) * n + (i + 1) % n, (a + 1) * n + i) for a in range(rings - 1) for i in range(n)]
    me = bpy.data.meshes.new('Liquid')
    me.from_pydata(pts.tolist(), [], quads + [tuple(range(n))[::-1], tuple(range((rings - 1) * n, rings * n))])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    edge = 4 + LIQ['rings'] - 1     # the ring of points where the liquid meets the glass
    near = {edge: 1.0, edge + 1: 0.9, edge + 2: 0.5, edge + 3: 0.15}
    me.attributes.new('lip', 'FLOAT', 'POINT').data.foreach_set('value', [near.get(k // n, 0.0) for k in range(len(pts))])
    C.assign(C.link(bpy.data.objects.new('Liquid', me), f), wet)

    # Bubbles: skins turned inside out, so that light leaves the liquid through them.
    BUBBLES.clear()
    rnd = random.Random(5)
    for i in range(20):
        r = rnd.choice((0.7, 0.9, 1.2, 1.6, 2.1))
        a, d = rnd.uniform(0, math.tau), rnd.uniform(3, 25)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r * MM)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        me = bpy.data.meshes.new('Bubble')
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        ob = C.assign(C.link(bpy.data.objects.new('Bubble', me), f), air)
        BUBBLES.append((ob, r, a, d, rnd.uniform(0.10, 0.55), rnd.uniform(4.5, 11 if i % 3 else 24), rnd.uniform(0, 6)))

    # Fired enamel: the scale and the volume.
    radius = lambda z: 33.45 + (12.75 - 33.45) * (z - 10.2) / 69.0 + 0.10
    bm = bmesh.new()
    marks = [(21, 11), (28, 6), (35, 11), (42, 6), (49, 11), (56, 6)]
    for z, half in marks:
        rows = []
        for i in range(13):
            a = math.radians(-90 - half + 2 * half * i / 12)
            rows.append([bm.verts.new((radius(z + h) * MM * math.cos(a), radius(z + h) * MM * math.sin(a), (z + h) * MM)) for h in (-0.5, 0.5)])
        for p, q in zip(rows, rows[1:]):
            bm.faces.new((p[0], q[0], q[1], p[1]))
    C.assign(C.mesh_object('Marks', bm, f, smooth=False), paint)
    lean = math.atan2(33.45 - 12.75, 69.0)
    for body, z, size, a in (('100', 21, 4.0, 20), ('150', 35, 4.0, 24), ('200', 49, 4.0, 30), ('250 ml', 64.5, 4.6, 0)):
        t = C.text_mesh('Scale', body, size * MM, WIDE, parent=f)
        t.matrix_local = Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Translation((0, -(radius(z) + 0.12) * MM, z * MM)) @ Matrix.Rotation(math.pi / 2 - lean, 4, 'X')
        t.data.materials.append(paint)
    return f


# ---------------------------------------------------------------- all of it

def build(scene):
    root = empty('textbooks')
    z = 0.0
    secs = {}
    for spec in BOOKS:
        name, L, W, T = spec[:4]
        b, secs[name] = book(root, spec, z, cover_print(L / MM, W / MM) if name == 'DataStructures' else None)
        z += T + 0.1 * MM
    first, second, top = (bpy.data.objects[s[0]] for s in BOOKS)
    ribbon(first, *BOOKS[0][1:4])
    flags(second, *BOOKS[1][1:4])

    zt = BOOKS[2][3]
    sticker('StickerTop', top, '25', 28 * MM, lambda x, y, up: (0.076 + x, -0.036 + y, zt + up), '#ffd21c', '#0c1236', math.radians(12))
    sec = secs['Calculus']

    def round_spine(x, y, up):
        yy, zz = on_spine(sec, y, up)
        return 0.066 + x, yy, zz
    sticker('StickerSpine', first, '40', 19 * MM, round_spine, '#ffd21c', '#0c1236', math.radians(-6))
    flask(bpy.data.objects['TurnDataStructures'], (0, 0, zt + 0.05 * MM))
    act(0)
    return root


def act(t):
    # From the bottom up, each with more to move and more to stop.
    for i, (name, *_, rest, fanned) in enumerate(BOOKS):
        a, b = 0.03 + 0.07 * i, 0.60 + 0.09 * i
        k = ease(part(t, a, b))
        back = math.sin(math.pi * part(t, 0, a + 0.16)) ** 2 * 0.05
        settle = swing(part(t, b - 0.10, 1.0), 1.5, 3.0) * 0.045
        bpy.data.objects['Turn' + name].rotation_euler.z = math.radians(rest + (fanned - rest) * (k - back + settle))
    # The liquid lags, climbs the glass, goes round and comes to rest.
    p = part(t, 0.10, 1.0)
    amp = 0.30 * math.sin(math.pi * min(1.0, p * 2.6) / 2) ** 2 * math.exp(-2.7 * p) * (1 - p) ** 0.8 * 2.3 if 0 < p < 1 else 0.0
    turn = 2.6 * math.tau * p + 0.6
    me = bpy.data.objects['Liquid'].data
    tilt = (amp * math.cos(turn), amp * math.sin(turn) * 0.8)
    ripple, phase = 2.6 * amp, 9 * p
    me.vertices.foreach_set('co', liquid_points(*tilt, ripple, phase).ravel())
    me.update()
    for ob, r, a, d, start, z0, wob in BUBBLES:
        u = part(t, start, start + 0.42)
        rise = u * u * (3 - 2 * u)
        swirl = a + 2.2 * ease(part(t, 0.1, 1.0))
        q = d + 1.4 * math.sin(wob + 14 * u) * math.sin(math.pi * u)
        x, y = q * math.cos(swirl), q * math.sin(swirl)
        top = surface(x, y, *tilt, ripple, phase) - r - 0.25
        z = z0 + (top - z0) * rise
        lim = inside(max(z, 3)) - r - 1.0
        if q > lim:
            x, y = x * lim / q, y * lim / q
        ob.location = (x * MM, y * MM, min(max(z, 3.4 + r), top) * MM)


def lights(scene, r):
    mid = (0, 0, 0.13)
    # Two tall cards with melting edges draw the sides of the glass; a warm one in front wakes the foil.
    fade(card('CardGlassL', (-4.6 * r, -2.4 * r, 2.0 * r), mid, (1.1 * r, 4.4 * r), 9.0), 0, -0.5, -0.4, 1.0, 0.5)
    fade(card('CardGlassR', (4.4 * r, -1.0 * r, 1.7 * r), mid, (0.8 * r, 4.0 * r), 6.0), 0, -0.5, -0.4, 1.0, 0.5)
    fade(card('CardFoil', (0.4 * r, -5.2 * r, 1.0 * r), mid, (4.6 * r, 2.2 * r), 1.3, (1.0, 0.94, 0.84)), 0, -0.5, -0.4, 1.0, 0.4)
    # Lies on the paper, for the foil alone: gold must not turn the colour of the paper, nor of the book below it.
    floor = fade(card('CardFloor', (0, 0, 0.0005), (0, 0, 1), (9.0 * r, 9.0 * r), 1.25, (1.0, 0.92, 0.78)), 1, -0.10, -0.40, 0.40)
    floor.rotation_euler = (0, 0, 0)
    for name in ('Calculus', 'Chemistry'):
        bpy.data.objects[name + 'Case'].visible_glossy = False
    # What is seen through the glass is the bare paper, in exactly the paper's colour: no lamps, no cards, no book.
    flask_ = bpy.data.objects['Flask']
    for ob in bpy.data.objects:
        if ob.parent is not flask_:
            ob.visible_transmission = False
    glassy = [ob for ob in flask_.children if ob.name.startswith(('FlaskBody', 'Liquid', 'Bubble'))]
    for lamp in ('Key', 'Fill'):    # the lamps would stand in the glass as hard rectangles
        only(bpy.data.objects[lamp], spared=glassy)
    spared = bpy.data.objects['Rim'].light_linking.receiver_collection
    for ob in glassy:
        spared.objects.link(ob)
    for c in spared.collection_objects:
        c.light_linking.link_state = 'EXCLUDE'
    nt = scene.world.node_tree
    ground = next(n for n in nt.nodes if n.type == 'BACKGROUND' and not n.inputs[0].links and n.inputs[1].default_value == 1.0 and n.outputs[0].links[0].to_node.outputs[0].links[0].to_node.type == 'OUTPUT_WORLD')
    clear = [untoned(tuple(ground.inputs[0].default_value)[:3]), (1.0, 0.98, 0.98)]
    # Behind the liquid it is lighter (more walls crossed than those of the empty flask), and it falls off downward,
    # so that the liquid glows from within and deepens toward its foot.
    depth, over, mix = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMath'), nt.nodes.new('ShaderNodeMix')
    over.operation, over.inputs[1].default_value = 'GREATER_THAN', 4.5
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*clear[0], 1), (*clear[1], 1)
    xyz, fall, tint = nt.nodes.new('ShaderNodeSeparateXYZ'), nt.nodes.new('ShaderNodeMapRange'), nt.nodes.new('ShaderNodeMix')
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Generated'], xyz.inputs[0])
    nt.links.new(xyz.outputs['Z'], fall.inputs['Value'])
    for k, v in (('From Min', -0.75), ('From Max', 0.45), ('To Min', 0.45), ('To Max', 1.25)):
        fall.inputs[k].default_value = v
    fall.interpolation_type = 'SMOOTHSTEP'
    tint.data_type, tint.blend_type, tint.inputs[0].default_value = 'RGBA', 'MULTIPLY', 1.0
    tint.inputs[6].default_value = (*clear[1], 1)
    nt.links.new(fall.outputs[0], tint.inputs[7])
    nt.links.new(tint.outputs[2], mix.inputs[7])
    nt.links.new(depth.outputs['Transmission Depth'], over.inputs[0])
    nt.links.new(over.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], ground.inputs[0])
    ground_shadow(r, (0, 0), 0.30)


def untoned(color):
    """The light that the camera's tone curve (Khronos PBR Neutral) turns into this colour."""
    peak = max(color)
    if peak > 0.76:
        k = (0.24 * 0.24 / (1 - peak) + 0.52) / peak
        color = tuple(c * k for c in color)
    return tuple(c + 0.04 for c in color)
