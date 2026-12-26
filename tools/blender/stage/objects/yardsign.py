"""The Lawn Guy: a cut block of lawn, grown long and wild, with a corrugated-plastic sign on a wire stake.
Pressed, a cut sweeps from left to right and leaves short striped turf; clippings fly, and the sign shivers as it goes by."""
import math, os
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, hd, part, swing

CAMERA = dict(yaw=22, pitch=16, lens=90)

FONT = os.path.join(C.HERE, '..', 'fonts', 'Archivo-Wide-600.ttf')
TW, TD, TH = 0.30, 0.22, 0.062     # the block of soil, as in hd/yardsign.py
SW, SH, ST = 0.206, 0.166, 0.0048  # the board
SX, SY, YAW = 0.010, 0.020, math.radians(12)
PRONG, LEG = 0.050, 0.061          # half the distance between the wires, in the board and in the ground
BOARD_Z = TH + 0.092               # the board's lower edge
BLADES, SEG = 76000, 5
UNDER = 60000                      # fine short blades between them
GROUND = TH - 0.002
LANES = 5

S = {}                             # what act() moves


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ribbons(name, count, seg, parent):
    """An empty mesh of `count` strips of `seg` quads, whose points act() sets. UV: which blade, and root to tip."""
    n = count * (seg + 1) * 2
    base = (np.arange(count) * (seg + 1) * 2)[:, None] + (np.arange(seg) * 2)[None, :]
    faces = np.stack([base, base + 1, base + 3, base + 2], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, faces.size, 4)); me.polygons.foreach_set('loop_total', np.full(len(faces), 4))
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), dtype=bool))
    me.update(calc_edges=True)
    who = np.repeat(np.random.default_rng(4).uniform(0.02, 0.98, count), seg * 4)
    k = np.tile(np.arange(seg), count)
    v = np.stack([k, k, k + 1, k + 1], -1).ravel() / seg
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.stack([who, 0.02 + 0.96 * v], -1).ravel().astype(np.float32))
    me.attributes.new('tint', 'FLOAT_COLOR', 'POINT')
    return C.link(bpy.data.objects.new(name, me), parent)


def put(ob, verts, tint=None):
    me = ob.data
    if verts is not None:
        me.vertices.foreach_set('co', verts.astype(np.float32).ravel())
    if tint is not None:
        rgba = np.ones((len(me.vertices), 4), np.float32)
        rgba[:, :3] = tint
        me.attributes['tint'].data.foreach_set('color', rgba.ravel())
    me.update()
    me.update_tag()


def blade(x, y, h, w, yaw, lx, ly, droop, tip, seg=SEG):
    """Points of the blades: root, height, width, the way they face, how far they lean, how much they hang, and how wide they end."""
    t = np.linspace(0, 1, seg + 1)[None, :]
    a = lambda q: np.asarray(q)[:, None]
    lean = np.hypot(lx, ly)
    cx = a(x) + a(lx) * a(h) * t ** 2
    cy = a(y) + a(ly) * a(h) * t ** 2
    cz = GROUND + a(h) * (t - 0.18 * t ** 2 * a(lean) - a(droop) * t ** 3)
    half = a(w) / 2 * (1 - (1 - a(tip)) * t ** 1.6)
    dx, dy = np.cos(a(yaw)) * half, np.sin(a(yaw)) * half
    out = np.empty((len(x), seg + 1, 2, 3))
    out[:, :, 0] = np.stack([cx - dx, cy - dy, cz], -1)
    out[:, :, 1] = np.stack([cx + dx, cy + dy, cz], -1)
    return out


def grass_material(M):
    mat = C.principled('LawnGrass', (0.10, 0.26, 0.05), 0.42)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    N, L = nt.nodes.new, nt.links.new
    uv, sep = N('ShaderNodeUVMap'), N('ShaderNodeSeparateXYZ')
    L(uv.outputs['UV'], sep.inputs['Vector'])

    def ramp(stops, sock):
        r = N('ShaderNodeValToRGB')
        cr = r.color_ramp
        cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
        cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
        for p, c in stops[1:-1]:
            cr.elements.new(p).color = (*c, 1)
        L(sock, r.inputs['Fac'])
        return r.outputs['Color']

    def times(a, b):
        m = N('ShaderNodeMix')
        m.data_type, m.blend_type = 'RGBA', 'MULTIPLY'
        m.inputs['Factor'].default_value = 1.0
        L(a, m.inputs['A']); L(b, m.inputs['B'])
        return m.outputs['Result']

    tint = N('ShaderNodeAttribute')
    tint.attribute_name = 'tint'
    color = times(times(ramp(M.TIP, sep.outputs['Y']), ramp(M.VAR, sep.outputs['X'])), tint.outputs['Color'])
    L(color, bsdf.inputs['Base Color'])
    trans, ms = N('ShaderNodeBsdfTranslucent'), N('ShaderNodeMixShader')
    ms.inputs['Fac'].default_value = 0.34
    L(color, trans.inputs['Color'])
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    L(bsdf.outputs['BSDF'], ms.inputs[1]); L(trans.outputs['BSDF'], ms.inputs[2]); L(ms.outputs['Shader'], out.inputs['Surface'])
    return mat


