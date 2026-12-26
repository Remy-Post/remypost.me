"""PostScripts: a heavy laid-paper envelope under a wax seal. Pressed, the wax cracks, the seal drops and leans at the foot of the envelope, the flap swings open and a card rises out with a small web page on it."""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, part

CAMERA = dict(yaw=-17, pitch=12, lens=90)
KEY, FILL, RIM, WORLD = 0.38, 0.28, 0.60, 0.64

MM = 0.001
W, H = 200 * MM, 146 * MM            # the envelope, from the middle of its bottom fold to its top
PAPER = 0.72 * MM                    # heavy stock
R = 2.9 * MM                         # radius of the folds
CORNER = 5.0 * MM                    # and of the bottom corners
PUFF = 3.6 * MM                      # how far the full envelope swells
LEAN = math.radians(-6)              # back
TIP_BOTTOM, TIP_TOP = 0.655 * H, 0.335 * H
SEAL_R, SEAL_Z = 23.0 * MM, 0.395 * H
CARD_W, CARD_H, CARD_T = 180 * MM, 141 * MM, 1.3 * MM
RISE = 79 * MM

# The PostScripts mark (a p with a cut), from its app icon: the stem, the bowl, the leaf.
MARK = (
    'M 740 597.2 C 789 593.6 859 630 896 662 C 949 708 987 778 991 848 L 991 1407 C 991 1432.4 970.4 1453 945 1453 L 740 1453 C 714.6 1453 694 1432.4 694 1407 L 694 643 C 694 618 714.6 598.6 740 597.2 Z',
    'M 1311.6 782.4 C 1317.7 781.8 1326.8 781.9 1333.2 781.8 C 1344.4 808.1 1351.2 838.4 1353.8 866.7 C 1360.4 944.2 1336.4 1021.3 1286.9 1081.4 C 1231.8 1147.5 1162.2 1182 1077.2 1189.6 C 1065.8 1190.7 1062 1190.6 1054 1190.4 C 1040.7 1190.1 1034 1183.3 1034 1170 L 1034 1024.1 C 1034.3 967.1 1055.4 915.1 1093.2 872.7 C 1152.6 806.1 1226.4 788.4 1311.6 782.4 Z',
    'M 876.7 597.1 C 929.8 594.7 985.5 598.6 1038.1 596.7 C 1155.3 592.3 1245.7 642.6 1309.9 738.7 C 1264.4 742.5 1233.3 747.3 1189.8 759.9 C 1127.2 780.9 1068.2 824 1034.3 881.2 C 1036.7 765.2 976.1 656.5 876.7 597.1 Z',
)
MARK_BOX = (694, 594, 1356, 1453)

S = {}                               # what act() moves


def hexlin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


CREAM, STONE = hexlin('#F7F0E4'), hexlin('#D9CFBF')


# ---------- pictures made here ----------

def image(name, a, colour=False):
    h, w = a.shape[:2]
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, axis=2)
    im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=not colour)
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1))], axis=2).astype(np.float32).ravel())
    im.pack()
    return im


def blur(a, sigma):
    """Gaussian, wrapping at the edges."""
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None, :]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy)), a.shape)


def noise(shape, sigma, rng):
    a = blur(rng.standard_normal(shape), sigma)
    return a / a.std()


def scatter(shape, count, length, bend, rng, scale):
    """Curved fibres strewn over a square that tiles; lengths in millimetres, scale in pixels to the millimetre."""
    a = np.zeros(shape)
    n = shape[0]
    for _ in range(count):
        long, turn, th = rng.uniform(*length) * scale, rng.normal(0, bend / scale), rng.uniform(0, math.tau)
        s = np.arange(0, long, 0.6)
        ang = th + turn * s + 0.5 * np.sin(s / long * rng.uniform(2, 7) + rng.uniform(0, 6))
        x, y = rng.uniform(0, n) + np.cumsum(np.cos(ang)) * 0.6, rng.uniform(0, n) + np.cumsum(np.sin(ang)) * 0.6
        np.add.at(a, (y.astype(int) % n, x.astype(int) % n), rng.uniform(0.35, 1.0) * np.sin(np.pi * s / long) ** 0.5)
    return a


def fibres(size=1800, tile=96.0, seed=4):
    """Paper up close, a tile of it: r the felted pulp, g the dark flecks, b the pale ones."""
    rng = np.random.default_rng(seed)
    px = size / tile
    felt = blur(scatter((size, size), 9000, (1.5, 6.0), 0.25, rng, px), 0.9)
    felt = np.clip(0.42 + 0.9 * (felt / felt.max() - 0.12) + 0.07 * noise((size, size), 5, rng), 0, 1)
    dark = np.clip(blur(scatter((size, size), 130, (0.8, 3.6), 0.45, rng, px), 1.25) * 2.6, 0, 1)
    pale = np.clip(blur(scatter((size, size), 420, (1.5, 6.5), 0.30, rng, px), 1.2) * 2.4, 0, 1)
    return np.stack([felt, dark, pale], 2)


