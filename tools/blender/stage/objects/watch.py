"""Music for Galaxy Watch: a steel watch with a bezel that turns, on a stitched leather strap, playing a song.
Pressed, the bezel clicks round, one record slides away for the next, the progress runs back to the start and the song begins."""
import math, os
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, part, spring

MM = 0.001
FONTS = os.path.join(C.HERE, '..', 'fonts')
WIDE = os.path.join(FONTS, 'Archivo-Wide-600.ttf')
MID = os.path.join(FONTS, 'Archivo-Wide-560.ttf')

BAR = (21.9, -7.6)           # the spring bars: up from the middle of the case, and behind its face
LEAN = math.radians(10)      # it rests on its strap, looking up a little
CAMERA = dict(yaw=24, pitch=14)
CLICKS, CLICK = 5, 6.0       # the bezel's clicks, degrees each
TILE = 15.4                  # the record's picture, mm
TILE_Y = 5.3
ARC = (15.95, 16.95)         # the progress ring, inner and outer
SLIDE = 21.0                 # how far a record travels
PLAYED = 0.64

ACT = {}


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


VIOLET, TEAL = lin('#7d86ff'), lin('#35e0c4')


# ---------------------------------------------------------------- materials

def bsdf_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def node(nt, kind, **values):
    n = nt.nodes.new('ShaderNode' + kind)
    for k, v in values.items():
        if hasattr(n, k):
            setattr(n, k, v)
        else:
            n.inputs[k.replace('_', ' ')].default_value = v
    return n