def grow(M, root):
    """The lawn twice, blade for blade: as it stands, and as the mower leaves it."""
    rng = np.random.default_rng(7)
    n = BLADES
    x = rng.uniform(-TW / 2 + 0.002, TW / 2 - 0.002, n)
    y = rng.uniform(-TD / 2 + 0.002, TD / 2 - 0.002, n)
    clump, patch, sway, turn = (M.value_noise(x, y, s, k) for s, k in ((0.020, 5), (0.060, 8), (0.034, 12), (0.030, 15)))
    yaw = rng.uniform(0, math.pi, n)
    w = rng.uniform(0.0016, 0.0027, n)
    edge = np.minimum.reduce([x + TW / 2, TW / 2 - x, y + TD / 2, TD / 2 - y])
    flop = np.clip(1 - edge / 0.012, 0, 1)
    ox = np.sign(x) * (np.abs(x) > TW / 2 - 0.012) * flop
    oy = np.sign(y) * (np.abs(y) > TD / 2 - 0.012) * flop
    press, px, py = np.zeros(n), np.zeros(n), np.zeros(n)
    c, s = math.cos(YAW), math.sin(YAW)
    for sx in (-1, 1):                                        # pushed aside where the stake went in
        dx, dy = x - (SX + sx * LEG * c), y - (SY + sx * LEG * s)
        d = np.hypot(dx, dy) + 1e-6
        k = np.clip(1 - d / 0.013, 0, 1)
        press = np.maximum(press, k); px += dx / d * k; py += dy / d * k

    # Wild: tufts of every height, each falling its own way, some blades far above the rest.
    way = turn * math.tau * 1.7
    much = 0.22 + 0.62 * sway
    h = (0.026 + 0.030 * clump ** 1.3 + 0.014 * (patch - 0.35) + rng.normal(0, 0.0058, n)).clip(0.014, 0.066)
    tall = rng.uniform(0, 1, n) > 0.975
    h = np.where(tall, (h * rng.uniform(1.2, 1.55, n)).clip(0, 0.080), h) * (1 - 0.35 * press)
    lx = np.cos(way) * much + rng.normal(0, 0.24, n) + ox * 0.42 + px * 0.9
    ly = np.sin(way) * much + rng.normal(0, 0.24, n) + oy * 0.42 + py * 0.9
    wild = blade(x, y, h, w * 1.12, yaw, lx, ly, 0.16 * much * rng.uniform(0.4, 1.4, n), np.full(n, 0.16))
    dry = rng.uniform(0, 1, n) ** 5
    tint_w = np.stack([0.92 + 0.95 * dry + 0.20 * patch, 0.86 + 0.18 * patch + 0.10 * dry, 0.80 + 0.30 * dry], -1)

    # Mown: one height, blunt ends, laid toward or away from the visitor lane by lane.
    lane_edge = 0.0045 * (M.value_noise(y, y * 0 + 0.5, 0.030, 3) - 0.5) * 2

    def lanes(x, edge, fray):
        n = np.floor((x + edge + fray + TW / 2) / (TW / LANES)).astype(int)
        return np.where(n % 2 == 0, 1.0, -1.0)
    light, deep = np.array([1.10, 1.09, 1.00]), np.array([0.80, 0.88, 0.80])   # one green; the lean of the blades does the rest

    def mown_tint(away, patch, n):
        each = rng.normal(1.0, 0.10, (n, 1)) * (1 + np.array([0.5, 0.1, 0.0]) * rng.uniform(0, 1, (n, 1)) ** 6)
        return np.where(away[:, None] > 0, light, deep) * (0.90 + 0.20 * patch[:, None]) * each
    away = lanes(x, lane_edge, rng.normal(0, 0.0032, n))
    hm = (0.0200 + 0.0040 * (clump - 0.5) + rng.normal(0, 0.0024, n)) * (1 - 0.35 * press)
    ly = rng.normal(0.52, 0.20, n) * away + oy * 0.25 + py * 0.9
    lx = rng.normal(0, 0.24, n) + ox * 0.25 + px * 0.9
    mown = blade(x, y, hm, w * rng.uniform(0.46, 0.72, n), yaw, lx, ly, np.zeros(n), rng.uniform(0.14, 0.42, n))
    tint_m = mown_tint(away, patch, n)

    # The undergrowth: there from the start, in the dark; the cut brings it to the light.
    m = UNDER
    ux, uy = rng.uniform(-TW / 2 + 0.003, TW / 2 - 0.003, m), rng.uniform(-TD / 2 + 0.003, TD / 2 - 0.003, m)
    ua = lanes(ux, 0.0045 * (M.value_noise(uy, uy * 0 + 0.5, 0.030, 3) - 0.5) * 2, rng.normal(0, 0.0032, m))
    clear = np.ones(m)
    for sx in (-1, 1):
        clear = np.minimum(clear, np.clip(np.hypot(ux - (SX + sx * LEG * c), uy - (SY + sx * LEG * s)) / 0.008, 0.4, 1))
    uh = (0.0172 + 0.0040 * (M.value_noise(ux, uy, 0.020, 5) - 0.5) + rng.normal(0, 0.0026, m)).clip(0.009, 0.023) * clear
    low = ribbons('Undergrowth', m, 3, root)
    put(low, blade(ux, uy, uh, rng.uniform(0.0007, 0.0013, m), rng.uniform(0, math.pi, m), rng.normal(0, 0.28, m), rng.normal(0.48, 0.22, m) * ua,
                   np.zeros(m), rng.uniform(0.15, 0.4, m), 3).reshape(-1, 3))
    um = mown_tint(ua, M.value_noise(ux, uy, 0.060, 8), m)
    S.update(low=low, low_m=um, low_w=um * 0.62, low_at=ux + 0.007 * (M.value_noise(uy, ux * 0 + 2.0, 0.028, 21) - 0.5) * 2)

    # The camera looks at a sample of the points only: here are the farthest tips, as bare points that draw nothing;
    # a little drawn in, for the last of them may stand in the picture's margin.
    tips = wild.reshape(-1, 3) * (0.90, 0.90, 1)
    bm = bmesh.new()
    for a in np.arange(0, math.tau, math.tau / 32):
        bm.verts.new(tips[np.argmax(tips[:, 0] * math.cos(a) + tips[:, 1] * math.sin(a))])
    C.mesh_object('Reach', bm, root)

    ob = ribbons('Grass', n, SEG, root)
    C.assign(ob, grass_material(M))
    C.assign(low, ob.data.materials[0])
    S.update(grass=ob, wild=wild, mown=mown, tint_w=tint_w, tint_m=tint_m, at=x + 0.007 * (M.value_noise(y, x * 0 + 2.0, 0.028, 21) - 0.5) * 2)