def path_points(d, steps=22):
    t, out, i, cur = d.split(), [], 0, (0, 0)
    while i < len(t):
        c = t[i]
        if c in 'ML':
            cur = (float(t[i + 1]), float(t[i + 2])); out.append(cur); i += 3
        elif c == 'C':
            p = [cur] + [(float(t[i + 1 + 2 * k]), float(t[i + 2 + 2 * k])) for k in range(3)]
            for s in range(1, steps + 1):
                u = s / steps
                b = ((1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3)
                out.append(tuple(sum(b[k] * p[k][j] for k in range(4)) for j in (0, 1)))
            cur = p[3]; i += 7
        else:
            i += 1
    return out


def mark_mask(n, half, height):
    """The mark, white on black, in a square from -half to half (metres), standing height tall."""
    x0, y0, x1, y1 = MARK_BOX
    k = height / (y1 - y0)
    c = (np.arange(n) + 0.5) / n * 2 * half - half
    X, Y = np.meshgrid(c, c)
    mask = np.zeros((n, n), bool)
    for d in MARK:
        pts = [((x - (x0 + x1) / 2) * k, -(y - (y0 + y1) / 2) * k) for x, y in path_points(d)]
        inside = np.zeros((n, n), bool)
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            if ay != by:
                inside ^= ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
        mask |= inside
    return mask.astype(float)


def landscape(w=1900, h=1160):
    """The picture on the page, printed in flat clean shapes: first light over a lake between wooded hills."""
    yy, xx = np.mgrid[0:h, 0:w]
    v, u = (yy + 0.5) / h, (xx + 0.5) / w * w / h                    # v up, u in heights
    wide = w / h
    hor = 0.37

    def over(img, col, a):
        return img + (np.asarray(col) - img) * np.clip(a, 0, 1)[..., None]

    def edge(d, soft=1.0):                                          # a clean edge: d in heights, inside positive
        return np.clip(d * h / soft + 0.5, 0, 1)
    stops = [(hor, (1.0, 0.86, 0.62)), (0.55, (0.99, 0.74, 0.54)), (0.76, (0.86, 0.66, 0.60)), (1.0, (0.44, 0.52, 0.62))]
    img = np.stack([np.interp(v, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], 2)
    sx, sy = 1.02, 0.635
    d = np.hypot(u - sx, v - sy)
    img = over(img, (1.0, 0.92, 0.72), 0.75 * np.exp(-(d / 0.20) ** 1.3))
    img = over(img, (1.0, 0.975, 0.89), edge(0.082 - d))
    for cx, cy, half, thick, tone in ((0.52, 0.80, 0.23, 0.020, 0.80), (0.63, 0.765, 0.17, 0.014, 0.65), (1.30, 0.86, 0.20, 0.017, 0.62), (1.22, 0.60, 0.17, 0.012, 0.85), (0.34, 0.63, 0.12, 0.010, 0.70)):
        x = (u - cx) / half                                         # a cloud: a long lens, flat below
        body = thick * np.clip(1 - x * x, 0, 1) ** 0.8 * (1 + 0.35 * np.sin(x * 5 + cx * 9))
        img = over(img, (1.0, 0.93, 0.84), tone * edge(np.minimum(body - (v - cy), (v - cy) + 0.25 * body), 1.4) * (np.abs(x) < 1))
    x = u[0]
    hills = (
        (0.520 + 0.050 * np.sin(x * 2.6 + 0.5) + 0.022 * np.sin(x * 6.1 + 2.0) + 0.006 * np.sin(x * 15), (0.70, 0.58, 0.60), (0.97, 0.76, 0.60)),
        (0.475 + 0.042 * np.sin(x * 3.1 + 3.4) + 0.016 * np.sin(x * 7.7 + 0.3) + 0.005 * np.sin(x * 19), (0.46, 0.47, 0.50), (0.86, 0.68, 0.57)),
        (0.425 + 0.040 * np.sin(x * 2.2 + 5.2) + 0.012 * np.sin(x * 8.9 + 1.0), (0.235, 0.335, 0.325), (0.50, 0.50, 0.45)),
    )
    for top, high, low in hills:
        k = np.clip((v - hor) / (top[None] - hor + 1e-6), 0, 1)[..., None]
        img = over(img, np.array(low) + (np.array(high) - np.array(low)) * k ** 0.8, edge(top[None] - v))
    shore = 0.375 + 0.030 * np.exp(-(x / 0.42) ** 2) + 0.022 * np.exp(-((x - wide) / 0.34) ** 2) + 0.004
    wood = edge(shore[None] - v)
    rng = np.random.default_rng(8)
    for cx in np.concatenate([rng.uniform(-0.02, 0.44, 15), rng.uniform(wide - 0.36, wide + 0.02, 12)]):
        tall = rng.uniform(0.075, 0.150) * (1 - 0.45 * min(abs(cx) / 0.44, abs(wide - cx) / 0.36))
        foot = np.interp(cx, x, shore) - 0.006
        q = np.clip((v - foot) / tall, 0, 1)
        tier = 0.72 + 0.28 * (1 - (q * 5.0) % 1.0)                 # boughs in five steps
        wood = np.maximum(wood, edge(0.21 * tall * (1 - q) * tier - np.abs(u - cx)) * edge(v - foot) * edge(foot + tall - v))
    img = over(img, (0.075, 0.145, 0.125), wood)
    # The lake gives it all back, softer the nearer it comes.
    k = int(hor * h)
    back = img[k:2 * k][::-1].copy() if 2 * k <= h else img[np.clip(np.arange(2 * k, k, -1), 0, h - 1)]
    fall = ((k - np.arange(k)) / k)[:, None, None]
    pad = np.concatenate([back, back[::-1]], 0)
    pad = np.concatenate([pad, pad[:, ::-1]], 1)
    soft = np.stack([np.fft.irfft2(np.fft.rfft2(pad[..., c]) * np.exp(-2 * (math.pi * 7) ** 2 * np.fft.fftfreq(pad.shape[0])[:, None] ** 2 - 2 * (math.pi * 3) ** 2 * np.fft.rfftfreq(pad.shape[1])[None] ** 2), pad.shape[:2]) for c in range(3)], 2)[:k, :w]
    lake = soft * (0.93 - 0.30 * fall) + np.array((0.10, 0.17, 0.21)) * (0.10 + 0.32 * fall)
    for row in range(16):                                          # the sun's road, in long clean strokes
        f = (row + 0.7) / 16
        cy, half, thick = hor * (1 - f ** 0.8) - 0.004, 0.030 + 0.085 * f + 0.03 * math.sin(row * 2.4), 0.0016 + 0.0042 * f
        cx = sx + 0.026 * math.sin(row * 1.9) * (0.5 + f)
        d = thick * np.sqrt(np.clip(1 - ((u[:k] - cx) / half) ** 2, 0, 1)) - np.abs(v[:k] - cy)
        lake = over(lake, (1.0, 0.94, 0.78), 0.85 * edge(d, 1.4))
    img[:k] = lake
    return np.clip(img, 0, 1)


# ---------- materials ----------

def nodes(mat):
    nt = mat.node_tree
    return nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')


def mathn(nt, op, a, b=None, c=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, x in enumerate((a, b, c)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def laid_paper(name, color, fibre, laid=1.0, rough=0.82, tint=0.12, shade=0.0, reach=6 * MM):
    """Mould-made paper: laid lines about 0.6 mm apart that come and go, chain lines every 25 mm, felted pulp with a few flecks in it, cloudy. Maps in metres.
    shade: how much the light dies in its corners and under what lies over it."""
    mat = C.principled(name, color, rough, Specular_IOR_Level=0.28, Subsurface_Weight=0.10, Subsurface_Radius=(1.0, 0.72, 0.45), Subsurface_Scale=0.0012, Sheen_Weight=0.12, Sheen_Roughness=0.6)
    nt, bsdf = nodes(mat)
    N, L = nt.nodes.new, nt.links.new
    uv, sep = N('ShaderNodeUVMap'), N('ShaderNodeSeparateXYZ')
    L(uv.outputs[0], sep.inputs[0])
    scale = N('ShaderNodeVectorMath'); scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1 / 0.096
    L(uv.outputs[0], scale.inputs[0])
    tex = N('ShaderNodeTexImage'); tex.image = fibre; tex.interpolation = 'Cubic'
    L(scale.outputs[0], tex.inputs[0])
    rgb = N('ShaderNodeSeparateColor')
    L(tex.outputs[0], rgb.inputs[0])
    felt, dark, pale = rgb.outputs

    def cloud(size, detail=4, squash=None):
        n = N('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = size, detail
        if squash:
            m = N('ShaderNodeMapping'); m.inputs['Scale'].default_value = squash
            L(uv.outputs[0], m.inputs['Vector']); L(m.outputs[0], n.inputs['Vector'])
        else:
            L(uv.outputs[0], n.inputs['Vector'])
        return mathn(nt, 'SUBTRACT', n.outputs[0], 0.5)
    mottle, patches = cloud(48, 5), cloud(17, 3)
    drift = cloud(420, 2, (0.02, 1, 1))                             # no two wires of the mould lie quite as far apart
    line = mathn(nt, 'SINE', mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', sep.outputs[1], math.tau / 0.00064), mathn(nt, 'MULTIPLY', drift, 9.0)))
    line = mathn(nt, 'MULTIPLY', line, mathn(nt, 'MAXIMUM', mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', mottle, 2.6), 0.62), 0.08))
    chain = mathn(nt, 'PINGPONG', mathn(nt, 'ADD', sep.outputs[0], mathn(nt, 'MULTIPLY', mottle, 0.0006)), 0.0125)
    chain = mathn(nt, 'SUBTRACT', 1.0, mathn(nt, 'MINIMUM', mathn(nt, 'DIVIDE', chain, 0.0007), 1.0))
    height = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', line, 0.105 * laid), mathn(nt, 'MULTIPLY', chain, -0.10 * laid))
    height = mathn(nt, 'ADD', height, mathn(nt, 'MULTIPLY', felt, 0.42))
    height = mathn(nt, 'ADD', height, mathn(nt, 'MULTIPLY', mathn(nt, 'ADD', dark, pale), 0.16))
    bump = N('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 1.0, 0.00012
    L(height, bump.inputs['Height'])
    L(bump.outputs[0], bsdf.inputs['Normal'])

    def mix(f, a, b, kind='MIX'):
        n = N('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = kind
        for s, x in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(x, (int, float)):
                s.default_value = x
            elif isinstance(x, tuple):
                s.default_value = (*x, 1)
            else:
                L(x, s)
        return n.outputs[2]
    f = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', felt, 0.55), 0.30)
    f = mathn(nt, 'ADD', f, mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', mottle, 1.1), mathn(nt, 'MULTIPLY', patches, 1.2)))
    f = mathn(nt, 'ADD', f, mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', line, 0.26 * laid), mathn(nt, 'MULTIPLY', chain, 0.16 * laid)))
    col = mix(f, tuple(c * (1 - tint * k) for c, k in zip(color, (1.0, 1.35, 2.0))), tuple(min(1, c * 1.03) for c in color))
    col = mix(mathn(nt, 'MULTIPLY', dark, 0.62), col, tuple(c * k for c, k in zip(color, (0.50, 0.40, 0.30))))
    col = mix(mathn(nt, 'MULTIPLY', pale, 0.60), col, tuple(min(1, c * 1.10) for c in color))
    if shade:
        ao = N('ShaderNodeAmbientOcclusion')
        ao.samples, ao.inputs['Distance'].default_value = 12, reach
        col = mix(mathn(nt, 'MULTIPLY', mathn(nt, 'SUBTRACT', 1.0, mathn(nt, 'POWER', ao.outputs['AO'], 1.5)), shade), col, (0.30, 0.20, 0.13), 'MULTIPLY')
    L(col, bsdf.inputs['Base Color'])
    return mat


def wax_material(name='Wax', broken=False):
    """Oxblood wax: deep in the field of the die, a clearer red where it stands proud. broken: the fresh, dull grain of a fracture."""
    mat = C.principled(name, (0.165, 0.016, 0.017), 0.24, Subsurface_Weight=0.30, Subsurface_Radius=(1.0, 0.16, 0.10), Subsurface_Scale=0.0022,
                       Coat_Weight=0.0 if broken else 0.45, Coat_Roughness=0.10, IOR=1.46)
    nt, bsdf = nodes(mat)
    N, L = nt.nodes.new, nt.links.new
    co = N('ShaderNodeTexCoord')
    n1, n2 = N('ShaderNodeTexNoise'), N('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value, n1.inputs['Detail'].default_value, n1.inputs['Distortion'].default_value = 130, 4, 1.6
    n2.inputs['Scale'].default_value, n2.inputs['Detail'].default_value = 1400 if broken else 900, 5
    for n in (n1, n2):
        L(co.outputs['Object'], n.inputs['Vector'])
    ramp = N('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = 0.3, 0.7
    ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = (0.42, 0.62) if broken else (0.08, 0.20)
    L(n1.outputs[0], ramp.inputs[0])
    L(ramp.outputs[0], bsdf.inputs['Roughness'])
    mix, lift = N('ShaderNodeMix'), N('ShaderNodeMix')
    mix.data_type = lift.data_type = 'RGBA'
    a, b = ((0.20, 0.024, 0.022), (0.33, 0.052, 0.044)) if broken else ((0.112, 0.010, 0.012), (0.200, 0.020, 0.020))
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*a, 1), (*b, 1)
    L((n2 if broken else n1).outputs[0], mix.inputs[0])
    if broken:
        L(mix.outputs[2], bsdf.inputs['Base Color'])
    else:
        mark = N('ShaderNodeAttribute'); mark.attribute_name = 'mark'
        L(mark.outputs['Fac'], lift.inputs[0])
        L(mix.outputs[2], lift.inputs[6])
        lift.inputs[7].default_value = (0.285, 0.029, 0.027, 1)
        L(lift.outputs[2], bsdf.inputs['Base Color'])
    bump = N('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = (0.7, 0.00022) if broken else (0.16, 0.00006)
    L(n2.outputs[0], bump.inputs['Height'])
    L(bump.outputs[0], bsdf.inputs['Normal'])
    return mat


def torn(name, P, X, Y, mat, parent):
    """What the wax leaves on the paper it let go of: a thin red skin with a torn edge. P: its points; X, Y: where they are, in metres from the middle of the seal."""
    rng = np.random.default_rng(3)
    n = 512
    rag = sum(a * noise((n, n), s, rng) for s, a in ((30, 0.50), (11, 0.36), (4.5, 0.26), (2.0, 0.16)))
    i, j = ((Y / MM * 9) % n).astype(int), ((X / MM * 9) % n).astype(int)
    keep = (12.5 - np.hypot(X, Y) / MM) / 7.0 + 1.1 * rag[i, j] - 0.90
    ob = sheet(name, P, np.stack([X, Y], 2), mat, parent, 0.02 * MM, 0)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    flat = keep.ravel()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if sum(flat[v.index] for v in f.verts) < 0], context='FACES_ONLY')
    bm.to_mesh(ob.data)
    bm.free()
    return ob


# ---------- the envelope ----------

def swell(x, z):
    """How far the pocket stands off its flat, at x across and z up."""
    a = np.clip(1 - np.abs(2 * x / W) ** 2.4, 0, 1)
    b = np.clip(np.sin(np.pi * np.clip(z / H, 0, 1)), 0, 1) ** 0.8
    return PUFF * a * b + 0.22 * MM * np.sin(x * 61 + 1.0) * np.sin(z * 83 + 0.4) * a * b


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


FRONT_TOP, BACK_TOP = 1.25 * MM, 1.45 * MM      # how near its middle the paper lies at the mouth, pressed shut


def fold(x, z):
    """How full the pocket is near its folds, 0 on the crease to 1: the same soft round along the sides, the bottom and the corners between."""
    e = W / 2 - np.abs(x)
    d = np.where((e < CORNER) & (z < CORNER), CORNER - np.hypot(CORNER - e, CORNER - z), np.minimum(e, z))
    return np.sqrt(np.clip(1 - (1 - np.clip(d / R, 0, 1)) ** 2, 0, 1))


def front(x, z, mouth=0.0):
    """How far the front of the pocket stands before its middle plane. mouth: 0 pressed shut, 1 standing open."""
    shut = soft((z - (H - 9 * MM)) / (9 * MM)) * (1 - mouth)
    bulge = 3.4 * MM * mouth * np.clip(1 - np.abs(2 * x / W) ** 3, 0, 1) * soft((z / H - 0.36) / 0.40)
    return fold(x, z) * (R + (FRONT_TOP - R) * shut) + swell(x, z) + bulge


def back(x, z):
    return fold(x, z) * (R + (BACK_TOP - R) * soft((z - (H - 9 * MM)) / (9 * MM))) + 0.6 * swell(x, z)


def lowest(x):
    """The height of the bottom crease at x: nothing, but for the round of the corners."""
    e = np.clip(CORNER - (W / 2 - np.abs(x)), 0, CORNER)
    return CORNER - np.sqrt(np.clip(CORNER ** 2 - e ** 2, 0, None))


def sheet(name, P, UV, mat, parent, thick=PAPER, bev=0.20 * MM):
    """A sheet of paper through a grid of points (rows, columns, 3)."""
    nr, nc = P.shape[:2]
    idx = np.arange(nr * nc).reshape(nr, nc)
    quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.from_pydata(P.reshape(-1, 3).tolist(), [], quads.tolist())
    me.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
    layer = me.uv_layers.new(name='UVMap')
    layer.data.foreach_set('uv', UV.reshape(-1, 2)[quads.ravel()].astype(np.float32).ravel())
    ob = C.link(bpy.data.objects.new(name, me), parent)
    s = ob.modifiers.new('Solid', 'SOLIDIFY')
    s.thickness, s.offset = thick, 0
    if bev:
        C.bevel(ob, bev, 2, 50)
    ob.data.materials.append(mat)
    return ob


SIDE_TIP = 0.565                     # height of the side flaps' points


def side_reach(z):
    """How far the side flaps reach in from the fold, at each height."""
    f = np.clip(1 - np.abs(z / H - SIDE_TIP) / np.where(z / H < SIDE_TIP, SIDE_TIP, 1 - SIDE_TIP), 0, 1)
    return 0.6 * MM + 0.94 * W / 2 * (f - 0.055 * np.exp(-((1 - f) / 0.07) ** 2))


def pocket_points(mouth):
    """The back, and the two side flaps folded round from it to meet in the middle: rings, from the bottom crease up."""
    zs = np.concatenate([R * (1 - np.cos(np.linspace(0, np.pi / 2, 11))), np.linspace(R, 0.52 * H, 34)[1:], np.linspace(0.52 * H, 0.63 * H, 26)[1:], np.linspace(0.63 * H, H - 9 * MM, 26)[1:], np.linspace(H - 9 * MM, H, 13)[1:]])
    t = np.linspace(1, 0, 46) ** 2.0
    v = np.linspace(-1, 1, 71)
    v = np.sign(v) * (1 - (1 - np.abs(v)) ** 2.0)
    rows = []
    for z in zs:
        out = W / 2 - (CORNER - math.sqrt(max(0.0, CORNER ** 2 - max(0.0, CORNER - z) ** 2)))
        inner = 0.02 * MM if z < SIDE_TIP * H else W / 2 - float(side_reach(z))
        x = -(out - (out - inner) * t)
        left = np.stack([x, -front(x, z, mouth), np.full_like(x, z)], 1)
        xb = out * v[1:-1]
        behind = np.stack([xb, back(xb, z), np.full_like(xb, z)], 1)
        rows.append(np.concatenate([left, behind, left[::-1] * (-1, 1, 1)]))
    return np.array(rows)


def pocket(mat, root):
    P = pocket_points(0.0)
    d = np.concatenate([np.zeros((len(P), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), axis=1)], 1)
    ob = sheet('Pocket', P, np.stack([d - d[:, -1:] / 2, P[..., 2]], 2), mat, root)
    S['pocket'].append((ob, pocket_points))
    return ob


LAP = PAPER + 0.10 * MM              # the bottom flap lies on the side flaps


def bottom_points(mouth):
    """The bottom flap: from under the back, round the crease from corner to corner, and up to its point."""
    around = R * (1 - np.cos(np.linspace(0, np.pi / 2, 12)))
    zeta = np.concatenate([np.linspace(10 * MM, R, 6)[:-1], around[::-1], around[1:], R + (1 - (1 - np.linspace(0, 1, 62)[1:]) ** 1.6) * (TIP_BOTTOM - R)])
    behind = 5 + 11
    f = np.where(np.arange(len(zeta)) > behind, zeta / TIP_BOTTOM, 0)
    u = np.linspace(-1, 1, 121)
    u = np.sign(u) * (1 - (1 - np.abs(u)) ** 1.5)
    x = u[None] * tip_width(f, W / 2 - 0.25 * MM)[:, None]
    low = lowest(x)
    z = low + zeta[:, None] * (1 - low / TIP_BOTTOM)
    side = (np.arange(len(zeta)) < behind)[:, None]
    P = np.stack([x, np.where(side, back(x, z), -front(x, z, mouth)), z], 2)
    n = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))
    n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-12
    n *= -np.sign(n[len(zeta) // 2, len(u) // 2, 1])
    return P + LAP * n


def bottom_flap(mat, root):
    P = bottom_points(0.0)
    mid = P[:, P.shape[1] // 2]
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))])
    ob = sheet('BottomFlap', P, np.stack([P[..., 0], np.repeat(-d[:, None], P.shape[1], 1)], 2), mat, root)
    S['pocket'].append((ob, bottom_points))
    return ob


def tip_width(f, half, soft=0.10):
    """Half the width of a pointed flap at f of its length: sides a little full, the point rounded."""
    f = np.clip(f, 0, 1)
    w = half * ((1 - f) + 0.16 * np.sin(np.pi * f) * (1 - f) ** 0.5)
    r = soft * half
    g = 1 - f
    cap = r * np.sqrt(np.clip(1 - (1 - np.clip(g / (soft * 0.95), 0, 1)) ** 2, 0, 1)) * 1.9
    return np.maximum(np.minimum(w, np.where(g < soft * 0.95, cap, w)), 0.4 * MM)


FLAP_OFF = LAP + PAPER + 0.24 * MM   # the top flap lies over the side and the bottom flaps
FLAP_TOP = PAPER + 0.12 * MM         # but at the mouth only over the sides
RT = (BACK_TOP + FRONT_TOP + FLAP_TOP) / 2
ARC = math.pi * RT
DROP = H - TIP_TOP                   # length of the flap from its fold to its point


def flap_off(z):
    return FLAP_TOP + (FLAP_OFF - FLAP_TOP) * soft((H - z) / (0.26 * H))


def flap_curve():
    """The middle line of the closed flap: arc length and direction (0 up, pi down)."""
    n = 320
    z = np.linspace(H, TIP_TOP, n)
    y = -front(np.zeros(n), z) - flap_off(z)
    d = np.hypot(np.diff(y), np.diff(z))
    s = ARC + np.concatenate([[0], np.cumsum(d)])
    phi = np.pi - np.arctan2(np.gradient(y, z), 1.0)
    return s, phi


def flap_points(s, u, half, off, A, relax, curl):
    """Points of the flap (or what lies on it, off outward) with its fold at angle A. s: lengths, u: across (or the x of every point), half: half width at each s."""
    fine = np.linspace(0, s[-1], 700)
    cs, cphi = S['curve']
    g = np.clip(fine / ARC, 0, 1)
    bow = np.where(fine > ARC, np.interp(fine, cs, cphi) - np.pi, 0)
    body = np.clip((fine - ARC) / (DROP * 0.62), 0, 1)
    phi = A * g + bow * relax + curl * (body * body * (3 - 2 * body))
    ds = np.diff(fine)
    mid = (phi[1:] + phi[:-1]) / 2
    y = np.concatenate([[0], np.cumsum(-np.sin(mid) * ds)]) + BACK_TOP
    z = np.concatenate([[0], np.cumsum(np.cos(mid) * ds)]) + H
    ys, zs, ph = (np.interp(s, fine, q) for q in (y, z, phi))
    x = u[None, :] * half[:, None] if u.ndim == 1 else u
    down = np.clip(s - ARC, 0, None)[:, None]
    rest_z = np.clip(H - down, 0, H)
    dip = (front(0 * x, rest_z) - front(x, rest_z)) * (0.35 + 0.65 * relax) * np.clip(down / (4 * MM), 0, 1)
    # Its free edges have sprung a little off the pocket, and throw a shadow there.
    f = np.clip(down / DROP, 0, 1)
    dip = dip - 0.9 * MM * np.sin(np.pi * np.clip(f * 1.25, 0, 1)) * np.abs(x / (tip_width(f, W / 2) + 1e-6)) ** 5 * relax * (np.abs(x) < W / 2)
    # Outward is toward the visitor when closed and away when open; the edges fall back from it as the pocket does.
    d = off - dip
    Y, Z = ys[:, None] + np.cos(ph)[:, None] * d, zs[:, None] + np.sin(ph)[:, None] * d
    # The ends of the fold are pressed flat, so that nothing shows of the hollow in it.
    e = np.clip((W / 2 - np.abs(x)) / (2.6 * MM), 0, 1)
    k = 1 - relax * np.clip(1 - down / (4 * MM), 0, 1) * (1 - np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1)))
    ymid = BACK_TOP - RT
    return np.stack([x, ymid + (Y - ymid) * k, H + (Z - H) * k], 2)


def flap_frame(A, relax, curl, at):
    """Where the seal sits: a point of the middle line and the direction of the paper there."""
    e = 1 * MM
    p = flap_points(np.array([at - e, at, at + e, ARC + DROP]), np.array([0.0]), np.zeros(4), 0, A, relax, curl)[:3, 0]
    down = Vector(p[2] - p[0]).normalized()
    x = Vector((1, 0, 0))
    outward = down.cross(x).normalized()          # closed: down = -z, so this is -y
    m = Matrix((x, -down, outward)).transposed().to_4x4()   # local x across, y up the flap, z out of the paper
    m.translation = Vector(p[1])
    return m


# ---------- the seal ----------

UNDER = -(FLAP_OFF - LAP) - 0.05 * MM                      # the pocket under the seal, below the flap it sits on


def crack():
    """The line the wax breaks along: across the lower right of the rim, steep and jagged. Any flatter, and the piece left behind smiles. Returns y (below the middle) at x."""
    rng = np.random.default_rng(21)
    xs = np.cumsum(np.concatenate([[-34.0], rng.uniform(1.5, 3.9, 28)]))
    ys = -14.6 + 0.80 * xs + np.where(np.arange(len(xs)) % 2, 1, -1) * rng.uniform(0.35, 1.5, len(xs)) + 0.9 * np.sin(xs * 0.16 + 1.0)
    fx = np.linspace(-34, 34, 500)
    fine = np.interp(fx, xs, ys) + 0.10 * np.interp(fx, np.linspace(-34, 34, 90), rng.standard_normal(90))
    return lambda x: np.interp(x, fx * MM, fine * MM)


def seal():
    """The wax: a pool that ran, pressed by a round die with the mark in it. Returns a maker of the whole of it, or of either piece of it once it has cracked."""
    n, half = 1700, 19.0 * MM
    die = 16.2 * MM                                # radius of the stamp that pressed it
    mask = mark_mask(n, half, 20.5 * MM)
    px = 2 * half / n
    relief = np.clip((blur(mask, 0.17 * MM / px) - 0.10) / 0.72, 0, 1)
    relief = blur(relief * relief * (3 - 2 * relief), 0.045 * MM / px)
    relief = relief * (0.90 + 0.10 * np.clip(blur(mask, 1.1 * MM / px), 0, 1))
    ph = np.random.default_rng(5).uniform(0, math.tau, 9)
    line = crack()

    def outline(th):
        edge = SEAL_R * (1 + 0.030 * np.sin(2 * th + ph[0]) + 0.026 * np.sin(3 * th + ph[1]) + 0.020 * np.sin(5 * th + ph[2]) + 0.011 * np.sin(8 * th + ph[3]) + 0.006 * np.sin(13 * th + ph[4]))
        for a0, amount, wide in ((-0.62, 0.17, 0.26), (3.75, 0.12, 0.22), (1.35, 0.07, 0.30)):     # where it ran before it set
            d = (th - a0 + math.pi) % math.tau - math.pi
            edge = edge + SEAL_R * amount * np.exp(-(d / wide) ** 2)
        return edge

    def broken(th):
        """How far out the crack lies in every direction."""
        r = np.linspace(0, 36 * MM, 1500)
        far = r[:, None] * np.sin(th) - line(r[:, None] * np.cos(th))
        under = far < 0
        k = np.maximum(np.argmax(under, 0), 1)
        i = np.arange(len(th))
        a, b = far[k - 1, i], far[k, i]
        return np.where(under.any(0), r[k - 1] + (r[1] - r[0]) * a / (a - b + 1e-15), np.inf)

    def shape(X, Y, rr, th, edge):
        """The top of the wax, and how much of the mark stands there."""
        wob = 0.35 * MM * (np.sin(2 * th + ph[5]) + 0.6 * np.sin(3 * th + ph[6]))
        thick = 5.2 * MM + 0.35 * MM * np.sin(2 * th + ph[7]) + 0.22 * MM * np.sin(5 * th + ph[8])
        gg = np.clip((rr - die - 0.15 * wob) / np.maximum(edge - die, 1e-6), 0, 1)       # 0 at the die's edge, 1 at the outside
        # From the die's wall over the pushed-up rim and down round the edge.
        rim = thick * np.sqrt(np.clip(1 - np.clip((gg - 0.36) / 0.64, 0, 1) ** 2.3, 0, 1))
        wall = np.clip((rr - die + 0.75 * MM) / (1.05 * MM), 0, 1)
        wall = wall * wall * (3 - 2 * wall)
        i = np.clip((X / half * 0.5 + 0.5) * n - 0.5, 0, n - 1.001)
        j = np.clip((Y / half * 0.5 + 0.5) * n - 0.5, 0, n - 1.001)
        i0, j0 = i.astype(int), j.astype(int)
        fi, fj = i - i0, j - j0
        samp = relief[j0, i0] * (1 - fi) * (1 - fj) + relief[j0, i0 + 1] * fi * (1 - fj) + relief[j0 + 1, i0] * (1 - fi) * fj + relief[j0 + 1, i0 + 1] * fi * fj
        ring = np.exp(-((rr - die + 2.1 * MM) / (0.30 * MM)) ** 2)
        inner = 1.7 * MM + 0.10 * MM * np.cos(rr / die * 1.5) + 0.45 * MM * (rr / die) ** 4 + 2.35 * MM * samp + 0.55 * MM * ring
        Z = inner * (1 - wall) + rim * wall + 0.05 * MM * np.sin(X * 900 + 2) * np.sin(Y * 760) * wall * (1 - gg)
        return np.where(gg >= 1, 0, Z), samp * (1 - wall)

    def rough(th, k, rows):
        """How the broken faces bulge and hollow, the same on both."""
        w = k / rows
        return 0.42 * MM * math.sin(math.pi * w) * (np.sin(th * 37 + w * 5) * 0.6 + np.sin(th * 83 + w * 9 + 1) * 0.4)

    cover_tip = SEAL_Z - TIP_TOP

    def bed(bx, by):
        """Underneath, flat as the paper it set on: up on the flap, and past the flap's point down on the pocket."""
        cover = tip_width(1 - np.clip(cover_tip + by, 0, None) / (0.55 * ARC + DROP), W / 2, 0.12) - 0.3 * MM      # the flap's own outline
        on = np.clip((cover - np.abs(bx)) / (0.5 * MM) + 0.5, 0, 1) * np.clip((cover_tip + by) / (0.5 * MM) + 0.5, 0, 1)
        return UNDER * (1 - on) + 0.02 * MM * on

    def make(kind, mats, parent):
        rows = 8
        if kind == 'rest':
            th = np.linspace(math.pi, math.tau, 4000)
            cut = broken(th) < outline(th)
            first, last = np.argmax(cut), len(cut) - 1 - np.argmax(cut[::-1])
            th = np.linspace(th[first], th[last], 460)
            edge = outline(th)
            near = np.minimum(broken(th), edge)
            f = np.linspace(0, 1, 90)[:, None] ** 0.8
            rr = near + (edge - near) * f
        else:
            segs = 900
            th = np.linspace(0, math.tau, segs, endpoint=False)
            edge = outline(th)
            far = np.minimum(broken(th), edge) if kind == 'main' else edge
            rr = (1 - (1 - np.linspace(0, 1, 280)) ** 1.25)[1:, None] * far
        cs, sn = np.cos(th), np.sin(th)
        Z, samp = shape(rr * cs, rr * sn, rr, th, edge)
        top = np.stack([rr * cs, rr * sn, Z], 2)
        blocks = []                                                  # (rows of points, material, mark)
        if kind == 'rest':
            foot = np.stack([np.stack([edge * k * cs, edge * k * sn, np.full_like(th, z)], 1) for k, z in ((1.0, 0.0), (1.004, UNDER * 0.45), (0.992, UNDER - 0.10 * MM))])
            blocks += [(top, 0, samp), (foot, 0, None)]
            rim, low, sign = top[0], np.full_like(th, UNDER - 0.10 * MM), 1
            split = near < edge * 0.9999
        else:
            rim, sign = top[-1], 1
            low = bed(rim[:, 0], rim[:, 1])
            split = far < edge * 0.9999
            blocks.append((top, 0, samp))
        r0 = np.hypot(rim[:, 0], rim[:, 1])
        wall = []
        for k in range(rows + 1):
            r = r0 + np.where(split, sign * rough(th, k, rows), -0.5 * MM * (k / rows) ** 2)
            wall.append(np.stack([r * cs, r * sn, rim[:, 2] * (1 - k / rows) + low * (k / rows)], 1))
        blocks.append((np.array(wall), np.where(split, 1, 2) if kind != 'rest' else np.ones(len(th), int), None))
        if kind != 'rest':
            br = np.linspace(1.0, 0.02, 60)[:, None]
            bx, by = wall[-1][:, 0] * br, wall[-1][:, 1] * br
            blocks.append((np.stack([bx, by, bed(bx, by)], 2), 2, None))
        pts, faces, which, marks, at = [], [], [], [], 0
        ring = kind != 'rest'
        for grid, m, mark in blocks:
            nr, nc = grid.shape[:2]
            idx = at + np.arange(nr * nc).reshape(nr, nc)
            q = np.concatenate([idx, idx[:, :1]], 1) if ring else idx
            quads = np.stack([q[:-1, :-1], q[1:, :-1], q[1:, 1:], q[:-1, 1:]], -1)
            pts.append(grid.reshape(-1, 3)); faces.append(quads.reshape(-1, 4))
            which.append(np.broadcast_to(np.asarray(m), (nr - 1, nc))[:, :quads.shape[1]].ravel())
            marks.append(np.zeros(nr * nc) if mark is None else mark.ravel())
            at += nr * nc
        pts, faces, which, marks = np.concatenate(pts), np.concatenate(faces).tolist(), np.concatenate(which).tolist(), np.concatenate(marks)
        if ring:                                                     # the middles, above and below
            segs = len(th)
            z0, _ = shape(np.zeros(1), np.zeros(1), np.zeros(1), np.zeros(1), np.full(1, SEAL_R))
            pts = np.concatenate([pts, [[0, 0, float(z0[0])], [0, 0, 0.02 * MM]]])
            marks = np.concatenate([marks, [float(relief[n // 2, n // 2]), 0]])
            faces += [(at, k, (k + 1) % segs) for k in range(segs)] + [(at - segs + k, at + 1, at - segs + (k + 1) % segs) for k in range(segs)]
            which += [0] * segs + [2] * segs
        me = bpy.data.meshes.new('Seal' + kind)
        me.from_pydata(pts.tolist(), [], faces)
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
        me.polygons.foreach_set('material_index', np.array(which, np.int32))
        at_ = me.attributes.new('mark', 'FLOAT', 'POINT')
        at_.data.foreach_set('value', marks.astype(np.float32))
        ob = C.link(bpy.data.objects.new('Seal' + kind, me), parent)
        for m in mats:
            ob.data.materials.append(m)
        return ob, pts
    return make, line


def chip(k, mat, parent):
    rng = random.Random(40 + k)
    bm = bmesh.new()
    size = rng.uniform(0.9, 1.7) * MM
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size)
    for v in bm.verts:
        v.co = Vector((v.co.x * rng.uniform(0.85, 1.15), v.co.y * rng.uniform(0.7, 1.0), v.co.z * rng.uniform(0.42, 0.55)))
    ob = C.mesh_object(f'Chip{k}', bm, parent, smooth=False)
    C.bevel(ob, 0.12 * MM, 2, 12)
    return C.assign(ob, mat), size * 0.45


# ---------- the card ----------

def rrect(w, h, r, seg=8):
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * i / seg)), cz + r * math.sin(math.radians(a0 + 90 * i / seg))) for i in range(seg + 1)]
    return pts


def slab(name, x, z, w, h, r, y0, y1, mat, parent, bev, uv=None):
    """A rounded plate, middle at x, z, from y0 (toward the visitor) to y1."""
    bm = bmesh.new()
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = rrect(w, h, r)
    front, back = [bm.verts.new((px, y0, pz)) for px, pz in pts], [bm.verts.new((px, y1, pz)) for px, pz in pts]
    bm.faces.new(front[::-1]); bm.faces.new(back)
    n = len(pts)
    for i in range(n):
        bm.faces.new((front[i], front[(i + 1) % n], back[(i + 1) % n], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    layer = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for l in f.loops:
            l[layer].uv = (l.vert.co.x / w + 0.5, l.vert.co.z / h + 0.5) if uv == 'unit' else (l.vert.co.x + x, l.vert.co.z + z)
    ob = C.mesh_object(name, bm, parent)
    ob.location = (x, 0, z)
    if bev:
        C.bevel(ob, bev, 3, 50)
    return C.assign(ob, mat)


def card(fibre, parent):
    """The web page: cut and laid up in coloured papers, so that every block has an edge. A whiter, cooler stock than the envelope."""
    g = C.link(bpy.data.objects.new('Card', None), parent)
    face = -CARD_T / 2
    white = laid_paper('CardWhite', (0.875, 0.885, 0.885), fibre, 0.0, 0.66, 0.035, 0.95, 13 * MM)
    slab('CardStock', 0, 0, CARD_W, CARD_H, 4.5 * MM, face, -face, white, g, 0.30 * MM)
    m = {k: laid_paper('Page' + k, col, fibre, 0.0, r, t, 0.95, 13 * MM) for k, col, r, t in (
        ('Bar', STONE, 0.75, 0.07), ('Ox', (0.118, 0.022, 0.022), 0.6, 0.14), ('Stone', tuple(0.74 * c for c in STONE), 0.75, 0.08), ('White', (0.92, 0.92, 0.90), 0.7, 0.03), ('Sage', (0.215, 0.268, 0.140), 0.6, 0.04))}
    button = C.principled('PageButton', (0.105, 0.143, 0.068), 0.34, Coat_Weight=0.5, Coat_Roughness=0.15)
    C.roughness_breakup(button, 500, 0.06)
    photo = C.principled('PagePhoto', (0.5, 0.5, 0.5), 0.34, Coat_Weight=0.4, Coat_Roughness=0.12)
    nt, bsdf = nodes(photo)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image, tex.interpolation = image('Photo', landscape(), True), 'Cubic'
    nt.links.new(tex.outputs[0], bsdf.inputs['Base Color'])

    top, left = CARD_H / 2, -CARD_W / 2

    def put(name, x0, y0, w, h, r, high, mat, bev=0.12, uv=None):
        """x0 from the left edge, y0 down from the top edge, all in millimetres."""
        return slab(name, left + (x0 + w / 2) * MM, top - (y0 + h / 2) * MM, w * MM, h * MM, r * MM, face - high * MM, face + 0.1 * MM, mat, g, bev * MM, uv)

    put('Bar', 3.0, 3.0, 174, 11.5, 2.4, 0.35, m['Bar'])
    for i, k in enumerate(('Ox', 'Stone', 'Sage')):
        put('Dot', 8.0 + i * 6.4, 6.75, 4.0, 4.0, 2.0, 0.75, m[k], 0.16)
    put('Address', 52, 5.7, 76, 6.1, 3.05, 0.65, m['White'], 0.14)
    put('AddressMark', 56, 7.75, 22, 2.0, 1.0, 0.82, m['Stone'], 0.08)
    put('Menu', 162, 7.0, 10, 1.0, 0.5, 0.6, m['Ox'], 0.08)
    put('Menu', 162, 9.4, 10, 1.0, 0.5, 0.6, m['Ox'], 0.08)
    put('Picture', 83, 20.0, 90, 55, 2.4, 0.55, photo, 0.16, 'unit')
    put('Head', 8, 21.5, 67, 8.4, 1.5, 0.62, m['Ox'], 0.18)
    put('Head', 8, 32.9, 47, 8.4, 1.5, 0.62, m['Ox'], 0.18)
    for i, w in enumerate((65, 59, 41)):
        put('Line', 8, 46.4 + i * 4.6, w, 2.0, 1.0, 0.42, m['Stone'], 0.1)
    put('Button', 8, 62.6, 37, 12.0, 6.0, 1.45, button, 0.42)
    put('ButtonLine', 17, 67.7, 15, 1.8, 0.9, 1.55, m['White'], 0.06)
    # A row of three, small enough to stand whole above the mouth of the envelope.
    for i, k in enumerate(('Sage', 'Bar', 'Ox')):
        put('Tile', 35.5 + i * 37.0, 82.5, 35, 17.5, 2.2, 0.5, m[k], 0.16)
    return g


# ---------- all of it ----------

def linked(ob, names):
    """A light for these objects only."""
    some = bpy.data.collections.new(ob.name + 'On')
    for n in names:
        some.objects.link(bpy.data.objects[n])
    ob.light_linking.receiver_collection = some


def fading():
    """The shadow thins out before the edge of the picture, wherever the object throws it."""
    nt, bsdf = nodes(bpy.data.materials['MatCatcher'])
    N, L = nt.nodes.new, nt.links.new
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    coord, sep, clear, mix = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeMixShader')
    L(coord.outputs['Window'], sep.inputs[0])
    kept = 1.0
    for axis, gone, whole in (('X', 0.03, 0.22), ('X', 0.95, 0.72), ('Y', 0.02, 0.16)):
        n = N('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHERSTEP'
        n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = gone, whole
        L(sep.outputs[axis], n.inputs['Value'])
        kept = mathn(nt, 'MULTIPLY', n.outputs[0], kept)
    L(kept, mix.inputs[0]); L(clear.outputs[0], mix.inputs[1]); L(bsdf.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs[0])


def lights(scene, r):
    """A key from the upper left that dies away across the envelope, a softer, higher one for the shadow on the ground, and a window for the wax to shine with."""
    f = Vector((0, 0, H * 0.7))

    def aim(ob, loc, at=f):
        ob.location = f + Vector(loc) * r
        ob.rotation_euler = (at - ob.location).to_track_quat('-Z', 'Y').to_euler()
    key = bpy.data.objects['Key']
    aim(key, (-2.9, -3.3, 8.2))
    key.data.size = 3.0 * r
    spared = bpy.data.objects['Rim'].light_linking.receiver_collection       # everything but the ground
    key.light_linking.receiver_collection = spared
    near = C.area_light('Near', f, f + Vector((1, 0, 0)), 0.7 * r, 47 * r * r, (1.0, 0.985, 0.96))
    aim(near, (-1.75, -1.15, 1.6), f + Vector((-0.45 * r, 0, 0.2 * r)))
    near.light_linking.receiver_collection = spared
    near.visible_camera = near.visible_glossy = False
    ground = C.area_light('GroundKey', f, f + Vector((1, 0, 0)), 5.0 * r, 2000 * r * r, (1.0, 0.985, 0.96))
    aim(ground, (-3.6, -2.9, 7.4))
    ground.data.shape = 'DISK'
    ground.visible_camera = ground.visible_glossy = False
    linked(ground, ['Catcher'])
    lift = C.area_light('GroundLift', f, f + Vector((1, 0, 0)), 6.0 * r, 520 * r * r, (1.0, 0.97, 0.92))      # throws no shadow, so that the shadow never goes black
    aim(lift, (0.5, -2.0, 8.4))
    lift.data.use_shadow = lift.visible_camera = lift.visible_glossy = False
    linked(lift, ['Catcher'])
    fading()
    for name, loc, size, power in (('SealWindow', (-2.6, -4.2, 5.2), (2.4, 2.4), 9.0), ('SealStrip', (4.4, -3.4, 2.0), (0.7, 4.0), 2.6), ('SealLeft', (-4.6, -2.6, 1.0), (0.8, 4.4), 3.4)):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0] * r, size[1] * r, 1))
        ob = C.mesh_object(name, bm, smooth=False)
        aim(ob, loc)
        C.assign(ob, C.emission('Mat' + name, (1, 0.98, 0.95), power))
        ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False


FOOT = PAPER / 2 + LAP                                      # the middle of the bottom crease stands this high
CRACK, FREE, LAND = 0.07, 0.20, 0.35


def build(scene):
    S.clear()
    S.update(pocket=[], sheets=[], chips=[])
    root = C.link(bpy.data.objects.new('letter', None))
    body = C.link(bpy.data.objects.new('Envelope', None), root)     # turns about its bottom fold
    body.location.z = FOOT
    fibre = image('Fibres', fibres())
    paper = laid_paper('LaidCream', CREAM, fibre, shade=0.95, reach=6 * MM)
    lining = laid_paper('Lining', (0.118, 0.020, 0.021), fibre, 0.0, 0.62, 0.16)
    wax, fresh = wax_material(), wax_material('WaxBreak', True)
    under = C.principled('WaxUnder', (0.105, 0.009, 0.010), 0.34, Subsurface_Weight=0.25, Subsurface_Radius=(1.0, 0.16, 0.10), Subsurface_Scale=0.002)
    C.roughness_breakup(under, 260, 0.12, 0.25)

    S['curve'] = flap_curve()
    S['body'] = body
    pocket(paper, body)
    bottom_flap(paper, body)

    # The lining goes down inside the back.
    zs, xs = np.linspace(8 * MM, H - 0.3 * MM, 60), np.linspace(-W / 2 + 4 * MM, W / 2 - 4 * MM, 40)
    X, Z = np.meshgrid(xs, zs)
    sheet('LiningBack', np.stack([X, back(X, Z) - PAPER / 2 - 0.12 * MM, Z], 2), np.stack([X, Z], 2), lining, body, 0.16 * MM, 0)

    u = np.linspace(-1, 1, 121)
    u = np.sign(u) * (1 - (1 - np.abs(u)) ** 1.5)
    s = np.concatenate([np.linspace(0, ARC, 22)[:-1], ARC + np.linspace(0, 8 * MM, 9)[:-1], ARC + 8 * MM + (1 - (1 - np.linspace(0, 1, 74)) ** 1.5) * (DROP - 8 * MM)])

    def width(s):
        return tip_width(np.clip((s - 0.9 * ARC) / (ARC + DROP - 0.9 * ARC), 0, 1), W / 2, 0.12)
    half = width(s)
    inset = 8.0 * MM
    half_in = np.maximum(half - inset * 1.25, 0.3 * MM)
    keep = s < s[-1] - 10 * MM
    for name, ss, hh, off, mat, th, bev in (('Flap', s, half, 0.0, paper, PAPER, 0.20 * MM), ('LiningFlap', s[keep], half_in[keep], -(PAPER / 2 + 0.10 * MM), lining, 0.16 * MM, 0)):
        P = flap_points(ss, u, hh, off, math.pi, 1.0, 0.0)
        ob = sheet(name, P, np.stack([u[None, :] * hh[:, None], np.repeat(ss[:, None], len(u), 1)], 2), mat, body, th, bev)
        S['sheets'].append((ob, ss, u, hh, off))
    # A double rule in oxblood, printed along the flap's edges and on over the fold.
    ink = laid_paper('Rule', (0.135, 0.022, 0.022), fibre, 0.6, 0.62, 0.2)
    slope = np.sqrt(1 + np.gradient(half, s) ** 2)
    on = half > 10 * MM * slope                                      # they end under the seal
    for side in (-1, 1):
        for a, b in ((4.2, 6.6), (7.9, 8.6)):
            xs = side * np.stack([half - (a + (b - a) * k / 2) * MM * slope for k in range(3)], 1)[on]
            xs = xs[:, ::side]
            off = PAPER / 2 + 0.025 * MM
            P = flap_points(s[on], xs, None, off, math.pi, 1.0, 0.0)
            ob = sheet('Rule', P, np.stack([xs, np.repeat(s[on][:, None], 3, 1)], 2), ink, body, 0.02 * MM, 0)
            S['sheets'].append((ob, s[on], xs, None, off))

    at = S['at'] = ARC + (H - SEAL_Z)
    make, line = seal()
    S['whole'], _ = make('whole', (wax, fresh, under), body)
    S['main'], pts = make('main', (wax, fresh, under), root)
    S['rest'], _ = make('rest', (wax, fresh, under), body)
    S['outline'] = pts[np.unique(np.concatenate([furthest(pts), np.arange(0, len(pts), 97)]))]
    S['set'] = Matrix.Translation((0, -PAPER / 2, 0)) @ flap_frame(math.pi, 1.0, 0.0, at)
    S['whole'].matrix_local = S['rest'].matrix_local = S['set']

    # What it leaves behind: on the pocket between the crack and where the flap's point lay, and on the flap.
    stain = C.principled('Stain', (0.17, 0.017, 0.017), 0.42, Specular_IOR_Level=0.4)
    q = np.linspace(-14 * MM, 6 * MM, 400)
    reach = width(np.clip(at - q, 0, ARC + DROP)) 
    x = np.linspace(-19 * MM, 19 * MM, 260)
    upper = np.interp(np.abs(x), np.maximum.accumulate(reach), q)
    lower = line(x) - 1.5 * MM
    k = np.linspace(0, 1, 110)[:, None]
    Y = lower * (1 - k) + np.maximum(upper, lower + 0.1 * MM) * k
    X, Z = np.repeat(x[None], 110, 0), SEAL_Z + Y
    torn('StainPocket', np.stack([X, -front(X, Z) - LAP - PAPER / 2 - 0.05 * MM, Z], 2), X, Y, stain, body)
    ss = np.linspace(at - 17 * MM, s[-1] - 1.4 * MM, 130)
    xs = np.linspace(-1, 1, 180)[None] * np.minimum(width(ss) - 1.2 * MM, 19 * MM)[:, None]
    off = PAPER / 2 + 0.045 * MM
    ob = torn('StainFlap', flap_points(ss, xs, None, off, math.pi, 1.0, 0.0), xs, np.repeat(at - ss[:, None], 180, 1), stain, body)
    S['sheets'].append((ob, ss, xs, None, off))

    rng = random.Random(9)
    for k in range(11):
        ob, low = chip(k, wax if k % 3 else fresh, root)
        cx = rng.uniform(-17, 17) * MM
        S['chips'].append((ob, low, Vector((cx, float(line(cx)), rng.uniform(1.5, 3.5) * MM)), rng.uniform(0.09, 0.17), rng.uniform(-0.12, 0.30), rng.uniform(0.12, 0.40), rng.uniform(-0.05, 0.40), [rng.uniform(-9, 9) for _ in range(3)]))
    S['card'] = card(fibre, body)

    # Where the seal comes to rest: on the ground, leaning back on the envelope.
    turn = leaning(REST_LEAN, REST_ROLL)
    v = S['outline'] @ np.array(turn).T
    v[:, 2] -= v[:, 2].min()
    a = Matrix.Rotation(LEAN, 4, 'X')
    zl = (v[:, 2] - FOOT) / math.cos(LEAN)
    xw = v[:, 0] + REST_X
    wall = -(front(xw, np.clip(zl, 0, H)) + LAP + PAPER / 2) / math.cos(LEAN) - zl * math.sin(LEAN)
    y = float(np.min((wall - v[:, 1])[zl > 6 * MM])) - 0.15 * MM
    S['toe'] = float(v[np.argmin(v[:, 2]), 1]) + y
    act(0)
    return root


REST_LEAN, REST_ROLL, REST_X = math.radians(17), math.radians(-12), -53 * MM


def furthest(pts):
    """Enough of the points to find the lowest of them, however the seal is turned: the furthest out in many directions."""
    rng = np.random.default_rng(1)
    d = rng.standard_normal((1500, 3))
    return np.argmax(pts @ d.T, axis=0)


def leaning(beta, roll):
    """The seal upright, its face to the visitor, leaning back by beta and rolled in its own plane."""
    up, out = Vector((0, math.sin(beta), math.cos(beta))), Vector((0, -math.cos(beta), math.sin(beta)))
    return Matrix((Vector((1, 0, 0)), up, out)).transposed() @ Matrix.Rotation(roll, 3, 'Z')


def standing(beta, roll, x, hop=0.0):
    """The seal on the ground, its toe where it stays."""
    turn = leaning(beta, roll)
    v = S['outline'] @ np.array(turn).T
    k = int(np.argmin(v[:, 2]))
    m = turn.to_4x4()
    m.translation = Vector((x, S['toe'] - v[k, 1], hop - v[k, 2]))
    return m


def bounce(t, turns):
    """0, away and back, and still at t = 1."""
    return math.sin(t * math.tau * turns) * math.exp(-3.5 * t) * (1 - t)


def act(t):
    # A held breath: the flap presses in, then strains against the wax. The wax cracks, holds a moment more, and lets go.
    press = ease(part(t, 0.0, 0.06)) * (1 - ease(part(t, 0.05, 0.11)))
    strain = ease(part(t, CRACK - 0.01, FREE))
    go = part(t, 0.27, 0.67)
    opened = 180 * ease(go ** 0.90)
    late = part(t, 0.58, 0.92)
    A = math.pi - math.radians(max(opened, 6.0 * strain) if go < 0.5 else opened) - math.radians(5.0) * ease(part(t, 0.45, 0.67)) - math.radians(5) * bounce(late, 1.5)
    relax = 1 - 0.85 * ease(part(opened, 12, 90))
    curl = min(0.62 * math.sin(math.pi * go), 0.7 * max(0.0, math.pi - A - math.radians(7)))     # the point follows the fold, and never through the pocket
    for ob, ss, u, hh, off in S['sheets']:
        ob.data.vertices.foreach_set('co', flap_points(ss, u, hh, off, A, relax, curl).astype(np.float32).ravel())
        ob.data.update()
    mouth = ease(part(opened, 20, 110))
    for ob, points in S['pocket']:
        ob.data.vertices.foreach_set('co', points(mouth).astype(np.float32).ravel())
        ob.data.update()

    lean = LEAN + math.radians(-0.9) * press + math.radians(1.3) * strain * (1 - ease(part(t, FREE, 0.30))) - math.radians(1.3) * math.sin(math.pi * part(t, 0.38, 0.68)) + math.radians(0.8) * math.sin(math.pi * part(t, 0.68, 0.94))
    S['body'].rotation_euler = (lean, 0, 0)
    body = Matrix.Translation((0, 0, FOOT)) @ Matrix.Rotation(lean, 4, 'X')

    # The seal: whole, cracked and carried by the flap, falling, rocking to rest against the envelope.
    S['whole'].hide_render = t >= CRACK
    S['main'].hide_render = S['rest'].hide_render = t < CRACK

    def carried(t):
        s = ease(part(t, CRACK - 0.01, FREE))
        m = flap_frame(math.pi - math.radians(6.0) * s, 1.0, 0.0, S['at'])
        n = m.to_3x3()
        return Matrix.Translation(n @ Vector((0, 1.3 * MM * ease(part(t, CRACK, 0.14)), PAPER / 2))) @ m
    if t < FREE:
        S['main'].matrix_local = body @ carried(t)
    elif t < LAND:
        q = part(t, FREE, LAND)
        a = Matrix.Translation((0, 0, FOOT)) @ Matrix.Rotation(LEAN + math.radians(1.3), 4, 'X') @ carried(FREE)
        b = standing(math.radians(-5), math.radians(-26), REST_X)
        p = a.translation.lerp(b.translation, q)
        p.y -= 9 * MM * math.sin(math.pi * q) ** 0.8
        p.z = a.translation.z + (b.translation.z - a.translation.z) * (1.35 * q * q - 0.35 * q)
        m = a.to_quaternion().slerp(b.to_quaternion(), q).to_matrix().to_4x4()
        m.translation = p
        S['main'].matrix_local = m
    else:
        fall = part(t, LAND + 0.03, LAND + 0.15)
        beta = math.radians(-5) + (REST_LEAN + math.radians(5)) * fall ** 1.9 - math.radians(4.0) * math.sin(math.pi * part(t, LAND + 0.15, LAND + 0.23))
        rock = part(t, LAND, LAND + 0.34)
        roll = REST_ROLL + (math.radians(-26) - REST_ROLL) * math.cos(rock * math.tau * 1.4) * math.exp(-3.6 * rock) * (1 - rock)
        hop = part(t, LAND, LAND + 0.07)
        S['main'].matrix_local = standing(beta, roll, REST_X, 5 * MM * 4 * hop * (1 - hop))

    # The card: a dip, a quick rise, a small settle.
    c = part(t, 0.53, 0.985)
    over = math.sin(math.pi * part(c, 0.62, 1.0)) * 0.030
    S['card'].location = (0, -0.2 * MM - 1.2 * MM * mouth, 3.5 * MM + CARD_H / 2 - 1.5 * MM * math.sin(math.pi * part(t, 0.45, 0.58)) + RISE * (ease(c ** 0.80) + over))
    S['card'].rotation_euler = (0, math.radians(0.5) * math.sin(math.pi * c), 0)

    # Crumbs fly from the crack, fall, and lie where they fell.
    still = Matrix.Translation((0, 0, FOOT)) @ Matrix.Rotation(LEAN, 4, 'X') @ S['set']
    for ob, low, at, when, vx, vy, vz, spin in S['chips']:
        ob.hide_render = t < when
        start = still @ at
        q = max(0.0, t - when) * 0.85
        fall = (vz + math.sqrt(vz * vz + 2 * 9.8 * (start.z - low))) / 9.8
        a, b = min(q, fall), clamp(q - fall, 0, 2 * 0.30 / 9.8)
        far = a + 0.45 * b
        ob.location = (start.x + vx * far, start.y - vy * far, max(low, start.z + vz * a - 4.9 * a * a if q < fall else low + 0.30 * b - 4.9 * b * b))
        turn = ease(clamp(q / (fall + 0.06)))
        ob.rotation_euler = (spin[0] * (1 - turn), spin[1] * (1 - turn), spin[2])