def maths(nt, op, a, b=None, c=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def noise_of(nt, vec, scale, detail=5, rough=0.6):
    n = node(nt, 'TexNoise', Scale=scale, Detail=detail, Roughness=rough)
    nt.links.new(vec, n.inputs['Vector'])
    return n.outputs['Fac']


def remap(nt, fac, lo, hi, a=0.3, b=0.7):
    r = node(nt, 'MapRange', From_Min=a, From_Max=b, To_Min=lo, To_Max=hi)
    nt.links.new(fac, r.inputs['Value'])
    return r.outputs['Result']


def bump(nt, height, strength, dist, normal=None):
    b = node(nt, 'Bump', Strength=strength, Distance=dist)
    nt.links.new(height, b.inputs['Height'])
    if normal:
        nt.links.new(normal, b.inputs['Normal'])
    return b.outputs['Normal']


def turned_steel(name, color, rough, strength=0.25, aniso=0.75):
    """Steel brushed round its axis: the lines run with the angle, and the light fans out across them."""
    mat = C.principled(name, color, rough, 1.0, Anisotropic=aniso)
    nt, bs = mat.node_tree, bsdf_of(mat)
    co = node(nt, 'TexCoord').outputs['Object']
    sep = node(nt, 'SeparateXYZ')
    nt.links.new(co, sep.inputs[0])
    x, y, z = sep.outputs
    ang = maths(nt, 'ARCTAN2', y, x)
    rad = maths(nt, 'SQRT', maths(nt, 'ADD', maths(nt, 'MULTIPLY', x, x), maths(nt, 'MULTIPLY', y, y)))
    com = node(nt, 'CombineXYZ')
    nt.links.new(maths(nt, 'MULTIPLY', rad, 1000.0), com.inputs[0])
    nt.links.new(maths(nt, 'MULTIPLY', z, 1000.0), com.inputs[1])
    nt.links.new(maths(nt, 'MULTIPLY', ang, 1.1), com.inputs[2])
    fine = noise_of(nt, com.outputs[0], 9.0, 5, 0.75)
    nt.links.new(remap(nt, fine, rough - 0.10, rough + 0.12), bs.inputs['Roughness'])
    nt.links.new(bump(nt, fine, strength, 0.00002), bs.inputs['Normal'])
    tan = node(nt, 'Tangent', direction_type='RADIAL', axis='Z')
    nt.links.new(tan.outputs[0], bs.inputs['Tangent'])
    return mat


def straight_steel(name, color, rough, stretch, strength=0.25):
    mat = C.principled(name, color, rough, 1.0)
    nt, bs = mat.node_tree, bsdf_of(mat)
    m = node(nt, 'Mapping')
    m.inputs['Scale'].default_value = stretch
    nt.links.new(node(nt, 'TexCoord').outputs['Object'], m.inputs['Vector'])
    fine = noise_of(nt, m.outputs[0], 6000, 4, 0.7)
    nt.links.new(remap(nt, fine, rough - 0.08, rough + 0.12), bs.inputs['Roughness'])
    nt.links.new(bump(nt, fine, strength, 0.00002), bs.inputs['Normal'])
    return mat


def band_steel(name, color, rough):
    """The flank of the case and its horns: one brush stroke all round, whichever way the metal turns. 'rest' is each point before the horns were bent."""
    mat = C.principled(name, color, rough, 1.0, Anisotropic=0.5)
    nt, bs = mat.node_tree, bsdf_of(mat)
    m = node(nt, 'Mapping')
    m.inputs['Scale'].default_value = (0.012, 0.012, 1)
    nt.links.new(node(nt, 'Attribute', attribute_name='rest').outputs['Vector'], m.inputs['Vector'])
    fine = noise_of(nt, m.outputs[0], 7.0, 4, 0.7)
    nt.links.new(remap(nt, fine, rough - 0.035, rough + 0.045), bs.inputs['Roughness'])
    nt.links.new(bump(nt, fine, 0.10, 0.00002), bs.inputs['Normal'])
    nt.links.new(node(nt, 'Tangent', direction_type='RADIAL', axis='Z').outputs[0], bs.inputs['Tangent'])
    return mat


def leather(name, color, grain=1.0, rough=0.5):
    """Full-grain calf: pebbles of two sizes with creases between them, a little worn on the high spots."""
    mat = C.principled(name, color, rough, Specular_IOR_Level=0.42)
    nt, bs = mat.node_tree, bsdf_of(mat)
    uv = node(nt, 'TexCoord').outputs['UV']
    warp = node(nt, 'TexNoise', Scale=500, Detail=3)
    nt.links.new(uv, warp.inputs['Vector'])
    add = node(nt, 'VectorMath', operation='MULTIPLY_ADD')
    nt.links.new(warp.outputs['Color'], add.inputs[0])
    add.inputs[1].default_value = (0.0007, 0.0007, 0)
    nt.links.new(uv, add.inputs[2])
    cells = node(nt, 'TexVoronoi', feature='DISTANCE_TO_EDGE', Scale=1750)
    nt.links.new(add.outputs[0], cells.inputs['Vector'])
    small = node(nt, 'TexVoronoi', feature='DISTANCE_TO_EDGE', Scale=4200)
    nt.links.new(add.outputs[0], small.inputs['Vector'])
    big = remap(nt, cells.outputs[0], 0, 1, 0.0, 0.24)
    tiny = remap(nt, small.outputs[0], 0, 1, 0.0, 0.25)
    height = maths(nt, 'ADD', maths(nt, 'MULTIPLY', big, 0.7), maths(nt, 'MULTIPLY', tiny, 0.3))
    nt.links.new(bump(nt, height, 0.50 * grain, 0.00012), bs.inputs['Normal'])
    cloud = noise_of(nt, uv, 130, 4)
    mix = node(nt, 'Mix', data_type='RGBA')
    mix.inputs[6].default_value = (*[c * 0.62 for c in color], 1)
    mix.inputs[7].default_value = (*[min(1, c * 1.25) for c in color], 1)
    nt.links.new(maths(nt, 'MULTIPLY', remap(nt, height, 0.35, 1.0, 0.1, 0.9), remap(nt, cloud, 0.65, 1.0)), mix.inputs[0])
    nt.links.new(mix.outputs[2], bs.inputs['Base Color'])
    nt.links.new(remap(nt, height, rough + 0.16, rough - 0.05, 0.1, 0.9), bs.inputs['Roughness'])
    return mat


def screen_mat(name, color=None, strength=1.0, image=None, head=None, fade=None):
    """Light from the display. fade = (from, to): it dims away between these distances from the middle, mm. 'Gain' fades the whole of it."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, em = node(nt, 'OutputMaterial'), node(nt, 'Emission', Strength=strength)
    alpha = None
    if color:
        em.inputs[0].default_value = (*color, 1)
    if image:
        tex = node(nt, 'TexImage', image=image, extension='CLIP', interpolation='Cubic')
        nt.links.new(tex.outputs['Color'], em.inputs[0])
        alpha = tex.outputs['Alpha']
    if fade:
        co = node(nt, 'TexCoord')
        co.object = head
        sep = node(nt, 'SeparateXYZ')
        nt.links.new(co.outputs['Object'], sep.inputs[0])
        x, y, _ = sep.outputs
        dist = maths(nt, 'SQRT', maths(nt, 'ADD', maths(nt, 'MULTIPLY', x, x), maths(nt, 'MULTIPLY', y, y)))
        f = remap(nt, dist if fade[2] else maths(nt, 'ABSOLUTE', x), 1, 0, fade[0] * MM, fade[1] * MM)
        alpha = f if alpha is None else maths(nt, 'MULTIPLY', alpha, f)
    if alpha is None:
        nt.links.new(em.outputs[0], out.inputs[0])
    else:
        mix, clear, gain = node(nt, 'MixShader'), node(nt, 'BsdfTransparent'), node(nt, 'Value')
        gain.name = 'Gain'
        gain.outputs[0].default_value = 1.0
        nt.links.new(maths(nt, 'MULTIPLY', alpha, gain.outputs[0]), mix.inputs[0])
        nt.links.new(clear.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
    return mat


def cover_mat():
    """The crystal over the display. Light passes straight through it, so the black stays black. Its anti-reflective coat leaves one thin crescent
    of a window, close inside the rim, that creeps round as the watch turns."""
    mat = bpy.data.materials.new('Cover')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, add, clear, em = node(nt, 'OutputMaterial'), node(nt, 'AddShader'), node(nt, 'BsdfTransparent'), node(nt, 'Emission', Strength=1.0)
    co = node(nt, 'TexCoord')
    sep, ref = node(nt, 'SeparateXYZ'), node(nt, 'SeparateXYZ')
    nt.links.new(co.outputs['Object'], sep.inputs[0])
    nt.links.new(co.outputs['Reflection'], ref.inputs[0])
    x, y, _ = sep.outputs
    az = maths(nt, 'ARCTAN2', ref.outputs[0], maths(nt, 'MULTIPLY', ref.outputs[1], -1.0))
    mid = maths(nt, 'ADD', math.radians(152), maths(nt, 'MULTIPLY', az, -0.30))
    rad = maths(nt, 'SQRT', maths(nt, 'ADD', maths(nt, 'MULTIPLY', x, x), maths(nt, 'MULTIPLY', y, y)))
    near = maths(nt, 'DIVIDE', maths(nt, 'ADD', maths(nt, 'MULTIPLY', x, maths(nt, 'COSINE', mid)), maths(nt, 'MULTIPLY', y, maths(nt, 'SINE', mid))), maths(nt, 'ADD', rad, 1e-6))
    share = node(nt, 'MapRange', interpolation_type='SMOOTHSTEP', From_Min=0.62, From_Max=0.99)
    nt.links.new(near, share.inputs['Value'])
    share = share.outputs['Result']
    inner = maths(nt, 'SUBTRACT', 18.12 * MM, maths(nt, 'MULTIPLY', share, 0.86 * MM))
    line = remap(nt, maths(nt, 'SUBTRACT', rad, inner), 0, 1, 0, 0.05 * MM)
    stop = remap(nt, rad, 1, 0, 18.10 * MM, 18.14 * MM)
    power = maths(nt, 'MULTIPLY', maths(nt, 'MULTIPLY', line, stop), maths(nt, 'MULTIPLY', share, 0.21))
    em.inputs['Color'].default_value = (0.62, 0.72, 1.0, 1)
    nt.links.new(power, em.inputs['Strength'])
    nt.links.new(clear.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    return mat


# ---------------------------------------------------------------- shapes, in mm

def grid_mesh(name, P, parent, mats, closed_u=False, smooth=True, uv=None):
    """A mesh from an array of points (rows, columns, 3)."""
    r, c = P.shape[:2]
    cc = c if closed_u else c - 1
    i, j = np.meshgrid(np.arange(r - 1), np.arange(cc), indexing='ij')
    a, b = i * c + j, i * c + (j + 1) % c
    faces = np.stack([a, b, b + c, a + c], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.from_pydata((P.reshape(-1, 3) * MM).tolist(), [], faces.tolist())
    me.update()
    me.shade_smooth() if smooth else me.shade_flat()
    if uv is not None:
        lay = me.uv_layers.new(name='UVMap')
        U = uv                       # one column more than the points when closed_u, for the seam
        q = np.stack([U[i, j], U[i, j + 1], U[i + 1, j + 1], U[i + 1, j]], -2).reshape(-1, 2)
        lay.data.foreach_set('uv', q.astype(np.float32).ravel())
    ob = C.link(bpy.data.objects.new(name, me), parent)
    for m in mats:
        me.materials.append(m)
    return ob


def turned(name, profile, parent, mat, steps=192, split=28):
    ob = C.lathe(name, [(r * MM, z * MM) for r, z in profile], steps, parent)
    ob.data.materials.append(mat)
    ob.modifiers.new('Edge', 'EDGE_SPLIT').split_angle = math.radians(split)
    return ob


def knurled(name, r, z0, z1, teeth, depth, parent, mat, straight=False):
    """A sleeve about Z with a coin edge, or a diamond knurl."""
    n = teeth * 8
    pitch = math.tau * r / teeth
    rows = 14 if straight else max(10, int((z1 - z0) / pitch * 8))
    phi, z = np.arange(n) / n, np.linspace(z0, z1, rows + 1)
    ph, zz = np.meshgrid(phi, z)
    tri = lambda v: np.abs((v % 1.0) * 2 - 1)
    if straight:
        cut = (0.5 + 0.5 * np.cos(ph * teeth * math.tau)) ** 0.75
    else:
        cut = np.clip(1.7 * np.minimum(tri(ph * teeth + zz / pitch / 2), tri(ph * teeth - zz / pitch / 2)), 0, 1)
    end = np.clip(np.minimum(zz - z0, z1 - zz) / 0.35, 0, 1)
    rad = r - depth * (1 - cut) - 0.30 * (1 - np.sqrt(1 - (1 - end) ** 2))
    P = np.stack([rad * np.cos(ph * math.tau), rad * np.sin(ph * math.tau), zz], -1)
    return grid_mesh(name, P, parent, [mat], closed_u=True)


def disc(name, r, z, parent, mat, x=0.0, y=0.0, steps=96):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=r * MM, segments=steps)
    ob = C.mesh_object(name, bm, parent, smooth=False)
    ob.location = Vector((x, y, z)) * MM
    ob.data.materials.append(mat)
    return ob


def flat(name, polys, z, parent, mat):
    bm = bmesh.new()
    for p in polys:
        bm.faces.new([bm.verts.new((x * MM, y * MM, 0)) for x, y in p])
    ob = C.mesh_object(name, bm, parent, smooth=False)
    ob.location.z = z * MM
    ob.data.materials.append(mat)
    return ob


# ---------------------------------------------------------------- the two records

def paint(name, picture, n=720):
    """Paints a square picture from a function of x, y in -1..1 (sRGB, 0..1), with the round corners of a cover."""
    ss = 2
    v = (np.arange(n * ss) + 0.5) / (n * ss) * 2 - 1
    x, y = np.meshgrid(v, v)
    rgb = np.clip(picture(x, y), 0, 1)
    rc = 0.20
    qx, qy = np.abs(x) - (1 - rc), np.abs(y) - (1 - rc)
    inside = (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) <= rc).astype(np.float32)
    px = np.concatenate([rgb, inside[..., None]], -1).reshape(n, ss, n, ss, 4).mean((1, 3)).astype(np.float32)
    im = bpy.data.images.new(name, n, n, alpha=True)
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def hexes(*hs):
    return [np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]) for h in hs]


def blend(y, stops):
    ys = [s[0] for s in stops]
    cols = hexes(*[s[1] for s in stops])
    return np.stack([np.interp(y, ys, [c[k] for c in cols]) for k in range(3)], -1)


def night_drive(x, y):
    hz = -0.18
    a = blend(y, [(hz, '#ffb24a'), (0.02, '#ff4f7f'), (0.40, '#7a2bd0'), (1.0, '#160b46')])
    over = lambda m, c: np.where(m[..., None], c, a)
    # The sun, going down in slices.
    sx, sy, sr = 0.0, 0.14, 0.52
    sun = np.hypot(x - sx, y - sy) < sr
    slit = np.zeros_like(sun)
    for k, w in enumerate((0.055, 0.045, 0.035, 0.024, 0.014)):
        slit |= np.abs(y - (hz + 0.055 + k * 0.105)) < w / 1.4
    a = over(sun & ~slit, blend(y, [(hz, '#ff3f8e'), (0.25, '#ffb13d'), (0.66, '#fff08a')]))
    for h, col, f, s in ((0.30, '#4a1a8c', 1.3, 0.4), (0.19, '#260f5c', 2.3, 2.2)):
        ridge = hz + h * (np.abs(((x * f + s) % 1.0) * 2 - 1) ** 0.9) * np.clip(np.abs(x) * 1.5 - 0.28, 0, 1)
        a = over((y < ridge) & (y > hz), hexes(col)[0])
    ground = y <= hz
    d = np.clip((hz - y) / (hz + 1), 0, 1)
    a = over(ground, blend(-d, [(-1, '#0b0524'), (0, '#3a1470')]))
    half = 0.045 + 0.80 * d
    a = over(ground & (np.abs(x) < half), blend(-d, [(-1, '#120b2c'), (0, '#1d0f3f')]))
    a = over(ground & (np.abs(np.abs(x) - half) < 0.012 + 0.05 * d), hexes('#ff5fb0')[0])
    z = 1 / (d + 0.12)
    a = over(ground & (np.abs(x) < 0.006 + 0.045 * d) & ((z * 1.15) % 1.0 < 0.55) & (d > 0.03), hexes('#fff2c2')[0])
    # Tail lights, some way ahead.
    for s in (-1, 1):
        r = np.hypot(x - 0.20 - s * 0.062, (y + 0.40) * 1.5)
        a = a + np.exp(-(r / 0.055) ** 2)[..., None] * np.array([1.0, 0.10, 0.08]) + (r < 0.026)[..., None] * 0.6
    return a


def slow_tide(x, y):
    a = blend(y, [(-0.1, '#ffe9c4'), (0.45, '#ffd0a6'), (1.0, '#f79a86')])
    a = np.where((np.hypot(x - 0.22, y - 0.36) < 0.36)[..., None], hexes('#fff9ea')[0], a)
    for base, amp, f, ph, col, foam in ((0.16, 0.085, 2.3, 0.4, '#8fe0cf', '#ffffff'), (-0.06, 0.10, 1.9, 2.1, '#35b9b0', '#c9fff0'), (-0.32, 0.11, 2.2, 4.0, '#138a98', '#8ef0e0'),
                                       (-0.58, 0.10, 1.7, 5.6, '#0c5d7c', '#4fd0d0'), (-0.82, 0.08, 2.4, 1.2, '#0a3a5c', '#2aa0b8')):
        w = base + amp * (np.sin(x * f * 1.5 + ph) + 0.35 * np.sin(x * f * 3.4 + ph * 2))
        a = np.where((y < w)[..., None], hexes(col)[0] * (1 + 0.10 * np.clip((y - w) * 3 + 0.4, -1, 1))[..., None], a)
        a = np.where(((y < w) & (y > w - 0.028))[..., None], hexes(foam)[0], a)
    return a


# ---------------------------------------------------------------- the display

def arc_points(share, r0, r1, z, n=160):
    """The progress ring up to its share, with round ends."""
    a = np.linspace(0, share * math.tau, n)
    mid, half = (r0 + r1) / 2, (r1 - r0) / 2
    cap = np.linspace(0, math.pi, 13)[1:-1]
    e = share * math.tau
    along = np.concatenate([-np.sin(cap[::-1][:6][::-1] * 0 + np.linspace(math.pi / 2, 0, 6)) * half / mid, a, e + np.sin(np.linspace(0, math.pi / 2, 6)) * half / mid])
    wide = np.concatenate([np.cos(np.linspace(math.pi / 2, 0, 6)), np.ones(n), np.cos(np.linspace(0, math.pi / 2, 6))]) * half
    ins, out = mid - wide, mid + wide
    return np.stack([np.stack([ins * np.sin(along), ins * np.cos(along), np.full_like(along, z)], -1),
                     np.stack([out * np.sin(along), out * np.cos(along), np.full_like(along, z)], -1)], 0) * MM


def icon_points(k):
    """Play (k = 0) to pause (k = 1): the triangle is two halves, and each becomes a bar."""
    h, x0, x1 = 1.62, -1.12, 1.75
    m = (x0 + x1) / 2
    play = [[(x0, -h), (m, -h / 2), (m, h / 2), (x0, h)], [(m, -h / 2), (x1, 0), (x1, 0), (m, h / 2)]]
    b, w, g = 1.45, 0.92, 0.42
    pause = [[(-g - w, -b), (-g, -b), (-g, b), (-g - w, b)], [(g, -b), (g + w, -b), (g + w, b), (g, b)]]
    return np.array(play).reshape(-1, 2) * (1 - k) + np.array(pause).reshape(-1, 2) * k


def display(head):
    z = 3.90
    black = C.principled('Panel', (0.0012, 0.0012, 0.0016), 0.6, Specular_IOR_Level=0.0)
    disc('Panel', 18.5, z, head, black, steps=160)
    tiles = []
    for name, picture in (('NightDrive', night_drive), ('SlowTide', slow_tide)):
        im = paint(name, picture)
        t = C.link(bpy.data.objects.new(name, None), head)
        s = TILE / 2 * MM
        me = bpy.data.meshes.new(name)
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1])
        ob = C.link(bpy.data.objects.new(name + 'Cover', me), t)
        me.materials.append(screen_mat(name, image=im, strength=1.05, head=head, fade=(14.9, 15.6, True)))
        ACT.setdefault('gains', []).append(me.materials[0].node_tree.nodes['Gain'].outputs[0])
        ob.location.z = (z + 0.04) * MM
        tiles.append(t)
    ACT['tiles'] = tiles

    titles = []
    for body in ('Night Drive', 'Slow Tide'):
        t = C.text_mesh('Title', body, 2.75 * MM, WIDE, parent=head)
        t.data.resolution_u = 12
        t.location = Vector((0, -5.35, z + 0.05)) * MM
        t.data.materials.append(screen_mat('Title' + body[:4], (0.95, 0.96, 1.0), 1.15, head=head, fade=(17.0, 18.0, False)))
        titles.append(t)
    ACT['titles'] = titles

    dim = screen_mat('ArcTrack', (0.075, 0.08, 0.10), 1.0)
    for name, mat, share, zz in (('ArcTrack', dim, 0.9999, 0.07), ('ArcDone', None, PLAYED, 0.09)):
        mat = mat or screen_mat('ArcDone', VIOLET, 1.25)
        P = arc_points(share, *ARC, 0) / MM
        ob = grid_mesh(name, P, head, [mat], smooth=False)
        ob.location.z = (z + zz) * MM
        if name == 'ArcDone':
            ACT['arc'], ACT['arclight'] = ob.data, mat.node_tree
            dot = disc('ArcDot', 0.86, z + 0.11, head, screen_mat('ArcDot', (1, 1, 1), 1.2), steps=48)
            ACT['dot'] = dot

    white = screen_mat('White', (0.95, 0.96, 1.0), 1.1)
    y = -10.7
    button = C.link(bpy.data.objects.new('Button', None), head)
    button.location = Vector((0, y, z)) * MM
    disc('ButtonDisc', 3.15, 0.06, button, white, steps=80)
    me = bpy.data.meshes.new('Icon')
    me.from_pydata([(0, 0, 0)] * 8, [], [(0, 1, 2, 3), (4, 5, 6, 7)])
    me.materials.append(screen_mat('IconDark', (0.004, 0.004, 0.006), 1.0))
    icon = C.link(bpy.data.objects.new('Icon', me), button)
    icon.location.z = 0.09 * MM
    ACT['button'], ACT['icon'] = button, me
    soft = screen_mat('Soft', (0.72, 0.75, 0.84), 1.0)
    for s in (-1, 1):
        x = s * 6.9
        tri = lambda a: [(x + s * a, y - 1.12), (x + s * (a + 1.55), y), (x + s * a, y + 1.12)]
        polys = [tri(-1.55), tri(-0.05), [(x + s * 1.5, y - 1.12), (x + s * 1.95, y - 1.12), (x + s * 1.95, y + 1.12), (x + s * 1.5, y + 1.12)]]
        flat('Skip', polys, z + 0.06, head, soft)

    # The crystal, with a ground edge.
    turned('CoverEdge', [(18.62, 3.9), (18.62, 4.34), (18.25, 4.62)], head, C.principled('CoverEdge', (0.004, 0.005, 0.007), 0.08, Coat_Weight=0.6), 192)
    top = turned('Cover', [(0, 4.72), (6, 4.715), (12, 4.69), (18.25, 4.62)], head, cover_mat(), 192, 60)
    top.visible_shadow = top.visible_diffuse = top.visible_glossy = False


# ---------------------------------------------------------------- the case

FLANK = 21.97                # radius of the case
Z1, Z0 = 1.15, -3.25         # its top and bottom
BEND_Y, HORN = 16.3, 14.6    # where the horns begin to bend down, and how long they are from there


def horn_curve():
    """The line of a horn seen from the side: out along the top of the case, then down round the wrist. (length, y, z, angle)"""
    u = np.linspace(0, 1, 600)
    w = np.clip(u / 0.80, 0, 1)
    th = math.radians(76) * (1 - (1 - w) ** 1.7) * np.clip(w * 4, 0, 1) ** 0.5
    run = lambda f: np.concatenate([[0], np.cumsum((f[1:] + f[:-1]) / 2)]) * HORN / 599
    return u * HORN, BEND_Y + run(np.cos(th)), Z1 - run(np.sin(th)), th


CURVE = horn_curve()


def bent(P):
    """Points of the flat outline, taken down with the horn."""
    s, cy, cz, th = CURVE
    l = np.clip(P[:, 1] - BEND_Y, 0, HORN)
    u = l / HORN
    deep = (Z1 - P[:, 2]) * (1 - 0.17 * u)
    full = (Z1 - Z0) * (1 - 0.17 * u)
    v = np.clip((l - (HORN - 1.7)) / 1.7, 0, 0.97)            # its end is round from the side as well
    deep = full / 2 + (deep - full / 2) * np.sqrt(1 - v ** 2)
    a = np.interp(l, s, th)
    y, z = np.interp(l, s, cy) - np.sin(a) * deep, np.interp(l, s, cz) - np.cos(a) * deep
    on = P[:, 1] > BEND_Y
    return np.stack([P[:, 0], np.where(on, y, P[:, 1]), np.where(on, z, P[:, 2])], -1)


def lug(parent, sx, sy, mats, cutter):
    """A horn that grows out of the flank of the case in one line, bends down to the strap, and has one polished chamfer all along."""
    t0, x0, x1, end, rc = math.radians(35), 10.45, 14.2, BEND_Y + HORN, 1.25
    r = FLANK + 0.012
    a, d = np.array([r * math.cos(t0), r * math.sin(t0)]), np.array([-math.sin(t0), math.cos(t0)])
    b = np.array([x1, a[1] + (a[0] - x1) / math.sin(t0) * math.cos(t0)])
    c = np.array([x1, b[1] + 3.4])
    # It rises out of the round of the case, so that nothing shows where it starts.
    line = [((r - q) * math.cos(t0 - 0.2), (r - q) * math.sin(t0 - 0.2)) for q in (5.0, 3.0, 1.4)]
    line += [((r - 0.6 * k * k) * math.cos(t0 - k * 0.2), (r - 0.6 * k * k) * math.sin(t0 - k * 0.2)) for k in np.linspace(1, 0.06, 14)]
    u = np.linspace(0, 1, 40)[:, None]
    line += [*((1 - u) ** 2 * a + 2 * u * (1 - u) * b + u ** 2 * c)]
    line += [(x1, y) for y in np.arange(c[1] + 0.3, end - rc, 0.3)]
    line += [(x1 - rc + rc * math.cos(q), end - rc + rc * math.sin(q)) for q in np.linspace(0, math.pi / 2, 14)]
    line += [(x0 + rc - rc * math.sin(q), end - rc + rc * math.cos(q)) for q in np.linspace(0, math.pi / 2, 14)]
    line += [(x0, y) for y in np.arange(end - rc - 0.3, 14.0, -0.3)]
    line += [(12.6, 12.4)]
    q = np.array([tuple(v) for v in line])
    n = len(q)
    t = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    nor = np.stack([t[:, 1], -t[:, 0]], -1)
    ch = 0.46
    bm = bmesh.new()
    rings = []
    for off, z in ((ch, Z1 + 0.012), (0, Z1 + 0.012 - ch), (0, Z0 - 0.012 + ch), (ch, Z0 - 0.012)):
        rings.append([bm.verts.new((*v, z)) for v in q - nor * off])
    for k, m in ((0, 1), (1, 2), (2, 1)):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((rings[k][i], rings[k + 1][i], rings[k + 1][j], rings[k][j])).material_index = m
    caps = [bm.faces.new(rings[0]), bm.faces.new(rings[3][::-1])]
    bmesh.ops.triangulate(bm, faces=caps)
    for y in np.arange(BEND_Y, end - 0.05, 0.3):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=(0, y, 0), plane_no=(0, 1, 0))
    P = np.array([v.co[:] for v in bm.verts])
    me = bpy.data.meshes.new('Lug')
    B = bent(P) * np.array([sx, sy, 1]) * MM
    for v, co in zip(bm.verts, B):
        v.co = co
    if sx * sy < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', P.astype(np.float32).ravel())
    me.shade_smooth()
    for m in mats:
        me.materials.append(m)
    ob = C.link(bpy.data.objects.new('Lug', me), parent)
    hole = ob.modifiers.new('Hole', 'BOOLEAN')
    hole.object, hole.solver, hole.material_mode = cutter, 'EXACT', 'TRANSFER'
    ob.modifiers.new('Edge', 'EDGE_SPLIT').split_angle = math.radians(24)
    return ob


def ring_mesh(name, profile, parent, mats, kinds, steps=360):
    """A turned part whose bands may have different finishes, with 'rest' for the brushed one."""
    P = np.array([[(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(0, math.tau, steps, endpoint=False)] for r, z in profile])
    ob = grid_mesh(name, P[::-1], parent, mats, closed_u=True)
    ob.data.polygons.foreach_set('material_index', np.repeat(np.array(kinds[::-1], dtype=np.int32), steps))
    ob.data.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', P[::-1].astype(np.float32).ravel())
    ob.modifiers.new('Edge', 'EDGE_SPLIT').split_angle = math.radians(24)
    return ob


def coin_edge(name, r, z0, z1, teeth, depth, parent, mat):
    """The grip of the bezel: round-topped teeth with round valleys, each one run out into a chamfer above and below."""
    per = 16
    n = teeth * per
    phi = np.arange(n) / n
    z = np.unique(np.concatenate([np.linspace(z0, z0 + 0.6, 9), np.linspace(z0 + 0.6, z1 - 0.6, 5), np.linspace(z1 - 0.6, z1, 9)]))
    ph, zz = np.meshgrid(phi, z)
    wave = np.cos(ph * teeth * math.tau)
    k = np.clip((wave + 0.62) / 1.24, 0, 1)
    tooth = r - depth * (1 - k * k * (3 - 2 * k))
    slope = r - depth - 0.10 + 1.15 * np.minimum(zz - z0, z1 - zz)
    e = 0.07                                                 # the edge between tooth and chamfer is broken, not sharp
    rad = -e * np.logaddexp(-tooth / e, -slope / e)
    P = np.stack([rad * np.cos(ph * math.tau), rad * np.sin(ph * math.tau), zz], -1)
    return grid_mesh(name, P, parent, [mat], closed_u=True)


def bezel(head, polish, milled, insert, paint_):
    """The ring that turns: a coin edge, a polished shoulder, and a black insert with its minutes cut in it."""
    ring = C.link(bpy.data.objects.new('Bezel', None), head)
    coin_edge('BezelGrip', 22.5, 1.78, 4.52, 116, 0.38, ring, milled)
    turned('BezelBase', [(18.8, 1.7), (21.6, 1.7), (21.8, 1.9), (21.8, 2.1), (18.8, 2.1)], ring, milled)
    turned('BezelShoulder', [(21.7, 4.40), (21.96, 4.46), (21.99, 4.52), (21.96, 4.59), (21.60, 4.99), (21.52, 5.05), (21.42, 5.08), (21.33, 5.075), (21.26, 5.03), (21.22, 4.92)], ring, polish, 384, 60)
    turned('BezelInsert', [(21.24, 4.96), (18.98, 4.62)], ring, insert, 256)
    turned('BezelLip', [(19.02, 4.55), (19.02, 4.72), (18.995, 4.77), (18.95, 4.80), (18.89, 4.81), (18.81, 4.80), (18.74, 4.76), (18.70, 4.70), (18.68, 4.62), (18.68, 3.8)], ring, milled, 384, 60)
    slope = math.atan2(4.96 - 4.62, 21.24 - 18.98)
    top = lambda r: 4.62 + (r - 18.98) * math.tan(slope) + 0.012

    def place(ob, ang, r):
        ob.matrix_local = Matrix.Rotation(-ang, 4, 'Z') @ Matrix.Translation(Vector((0, r, top(r))) * MM) @ Matrix.Rotation(slope, 4, 'X')
    for i in range(60):
        a = math.tau * i / 60
        if i == 0:
            ob = flat('Pip', [[(-1.0, 0.86), (0, -0.86), (1.0, 0.86)]], 0, ring, paint_)
            place(ob, a, 20.12)
        elif i % 5 == 0:
            ob = C.text_mesh('Minute', str(i), 1.72 * MM, WIDE, parent=ring)
            ob.data.materials.append(paint_)
            place(ob, a, 20.08)
        else:
            ob = flat('Mark', [[(-0.07, -0.42), (0.07, -0.42), (0.07, 0.42), (-0.07, 0.42)]], 0, ring, paint_)
            place(ob, a, 20.3)
    return ring


def case(head, mats):
    steel, polish, lugsteel, flank, satin, ceramic, dark = mats
    c = 0.46
    ring_mesh('Case', [(18.0, 1.72), (21.1, 1.72), (21.1, Z1), (FLANK - c, Z1), (FLANK, Z1 - c), (FLANK, Z0 + c), (FLANK - c, Z0), (20.6, Z0), (20.4, Z0 - 0.3), (19.4, -4.35), (16.2, -5.1), (15.4, -5.1)],
              head, [flank, polish, satin], [1, 1, 1, 1, 0, 1, 2, 2, 2, 2, 2])
    turned('SensorRing', [(15.6, -4.6), (15.5, -5.3), (14.4, -5.7), (14.0, -5.6)], head, polish, 192)
    turned('Sensor', [(14.2, -5.45), (12, -6.0), (8, -6.45), (0, -6.7)], head, ceramic, 160, 60)
    # The holes for the spring bars, countersunk, with the end of a bar down in each.
    for sx in (-1, 1):
        for sy in (-1, 1):
            at = Matrix.Translation(Vector((sx * 14.2, sy * BAR[0], BAR[1])) * MM) @ Matrix.Rotation(sx * math.pi / 2, 4, 'Y')
            cutter = C.lathe('HoleCut', [(r * MM, z * MM) for r, z in ((0, -2.2), (0.74, -2.2), (0.74, -0.42), (1.12, 0.0), (1.12, 0.6), (0, 0.6))], 48, head)
            cutter.data.materials.append(polish)
            cutter.matrix_local = at
            cutter.hide_render, cutter.hide_viewport, cutter.display_type = True, False, 'WIRE'
            lug(head, sx, sy, (lugsteel, polish, flank), cutter)
            pin = turned('BarEnd', [(0, -0.66), (0.30, -0.68), (0.52, -0.76), (0.64, -0.92), (0.66, -1.2), (0.66, -2.1)], head, polish, 40, 50)
            pin.matrix_local = at

    # The crown at three, knurled, and a pusher on each side of it.
    def side(name, deg, z=-0.75):
        e = C.link(bpy.data.objects.new(name, None), head)
        e.matrix_local = Matrix.Rotation(math.radians(deg), 4, 'Z') @ Matrix.Translation(Vector((21.6, 0, z)) * MM) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        return e
    e = side('Crown', 0)
    turned('CrownTube', [(2.1, 0), (2.1, 0.95)], e, polish, 64)
    knurled('CrownGrip', 2.75, 0.8, 3.5, 34, 0.24, e, polish)
    turned('CrownFace', [(0, 0.82), (2.55, 0.82), (2.5, 1.0), (2.5, 3.4), (2.45, 3.62), (2.1, 3.80), (1.75, 3.80), (1.62, 3.66), (0, 3.70)], e, polish, 96)
    for deg in (31, -31):
        e = side('Pusher', deg)
        turned('PusherCollar', [(0, 0.0), (2.15, 0.0), (2.15, 0.55), (2.0, 0.72), (1.35, 0.72)], e, polish, 64)
        turned('PusherStem', [(1.25, 0.6), (1.25, 1.7)], e, steel, 48)
        turned('PusherCap', [(0, 1.45), (1.75, 1.45), (1.95, 1.6), (1.95, 2.55), (1.75, 2.8), (1.5, 2.86), (0, 2.92)], e, polish, 64)


# ---------------------------------------------------------------- the strap

CY, RY, RZ = 29.4, 25.2, 36.6     # the loop, seen from the side: middle, half depth, half height (mm)
A0 = math.radians(33.2)           # from the front, where it leaves the case


def loop_table():
    """The loop's line from the upper lugs over the back to the lower lugs, by its length."""
    a = np.linspace(A0, math.tau - A0, 1600)
    p = 2.25
    c, s = np.cos(a), np.sin(a)
    y = CY - RY * np.sign(c) * np.abs(c) ** (2 / p)
    z = RZ * np.sign(s) * np.abs(s) ** (2 / p)
    q = np.stack([y, z], -1)
    L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    return L, q


LENS, LINE = loop_table()
TOTAL = LENS[-1]


def along(u, lift=0.0):
    """Points at length u, raised outward; and the outward normals. (y, z)"""
    u = np.asarray(u, dtype=float)
    at = lambda v: np.stack([np.interp(v, LENS, LINE[:, 0]), np.interp(v, LENS, LINE[:, 1])], -1)
    p = at(np.clip(u, 0, TOTAL))
    t = at(np.clip(u + 0.8, 0, TOTAL)) - at(np.clip(u - 0.8, 0, TOTAL))
    t = t / np.linalg.norm(t, axis=-1, keepdims=True)
    n = np.stack([-t[..., 1], t[..., 0]], -1)
    n = n * np.sign(np.sum(n * (p - np.array([CY, 0])), -1, keepdims=True))
    over = np.where(u < 0, u, np.where(u > TOTAL, u - TOTAL, 0))[..., None] * t
    return p + over + n * (np.asarray(lift)[..., None] if np.ndim(lift) else lift), n, t


def band(name, u, width, thick, lift, root, mats, pad=1.0, tip=0.0):
    """A length of strap: padded in the middle, turned down at the edges, with a channel for the thread. Returns the height of its face."""
    m = 21
    v = np.sin(np.linspace(-1, 1, 2 * m + 1) * math.pi / 2)
    P, UV, hs = [], [], []
    lift, pad = np.broadcast_to(lift, np.shape(u)), np.broadcast_to(pad, np.shape(u))
    for uu, w, th, li, pad in zip(u, width, thick, lift, pad):
        x = v * w / 2
        edge = np.clip((w / 2 - np.abs(x)) / 0.9, 0, 1)
        rounded = np.sqrt(1 - (1 - edge) ** 2)
        body = 0.72 + 0.28 * np.clip((w / 2 - np.abs(x) - 2.2) / 3.2, 0, 1) ** 0.7 * pad + (0.28 * (1 - pad))
        groove = 0.20 * np.exp(-((np.abs(x) - (w / 2 - 1.75)) / 0.45) ** 2)
        top = th * body * (0.35 + 0.65 * rounded) - groove
        bot = th * 0.35 * (1 - rounded)
        o, n, _ = along(uu)
        y_out = o + n * (li + top)[:, None]
        y_in = o + n * (li + bot)[:, None]
        outer = np.stack([x, y_out[:, 0], y_out[:, 1]], -1)
        inner = np.stack([x[::-1], y_in[::-1, 0], y_in[::-1, 1]], -1)
        P.append(np.concatenate([outer, inner]))
        way = np.concatenate([P[-1], P[-1][:1]])
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=-1))])
        UV.append(np.stack([np.full(len(run), uu), run - run[m]], -1) * MM)
    P = np.array(P)
    # Close both ends.
    for k, end in ((0, 0), (-1, -1)):
        mid = P[end].copy()
        half = len(v)
        mean = (mid[:half] + mid[half:][::-1]) / 2
        cap = np.concatenate([mean, mean[::-1]])
        P = np.concatenate([cap[None], P]) if k == 0 else np.concatenate([P, cap[None]])
        UV = [UV[0] - np.array([1.2, 0]) * MM] + UV if k == 0 else UV + [UV[-1] + np.array([1.2, 0]) * MM]
    ob = grid_mesh(name, P, root, mats, closed_u=True, uv=np.array(UV))
    c = P.shape[1]
    kind = np.tile((np.arange(c) >= len(v)).astype(np.int32), P.shape[0] - 1)
    ob.data.polygons.foreach_set('material_index', kind)
    return ob