def clippings(root):
    """Cut ends of blades: each is thrown up as the cut reaches it, turns over in the air, and comes down in the lawn."""
    rng = np.random.default_rng(23)
    n = 380
    x0, y0 = rng.uniform(-TW / 2 + 0.012, TW / 2 - 0.040, n), rng.uniform(-TD / 2 + 0.012, TD / 2 - 0.012, n)
    ob = ribbons('Clippings', n, 3, root)
    C.assign(ob, bpy.data.materials['LawnGrass'])
    ln, w = rng.uniform(0.0060, 0.0135, n), rng.uniform(0.0011, 0.0018, n)
    t = np.linspace(-0.5, 0.5, 4)
    bend = rng.uniform(-0.4, 0.4, n)
    local = np.zeros((n, 4, 2, 3))
    for k in (0, 1):
        local[:, :, k, 0] = ln[:, None] * t
        local[:, :, k, 1] = (k - 0.5) * w[:, None] * (1 - 0.6 * np.abs(t) * 2)
        local[:, :, k, 2] = bend[:, None] * ln[:, None] * (t ** 2 - 0.1)
    far = np.minimum(rng.uniform(0.030, 0.085, n), (TW / 2 - 0.010 - x0) * rng.uniform(0.6, 1.0, n))   # thrown ahead, the way of the cut
    S.update(clip=ob, clip_local=local, clip_a=np.stack([x0, y0], -1),
             clip_b=np.stack([x0 + far, np.clip(y0 + rng.normal(0, 0.008, n), -TD / 2 + 0.010, TD / 2 - 0.010)], -1),
             clip_h=np.where(np.abs((y0 - SY) * math.cos(YAW) - (x0 - SX) * math.sin(YAW)) < 0.030, 0.026, 0.030 + 0.044 * rng.uniform(0, 1, n)), clip_t=rng.uniform(0.19, 0.27, n),
             clip_z=np.where(rng.uniform(0, 1, n) < 0.10, GROUND + 0.0175, GROUND + 0.004), clip_rest=np.stack([rng.uniform(-0.4, 0.4, n), rng.uniform(-0.25, 0.25, n), rng.normal(0, 0.30, n)], -1),
             clip_spin=rng.uniform(-1, 1, (n, 3)) * np.array([6, 0.5, 0.5]))
    ob.data.attributes.new('velocity', 'FLOAT_VECTOR', 'POINT')
    tint = np.repeat(np.stack([rng.uniform(1.9, 2.9, n), rng.uniform(1.6, 2.2, n), rng.uniform(1.1, 1.6, n)], -1), 8, axis=0)   # fresh cut ends are pale
    put(ob, np.zeros((n * 8, 3)), tint)


