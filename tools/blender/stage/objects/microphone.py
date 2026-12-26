"""TheOSUI: a 1950s chrome desk microphone. Pressed, its head tilts back to face you, the jewel lamp comes on, and a voice moves in light behind the grille.

Three things are built in the head's own frame, whose origin is the pivot between the yoke's knobs: the ribs, the woven mesh behind them,
and the light bars behind that. All of them follow one shape, `skin(x, angle)`.
"""
import math
import os
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import ease, part, spring

CAMERA = dict(yaw=18, pitch=13, lens=95)
KEY, FILL, RIM, WORLD = 1.05, 0.7, 1.0, 0.9

FONT = os.path.join(C.HERE, '..', 'fonts', 'Archivo-Wide-600.ttf')

A, B, CZ = 0.0375, 0.0315, 0.0480        # half width, half depth, half height of the head
P, R = 2.5, 2.7                          # how square it is, seen from above and from the front
CHEEK = 0.0275                           # the ribs stand between the two solid cheeks
SLOTS = 7
PITCH = 2 * CHEEK / SLOTS
RIB, DEEP = 0.0031, 0.0042                # a rib's width, and how far it reaches in
BELT = 0.0050                            # the belt's height above the pivot; the voice moves about it
HEAD_Z = 0.1165
REST, FACING = 9.0, -14.0               # degrees the head nods, and looks up
VOICE = (0.20, 0.62, 0.36, 1.0, 0.44, 0.78, 0.26)     # the pattern the bars settle in

LAMP = Vector((0, -0.0400, 0.0150))

S = {}


def skin(x, a, grow=0.0):
    """The head's shape: a point at this x, looking from the pivot at angle a (0 = front, a quarter turn = up)."""
    dy, dz = -np.cos(a), np.sin(a)
    lo, hi = np.zeros_like(a), np.full_like(a, 0.09)
    for _ in range(36):
        mid = (lo + hi) / 2
        inside = (np.abs(x / A) ** P + np.abs(mid * dy / B) ** P) ** (R / P) + np.abs(mid * dz / CZ) ** R < 1
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    rho = lo + grow
    return rho * dy, rho * dz


def level(z, n=192, grow=0.0):
    """The head's outline at this height, as n points around."""
    k = max(1e-6, 1 - abs(z / CZ) ** R) ** (1 / R)
    a = np.linspace(0, math.tau, n, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    q = (np.abs(c) ** P + np.abs(s) ** P) ** (-1 / P)
    return (A * k + grow) * c * q, (B * k + grow) * s * q


def mesh(name, verts, faces, parent, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = C.link(bpy.data.objects.new(name, me), parent)
    me.materials.append(mat)
    return ob


def loft(name, rings, parent, mat, closed=False, caps=False, smooth=True):
    """Skin over rings of the same number of points."""
    n, m = len(rings[0]), len(rings)
    verts = np.concatenate([np.asarray(r) for r in rings])
    faces = []
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        faces += [(i * n + k, i * n + (k + 1) % n, j * n + (k + 1) % n, j * n + k) for k in range(n)]
    if caps:
        faces += [tuple(range(n))[::-1], tuple(range((m - 1) * n, m * n))]
    ob = mesh(name, verts, faces, parent, mat, smooth)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def rounded(w, h, r, n=5):
    """A rounded rectangle about 0, as points."""
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 1), (-w / 2 + r, -h / 2 + r, 2), (w / 2 - r, -h / 2 + r, 3)):
        out += [(cx + r * math.cos((a0 + i / n) * math.pi / 2), cy + r * math.sin((a0 + i / n) * math.pi / 2)) for i in range(n + 1)]
    return out