def stitches(name, spans, root, mats):
    """Saddle stitch: a waxed thread of two plies, each stitch a little askew and drawn down into its needle holes."""
    V, F, kind = [], [], []
    ring, steps = 12, 15
    rng = np.random.default_rng(4)
    s, q = np.linspace(-1, 1, steps), np.arange(ring) / ring * math.tau
    a, b = np.meshgrid(np.arange(steps - 1), np.arange(ring), indexing='ij')
    quads = np.stack([a * ring + b, a * ring + (b + 1) % ring, (a + 1) * ring + (b + 1) % ring, (a + 1) * ring + b], -1).reshape(-1, 4)
    count = 0
    for u0, u1, width, height in spans:
        n = round((u1 - u0) / 2.15)
        for side in (-1, 1):
            for k in range(n):
                uu = u0 + (k + 0.5) * (u1 - u0) / n + rng.normal(0, 0.02) + s * 0.86
                w, h = np.interp(uu, *width), np.interp(uu, *height)
                x = side * (w / 2 - 1.75) + s * 0.21 + rng.normal(0, 0.012)
                p, nn, _ = along(uu, h + 0.10 - 0.46 * np.abs(s) ** 3.5)
                twist = 0.185 * (1 + 0.17 * np.cos(2 * (q[None] - s[:, None] * 3.1 * side))) * np.sqrt(np.maximum(0.05, 1 - np.abs(s) ** 8))[:, None]
                up = p[:, None] + nn[:, None] * (twist * np.sin(q))[..., None]
                V.append(np.concatenate([(x[:, None] + twist * np.cos(q))[..., None], up], -1).reshape(-1, 3))
                F.append(quads + count)
                kind.append(np.zeros(len(quads), dtype=np.int32))
                count += steps * ring
                for e in (0, -1):                            # the holes, a little longer than wide
                    hu = uu[e] + 0.36 * np.cos(q) * 0.9
                    hp, hn, _ = along(hu, np.interp(hu, *height) + 0.035)
                    V.append(np.concatenate([(x[e] + 0.25 * np.sin(q))[:, None], hp], -1))
                    i = np.arange(ring // 2 - 1)
                    F.append(np.stack([i, i + 1, ring - 2 - i, ring - 1 - i], -1) + count)
                    kind.append(np.ones(len(i), dtype=np.int32))
                    count += ring
    me = bpy.data.meshes.new(name)
    me.from_pydata((np.concatenate(V) * MM).tolist(), [], np.concatenate(F).tolist())
    me.update()
    me.shade_smooth()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.concatenate(kind))
    return C.link(bpy.data.objects.new(name, me), root)