def weeds(M, root):
    """What a lawn left alone grows: seeding stalks, and dandelions."""
    rng = np.random.default_rng(31)
    stem_m = C.principled('Stem', (0.20, 0.30, 0.09), 0.5, Subsurface_Weight=0.2, Subsurface_Scale=0.002)
    straw = C.principled('Straw', (0.46, 0.36, 0.17), 0.7)
    petal = C.principled('Petal', (1.0, 0.80, 0.010), 0.55, Subsurface_Weight=0.25, Subsurface_Scale=0.002)
    heart = C.principled('Heart', (0.95, 0.46, 0.006), 0.7)
    cup = C.principled('Cup', (0.10, 0.20, 0.04), 0.6)

    def stalk(name, h, lean, r, mat, at):
        pivot = C.link(bpy.data.objects.new(name, None), root)
        pivot.location = (at[0], at[1], GROUND)
        cu = bpy.data.curves.new(name, 'CURVE')
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = '3D', r, 2, 8
        sp = cu.splines.new('BEZIER')
        sp.bezier_points.add(2)
        for bp, p, k in zip(sp.bezier_points, ((0, 0, 0), (lean[0] * 0.3, lean[1] * 0.3, h * 0.55), (lean[0], lean[1], h)), (1.0, 0.9, 0.75)):
            bp.co, bp.radius = p, k
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
        ob = C.link(bpy.data.objects.new(name, cu), pivot)
        ob.data.materials.append(mat)
        return pivot, Vector((lean[0], lean[1], h))

    # A dandelion, from the side: a green cup and five rings of strap petals, each ring steeper than the last.
    bm = bmesh.new()
    for ring, (count, length, rise, z) in enumerate(((26, 0.0098, 0.10, 0.0002), (24, 0.0090, 0.36, 0.0006), (20, 0.0076, 0.66, 0.0010), (16, 0.0058, 0.98, 0.0013), (12, 0.0040, 1.25, 0.0015))):
        for i in range(count):
            a = math.tau * (i + 0.5 * (ring % 2)) / count + rng.normal(0, 0.05)
            up = rise + rng.normal(0, 0.07)
            ln = length * rng.uniform(0.90, 1.06)
            u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            rows = []
            for q, wd in ((0.0, 0.0006), (0.45, 0.0013), (0.92, 0.0013), (1.0, 0.0007)):
                p = u * (ln * q * math.cos(up)) + Vector((0, 0, z + ln * (q * math.sin(up) + 0.10 * q * q)))
                rows.append((bm.verts.new(p - v * wd), bm.verts.new(p + v * wd)))
            for (p0, p1), (p2, p3) in zip(rows, rows[1:]):
                bm.faces.new((p0, p1, p3, p2))
    flower = C.mesh_object('Petals', bm)
    C.assign(flower, petal)
    base = flower.data
    bpy.data.objects.remove(flower)

    S['weeds'], S['heads'] = [], []
    spots = [(-0.112, -0.070, 0.050), (-0.066, 0.052, 0.066), (-0.036, -0.082, 0.045), (0.052, -0.050, 0.057), (0.112, -0.078, 0.047), (0.106, 0.038, 0.064)]
    for i, (x, y, h) in enumerate(spots):
        lean = (rng.normal(0, 0.005), rng.normal(-0.004, 0.004))
        pivot, top = stalk('DandelionStem', h, lean, 0.00115, stem_m, (x, y))
        S['weeds'].append((pivot, x))
        head = C.link(bpy.data.objects.new('Dandelion', None), root)
        size = rng.uniform(0.94, 1.16)
        C.link(bpy.data.objects.new('Petals', base), head).scale = [size] * 3
        for nm, mat, z, sc in (('Heart', heart, 0.0024, (0.0019, 0.0019, 0.0017)), ('Cup', cup, -0.0010, (0.0024, 0.0024, 0.0026))):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1)
            o = C.assign(C.mesh_object(nm, bm, head), mat)
            o.scale, o.location = [q * size for q in sc], (0, 0, z)
        kept = i == 4                                         # one is left lying by the edge; the mower takes the others
        S['heads'].append(dict(ob=head, x=x, kept=kept, a=Vector((x, y, GROUND)) + top, tilt=Vector((rng.uniform(0.15, 0.55), rng.uniform(-0.3, 0.3), rng.uniform(0, 6))),
                               b=Vector((TW / 2 - 0.021, y - 0.004, GROUND + 0.0165)) if kept else Vector((min(x + 0.030, TW / 2 - 0.022), y + 0.004, GROUND - 0.016)),
                               rest=Vector((0.95, 0.75, 1.0)) if kept else Vector((rng.uniform(0.6, 1.1), 0.5, rng.uniform(0, 6))), up=0.010, dur=0.16 if kept else 0.11))
    for i in range(26):
        x, y = rng.uniform(-TW / 2 + 0.012, TW / 2 - 0.012), rng.uniform(-TD / 2 + 0.012, TD / 2 - 0.012)
        h = rng.uniform(0.066, 0.092)
        lean = (rng.normal(0, 0.012), rng.normal(0, 0.010))
        pivot, top = stalk('SeedStalk', h, lean, 0.00042, straw, (x, y))
        bm = bmesh.new()                                      # its ear: small husks up the last centimetre and a half
        aim = Vector((lean[0], lean[1], h * 0.6)).normalized()
        for k in range(20):
            q = k / 19
            g = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)['verts']
            a = k * 2.4
            out = Vector((math.cos(a), math.sin(a), 0)) * (0.0011 * (1 - 0.7 * q))
            rot = Matrix.Rotation(0.5, 3, Vector((-math.sin(a), math.cos(a), 0)))
            for vt in g:
                vt.co = top - aim * 0.0020 + aim * (0.0155 * q) + out + rot @ Vector((vt.co.x * 0.00062, vt.co.y * 0.00062, vt.co.z * 0.0016))
        C.assign(C.mesh_object('Ear', bm, pivot), straw)
        S['weeds'].append((pivot, x))