def tubes(name, paths, radius, parent, mat, sides=6, flat=1.0, normals=None):
    """Many wires as one mesh. paths: (count, points, 3); the wire is `flat` times as thick along its normal."""
    paths = np.asarray(paths)
    c, n, _ = paths.shape
    tan = np.gradient(paths, axis=1)
    tan /= np.linalg.norm(tan, axis=2, keepdims=True)
    nrm = np.asarray(normals) if normals is not None else np.broadcast_to(np.array([0.0, 0.0, 1.0]), paths.shape)
    nrm = nrm - tan * (nrm * tan).sum(2, keepdims=True)
    nrm = nrm / np.linalg.norm(nrm, axis=2, keepdims=True)
    side = np.cross(tan, nrm)
    a = np.arange(sides) * math.tau / sides
    v = paths[:, :, None] + (nrm[:, :, None] * (np.cos(a) * flat)[None, None, :, None] + side[:, :, None] * np.sin(a)[None, None, :, None]) * radius
    idx = np.arange(c * n * sides).reshape(c, n, sides)
    p, q = idx[:, :-1], idx[:, 1:]
    faces = np.stack([p, np.roll(p, -1, 2), np.roll(q, -1, 2), q], axis=-1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(v.size // 3)
    me.vertices.foreach_set('co', v.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(len(faces)) * 4)
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    me.update(calc_edges=True)
    me.materials.append(mat)
    return C.link(bpy.data.objects.new(name, me), parent)


# ---------------------------------------------------------------- materials

def chrome(name='Chrome', rough=0.045, color=(0.86, 0.87, 0.89)):
    mat = C.principled(name, color, rough, 1.0)
    C.roughness_breakup(mat, scale=55, amount=0.022)
    return mat


def enamel(name='Enamel'):
    mat = C.principled(name, (0.002, 0.13, 0.145), 0.32, Coat_Weight=1.0, Coat_Roughness=0.03, Coat_IOR=1.6)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    coord, noise, mix = (nt.nodes.new('ShaderNode' + n) for n in ('TexCoord', 'TexNoise', 'ValToRGB'))
    noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 90, 6
    mix.color_ramp.elements[0].position, mix.color_ramp.elements[0].color = 0.3, (0.002, 0.112, 0.128, 1)
    mix.color_ramp.elements[1].position, mix.color_ramp.elements[1].color = 0.7, (0.003, 0.150, 0.162, 1)
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.05, 0.0004
    nt.links.new(coord.outputs['Object'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], mix.inputs['Fac'])
    nt.links.new(mix.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Coat Normal'])
    return mat


def felt():
    mat = C.principled('Felt', (0.018, 0.018, 0.022), 1.0, Sheen_Weight=0.6, Sheen_Roughness=0.5)
    return C.roughness_breakup(mat, scale=1500, amount=0.05, bump=0.6)


def shader(mat):
    """What a material's nodes are made with: its tree, its principled node, and new(kind, property=value, 0=input, ...)."""
    nt = mat.node_tree

    def new(kind, *inputs, **props):
        n = nt.nodes.new('ShaderNode' + kind)
        for k, v in props.items():
            setattr(n, k, v)
        for sock, v in zip(n.inputs, inputs):
            if isinstance(v, bpy.types.NodeSocket):
                nt.links.new(v, sock)
            elif v is not None:
                sock.default_value = v
        return n
    return nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), new


def power(mat, color, much):
    """The material's own light: its colour and how much of it, times a 'Power' that act() turns up."""
    nt, bsdf, new = shader(mat)
    n = new('Math', much, 0.0, operation='MULTIPLY', name='Power')
    nt.links.new(color, bsdf.inputs['Emission Color'])
    nt.links.new(n.outputs[0], bsdf.inputs['Emission Strength'])


def ramp(new, value, *stops):
    n = new('ValToRGB', value)
    el = n.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (at, c) in zip(el, stops):
        e.position, e.color = at, (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
    return n


def filament():
    """The bars of the voice: white hot along the middle, then orange, then a red that dies away."""
    mat = C.principled('Bar', (0.004, 0.003, 0.003), 0.9)
    nt, bsdf, new = shader(mat)
    away = new('Attribute', attribute_name='away').outputs['Fac']
    hue = ramp(new, away, (0.0, (1.0, 0.66, 0.26)), (0.26, (1.0, 0.44, 0.085)), (0.46, (1.0, 0.16, 0.012)), (1.0, (0.8, 0.03, 0.002)))
    much = new('MapRange', away, 0.0, 1.0, 1.0, 0.0)
    fall = new('Math', much.outputs[0], 3.6, operation='POWER')
    # it lights the mesh and the ribs much less than it looks, so that the gaps stay dark
    seen = new('MapRange', new('LightPath').outputs['Is Camera Ray'], 0.0, 1.0, 0.30, 1.0)
    power(mat, hue.outputs[0], new('Math', fall.outputs[0], seen.outputs[0], operation='MULTIPLY').outputs[0])
    return mat


def jewel():
    """Cut red glass. Lit, it is hot where the lamp stands behind it and falls to a deep red at its rim, facet by facet."""
    mat = C.principled('Jewel', (0.62, 0.012, 0.012), 0.02, IOR=1.55, Transmission_Weight=1.0)
    nt, bsdf, new = shader(mat)
    flat = new('VectorMath', new('TexCoord').outputs['Object'], (1, 1, 0), operation='MULTIPLY')
    r = new('MapRange', new('VectorMath', flat.outputs[0], operation='LENGTH').outputs['Value'], 0.0, 0.0060)
    hue = ramp(new, r.outputs[0], (0.0, (1.0, 0.68, 0.26)), (0.26, (1.0, 0.36, 0.045)), (0.55, (1.0, 0.075, 0.006)), (1.0, (0.60, 0.006, 0.002)))
    much = ramp(new, r.outputs[0], (0.0, 1.0), (0.24, 0.34), (0.55, 0.055), (1.0, 0.012))
    face = new('LayerWeight', 0.5)
    each = new('MapRange', face.outputs['Facing'], 0.0, 0.8, 1.0, 0.35)
    power(mat, hue.outputs[0], new('Math', much.outputs[0], each.outputs[0], operation='MULTIPLY').outputs[0])
    return mat


def glazed(at):
    """The dome's enamel, which takes up a little of the lamp's light about the jewel."""
    mat = enamel('DomeEnamel')
    nt, bsdf, new = shader(mat)
    far = new('VectorMath', new('TexCoord').outputs['Object'], tuple(at), operation='DISTANCE').outputs['Value']
    fall = new('MapRange', far, 0.0070, 0.0230, 1.0, 0.0)
    red = new('RGB')
    red.outputs[0].default_value = (1.0, 0.13, 0.012, 1)
    near = new('Math', fall.outputs[0], 2.4, operation='POWER').outputs[0]
    power(mat, red.outputs[0], near)
    # red light finds little to come back from in a teal: there the glaze goes dark under the glow
    sock = bsdf.inputs['Base Color']
    dim = new('Mix', data_type='RGBA', name='Dim')
    old = sock.links[0].from_socket
    a, b, out = (next(q for q in side if q.name == n and q.type == 'RGBA') for side, n in ((dim.inputs, 'A'), (dim.inputs, 'B'), (dim.outputs, 'Result')))
    much = new('Math', near, 0.0, operation='MULTIPLY', name='DimPower')
    nt.links.new(much.outputs[0], dim.inputs['Factor'])
    nt.links.new(old, a)
    b.default_value = (0.05, 0.012, 0.006, 1)
    nt.links.new(out, sock)
    return mat


def glow(mat, strength):
    mat.node_tree.nodes['Power'].inputs[1].default_value = strength


# ---------------------------------------------------------------- parts

def knurled(name, r, h, parent, mat, teeth=44, depth=0.00055):
    """A turned knob along +X with a diamond knurl and chamfered ends."""
    n, rows = teeth * 8, 30
    a = np.arange(n) * math.tau / n
    rings = []

    def ring(x, rr):
        return np.stack([np.full(n, x), rr * np.cos(a), rr * np.sin(a)], 1)
    tri = lambda v: np.abs((v % 1.0) * 2 - 1)
    for x, rr in ((0, 0.45 * r), (0, r * 0.86), (h * 0.02, r * 0.90), (h * 0.10, r - depth * 0.7)):
        rings.append(ring(x, np.full(n, rr)))
    for i in range(rows + 1):
        v = i / rows
        x = h * (0.12 + 0.60 * v)
        u = a / math.tau * teeth
        k = v * h * 0.60 / (math.tau * r / teeth)
        d = np.maximum(tri(u + k), tri(u - k))
        rings.append(ring(x, r - depth * np.clip((d - 0.30) / 0.7, 0, 1)))
    for x, rr in ((0.745, r - depth * 0.9), (0.76, r * 0.88), (0.80, r * 0.86), (0.83, r * 0.90), (0.92, r * 0.90), (0.97, r * 0.86), (1.0, r * 0.78), (1.0, r * 0.62), (0.965, r * 0.60)):
        rings.append(ring(h * x, np.full(n, rr)))
    ob = loft(name, rings, parent, mat, smooth=True)
    m = ob.modifiers.new('Edges', 'EDGE_SPLIT')
    m.split_angle = math.radians(42)
    return ob


def head(parent, m):
    turn = np.linspace(0, math.tau, 240, endpoint=False)
    # Ribs: bars bent over the front, the top and the back.
    for i in range(SLOTS - 1):
        x = -CHEEK + PITCH * (i + 1)
        y, z = skin(x, turn)
        dy, dz = np.roll(y, -1) - np.roll(y, 1), np.roll(z, -1) - np.roll(z, 1)
        ln = np.hypot(dy, dz)
        ny, nz = -dz / ln, dy / ln
        flip = np.sign((ny * y + nz * z).sum())
        ny, nz = ny * flip, nz * flip
        sec = [(sx, sn - DEEP / 2) for sx, sn in rounded(RIB, DEEP, 0.00125, 6)]
        rings = [np.array([(x + sx, y[j] + ny[j] * sn, z[j] + nz[j] * sn) for sx, sn in sec]) for j in range(len(turn))]
        loft(f'Rib{i}', rings, parent, m['chrome'], closed=True)

    # Cheeks: the solid ends of the casting, with a rolled inner lip.
    for s in (-1, 1):
        rings = []
        for x, g in ((CHEEK + 0.0012, -0.0070), (CHEEK + 0.0004, -0.0066), (CHEEK, -0.0058), (CHEEK, -0.0012), (CHEEK + 0.0003, -0.0004), (CHEEK + 0.0010, 0.0)):
            y, z = skin(x, turn, g)
            rings.append(np.stack([np.full_like(y, s * x), y, z], 1))
        for k in range(1, 36):
            x = CHEEK + 0.0010 + (A * 0.99995 - CHEEK - 0.0010) * math.sin(k / 35 * math.pi / 2)
            y, z = skin(x, turn)
            rings.append(np.stack([np.full_like(y, s * x), y, z], 1))
        loft(f'Cheek{s}', rings, parent, m['chrome'], caps=True)

    # A slim belt across the middle: the line the voice moves about.
    belt = []
    for dz, g in rounded(0.0030, 0.0036, 0.0009, 4):
        x, y = level(BELT + dz, 256, g - 0.0006)
        belt.append(np.stack([x, y, np.full_like(x, BELT + dz)], 1))
    loft('Belt', belt, parent, m['chrome'], closed=True)

    # Chin: chrome lip, enamel band, chrome cup.
    def band(name, prof, mat, caps=False):
        rings = []
        for z, g in prof:
            x, y = level(z, 256, g)
            rings.append(np.stack([x, y, np.full_like(x, z)], 1))
        return loft(name, rings, parent, mat, caps=caps)
    z0, z1 = -0.0168, -0.0312
    lip = lambda z, s: [(z + s * 0.0000, -0.0060), (z, 0.0008), (z - 0.0003, 0.0016), (z - 0.0010, 0.0020), (z - 0.0017, 0.0016), (z - 0.0020, 0.0009), (z - 0.0020, -0.0020)]
    band('ChinLip', lip(z0, 0), m['chrome'])
    band('ChinEnamel', [(z0 - 0.0018, 0.0002), (z0 - 0.0021, 0.0008), (z0 - 0.0030, 0.0012)] + [(z0 - 0.0030 + (z1 - z0 + 0.0040) * i / 12, 0.0012) for i in range(1, 12)]
         + [(z1 + 0.0010, 0.0012), (z1 + 0.0002, 0.0008), (z1, 0.0002)], m['enamel'])
    cup = [(z1 + 0.0002, -0.0020), (z1 + 0.0002, 0.0009), (z1 - 0.0001, 0.0016), (z1 - 0.0008, 0.0020), (z1 - 0.0016, 0.0017), (z1 - 0.0020, 0.0010)]
    zb = z1 - 0.0020
    for k in range(1, 26):
        z = zb + (-CZ * 0.9995 - zb) * math.sin(k / 25 * math.pi / 2)
        cup.append((z, 0.0010 * (1 - k / 25)))
    band('ChinCup', cup, m['chrome'], caps=True)

    # Raised letters on the enamel, bent to it.
    cu = C.text_mesh('Name', 'OSUI', 0.0088, FONT, 0.0, parent)
    cu.data.space_character = 1.16
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(cu.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(cu)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(2):
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.0012], cuts=1)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    top = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    raised = {v for v in top['geom'] if isinstance(v, bmesh.types.BMVert)}
    zc = (z0 + z1) / 2 - 0.0006
    for v in bm.verts:
        x, z = v.co.x, v.co.y + zc
        k = max(1e-6, 1 - abs(z / CZ) ** R) ** (1 / R)
        y = -((B * k + 0.0012) ** P * max(0, 1 - abs(x / (A * k + 0.0012)) ** P)) ** (1 / P)
        v.co = (x, y - (0.0009 if v in raised else -0.0004), z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    name = C.assign(C.mesh_object('Name', bm, parent, smooth=False), m['ivory'])
    C.bevel(name, 0.00018, 2, 50)

    # Woven mesh: wires across and around, over and under each other.
    step, w = 0.00125, 0.00020
    na = 198
    nx = int(2 * CHEEK / step) + 1
    xs = np.linspace(-CHEEK - 0.0004, CHEEK + 0.0004, nx)
    aa = np.arange(na) * math.tau / na
    sub = 2
    paths, nrms = [], []
    fine = np.linspace(0, math.tau, na * sub + 1)
    for i, x in enumerate(xs):                                 # around
        y, z = skin(x, fine, -0.0033)
        d = np.stack([np.zeros_like(y), -np.cos(fine), np.sin(fine)], 1)
        wave = np.cos(np.arange(len(fine)) * math.pi / sub) * (1 if i % 2 else -1) * w * 0.8
        paths.append(np.stack([np.full_like(y, x), y, z], 1) + d * wave[:, None])
        nrms.append(d)
    tubes('MeshAround', paths, w, parent, m['weave'], 5, normals=nrms)
    paths, nrms = [], []
    fx = np.linspace(xs[0], xs[-1], (nx - 1) * sub + 1)
    grid = [skin(x, aa, -0.0033) for x in fx]
    gy, gz = np.array([g[0] for g in grid]), np.array([g[1] for g in grid])
    for j in range(na):                                        # across
        d = np.broadcast_to(np.array([0, -math.cos(aa[j]), math.sin(aa[j])]), (len(fx), 3))
        wave = -np.cos(np.arange(len(fx)) * math.pi / sub) * (1 if j % 2 else -1) * w * 0.8
        paths.append(np.stack([fx, gy[:, j], gz[:, j]], 1) + d * wave[:, None])
        nrms.append(d)
    tubes('MeshAcross', paths, w, parent, m['weave'], 5, normals=nrms)

    # The dark inside, a little lighter than black so that it takes the glow.
    rings = []
    for x in np.linspace(-CHEEK - 0.001, CHEEK + 0.001, 24):
        y, z = skin(x, turn, -0.0062)
        rings.append(np.stack([np.full_like(y, x), y, z], 1))
    loft('Inside', rings, parent, m['inside'], caps=True)

    # Light bars, one behind each slot: a ribbon that is hottest along its middle and dies away to its edge.
    S['bars'] = []
    for i in range(SLOTS):
        n, k = ROWS, ACROSS
        idx = np.arange(n * k).reshape(n, k)
        faces = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
        ob = mesh(f'Bar{i}', np.zeros((n * k, 3)), faces, parent, m['bar'])
        end = np.concatenate([np.linspace(1, 0, CAP), np.zeros(n - 2 * CAP), np.linspace(0, 1, CAP)])
        away = np.hypot(end[:, None], np.linspace(-1, 1, k)[None])
        ob.data.attributes.new('away', 'FLOAT', 'POINT').data.foreach_set('value', away.ravel())
        S['bars'].append((ob, -CHEEK + PITCH * (i + 0.5) + ASIDE))


ROWS, ACROSS, CAP = 72, 15, 12
WIDE = 0.0020                            # half a bar's width, its glow included
ASIDE = 0.0005                           # to the side, so that a bar stands in the middle of its gap as the camera sees it


def set_bars(heights):
    """Bars this high (in metres from the belt, up and down), bent to the head."""
    for (ob, x), h in zip(S['bars'], heights):
        ob.hide_render = h < 0.0006
        core = max(0.0, h - WIDE)
        z = np.concatenate([-core - np.linspace(1, 0, CAP) * WIDE, np.linspace(-core, core, ROWS - 2 * CAP), core + np.linspace(0, 1, CAP) * WIDE])
        a = np.linspace(-1.3, 1.3, 400)
        ys, zs = skin(x, a, -0.0041)
        v = np.empty((ROWS, ACROSS, 3))
        v[:, :, 0] = x + np.linspace(-WIDE, WIDE, ACROSS)[None]
        v[:, :, 1] = np.interp(BELT + z, zs, ys)[:, None]
        v[:, :, 2] = (BELT + z)[:, None]
        ob.data.vertices.foreach_set('co', v.ravel())
        ob.data.update()


def yoke(parent, m):
    """A flat bar bent into a U, round at the pivots, on a turned boss."""
    ax, drop, rad = 0.0425, 0.0585, 0.024
    line = [(-ax, 0.0)] + [(-ax, -(drop - rad) * i / 6) for i in range(1, 6)]
    line += [(-ax + rad - rad * math.cos(t), -(drop - rad) - rad * math.sin(t)) for t in [i * math.pi / 2 / 20 for i in range(21)]]
    line += [(-x, z) for x, z in line[::-1]]
    pts = np.array(line)
    tan = np.gradient(pts, axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    nrm = np.stack([-tan[:, 1], tan[:, 0]], 1)
    # half-oval bar: flat inside, crowned outside, so that it carries a line of light along its whole length
    sec = [(0.0070 * math.cos(q), 0.0012 - 0.0028 * math.sin(q) ** 0.8) for q in [math.pi * i / 28 for i in range(29)]]
    sec += [(-0.0068, 0.0015), (-0.0062, 0.0018), (0.0062, 0.0018), (0.0068, 0.0015)]
    rings = [np.array([(p[0] + n[0] * sn, sy * (1.0 + 0.25 * abs(p[1] / drop) ** 3), p[1] + n[1] * sn) for sy, sn in sec]) for p, n in zip(pts, nrm)]
    ob = loft('Yoke', rings, parent, m['chrome'], caps=True)
    ob.modifiers.new('Edges', 'EDGE_SPLIT').split_angle = math.radians(50)
    for s in (-1, 1):
        # eye of the yoke, washer, knob, and an enamel dot on the knob's end
        eye = C.lathe(f'Eye{s}', [(0, 0), (0.0074, 0), (0.0084, 0.0005), (0.0088, 0.0012), (0.0088, 0.0026), (0.0084, 0.0033), (0.0074, 0.0038), (0, 0.0038)], 96, parent)
        eye.rotation_euler = (0, s * math.pi / 2, 0)
        eye.location = (s * (ax - 0.0019), 0, 0)
        C.assign(eye, m['chrome']).modifiers.new('Edges', 'EDGE_SPLIT').split_angle = math.radians(50)
        shaft = C.lathe(f'Shaft{s}', [(0.0036, -0.0065), (0.0036, 0.0040), (0.0062, 0.0040), (0.0066, 0.0044), (0.0066, 0.0052), (0.0062, 0.0056), (0, 0.0056)], 64, parent)
        shaft.rotation_euler = (0, s * math.pi / 2, 0)
        shaft.location = (s * (ax - 0.0005), 0, 0)
        C.assign(shaft, m['chrome']).modifiers.new('Edges', 'EDGE_SPLIT').split_angle = math.radians(40)
        k = knurled(f'Knob{s}', 0.0086, 0.0110, parent, m['chrome'])
        k.location = (s * (ax + 0.0050), 0, 0)
        k.scale.x = s
        dot = C.lathe(f'Dot{s}', [(0, 0.0008), (0.0025, 0.00066), (0.0045, 0.0002), (0.0054, -0.0004)], 64, parent)
        dot.rotation_euler = (0, s * math.pi / 2, 0)
        dot.location = (s * (ax + 0.0050 + 0.0110 - 0.0004), 0, 0)
        C.assign(dot, m['enamel'])
    return ob


def curve3(pts, sub=24):
    """A smooth path through points."""
    c = [Vector(p) for p in (pts[0], *pts, pts[-1])]
    out = []
    for i in range(1, len(c) - 2):
        p0, p1, p2, p3 = c[i - 1:i + 3]
        out += [0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3) for t in [k / sub for k in range(sub)]]
    return np.array([tuple(p) for p in out + [c[-1]]])


def even(path, n):
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    at = np.linspace(0, d[-1], n)
    return np.stack([np.interp(at, d, path[:, i]) for i in range(3)], 1), d[-1]


def cable(parent, m, pts, r=0.0021):
    """A round cord in a cotton braid: strands wound both ways, each passing over and under the others."""
    path, length = even(curve3(pts), 40)
    path, length = even(curve3([tuple(p) for p in path], 12), int(length / 0.00042))
    tan = np.gradient(path, axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    up = np.array([0, 0, 1.0]) - tan * tan[:, 2:3]
    up /= np.linalg.norm(up, axis=1)[:, None]
    side = np.cross(tan, up)
    s = np.linspace(0, length, len(path))
    ways, turn = 10, 0.0125                                       # strands each way, and how far one goes round in
    for colour in (0, 1):
        paths, nrms = [], []
        for way in (1, -1):
            for k in range(ways):
                if (k % 5 == 0) != bool(colour):
                    continue
                a = way * (s / turn * math.tau) + k * math.tau / ways
                lift = np.cos(ways * s / turn * math.tau + (0 if way > 0 else math.pi)) * 0.00016
                d = up * np.cos(a)[:, None] + side * np.sin(a)[:, None]
                paths.append(path + d * (r + lift)[:, None])
                nrms.append(d)
        tubes(f'Braid{colour}', paths, 0.00052, parent, m['cotton2' if colour else 'cotton'], 6, flat=0.42, normals=nrms)
    tubes('Core', [path], r * 0.97, parent, m['cotton'], 16, normals=[up])
    return path


def turned(name, prof, parent, mat, at, along, steps=64, split=40):
    ob = C.lathe(name, prof, steps, parent)
    ob.location = at
    ob.rotation_euler = Vector(along).to_track_quat('Z', 'Y').to_euler()
    C.assign(ob, mat).modifiers.new('Edges', 'EDGE_SPLIT').split_angle = math.radians(split)
    return ob


def arcs(*pts, n=8):
    """A profile whose corners (r, z, radius) are rounded."""
    out = []
    for i, (x, y, rad) in enumerate(pts):
        if not rad or i in (0, len(pts) - 1):
            out.append((x, y))
            continue
        p, a, b = Vector((x, y)), Vector(pts[i - 1][:2]), Vector(pts[i + 1][:2])
        u, v = (a - p).normalized(), (b - p).normalized()
        rad = min(rad, (a - p).length * 0.49, (b - p).length * 0.49)
        for k in range(n + 1):
            t = k / n
            q = p + u * rad * (1 - t) ** 2 + v * rad * t ** 2
            out.append((q.x, q.y))
    return out


def base(parent, m):
    C.assign(C.lathe('Foot', arcs((0, 0.0002, 0), (0.0505, 0.0002, 0.0004), (0.0510, 0.0022, 0.0004), (0, 0.0024, 0)), 160, parent), m['felt'])
    split = lambda ob: ob.modifiers.new('Edges', 'EDGE_SPLIT').__setattr__('split_angle', math.radians(40))
    skirt = C.lathe('Skirt', arcs((0.03, 0.0022, 0), (0.0535, 0.0022, 0.0006), (0.0550, 0.0036, 0.0012), (0.0550, 0.0072, 0.0016), (0.0528, 0.0084, 0.0008), (0.0520, 0.0084, 0.0004), (0.0518, 0.0070, 0.0003), (0.03, 0.0070, 0)), 192, parent)
    split(C.assign(skirt, m['chrome']))
    # the enamelled dome
    dome = [(0.0514, 0.0066), (0.0514, 0.0076), (0.0512, 0.0086), (0.0506, 0.0096)]
    for k in range(1, 25):
        t = k / 24
        dome.append((0.0506 - 0.0256 * t, 0.0096 + 0.0088 * math.sin(t * math.pi / 2) ** 0.9))
    C.assign(C.lathe('Dome', dome + [(0.02, 0.0184)], 192, parent), m['dome'])
    # steps of chrome up to the stem
    top = C.lathe('Steps', arcs((0.0268, 0.0168, 0), (0.0268, 0.0196, 0.0008), (0.0215, 0.0204, 0.0003), (0.0212, 0.0204, 0.0003), (0.0212, 0.0232, 0.0008), (0.0162, 0.0240, 0.0003), (0.0160, 0.0240, 0.0003),
                                (0.0160, 0.0266, 0.0008), (0.0110, 0.0278, 0.0020), (0.0088, 0.0310, 0.0040), (0.0082, 0.0380, 0.0030), (0.0082, 0.0400, 0)), 160, parent)
    split(C.assign(top, m['chrome']))
    # knurled locking ring under the yoke, and the yoke's boss
    ring = knurled('Lock', 0.0118, 0.0088, parent, m['chrome'], 56, 0.0006)
    ring.rotation_euler = (0, -math.pi / 2, 0)
    ring.location = (0, 0, 0.0385)
    boss = C.lathe('Boss', arcs((0.0078, 0.0465, 0), (0.0078, 0.0490, 0.0004), (0.0098, 0.0500, 0.0006), (0.0098, 0.0548, 0.0006), (0.0088, 0.0560, 0.0004), (0.0088, HEAD_Z - 0.0585, 0)), 96, parent)
    split(C.assign(boss, m['chrome']))
    screw = C.lathe('YokeScrew', arcs((0.0062, HEAD_Z - 0.0575, 0), (0.0062, HEAD_Z - 0.0556, 0.0008), (0.0030, HEAD_Z - 0.0546, 0.0010), (0, HEAD_Z - 0.0546, 0)), 64, parent)
    split(C.assign(screw, m['chrome']))


def lamp(parent, m):
    """A pilot lamp: a cut glass jewel in a chrome bezel, standing square on the dome's slope."""
    at, slope = LAMP, math.radians(30)
    hold = C.link(bpy.data.objects.new('Lamp', None), parent)
    hold.location, hold.rotation_euler = at, (slope, 0, 0)
    bez = C.lathe('Bezel', arcs((0.0060, -0.004, 0), (0.0084, -0.004, 0), (0.0084, 0.0012, 0.0005), (0.0078, 0.0026, 0.0006), (0.0068, 0.0030, 0.0004), (0.0062, 0.0024, 0.0003), (0.0060, 0.0004, 0.0003), (0.0048, -0.0016, 0), (0, -0.0018, 0)), 96, hold)
    C.assign(bez, m['chrome']).modifiers.new('Edges', 'EDGE_SPLIT').split_angle = math.radians(40)
    n = 12
    rows = [(0.00595, 0.0010, 0), (0.00590, 0.0024, 0), (0.0050, 0.0040, 0.5), (0.0033, 0.0052, 0)]
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos((k + o) * math.tau / n), r * math.sin((k + o) * math.tau / n), z)) for k in range(n)] for r, z, o in rows]
    for a, b, o0, o1 in zip(rings, rings[1:], [r[2] for r in rows], [r[2] for r in rows[1:]]):
        for k in range(n):
            j = (k + 1) % n
            if o0 == o1:
                bm.faces.new((a[k], a[j], b[j], b[k]))
            elif o1 > o0:
                bm.faces.new((a[k], a[j], b[k]))
                bm.faces.new((a[j], b[j], b[k]))
            else:
                bm.faces.new((a[k], b[j], b[k]))
                bm.faces.new((a[k], a[j], b[j]))
    bm.faces.new(rings[-1])
    bm.faces.new(rings[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.assign(C.mesh_object('Jewel', bm, hold, smooth=False), m['jewel'])
    bv = ob.modifiers.new('Bevel', 'BEVEL')
    bv.width, bv.segments = 0.00016, 2
    # What it throws on its bezel and on the enamel: a small ball of light just before it.
    li = bpy.data.lights.new('Spill', 'POINT')
    li.color, li.shadow_soft_size, li.use_shadow = (1.0, 0.20, 0.035), 0.0022, True
    S['spill'] = C.link(bpy.data.objects.new('Spill', li), hold)
    S['spill'].location = (0, 0, 0.0085)
    S['spill'].visible_camera = False
    spared = bpy.data.collections.new('NotBySpill')
    spared.objects.link(ob)
    S['spill'].light_linking.receiver_collection = spared
    spared.collection_objects[0].light_linking.link_state = 'EXCLUDE'


def build(scene):
    S.clear()
    root = C.link(bpy.data.objects.new('microphone', None))
    m = dict(chrome=chrome(), enamel=enamel(), felt=felt())
    m['weave'] = C.principled('Weave', (0.10, 0.10, 0.115), 0.34, 1.0)
    m['inside'] = C.principled('Inside', (0.012, 0.010, 0.011), 0.8)
    m['bar'], m['jewel'], m['dome'] = filament(), jewel(), glazed(LAMP)
    m['ivory'] = C.principled('Ivory', (0.86, 0.79, 0.64), 0.25, Coat_Weight=1.0, Coat_Roughness=0.04)
    m['cotton'] = C.principled('Cotton', (0.012, 0.075, 0.085), 0.8, Sheen_Weight=0.5, Sheen_Roughness=0.4)
    m['cotton2'] = C.principled('CottonCream', (0.80, 0.72, 0.56), 0.8, Sheen_Weight=0.4, Sheen_Roughness=0.4)
    S['bar'], S['jewel'], S['dome'] = m['bar'], m['jewel'], m['dome']

    base(root, m)
    lamp(root, m)
    neck = C.link(bpy.data.objects.new('Neck', None), root)
    neck.location = (0, 0, HEAD_Z)
    yoke(neck, m)
    S['head'] = C.link(bpy.data.objects.new('Head', None), neck)
    head(S['head'], m)

    # Cable: out of the back of the base and round behind it in one calm curve, close to the foot, to a slim plug.
    z = 0.0024
    pts = [(-0.020, 0.0460, 0.0056), (-0.021, 0.0560, 0.0044), (-0.012, 0.0680, z), (0.010, 0.0725, z), (0.034, 0.0655, z), (0.053, 0.0500, z), (0.0645, 0.0290, z), (0.0670, 0.0060, z), (0.0625, -0.0130, z)]
    path = cable(root, m, pts, 0.0019)
    turned('Relief', arcs((0.0020, 0.010, 0), (0.0027, 0.010, 0.0004), (0.0032, 0.005, 0.001), (0.0042, 0.003, 0.0006), (0.0042, -0.004, 0), (0, -0.004, 0)), root, m['chrome'], path[0] + np.array([0.0006, -0.0030, 0.0001]), (-0.25, 1, -0.06))
    end, d = path[-1], path[-1] - path[-6]
    at, along = tuple(end + np.array([0, 0, 0.0002])), (d[0], d[1], 0.0)
    turned('Plug', arcs((0.0019, -0.003, 0), (0.0024, -0.003, 0.0003), (0.0026, 0.0005, 0.0006), (0.0026, 0.0105, 0.0004), (0.0021, 0.0110, 0.0003), (0, 0.0110, 0)), root, m['cotton'], at, along, split=38)
    turned('PlugTip', arcs((0.0023, 0.0108, 0), (0.0024, 0.0122, 0.0003), (0.0015, 0.0124, 0.0002), (0.0015, 0.0190, 0.0002), (0.0012, 0.0195, 0.0002), (0.0015, 0.0201, 0.0003), (0.0008, 0.0218, 0.0003), (0, 0.0221, 0)), root, m['chrome'], at, along, split=38)
    act(0)
    return root


def act(t):
    # It gathers itself with a small nod, then swings back past the visitor's eyes and settles on them.
    nod = math.sin(math.pi * part(t, 0, 0.16)) * 2.2
    S['head'].rotation_euler.x = math.radians(REST + nod + (FACING - REST) * spring(part(t, 0.10, 0.88) ** 1.5, turns=1.2))
    on = part(t, 0.30, 0.46)
    flicker = 1 - 0.55 * math.exp(-((t - 0.40) / 0.022) ** 2)
    k = ease(on) * flicker
    glow(S['jewel'], 3.0 * k)
    glow(S['dome'], 0.60 * k)
    S['dome'].node_tree.nodes['DimPower'].inputs[1].default_value = 0.9 * k
    S['spill'].data.energy = 0.030 * k
    rise = part(t, 0.42, 1.0)
    calm = ease(part(t, 0.55, 1.0))
    heights = []
    for i, v in enumerate(VOICE):
        out = ease(part(rise, 0.05 * abs(i - 3), 0.05 * abs(i - 3) + 0.42))
        talk = 0.62 + 0.38 * math.sin(math.tau * (2.3 * rise + 0.31 * i + 0.13 * i * i))
        heights.append(0.0198 * out * (v * calm + (1 - calm) * talk * (0.55 + 0.45 * v)))
    set_bars(heights)
    glow(S['bar'], 8.0 * ease(part(t, 0.40, 0.60)))


def card(name, loc, target, size, strength, color=(1, 1, 1)):
    """A panel seen only in reflections: white ones light the chrome, black ones draw its edges."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0], size[1], 1))
    ob = C.mesh_object(name, bm, smooth=False)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    mat = C.assign(ob, C.emission('Mat' + name, color, strength)).data.materials[0]
    # soft edges, as a softbox has
    nt = mat.node_tree
    new = lambda kind, **kw: [n := nt.nodes.new('ShaderNode' + kind), [setattr(n, k, v) for k, v in kw.items()]][0]
    coord, sep, both = new('TexCoord'), new('SeparateXYZ'), new('Math', operation='MULTIPLY')
    nt.links.new(coord.outputs['Generated'], sep.inputs[0])
    for i in (0, 1):
        away, fall = new('Math', operation='PINGPONG'), new('MapRange', interpolation_type='SMOOTHERSTEP')
        away.inputs[1].default_value = 0.5
        fall.inputs['From Max'].default_value = 0.22 if size[i] > 3 * size[1 - i] / 2 else 0.45
        nt.links.new(sep.outputs[i], away.inputs[0])
        nt.links.new(away.outputs[0], fall.inputs['Value'])
        nt.links.new(fall.outputs['Result'], both.inputs[i])
    power = new('Math', operation='MULTIPLY')
    power.inputs[1].default_value = strength
    nt.links.new(both.outputs[0], power.inputs[0])
    nt.links.new(power.outputs[0], next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Emission Strength'])
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = ob.visible_transmission = False


def floor(r):
    """What the metal sees of the ground. Upright chrome, looked at from a little above, mirrors the floor and not the air: by the object it is the
    paper, further off it goes black, and strips of light lie on it like the spokes of a wheel. Each spoke is one long bright line in every upright part."""
    n = 128
    bm = bmesh.new()
    rings = [[bm.verts.new((q * math.cos(k * math.tau / n), q * math.sin(k * math.tau / n), -0.0002)) for k in range(n)] for q in (0.02, 0.1, 0.4, 16 * r)]
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    paper = tuple(bpy.data.materials['MatPaper'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3])
    mat = C.principled('MatDarkFloor', paper, 0.9)
    nt, bsdf, new = shader(mat)
    flat = new('VectorMath', new('TexCoord').outputs['Object'], (1, 1, 0), operation='MULTIPLY').outputs[0]
    far = new('VectorMath', flat, operation='LENGTH').outputs['Value']
    way = new('VectorMath', flat, operation='NORMALIZE').outputs[0]
    ground = ramp(new, new('MapRange', far, 0.0, 0.2).outputs[0], (0.255, paper), (0.37, (0.010, 0.008, 0.016)))
    nt.links.new(ground.outputs[0], bsdf.inputs['Base Color'])
    total = None
    for angle, half, soft, much in SPOKES:                  # degrees from the camera, to its right
        q = math.radians(angle)
        dot = new('VectorMath', way, (math.sin(q), -math.cos(q), 0), operation='DOT_PRODUCT').outputs['Value']
        on = new('MapRange', dot, math.cos(math.radians(half + soft)), math.cos(math.radians(half)), 0.0, much, interpolation_type='SMOOTHSTEP').outputs[0]
        total = on if total is None else new('Math', total, on, operation='ADD').outputs[0]
    begin = new('MapRange', far, 0.075, 0.115, interpolation_type='SMOOTHSTEP').outputs[0]
    bsdf.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    nt.links.new(new('Math', total, begin, operation='MULTIPLY').outputs[0], bsdf.inputs['Emission Strength'])
    ob = C.assign(C.mesh_object('DarkFloor', bm, smooth=False), mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = ob.visible_transmission = False


SPOKES = ((-58, 8, 5, 2.6), (-132, 9, 8, 2.4), (72, 5, 4, 2.4), (138, 7, 8, 1.6))


def lights(scene, r):
    f = Vector((0, 0, 0.09))
    # The key stands higher and is wider than the studio's, so that the shadow stays at the foot and dies away inside the picture.
    key = bpy.data.objects['Key']
    key.location = f + Vector((-1.0 * r, -2.6 * r, 8.8 * r))
    key.rotation_euler = (f - key.location).to_track_quat('-Z', 'Y').to_euler()
    key.data.size = 4.8 * r
    bpy.data.objects['Fill'].visible_glossy = False
    card('CardLeft', f + Vector((-5.0 * r, -3.2 * r, 1.6 * r)), f, (2.2 * r, 6.5 * r), 3.2)
    card('CardRight', f + Vector((4.8 * r, -2.2 * r, 1.4 * r)), f, (0.9 * r, 6.0 * r), 3.6, (0.94, 0.97, 1.0))
    card('CardTop', f + Vector((0.5 * r, -1.0 * r, 6.0 * r)), f, (4.5 * r, 2.0 * r), 2.2)
    floor(r)