def swept(name, u, lift, wide, tall, root, mat, x=0.0, ring=16):
    """A bar that runs along the strap, from (length, lift) to (length, lift), with an oval section."""
    p, n, t = along(np.asarray(u), np.asarray(lift))
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    up = np.stack([-d[:, 1], d[:, 0]], -1)
    up *= np.sign(np.sum(up * n, -1, keepdims=True))
    q = np.arange(ring) / ring * math.tau
    P = np.stack([np.concatenate([(x + w * np.cos(q))[:, None], c[None] + e[None] * (h * np.sin(q))[:, None]], -1) for c, e, w, h in zip(p, up, wide, tall)])
    ob = grid_mesh(name, P, root, [mat], closed_u=True)
    return ob


def ring_round(name, w, h, r, section, frame, root, mat, n=9):
    """A closed rounded-rectangle hoop swept by a flat section (half thickness, half width, corner)."""
    path = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n):
            a = math.radians(a0 + 90 * k / (n - 1))
            path.append(((cx + r * math.cos(a), cy + r * math.sin(a)), (math.cos(a), math.sin(a))))
    ht, hw, rc = section
    sec = []
    for cx, cy, a0 in ((ht - rc, hw - rc, 0), (-ht + rc, hw - rc, 90), (-ht + rc, -hw + rc, 180), (ht - rc, -hw + rc, 270)):
        for k in range(6):
            a = math.radians(a0 + 90 * k / 5)
            sec.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))
    sec = np.array(sec)
    P = np.array([[(c[0] + d[0] * s[0], c[1] + d[1] * s[0], s[1]) for s in sec] for c, d in path + path[:1]])
    run = np.cumsum([0] + [math.dist(path[i][0], path[(i + 1) % len(path)][0]) for i in range(len(path))])
    side = np.cumsum(np.concatenate([[0], np.hypot(*np.diff(np.concatenate([sec, sec[:1]]), axis=0).T)]))
    uv = np.stack([np.repeat(run[:, None], len(side), 1), np.repeat(side[None], len(run), 0)], -1) * MM
    ob = grid_mesh(name, P, root, [mat], closed_u=True, uv=uv)
    ob.matrix_local = frame
    return ob