def wire(name, pts, r, bend, parent, mat):
    """A round wire through points (x, y, z), with true bends of one radius."""
    path = [Vector(pts[0])]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        u, v = (a - b).normalized(), (c - b).normalized()
        ang = u.angle(v)
        d = min(bend / math.tan(ang / 2), (a - b).length * 0.49, (c - b).length * 0.49)
        p, q = b + u * d, b + v * d
        for i in range(9):
            s = i / 8
            path.append(p.lerp(b, s).lerp(b.lerp(q, s), s))
    path.append(Vector(pts[-1]))
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = '3D', r, 6, True
    sp = cu.splines.new('POLY')
    sp.points.add(len(path) - 1)
    for pt, p in zip(sp.points, path):
        pt.co = (*p, 1)
    sp.use_smooth = True
    ob = C.link(bpy.data.objects.new(name, cu), parent)
    ob.data.materials.append(mat)
    return ob


def fluted(mat, pitch, strength):
    """The walls inside show on the face as faint upright lines."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    N, L = nt.nodes.new, nt.links.new
    coord, sep = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ')
    coord.object = bpy.data.objects['Board']
    (ph, cs, ab, pw), bump = (N('ShaderNodeMath') for _ in range(4)), N('ShaderNodeBump')
    ph.operation, cs.operation, ab.operation, pw.operation = 'MULTIPLY', 'COSINE', 'ABSOLUTE', 'POWER'
    ph.inputs[1].default_value, pw.inputs[1].default_value = math.pi / pitch, 9
    L(coord.outputs['Object'], sep.inputs[0]); L(sep.outputs['X'], ph.inputs[0]); L(ph.outputs[0], cs.inputs[0]); L(cs.outputs[0], ab.inputs[0]); L(ab.outputs[0], pw.inputs[0])
    wave = N('ShaderNodeTexNoise')
    wave.inputs['Scale'].default_value, wave.inputs['Detail'].default_value = 26, 2
    L(coord.outputs['Object'], wave.inputs['Vector'])
    add = N('ShaderNodeMath'); add.operation = 'MULTIPLY_ADD'; add.inputs[1].default_value = -1.0
    L(pw.outputs[0], add.inputs[0]); L(wave.outputs['Fac'], add.inputs[2])
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = strength, 0.00022
    L(add.outputs[0], bump.inputs['Height']); L(bump.outputs['Normal'], bsdf.inputs['Normal'])
    if 'Coat Normal' in bsdf.inputs:
        L(bump.outputs['Normal'], bsdf.inputs['Coat Normal'])
    return mat


def sign(root):
    sway = S['sway'] = C.link(bpy.data.objects.new('Sway', None), root)   # it rocks where the wires enter the ground
    sway.location = (SX, SY, TH)
    rig = C.link(bpy.data.objects.new('Sign', None), sway)
    rig.location = (0, 0, BOARD_Z - TH)

    # The board: two skins with upright walls between them, open along the top.
    skin, walls = 0.00050, 26
    pitch = (SW - skin) / walls
    bm = bmesh.new()

    def box(cx, cy, cz, dx, dy, dz):
        g = bmesh.ops.create_cube(bm, size=1.0)['verts']
        bmesh.ops.scale(bm, verts=g, vec=(dx, dy, dz)); bmesh.ops.translate(bm, verts=g, vec=(cx, cy, cz))
    for s in (-1, 1):
        box(0, s * (ST - skin) / 2, SH / 2, SW, skin, SH)
    for i in range(walls + 1):                                # the sheet is cut along a wall at each side
        box(-SW / 2 + skin / 2 + i * pitch, 0, SH / 2, skin, ST - skin, SH - 0.0006)
    board = C.mesh_object('Board', bm, rig, smooth=False)
    b = board.modifiers.new('Bevel', 'BEVEL')
    b.width, b.segments, b.limit_method = 0.00009, 2, 'ANGLE'
    plastic = fluted(C.principled('Fluted', (0.90, 0.885, 0.845), 0.34, Subsurface_Weight=0.35, Subsurface_Scale=0.004, Coat_Weight=0.15, Coat_Roughness=0.25), pitch, 0.42)
    C.assign(board, plastic)
    board.data.materials.append(C.principled('Inside', (0.36, 0.42, 0.41), 0.6))
    for f in board.data.polygons:                             # little light gets down between the skins
        if abs(f.center.y) < ST / 2 - skin * 0.6 and abs(f.normal.z) < 0.5 and abs(f.center.x) < SW / 2 - skin * 0.1:
            f.material_index = 1

    def ink(name, color):
        m = C.principled(name, color, 0.36, Coat_Weight=0.35, Coat_Roughness=0.20)
        return fluted(m, pitch, 0.30)
    deep, white = ink('InkDeep', (0.006, 0.066, 0.026)), ink('InkWhite', (0.90, 0.89, 0.85))
    lime, mid = ink('InkLime', (0.250, 0.500, 0.036)), ink('InkMid', (0.045, 0.225, 0.032))
    face = -ST / 2

    def printed(name, outline, mat, lift):
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in outline])
        f.normal_update()
        if f.normal.y > 0:
            f.normal_flip()
        o = C.assign(C.mesh_object(name, bm, rig, smooth=False), mat)
        o.location.y = face - lift
        return o
    # Round the white border runs a hair of the same green: it holds the board's outline against the paper.
    bm = bmesh.new()
    a, b = ([bm.verts.new((sx * (SW / 2 - d), 0, SH / 2 + sz * (SH / 2 - d))) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for d in (0.00015, 0.0019))
    for i in range(4):
        bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    C.assign(C.mesh_object('Keyline', bm, rig, smooth=False), deep).location.y = face - 0.00004
    m = 0.0072
    x0, x1, z0, z1 = -SW / 2 + m, SW / 2 - m, m, SH - m
    hill = z0 + 0.043
    printed('White', [(-SW / 2 + 0.0010, 0.0010), (SW / 2 - 0.0010, 0.0010), (SW / 2 - 0.0010, SH - 0.0010), (-SW / 2 + 0.0010, SH - 0.0010)], white, 0.00002)
    printed('Field', [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], deep, 0.00004)
    # The emblem: a lawn in stripes, running to a point beyond a low hill.
    top = lambda x: hill + 0.0085 * (1 - (x / (SW / 2)) ** 2)
    lines, far = 11, 0.34
    xs = [x0 * 2.6 + (x1 - x0) * 2.6 * i / lines for i in range(lines + 1)]
    for i in range(lines):
        bm = bmesh.new()
        rows = []
        for k in range(33):
            q = k / 32
            z = z0 + (hill + 0.0085 - z0) * q
            row = [clamp(x * (1 - q * (1 - far)), x0, x1) for x in xs[i:i + 2]]
            rows.append([bm.verts.new((x, 0, min(z, top(x)))) for x in row])
        for (p, q), (u, v) in zip(rows, rows[1:]):
            if q.co.x - p.co.x > 1e-6 or v.co.x - u.co.x > 1e-6:
                bm.faces.new((p, q, v, u))
        C.assign(C.mesh_object('Stripe', bm, rig, smooth=False), lime if i % 2 == 0 else mid).location.y = face - 0.00007

    def label(body, size, z, fat):
        t = C.text_mesh('Name', body, size, FONT, parent=rig)
        t.data.offset, t.data.resolution_u = fat, 24
        t.rotation_euler, t.location = (math.pi / 2, 0, 0), (0, face - 0.00010, z)
        t.data.materials.append(white)
        bpy.context.view_layer.update()
        return t
    a = label('THE LAWN', 0.0300, 0.1360, 0.00040)
    a.data.space_character = 1.05
    a.data.body_format[4].kerning = 1.6                       # the foot of the L against the A
    b = label('GUY', 0.0560, 0.0885, 0.0)
    a.data.size *= 0.168 / a.dimensions.x
    b.data.size *= 0.150 / b.dimensions.x

    # The stake: each upright is one wire, drawn in below the board so the board rests on its shoulder; a rung is welded across.
    steel = C.principled('Wire', (0.66, 0.67, 0.68), 0.30, 1.0)
    C.roughness_breakup(steel, scale=900, amount=0.12, bump=0.04)
    r = 0.0018
    down = TH - 0.040 - BOARD_Z
    for s in (-1, 1):
        wire('Upright', [(s * LEG, 0, down), (s * LEG, 0, -0.0150), (s * PRONG, 0, -0.0045), (s * PRONG, 0, SH * 0.7)], r, 0.0052, rig, steel)
    for z in (-0.0215,):
        y = -1.75 * r
        wire('Rung', [(-LEG - 0.0060, y, z), (LEG + 0.0060, y, z)], r, 0.004, rig, steel)
        for s in (-1, 1):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1)
            w = C.assign(C.mesh_object('Weld', bm, rig), steel)
            w.scale, w.location = (0.0021, 0.0019, 0.0024), (s * LEG, y * 0.5, z)


def build(scene):
    S.clear()
    M = hd('yardsign')
    M.PX, M.SIGN_POS, M.SIGN_YAW = LEG, (SX, SY), YAW
    root = C.link(bpy.data.objects.new('yardsign', None))
    _, old = M.build_turf(root, scene)                        # its soil, stones and roots; the grass is grown anew
    bpy.data.meshes.remove(old.data)
    for ob in [o for o in root.children if o.name.startswith('Root')]:   # loose strands: the soil has better roots of its own
        bpy.data.objects.remove(ob)
    grow(M, root)
    clippings(root)
    weeds(M, root)
    sign(root)
    return root


def linked(ob, names, state='INCLUDE'):
    """A light for these objects only, or for all but these."""
    some = bpy.data.collections.new(ob.name + 'On')
    for n in names:
        some.objects.link(bpy.data.objects[n])
    ob.light_linking.receiver_collection = some
    for c in some.collection_objects:
        c.light_linking.link_state = state


def paper_edge(strength=1.0):
    """The shadow thins out toward the edges of the picture, and is gone before it reaches them."""
    mat = bpy.data.materials['MatCatcher']
    mat.cycles.emission_sampling = 'NONE'
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    N, L = nt.nodes.new, nt.links.new
    coord, sep = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ')
    L(coord.outputs['Window'], sep.inputs[0])
    left = None
    for axis, at, gone in (('X', 0.86, 0.988), ('X', 0.14, 0.012), ('Y', 0.10, 0.015)):
        edge = N('ShaderNodeMapRange')
        edge.interpolation_type = 'SMOOTHSTEP'
        for k, v in (('From Min', at), ('From Max', gone), ('To Min', 1.0), ('To Max', 0.004)):
            edge.inputs[k].default_value = v
        L(sep.outputs[axis], edge.inputs['Value'])
        if left:
            both = N('ShaderNodeMath'); both.operation = 'MULTIPLY'
            L(left, both.inputs[0]); L(edge.outputs['Result'], both.inputs[1])
            left = both.outputs[0]
        else:
            left = edge.outputs['Result']
    div, less, mul = (N('ShaderNodeMath') for _ in range(3))  # light of its own in the measure that dilutes the shadow to what is left
    div.operation, less.operation, mul.operation = 'DIVIDE', 'SUBTRACT', 'MULTIPLY'
    div.inputs[0].default_value, less.inputs[1].default_value, mul.inputs[1].default_value = 1.0, 1.0, strength
    L(left, div.inputs[1]); L(div.outputs[0], less.inputs[0]); L(less.outputs[0], mul.inputs[0])
    bsdf.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    L(mul.outputs[0], bsdf.inputs['Emission Strength'])


def lights(scene, r):
    """The sign turns its face from the key: it gets a warm light of its own, and a soft lamp to shine in the print."""
    paper_edge()
    scene.render.use_motion_blur = True                       # for the clippings alone, which carry their own speed
    scene.render.motion_blur_shutter = 1.0
    for ob in scene.objects:
        ob.cycles.use_motion_blur = ob.name == 'Clippings'
    mid = Vector((0, 0, 0.13))
    key = bpy.data.objects['Key']
    key.location = mid + Vector((-3.2 * r, -4.6 * r, 7.9 * r))  # a little higher than for the others: a shorter shadow
    key.rotation_euler = (mid - key.location).to_track_quat('-Z', 'Y').to_euler()
    names = [o.name for o in bpy.data.objects['Sign'].children if not o.name.startswith(('Upright', 'Rung', 'Weld'))]
    front = C.area_light('SignFront', mid + Vector((3.0 * r, -6.5 * r, 2.6 * r)), mid, 4 * r, 420 * r * r, (1.0, 0.955, 0.88))
    sheen = C.area_light('Sheen', (4.6 * r, -2.2 * r, 0.5 * r), (0, 0, 0.18), 1.3 * r, 25 * r * r, (1.0, 0.98, 0.94), size_y=1.6 * r)
    for li in (front, sheen):
        li.visible_camera = False
        linked(li, names)
    sheen.visible_diffuse = False


START, END = 0.08, 0.70


def reaches(x):
    """When the cut comes to x."""
    return START + (END - START) * (np.asarray(x) + TW / 2 + 0.012) / (TW + 0.024)


def turned(angles):
    """Rotation matrices from many (x, y, z) angles."""
    (cx, cy, cz), (sx, sy, sz) = np.cos(angles).T, np.sin(angles).T
    return np.stack([np.stack([cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz], -1),
                     np.stack([cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], -1),
                     np.stack([-sy, sx * cy, cx * cy], -1)], -2)


BLUR = 0.42 * 24 / 30               # of the way between two frames of the action, as speed per second at the scene's 24 frames


def flight(t):
    """Where the clippings are, and how far along."""
    a, b, top = S['clip_a'], S['clip_b'], S['clip_h']
    q = np.clip((t - reaches(a[:, 0])) / S['clip_t'], 0, 1)
    out = 1 - (1 - q) ** 1.6
    pos = np.empty((len(a), 3))
    pos[:, :2] = a + (b - a) * out[:, None]
    start = GROUND + 0.018
    pos[:, 2] = start + (S['clip_z'] - start) * q ** 2 + top * 4 * q * (1 - q)
    turn = S['clip_rest'] + S['clip_spin'] * (1 - q)[:, None]
    run, rise = (b - a)[:, 0] * 1.6 * (1 - q) ** 0.6 + 0.004, 2 * (S['clip_z'] - start) * q + top * 4 * (1 - 2 * q)
    turn[:, 1] -= np.arctan2(rise, run) * (1 - q ** 4)        # each flies point first: the spray has a direction
    verts = np.einsum('nij,nabj->nabi', turned(turn), S['clip_local']) * (q > 0)[:, None, None, None]
    pos[q <= 0] = (0, 0, TH * 0.5)                            # not yet cut: nothing, inside the soil
    return verts + pos[:, None, None, :], q


def act(t):
    # Each blade bows as the cut comes near, and is short once it has gone by.
    when = reaches(S['at'])
    k = smooth((t - when + 0.004) / 0.022)[:, None, None, None]
    near = np.exp(-(((when - t) - 0.012) / 0.030) ** 2) * (when > t - 0.02) * (0.0 if t <= 0 else min(1.0, t / 0.06))
    v = S['wild'] * (1 - k) + S['mown'] * k
    height = (v[..., 2] - GROUND)
    v[..., 0] += near[:, None, None] * height * 0.42 * (1 - k[..., 0])
    tint = S['tint_w'] * (1 - k[:, 0, 0]) + S['tint_m'] * k[:, 0, 0]
    put(S['grass'], v.reshape(-1, 3), np.repeat(tint, (SEG + 1) * 2, axis=0))

    k = smooth((t - reaches(S['low_at']) + 0.004) / 0.022)[:, None]
    put(S['low'], None, np.repeat(S['low_w'] * (1 - k) + S['low_m'] * k, 8, axis=0))

    # Clippings, and how fast they go: the camera blurs them along their flight.
    e = 0.004
    now, before, after = flight(t), flight(t - e), flight(t + e)
    put(S['clip'], now[0].reshape(-1, 3))
    flying = (before[1] > 0) & (after[1] < 1)
    speed = (after[0] - before[0]) / (2 * e) * flying[:, None, None, None] * BLUR
    S['clip'].data.attributes['velocity'].data.foreach_set('vector', speed.astype(np.float32).ravel())

    # Weeds: the stems are cut down, the flowers thrown.
    for pivot, x in S['weeds']:
        c = float(smooth((t - reaches(x)) / 0.02))
        pivot.scale = (1, 1, 1 - 0.86 * c)
        pivot.location.z = GROUND - 0.006 * c
        lean = math.exp(-(((float(reaches(x)) - t) - 0.012) / 0.03) ** 2) if 0 < t < reaches(x) else 0
        pivot.rotation_euler.y = 0.28 * lean
    for h in S['heads']:
        q = part(t, float(reaches(h['x'])), float(reaches(h['x'])) + h['dur'])
        p = h['a'].lerp(h['b'], 1 - (1 - q) ** 1.5)
        p.z = h['a'].z + (h['b'].z - h['a'].z) * q * q + h['up'] * 4 * q * (1 - q)
        h['ob'].location = p
        h['ob'].rotation_euler = h['tilt'].lerp(h['rest'], ease(q))
        h['ob'].scale = [1.0 if h['kept'] else 1 - 0.8 * ease(part(q, 0.35, 1.0))] * 3

    # The sign: knocked as the cut goes under it, then slower and slower.
    hit = float(reaches(SX - LEG))
    w = part(t, hit, 1.0)
    S['sway'].rotation_euler = (math.radians(1.8 + 3.4 * swing(w, 2.6, 2.6)), math.radians(1.0 + 4.2 * swing(w, 2.1, 2.4)), YAW + math.radians(3.0 * swing(w, 3.1, 2.8)))