def strap_frame(u, lift, axis):
    """A frame on the strap: x across it, y outward (or along), z the other."""
    p, n, t = along(np.array([u]), lift)
    o, nn, tt = Vector((0, *p[0])) * MM, Vector((0, *n[0])), Vector((0, *t[0]))
    x = Vector((1, 0, 0))
    y = nn if axis == 'out' else tt
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = o
    return m


def strap(root, skin, lining, thread, polish, dark):
    """Two straps. The upper one is folded round the bar of the buckle and stitched back; the lower one comes through the frame, over that bar, has the
    tongue through one of its holes, and runs on under both keepers."""
    b = 0.565 * TOTAL                                   # where the bar of the buckle is
    end = b - 57                                        # and the tip of the lower strap
    share = lambda u: np.sin(np.pi * np.clip(u / TOTAL, 0, 1)) ** 0.8          # 0 at the lugs, 1 at the back
    width = lambda u: 20.2 - 2.6 * share(u)
    full = lambda u: 4.1 - 1.7 * share(u)

    def rounded(u):                                      # each end is rounded over its spring bar
        near = np.clip(np.minimum(u, TOTAL - u) / 2.1, 0, 1)
        return np.maximum(np.sqrt(1 - (1 - near) ** 2), 0.12)
    step = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    face = lambda th, pad: th * (0.72 + 0.28 * (1 - pad)) - 0.20

    # The upper strap.
    ua = np.unique(np.concatenate([np.linspace(0, b, 150), np.linspace(0, 2.1, 9)]))
    ta, ra = full(ua), rounded(ua)
    thin = 1 - 0.18 * step((ua - (b - 8)) / 8)
    band('StrapUpper', ua, width(ua), ta * ra * thin, -1.2 + ta * 0.42 * (1 - ra), root, [skin, lining])
    level = float(full(b - 20)) - 1.2 + 0.10            # the lower strap lies on it at this height

    # The lower strap, from its tip.
    ub = np.unique(np.concatenate([end + 9 * (1 - np.cos(np.linspace(0, math.pi / 2, 22))), np.linspace(end + 9, b + 24, 110), np.linspace(b + 24, TOTAL, 110), TOTAL - np.linspace(0, 2.1, 9)]))
    d = np.clip((end + 9 - ub) / 9, 0, 0.9995)
    wb = width(ub) * (1 - 0.015 * step((b + 10 - ub) / 10)) * np.maximum((1 - d ** 2.3) ** 0.5, 0.10)
    down = step((ub - (b - 3)) / 19)
    rb = np.where(ub > b, rounded(ub), 1)
    tb = (2.1 + (full(ub) - 2.1) * step((ub - b) / 30)) * (1 - 0.45 * d ** 6)
    lb = level + (-1.2 - level) * down
    pad = 0.35 + 0.65 * step((ub - b - 4) / 26)
    band('StrapLower', ub, wb, tb * rb, lb + full(ub) * 0.42 * (1 - rb), root, [skin, lining], pad=pad)
    top = lambda u: np.interp(u, ub, lb + tb)
    hb = face(tb, pad) + lb
    stitches('Thread', [(5.5, end - 1.0, (ua, width(ua)), (ua, face(ta, 1.0) - 1.2)), (b + 15.5, TOTAL - 5.5, (ub, wb), (ub, hb)), (end + 10.5, b - 26.5, (ub, wb), (ub, hb)),
                        (b - 20.9, b - 14.2, (ub, wb), (ub, hb)), (b - 8.8, b - 1.5, (ub, wb), (ub, hb))], root, (thread, dark))

    # The buckle: a frame whose near side is the bar, tilted up over the lower strap.
    reach, low = 11.6, -0.25
    high = float(top(b + reach)) + 0.75
    pa, na, _ = along(np.array([b]), low)
    pb, _, _ = along(np.array([b + reach]), high)
    a, z = Vector((0, *pa[0])), Vector((0, *pb[0]))
    way = (z - a).normalized()
    out = Vector((1, 0, 0)).cross(way)
    if out.dot(Vector((0, *na[0]))) < 0:
        out = -out
    m = Matrix((Vector((1, 0, 0)), way, Vector((1, 0, 0)).cross(way))).transposed().to_4x4()
    m.translation = (a + z) / 2 * MM
    ring_round('Buckle', 22.9, (z - a).length + 1.7, 2.7, (0.85, 1.0, 0.42), m, root, polish, n=14)

    # The end of the upper strap, folded round the bar on both sides of the tongue.
    q = np.linspace(-0.5, math.pi + 0.5, 26)
    for sx in (-1, 1):
        xs = sx * np.concatenate([[1.55, 1.62], np.linspace(1.75, 8.45, 8), [8.6, 8.68]])
        puff = np.concatenate([[0.72, 0.93], np.ones(8), [0.93, 0.72]])
        P = np.stack([np.stack([np.concatenate([[x], np.array(a)[1:] + (np.array(way)[1:] * math.sin(w) + np.array(out)[1:] * math.cos(w)) * 1.55 * f]) for x, f in zip(xs, puff)]) for w in q])
        uv = np.stack([np.repeat(q[:, None] * 1.55, len(xs), 1), np.repeat(xs[None], len(q), 0)], -1) * MM
        ob = grid_mesh('Fold', P if sx > 0 else P[:, ::-1], root, [skin], uv=uv)
        ob.modifiers.new('Thick', 'SOLIDIFY').thickness = 0.5 * MM

    # The tongue: from its loop round the bar, up through the hole, and down on the far side of the frame.
    hole = b + 4.7
    tu = np.array([b + 0.5, b + 1.5, b + 2.9, hole - 0.5, hole + 0.9, b + 7.6, b + 9.6, b + reach, b + reach + 0.9, b + reach + 1.35])
    th = np.array([low + 1.0, low + 1.35, float(top(b + 2.9)) - 1.3, float(top(hole)) - 0.25, float(top(hole + 0.9)) + 0.45, float(top(b + 7.6)) + 1.15, high + 1.25, high + 1.42, high + 1.30, high + 1.15])
    k = np.linspace(0, len(tu) - 1, 60)
    fine = np.interp(k, np.arange(len(tu)), tu)
    soft = np.convolve(np.pad(np.interp(k, np.arange(len(tu)), th), 4, mode='edge'), np.ones(9) / 9, 'valid')
    tip = np.sqrt(np.clip((fine[-1] + 0.05 - fine) / 0.9, 0.03, 1))
    swept('Tongue', fine, soft, 0.92 * tip, 0.52 * tip, root, polish)
    loop = turned('TongueLoop', [(1.0, -1.15), (1.32, -1.1), (1.42, -0.9), (1.42, 0.9), (1.32, 1.1), (1.0, 1.15)], root, polish, 32)
    loop.matrix_local = Matrix.Translation(a * MM) @ Matrix.Rotation(math.pi / 2, 4, 'Y')

    ceiling = level + 2.1
    for k, off in enumerate((11.5, 24.0)):
        ring_round(f'Keeper{k}', 20.0, ceiling + 1.2 + 1.7, 1.5, (0.62, 2.5, 0.45), strap_frame(b - off, (ceiling - 1.2) / 2 + 0.05, 'out'), root, skin)
    for k in range(-1, 8):                               # its holes, punched clean, the one in use drawn out a little by the tongue
        at = hole - k * 6.4
        if at < end + 11 or min(abs(at - (b - 11.5)), abs(at - (b - 24.0))) < 3.2:
            continue
        h = turned('Hole', [(0, 0.02), (0.92, 0.02), (1.02, 0.05), (1.16, 0.045), (1.26, -0.02)], root, dark, 32)
        h.matrix_local = strap_frame(at, float(top(at)) + 0.0, 'out') @ Matrix.Rotation(-math.pi / 2, 4, 'X') @ Matrix.Diagonal((1, 1.35 if k == 0 else 1, 1, 1))
    for sy in (-1, 1):                                   # the spring bars it hangs on
        bar = turned('Bar', [(0.75, -10.5), (0.75, 10.5)], root, polish, 24)
        bar.matrix_local = Matrix.Translation(Vector((0, -BAR[1], BAR[0] * sy)) * MM) @ Matrix.Rotation(math.pi / 2, 4, 'Y')


# ---------------------------------------------------------------- the whole

def build(scene):
    root = C.link(bpy.data.objects.new('Watch', None))
    body = C.link(bpy.data.objects.new('Body', None), root)
    head = C.link(bpy.data.objects.new('Head', None), body)
    head.rotation_euler = (math.pi / 2, 0, 0)             # its face looks at the viewer

    steel = turned_steel('Steel', (0.56, 0.555, 0.55), 0.30)
    polish = C.principled('Polish', (0.70, 0.695, 0.69), 0.09, 1.0)
    C.roughness_breakup(polish, scale=500, amount=0.035)
    lugsteel = straight_steel('LugSteel', (0.52, 0.517, 0.512), 0.28, (1, 0.02, 0.02))
    flank = band_steel('Flank', (0.60, 0.597, 0.59), 0.24)
    satin = C.principled('Satin', (0.56, 0.555, 0.55), 0.30, 1.0)
    milled = C.principled('Milled', (0.66, 0.655, 0.65), 0.21, 1.0)
    ceramic = C.principled('Ceramic', (0.012, 0.012, 0.014), 0.12, Coat_Weight=1.0)
    insert = turned_steel('Insert', (0.022, 0.023, 0.027), 0.34, 0.12, 0.6)
    bsdf_of(insert).inputs['Metallic'].default_value = 0.3
    mark = C.principled('Mark', (0.86, 0.85, 0.80), 0.55)
    dark = C.principled('Dark', (0.006, 0.006, 0.007), 0.7)
    skin = leather('Leather', (0.012, 0.022, 0.060))
    lining = leather('Lining', (0.011, 0.014, 0.024), 0.30, 0.78)
    thread = C.principled('Thread', (0.66, 0.60, 0.48), 0.75, Sheen_Weight=0.3)

    case(head, (steel, polish, lugsteel, flank, satin, ceramic, dark))
    ACT['bezel'] = bezel(head, polish, milled, insert, mark)
    display(head)
    strap(body, skin, lining, thread, polish, dark)

    body.rotation_euler = (-LEAN, 0, 0)
    bpy.context.view_layer.update()
    low = min((ob.matrix_world @ Vector(v.co)).z for ob in body.children_recursive if ob.name.startswith('Strap') and ob.type == 'MESH' for v in ob.data.vertices)
    body.location.z = -low
    act(0)
    return root


def act(t):
    # The bezel: five clicks, each a quick turn that lands with a tick.
    ang = 0.0
    for i in range(CLICKS):
        a = 0.05 + i * 0.105
        ang += CLICK * spring(part(t, a, a + 0.15), 0.16, 1.2)
    ang -= 1.3 * math.sin(math.pi * part(t, 0.0, 0.09))   # a breath the other way first
    ACT['bezel'].rotation_euler = (0, 0, -math.radians(ang))

    # One record leaves to the left as the next comes in from the right.
    go = ease(part(t, 0.24, 0.66))
    late = ease(part(t, 0.29, 0.73))
    settle = 0.5 * math.sin(math.pi * part(t, 0.66, 0.86)) * (1 - part(t, 0.66, 0.86))
    for k, (tile, title) in enumerate(zip(ACT['tiles'], ACT['titles'])):
        x = (k - go) * SLIDE - settle
        tile.location = Vector((x, TILE_Y, 0)) * MM
        s = 1 - 0.20 * min(1.0, abs(x) / SLIDE)
        tile.scale = (s, s, 1)
        # A name moves as one: it fades out whole as it starts to leave, and the next one fades in whole as it arrives.
        seen = 1 - ease(part(late, 0.0, 0.42)) if k == 0 else ease(part(late, 0.52, 0.95))
        title.location.x = ((k - late) * 9 - settle * 0.6) * MM
        title.data.materials[0].node_tree.nodes['Gain'].outputs[0].default_value = seen
        ACT['gains'][k].default_value = 1 - ease(part(abs(x) / SLIDE, 0.30, 0.80))
        gone = abs(x) > SLIDE * 0.80
        for ob in tile.children:
            ob.hide_render = gone
        title.hide_render = seen < 0.004

    # The progress runs back, and has just begun again at the end.
    back = ease(part(t, 0.22, 0.70))
    share = PLAYED * (1 - back) + 0.0 * back + 0.035 * ease(part(t, 0.78, 1.0))
    share = max(share, 0.0008)
    P = arc_points(share, *ARC, 0)
    ACT['arc'].vertices.foreach_set('co', P.reshape(-1, 3).astype(np.float32).ravel())
    ACT['arc'].update()
    mid, a = sum(ARC) / 2 * MM, share * math.tau
    ACT['dot'].location.x, ACT['dot'].location.y = mid * math.sin(a), mid * math.cos(a)
    hue = ease(part(t, 0.32, 0.66))
    col = [v + (w - v) * hue for v, w in zip(VIOLET, TEAL)]
    next(n for n in ACT['arclight'].nodes if n.type == 'EMISSION').inputs[0].default_value = (*col, 1)

    # Play becomes pause as the button gives and comes back.
    k = ease(part(t, 0.66, 0.84))
    press = 1 - 0.15 * math.sin(math.pi * part(t, 0.60, 0.80)) + 0.04 * math.sin(math.pi * part(t, 0.80, 0.94))
    ACT['button'].scale = (press, press, 1)
    q = icon_points(k)
    ACT['icon'].vertices.foreach_set('co', np.concatenate([q * MM, np.zeros((8, 1))], 1).astype(np.float32).ravel())
    ACT['icon'].update()


def card(name, loc, target, size, strength, color=(1, 1, 1), spin=0.0, soft=0.0):
    """A white card seen only in reflections; soft: how far its light fades in from its left and right edges, as a share of it."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    ob = C.mesh_object(name, bm, smooth=False)
    ob.scale = (size[0], size[1], 1)
    ob.location = loc
    ob.rotation_euler = ((Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_matrix() @ Matrix.Rotation(math.radians(spin), 3, 'Z')).to_euler()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, em, clear, mix = node(nt, 'OutputMaterial'), node(nt, 'Emission', Strength=strength), node(nt, 'BsdfTransparent'), node(nt, 'MixShader')
    em.inputs[0].default_value = (*color, 1)
    sep = node(nt, 'SeparateXYZ')
    nt.links.new(node(nt, 'TexCoord').outputs['Object'], sep.inputs[0])
    if soft:
        fx = remap(nt, maths(nt, 'ABSOLUTE', sep.outputs[0]), 1, 0, 0.5 - soft, 0.5)
        fy = remap(nt, maths(nt, 'ABSOLUTE', sep.outputs[1]), 1, 0, 0.5 - soft, 0.5)
        nt.links.new(maths(nt, 'POWER', maths(nt, 'MULTIPLY', fx, fy), 1.5), mix.inputs[0])
    else:
        mix.inputs[0].default_value = 1
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    ob.data.materials.append(mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = ob.visible_transmission = False
    return ob


def paper_edge(sides):
    """The shadow thins out toward the edges of the picture, and is gone before it reaches them. sides: (axis, where it starts, where it is gone)."""
    mat = bpy.data.materials['MatCatcher']
    mat.cycles.emission_sampling = 'NONE'
    nt, bs = mat.node_tree, bsdf_of(mat)
    sep = node(nt, 'SeparateXYZ')
    nt.links.new(node(nt, 'TexCoord').outputs['Window'], sep.inputs[0])
    left = 1.0
    for axis, at, gone in sides:
        edge = node(nt, 'MapRange', interpolation_type='SMOOTHERSTEP', From_Min=at, From_Max=gone, To_Min=1.0, To_Max=0.004)
        nt.links.new(sep.outputs[axis], edge.inputs['Value'])
        left = maths(nt, 'MULTIPLY', left, edge.outputs['Result'])
    # The paper gets as much light of its own as dilutes the shadow to what is left of it.
    bs.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    nt.links.new(maths(nt, 'SUBTRACT', maths(nt, 'DIVIDE', 1.0, left), 1.0), bs.inputs['Emission Strength'])


def only(light, names):
    """A light for these objects alone."""
    some = bpy.data.collections.new(light.name + 'On')
    for ob in bpy.data.objects:
        if ob.name.startswith(names):
            some.objects.link(ob)
    light.light_linking.receiver_collection = some


def lights(scene, r):
    f = Vector((0, 0.012, 0.040))
    at = lambda az, el, d: f + Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el)))) * d * r
    # The steel looks down on a pale table as well as the coloured paper, or its lower half would vanish into the ground.
    for name, x, y, w, h in (('TableFront', 0, -3.65, 13, 7.1), ('TableLeft', -3.7, 2.2, 6.6, 6.4), ('TableRight', 3.7, 2.2, 6.6, 6.4)):
        card(name, Vector((x * r, y * r, 0.02 * r)), Vector((x * r, y * r, 1)), (w * r, h * r), 0.50, (0.90, 0.95, 1.0), soft=0.07)
    card('Side', at(-78, -4, 5.5), f, (3.2 * r, 5 * r), 0.9, (0.92, 0.96, 1.0), soft=0.3)
    paper_edge((('X', 0.64, 0.985), ('X', 0.14, 0.015), ('Y', 0.10, 0.012)))
    key = bpy.data.objects['Key']                        # higher than for the others: a shorter shadow
    key.location = f + Vector((-3.0, -4.9, 7.6)) * r
    key.rotation_euler = (f - key.location).to_track_quat('-Z', 'Y').to_euler()
    # Under the watch the paper throws so much red that navy leather turns purple: to everything matt it is a greyer paper, and a low white
    # light on either side keeps the blue and the grain of the lower strap. Metal and glass still see its full colour.
    nt = bpy.data.materials['MatPaper'].node_tree
    bs = bsdf_of(bpy.data.materials['MatPaper'])
    red = tuple(bs.inputs['Base Color'].default_value)
    calm = node(nt, 'Mix', data_type='RGBA')
    calm.inputs[6].default_value, calm.inputs[7].default_value = red, (*[0.30 * v + 0.70 * g for v, g in zip(red, (0.24, 0.27, 0.32))], 1)
    nt.links.new(node(nt, 'LightPath').outputs['Is Diffuse Ray'], calm.inputs[0])
    nt.links.new(calm.outputs[2], bs.inputs['Base Color'])
    low = C.area_light('LowFill', f + Vector((-2.7, -2.5, -0.35)) * r, f + Vector((0, 0, -0.6)) * r, 1.3 * r, 170 * r * r, (1.0, 0.97, 0.90))
    front = C.area_light('LowFront', f + Vector((1.9, -3.4, -0.45)) * r, f + Vector((0, 0, -0.6)) * r, 1.6 * r, 230 * r * r, (0.74, 1.0, 0.80))
    for li, names in ((low, ('Strap', 'Thread')), (front, ('StrapLower',))):
        li.visible_camera = li.visible_glossy = False
        only(li, names)
