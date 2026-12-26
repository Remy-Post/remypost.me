"""CFTDC SharePoint: a cloth-covered desk file with a sloping rim, its coloured hanging folders stepping up from front to back.
Pressed, the folders riffle apart and one page rises out: a site map, a padlock, three rows.

The cloth, brass and drawing helpers at the top are also used by textbooks.py.
"""
import math, os, random
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, part, swing

MM = 0.001
FONTS = os.path.join(C.HERE, '..', 'fonts')
WIDE = os.path.join(FONTS, 'Archivo-Wide-600.ttf')
REG = os.path.join(FONTS, 'Archivo-Regular-500.ttf')

CAMERA = dict(yaw=24, pitch=23, lens=90)
FILL = 1.5


def srgb(hex_):
    c = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ---------------------------------------------------------------- materials

class Nodes:
    """A short way to write a node tree on a Principled material."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.bsdf = next(n for n in self.nt.nodes if n.type == 'BSDF_PRINCIPLED')

    def put(self, sock, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.nt.links.new(value, sock)
        elif isinstance(value, tuple) and len(value) == 3 and sock.type == 'RGBA':
            sock.default_value = (*value, 1)
        else:
            sock.default_value = value

    def node(self, kind, _props=None, **inputs):
        n = self.nt.nodes.new('ShaderNode' + kind)
        for k, v in (_props or {}).items():
            setattr(n, k, v)
        for k, v in inputs.items():
            self.put(n.inputs[k.replace('_', ' ')], v)
        return n

    def math(self, op, a, b=0.0, c=0.0):
        n = self.nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for sock, v in zip(n.inputs, (a, b, c)):
            self.put(sock, v)
        return n.outputs[0]

    def range(self, v, a, b, c=0.0, d=1.0):
        return self.node('MapRange', Value=v, From_Min=a, From_Max=b, To_Min=c, To_Max=d).outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.nt.nodes.new('ShaderNodeMix')
        n.data_type, n.blend_type = 'RGBA', blend
        self.put(n.inputs[0], fac)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def noise(self, vec, scale, detail=4.0, rough=0.55):
        return self.node('TexNoise', Vector=vec, Scale=scale, Detail=detail, Roughness=rough).outputs[0]

    def mapped(self, vec, scale):
        return self.node('Mapping', Vector=vec, Scale=scale).outputs[0]

    def coord(self, name='Object'):
        return self.node('TexCoord').outputs[name]

    def edge(self, radius):
        """0 on the flat, up to 1 on corners and edges."""
        soft = self.node('Bevel', {'samples': 6}, Radius=radius).outputs[0]
        flat = self.node('NewGeometry').outputs['Normal']
        n = self.nt.nodes.new('ShaderNodeVectorMath')
        n.operation = 'DOT_PRODUCT'
        self.put(n.inputs[0], soft)
        self.put(n.inputs[1], flat)
        return self.range(n.outputs['Value'], 0.992, 0.86)

    def bump(self, height, strength, distance, normal=None):
        n = self.node('Bump', Height=height, Strength=strength, Distance=distance)
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def out(self, **inputs):
        for k, v in inputs.items():
            self.put(self.bsdf.inputs[k.replace('_', ' ')], v)


def boxuv(ob):
    """UVs in metres, laid flat on each face from its main direction, for woven materials."""
    me = ob.data
    uv = (me.uv_layers.active or me.uv_layers.new(name='UVMap')).data
    for p in me.polygons:
        n = [abs(x) for x in p.normal]
        a, b = ((1, 2), (0, 2), (0, 1))[n.index(max(n))]
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = (co[a], co[b])
    return ob


def cloth(name, color, thread=0.62 * MM, worn=None, wear=0.7, wear_radius=1.6 * MM, contrast=1.0, sheen=0.12):
    """Book cloth, really woven: threads over and under, each with its own tone, thin and pale where the edges rub. Needs boxuv."""
    mat = C.principled(name, color, 0.82, Sheen_Weight=sheen, Specular_IOR_Level=0.28)
    g = Nodes(mat)
    uv = g.node('UVMap').outputs[0]
    drift = g.node('TexNoise', Vector=uv, Scale=90.0, Detail=2.0).outputs[1]
    bend = g.nt.nodes.new('ShaderNodeVectorMath')
    bend.operation = 'MULTIPLY_ADD'
    g.put(bend.inputs[0], drift)
    bend.inputs[1].default_value = (thread * 1.8,) * 3
    g.put(bend.inputs[2], uv)
    sep = g.node('SeparateXYZ', Vector=bend.outputs[0])
    u, v = (g.math('DIVIDE', sep.outputs[i], thread) for i in (0, 1))
    cu, cv = g.math('FLOOR', u), g.math('FLOOR', v)
    su, sv = (g.math('SINE', g.math('MULTIPLY', g.math('FRACT', x), math.pi)) for x in (u, v))
    over = g.math('FLOORED_MODULO', g.math('ADD', cu, cv), 2.0)
    swell = lambda a, b: g.math('MULTIPLY', a, g.math('MULTIPLY_ADD', b, 0.45, 0.55))
    pick = lambda a, b: g.math('ADD', g.math('MULTIPLY', a, over), g.math('MULTIPLY', b, g.math('SUBTRACT', 1.0, over)))
    height = pick(swell(su, sv), swell(sv, su))
    # each thread changes tone every few crossings, never along its whole length: that would draw bars across the cloth
    dash = lambda a, b, k: g.node('TexWhiteNoise', {'noise_dimensions': '2D'}, Vector=g.node(
        'CombineXYZ', X=g.math('ADD', a, k), Y=g.math('FLOOR', g.math('MULTIPLY_ADD', b, 0.13, g.math('MULTIPLY', a, 0.618)))).outputs[0]).outputs[0]
    tone = pick(dash(cu, cv, 0.0), dash(cv, cu, 731.0))
    obj = g.coord()
    cloud = g.noise(obj, 16.0, 7.0, 0.62)
    shade = g.math('MULTIPLY', g.range(tone, 0, 1, 1 - 0.11 * contrast, 1 + 0.09 * contrast), g.range(height, 0.1, 1, 1 - 0.40 * contrast, 1.06))
    shade = g.math('MULTIPLY', shade, g.range(cloud, 0.3, 0.7, 0.965, 1.025))
    grey = g.node('CombineColor', Red=shade, Green=shade, Blue=shade).outputs[0]
    col = g.mix(1.0, color, grey, 'MULTIPLY')
    worn = worn or tuple(min(1, c * 0.45 + 0.34) for c in color)
    rub = g.math('MULTIPLY', g.edge(wear_radius), g.range(g.noise(obj, 95.0, 8.0, 0.68), 0.40, 0.60))
    rub = g.math('MULTIPLY', rub, g.range(height, 0.0, 0.8, 0.45, 1.0))
    col = g.mix(g.math('MULTIPLY', rub, wear), col, worn)
    g.out(Base_Color=col, Roughness=g.range(cloud, 0.3, 0.7, 0.72, 0.92), Normal=g.bump(height, 0.75, thread * 0.32))
    return mat


def brass_mat(name='BrassAged', bright=(0.87, 0.60, 0.25), dark=(0.23, 0.115, 0.04), age=1.0, rough=0.24):
    """Lacquered brass that has been handled: brown in the hollows, bright on the edges, hairlines everywhere."""
    mat = C.principled(name, bright, rough, 1.0)
    g = Nodes(mat)
    obj = g.coord()
    cloud = g.noise(obj, 70.0, 9.0, 0.66)
    spots = g.range(g.noise(obj, 420.0, 5.0, 0.7), 0.60, 0.74)
    edge = g.edge(1.4 * MM)
    old = g.math('ADD', g.range(cloud, 0.46, 0.80, 0, 0.75 * age), g.math('MULTIPLY', spots, 0.35 * age))
    old = g.math('MULTIPLY', old, g.math('SUBTRACT', 1.0, g.math('MULTIPLY', edge, 0.85)), 0)
    hair = g.noise(g.mapped(obj, (1.0, 1.0, 14.0)), 900.0, 3.0)
    g.nt.nodes[-1].label = 'hair'
    g.out(Base_Color=g.mix(old, bright, dark),
          Roughness=g.math('ADD', g.range(old, 0, 1, rough, rough + 0.26), g.range(hair, 0.35, 0.65, -0.05, 0.07)),
          Normal=g.bump(g.math('ADD', g.math('MULTIPLY', hair, 0.5), cloud), 0.10, 0.12 * MM))
    return mat


def card_mat(name, color, rough=0.62, fibre=0.10, tooth=0.10):
    """Pressed card or paper: fibres, a little mottling, a tooth that catches the light."""
    mat = C.principled(name, color, rough, Specular_IOR_Level=0.35)
    g = Nodes(mat)
    obj = g.coord()
    fib = g.noise(g.mapped(obj, (1.0, 1.0, 3.5)), 620.0, 6.0, 0.7)
    cloud = g.noise(obj, 22.0, 5.0)
    k = g.math('MULTIPLY', g.range(fib, 0.3, 0.7, 1 - fibre, 1 + fibre * 0.6), g.range(cloud, 0.3, 0.7, 0.95, 1.04))
    grey = g.node('CombineColor', Red=k, Green=k, Blue=k).outputs[0]
    g.out(Base_Color=g.mix(1.0, color, grey, 'MULTIPLY'), Roughness=g.range(cloud, 0.3, 0.7, rough - 0.07, rough + 0.07),
          Normal=g.bump(fib, tooth, 0.12 * MM))
    return mat


# ---------------------------------------------------------------- shapes

def empty(name, parent=None, loc=(0, 0, 0)):
    ob = C.link(bpy.data.objects.new(name, None), parent)
    ob.location = loc
    return ob


def prism(name, outline, depth, parent, mat, basis=None, bev=0.0, seg=3, hole=None):
    """An outline (x, z pairs) made `depth` thick toward -Y, then placed by a matrix. An equal-length hole makes a frame."""
    bm = bmesh.new()
    rings = []
    for y in (0.0, -depth):
        rings.append([bm.verts.new((x, y, z)) for x, z in outline])
        if hole:
            rings.append([bm.verts.new((x, y, z)) for x, z in hole])
    n = len(outline)
    if hole:
        bo, bi, fo, fi = rings
        for i in range(n):
            j = (i + 1) % n
            for q in ((bo[i], bo[j], bi[j], bi[i]), (fo[j], fo[i], fi[i], fi[j]), (bo[j], bo[i], fo[i], fo[j]), (bi[i], bi[j], fi[j], fi[i])):
                bm.faces.new(q)
    else:
        b, f = rings
        bm.faces.new(b)
        bm.faces.new(f[::-1])
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((b[j], b[i], f[i], f[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if basis is not None:
        bm.transform(basis)
        if basis.determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = boxuv(C.mesh_object(name, bm, parent))
    if bev:
        C.bevel(ob, bev, seg, 40)
    ob.data.materials.append(mat)
    return ob


def block(name, size, loc, parent, mat, bev=0.0, seg=3, rot=None):
    x, z = size[0] / 2, size[2] / 2
    ob = prism(name, [(-x, -z), (x, -z), (x, z), (-x, z)], size[1], parent, mat, Matrix.Translation((0, size[1] / 2, 0)), bev, seg)
    ob.location = loc
    if rot:
        ob.rotation_euler = rot
    return ob


def rounded(w, h, r, n=8):
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cz + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return pts


def dome(name, r, h, parent, mat, loc, rot=(0, 0, 0)):
    """A rivet or nail head."""
    prof = [(0, h)] + [(r * math.sin(a), h * math.cos(a)) for a in [math.pi / 2 * i / 8 for i in range(1, 8)]] + [(r, h * 0.06), (r * 1.02, 0)]
    ob = C.lathe(name, prof, 28, parent)
    ob.data.materials.append(mat)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def words(body, size, loc, parent, mat, font=REG, align='CENTER', rot=(math.pi / 2, 0, 0), extrude=0.0):
    t = C.text_mesh('Print', body, size, font, extrude, parent, align)
    t.location, t.rotation_euler = loc, rot
    t.data.resolution_u = 6
    t.data.materials.append(mat)
    return t


# ---------------------------------------------------------------- the printed page

class Sheet:
    """A small raster page: flat shapes with clean edges, measured in millimetres from the top left."""

    def __init__(self, w, h, ppm=14, paper='#fdfcf8'):
        self.k, self.w, self.h = ppm, int(w * ppm), int(h * ppm)
        self.px = np.ones((self.h, self.w, 4), np.float32)
        self.px[..., :3] = [int(paper[i:i + 2], 16) / 255 for i in (1, 3, 5)]

    def _lay(self, box, sdf, color):
        x0, y0, x1, y1 = (int(b * self.k) for b in box)
        x0, y0, x1, y1 = max(x0 - 3, 0), max(y0 - 3, 0), min(x1 + 4, self.w), min(y1 + 4, self.h)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        a = np.clip(0.5 - sdf((xx + 0.5) / self.k, (yy + 0.5) / self.k) * self.k, 0, 1)[..., None]
        c = np.array([int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
        self.px[y0:y1, x0:x1, :3] = self.px[y0:y1, x0:x1, :3] * (1 - a) + c * a

    @staticmethod
    def _box(x, y, cx, cy, hw, hh, r):
        qx, qy = np.abs(x - cx) - hw + r, np.abs(y - cy) - hh + r
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

    def rect(self, x, y, w, h, color, r=0.0, line=0.0):
        def sdf(px, py):
            d = self._box(px, py, x + w / 2, y + h / 2, w / 2, h / 2, r)
            return np.abs(d + line / 2) - line / 2 if line else d
        self._lay((x, y, x + w, y + h), sdf, color)

    def disc(self, cx, cy, r, color):
        self._lay((cx - r, cy - r, cx + r, cy + r), lambda x, y: np.hypot(x - cx, y - cy) - r, color)

    def path(self, pts, width, color):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            def sdf(x, y):
                dx, dy = bx - ax, by - ay
                t = np.clip(((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
                return np.hypot(x - ax - t * dx, y - ay - t * dy) - width / 2
            m = width / 2
            self._lay((min(ax, bx) - m, min(ay, by) - m, max(ax, bx) + m, max(ay, by) + m), sdf, color)

    def padlock(self, cx, cy, s, color, hole):
        def shackle(x, y):
            top = cy - 0.10 * s
            ring = np.hypot(x - cx, np.minimum(y - top, 0))
            return np.maximum(np.abs(ring - 0.27 * s) - 0.075 * s, y - cy - 0.1 * s)
        self._lay((cx - s / 2, cy - s * 0.6, cx + s / 2, cy + s * 0.2), shackle, color)
        self.rect(cx - 0.42 * s, cy + 0.02 * s, 0.84 * s, 0.62 * s, color, 0.10 * s)
        self.disc(cx, cy + 0.26 * s, 0.085 * s, hole)
        self.path([(cx, cy + 0.28 * s), (cx, cy + 0.44 * s)], 0.08 * s, hole)

    def image(self, name):
        im = bpy.data.images.new(name, self.w, self.h, alpha=False)
        im.pixels.foreach_set(self.px[::-1].ravel())
        im.pack()
        return im


def sheet_mat(name, image):
    mat = C.principled(name, (0.9, 0.9, 0.88), 0.62, Specular_IOR_Level=0.35)
    g = Nodes(mat)
    fib = g.noise(g.coord(), 700.0, 6.0, 0.7)
    tex = g.node('TexImage', {'image': image, 'interpolation': 'Cubic'}, Vector=g.node('UVMap').outputs[0]).outputs[0]
    k = g.range(fib, 0.3, 0.7, 0.955, 1.0)
    g.out(Base_Color=g.mix(1.0, tex, g.node('CombineColor', Red=k, Green=k, Blue=k).outputs[0], 'MULTIPLY'), Normal=g.bump(fib, 0.08, 0.1 * MM))
    return mat


# ---------------------------------------------------------------- the box

W, D, HF, HR, WALL = 292 * MM, 214 * MM, 112 * MM, 196 * MM, 4.2 * MM
SLOPE = (HR - HF) / D
FOLDERS = [  # card colour, plastic of its tab, name on the tab, where the tab stands across the width
    ('#e4452f', 'Documents', -0.36), ('#f28a1c', 'Photos', 0.02), ('#f6bf2c', 'Contacts', 0.37), ('#8ed03f', 'Permissions', -0.37),
    ('#76bfe6', 'Instructions', 0.0), ('#2f62cf', 'Services', 0.36), ('#7a4fb5', 'Archives', -0.34), ('#f08fae', 'Questions', 0.03)]
DOC = 3                         # the folder the page is filed in
DW, DH = 152 * MM, 180 * MM     # the page
REST = [-83, -59.5, -36, -12.5, 11.5, 35, 58.5, 82]     # millimetres along the box, front to back
OPEN = [-88.5, -72, -55.5, -15, 26, 46, 66, 85.5]       # and when the page is out
RAIL, RAILTOP = 6.5 * MM, 4.0 * MM   # how far the rails stand off the wall, and below the rim
GAP = 9.0                       # between the two sides of a folder at its top edge
UNITS = []                      # (object of the leaf, folder, side)
UNITS = []                      # (object of the leaf, folder, side)


def rim(y):
    return HF + SLOPE * (y + D / 2)


def crisp(ob):
    """Keeps the smooth shading of a bent sheet from running over its cut edges."""
    m = ob.modifiers.new('Crisp', 'EDGE_SPLIT')
    m.split_angle = math.radians(50)


def leaf_mesh(name, width, height, parent, mat, seed, amp=1.0 * MM, thick=0.5 * MM):
    """One card side of a folder, hanging from the origin down."""
    rnd = random.Random(seed)
    ph = rnd.uniform(0, 6)
    bm = bmesh.new()
    nx, nz = 40, 16
    grid = [[bm.verts.new((-width / 2 + width * i / nx,
                           amp * math.sin(i / nx * 5.2 + ph) * math.sin(j / nz * math.pi) + 0.35 * amp * math.sin(i / nx * 14 + ph * 2) * math.sin(j / nz * math.pi),
                           -height * j / nz)) for i in range(nx + 1)] for j in range(nz + 1)]
    for a, b in zip(grid, grid[1:]):
        for i in range(nx):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    ob = C.mesh_object(name, bm, parent)
    s = ob.modifiers.new('Solid', 'SOLIDIFY')
    s.thickness, s.offset = thick, 0
    crisp(ob)
    ob.data.materials.append(mat)
    return ob


def guard(root, sx, sy, z, up, size, brass, name):
    """A stamped brass corner: two faces from one piece, a rolled edge, a lip over the rim, dome-headed nails."""
    off = 1.9 * MM if up else 0.7 * MM
    x0, y0 = sx * (W / 2 + off), sy * (D / 2 + off)
    slope = SLOPE if up else 0.0
    n = 14
    # the outline of one face, from the corner: along the rim, in a scooped line down, back up the edge
    face = [(0.0, 0.0), (size, 0.0)] + [(a, b) for a, b in [(size, size * 0.40)] + [(size * (1 - 0.60 * math.sin(t)), size * (1 - 0.60 * math.cos(t))) for t in [math.pi / 2 * i / n for i in range(n + 1)]] + [(size * 0.40, size)]] + [(0.0, size)]
    seen = []
    for p in face:
        if not seen or math.dist(p, seen[-1]) > 1e-6:
            seen.append(p)
    face = seen
    bm = bmesh.new()
    low = bm.verts.new((x0, y0, (-1 if up else 1) * size))
    lip, n = 7.6 * MM, 10
    # how high the side of the rim stands, d in from the corner: the front one climbs at once, the back one is level first
    climb = lambda d: slope * d if sy < 0 else -slope * size * max(0.0, d - lip) / (size - lip)
    along = lambda across, d: (x0 - sx * d, y0, 0) if across else (x0, y0 - sy * d, climb(d))
    crease = [bm.verts.new((x0 - sx * lip * i / n, y0 - sy * lip * i / n, climb(lip * i / n))) for i in range(n + 1)] if up else [bm.verts.new((x0, y0, 0))]
    steps = [lip * i / n for i in range(1, n + 1)] + [size] if up else [size]
    for across in (True, False):
        edge = [crease[0]] + [bm.verts.new(along(across, d)) for d in steps]
        vs = edge[:]
        for a, b in face[2:-1]:
            zz = -b if up else b
            vs.append(bm.verts.new((x0 - sx * a, y0, zz) if across else (x0, y0 - sy * a, zz + slope * (-sy * a))))
        vs.append(low)
        bm.faces.new(vs)
        if up:  # the lip, folded over the rim from the same sheet, mitred on the crease
            inner = {}
            for i in range(1, n + 1):
                for j in range(1, i):
                    d, e = lip * i / n, lip * j / n
                    inner[i, j] = bm.verts.new((x0 - sx * d, y0 - sy * e, climb(e) * j / i) if across else (x0 - sx * e, y0 - sy * d, climb(d)))
            get = lambda i, j: edge[i] if j == 0 else crease[i] if i == j else inner[i, j]
            for i in range(1, n + 1):
                bm.faces.new((get(i - 1, 0), get(i, 0), get(i, 1)) if i == 1 else (get(i - 1, 0), get(i, 0), get(i, 1), get(i - 1, 1)))
                for j in range(1, i):
                    bm.faces.new((get(i - 1, j), get(i, j), get(i, j + 1)) if j == i - 1 else (get(i - 1, j), get(i, j), get(i, j + 1), get(i - 1, j + 1)))
            row = [get(n, j) for j in range(n + 1)]
            far = [bm.verts.new((x0 - sx * size, y0 - sy * lip * j / n, 0) if across else (x0 - sx * lip * j / n, y0 - sy * size, climb(size))) for j in range(1, n + 1)]
            far = [edge[-1]] + far
            for j in range(n):
                bm.faces.new((row[j], far[j], far[j + 1], row[j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    out = Vector((sx, sy, 0))
    if sum((f.normal.dot(out) for f in bm.faces)) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, root)
    ob.location.z = z
    s = ob.modifiers.new('Solid', 'SOLIDIFY')
    s.thickness, s.offset, s.use_even_offset = 1.0 * MM, 1, True
    C.bevel(ob, 0.7 * MM, 4, 35)
    ob.data.materials.append(brass)
    q = 1 if up else -1
    for a, b in ((0.76, 0.20), (0.20, 0.76)):
        dome(name + 'Nail', 1.75 * MM, 1.25 * MM, root, brass, (x0 - sx * a * size, y0 + sy * 0.95 * MM, z - q * b * size), (math.pi / 2 * sy * -1, 0, 0))
        dome(name + 'Nail', 1.75 * MM, 1.25 * MM, root, brass, (x0 + sx * 0.95 * MM, y0 - sy * a * size, z - q * b * size + slope * -sy * a * size), (0, math.pi / 2 * sx, 0))


def binding(root, p, q, leather, thread):
    """Leather folded over a rim from p to q, saddle-stitched along the outside."""
    p, q = Vector(p), Vector(q)
    d = q - p
    basis = Matrix.Translation((p + q) / 2) @ d.to_track_quat('X', 'Z').to_matrix().to_4x4()
    h, w = 11 * MM, WALL + 2.4 * MM
    ob = block('Binding', (d.length, w, h), (0, 0, 0), root, leather, 1.5 * MM, 5)
    ob.matrix_local = basis @ Matrix.Translation((0, 0, -h / 2 + 1.4 * MM))
    bm = bmesh.new()
    step, n = 5.2 * MM, int(d.length / (5.2 * MM))
    for side in (-1, 1):
        for i in range(n):
            m = basis @ Matrix.Translation(((i - (n - 1) / 2) * step, side * (w / 2 + 0.05 * MM), -h + 4.2 * MM)) @ Matrix.Rotation(math.radians(7 * side), 4, 'Y') @ Matrix.Diagonal((1.9 * MM, 0.42 * MM, 0.42 * MM, 1))
            bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0, matrix=m)
    C.assign(C.mesh_object('Stitches', bm, root), thread)


def page_image():
    s = Sheet(DW / MM, DH / MM)
    w = DW / MM
    navy, blue, sky, coral, amber, pale, line = '#1c2e5e', '#2c5fd0', '#8ec5ea', '#e8553c', '#f4b52a', '#dfe6f0', '#33456f'
    s.rect(0, 0, w, 17, blue)
    s.disc(11, 8.5, 3.6, '#ffffff')
    s.rect(18, 6.6, 42, 3.8, '#ffffff', 1.9)
    s.rect(64, 6.9, 18, 3.2, sky, 1.6)
    s.rect(86, 6.9, 18, 3.2, sky, 1.6)
    # the site map
    cx = w / 2
    kids = (27, cx, w - 27)
    s.path([(cx, 38), (cx, 48.5)], 1.1, line)
    s.path([(kids[0], 48.5), (kids[2], 48.5)], 1.1, line)
    for x in kids:
        s.path([(x, 48.5), (x, 60)], 1.1, line)
    s.rect(cx - 23, 24, 46, 15, navy, 2.4)
    s.rect(cx - 15, 29.8, 30, 3.4, '#ffffff', 1.7)
    for x, c in zip(kids, (coral, amber, sky)):
        s.rect(x - 17.5, 55, 35, 13, c, 2.2)
        s.rect(x - 11, 60, 22, 3, '#ffffff', 1.5)
        s.path([(x, 68), (x, 73.5)], 1.0, line)
        s.path([(x - 9.5, 73.5), (x + 9.5, 73.5)], 1.0, line)
        for dx in (-9.5, 9.5):
            s.path([(x + dx, 73.5), (x + dx, 78)], 1.0, line)
            s.rect(x + dx - 7.6, 77.5, 15.2, 9.5, '#ffffff', 1.6)
            s.rect(x + dx - 7.6, 77.5, 15.2, 9.5, line, 1.6, 0.9)
            s.rect(x + dx - 4.6, 81.2, 9.2, 2.0, pale, 1.0)
    # the padlock on its shield of colour, and three rows
    s.rect(11, 97, 38, 47, pale, 3.5)
    s.padlock(30, 118, 27, navy, '#ffffff')
    for i, (c, a) in enumerate(((coral, 62), (amber, 50), (blue, 57))):
        y = 97 + i * 16.6
        s.rect(56, y, w - 67, 13.8, '#ffffff', 2.0)
        s.rect(56, y, w - 67, 13.8, '#b9c4d8', 2.0, 0.7)
        s.rect(59.2, y + 3.0, 7.8, 7.8, c, 1.6)
        s.rect(71, y + 3.6, a * 0.72, 2.6, line, 1.3)
        s.rect(71, y + 8.0, a * 0.5, 2.0, '#b9c4d8', 1.0)
        s.path([(w - 19.5, y + 7.0), (w - 17.6, y + 9.0), (w - 14.2, y + 4.8)], 1.3, '#2a9d6a')
    for i, a in enumerate((130, 118, 96)):
        s.rect(11, 153 + i * 7, a, 2.2, '#c3ccdc', 1.1)
    return s.image('PagePrint')


def page(name, parent, mat, back, curl):
    """The page: stiff paper with a slight belly, printed on the front. Origin at the middle of its lower edge."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    nx, nz = 28, 34
    at = lambda i, j: (DW * (i / nx - 0.5), curl * (1 - (2 * i / nx - 1) ** 2) * (0.35 + 0.65 * j / nz) + 0.6 * curl * (j / nz) ** 3, DH * j / nz)
    grid = [[bm.verts.new(at(i, j)) for i in range(nx + 1)] for j in range(nz + 1)]
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (a / nx, b / nz)
    ob = C.mesh_object(name, bm, parent)
    ob.data.materials.append(mat)
    ob.data.materials.append(back)
    s = ob.modifiers.new('Solid', 'SOLIDIFY')
    s.thickness, s.offset, s.material_offset, s.material_offset_rim = 0.30 * MM, -1, 1, 1
    crisp(ob)
    return ob


def build(scene):
    root = empty('filebox')
    UNITS.clear()
    buckram = cloth('BoxCloth', srgb('#5f88e6'), 0.72 * MM, worn=(0.72, 0.78, 0.90), contrast=1.45)
    liner = card_mat('BoxLiner', srgb('#4a3a2c'), 0.85)
    leather = C.principled('Leather', srgb('#8a4526'), 0.46, Specular_IOR_Level=0.45)
    g = Nodes(leather)
    obj = g.coord()
    grain = g.node('TexVoronoi', {'feature': 'DISTANCE_TO_EDGE'}, Vector=obj, Scale=900.0).outputs[0]
    worn = g.math('MULTIPLY', g.edge(1.8 * MM), g.range(g.noise(obj, 60.0, 6.0), 0.35, 0.65))
    g.out(Base_Color=g.mix(worn, g.mix(g.noise(obj, 30.0, 6.0), srgb('#713418'), srgb('#a05630')), srgb('#c98a58')),
          Normal=g.bump(g.range(grain, 0, 0.12), 0.35, 0.10 * MM))
    waxed = C.principled('WaxedThread', srgb('#f2e3c4'), 0.6)
    brass = brass_mat()
    steel = C.principled('RodSteel', (0.70, 0.71, 0.72), 0.27, 1.0)
    C.roughness_breakup(steel, 500, 0.08, stretch=(0.05, 1, 1))
    ink = C.principled('TabInk', srgb('#16203c'), 0.6)
    white = card_mat('WhiteCard', (0.86, 0.85, 0.81), 0.6, 0.04, 0.06)
    dark = C.principled('Hollow', (0.01, 0.009, 0.008), 0.9)

    # Walls and floor of cloth-covered board.
    rect = lambda w, h: [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    bm = bmesh.new()
    foot = [(-W / 2, -D / 2, HF), (W / 2, -D / 2, HF), (W / 2, D / 2, HR), (-W / 2, D / 2, HR)]
    low, top = [bm.verts.new((x, y, 0)) for x, y, _ in foot], [bm.verts.new(p) for p in foot]
    bm.faces.new(low[::-1])
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((low[i], low[j], top[j], top[i]))
    shell = boxuv(C.mesh_object('Box', bm, root))
    s = shell.modifiers.new('Solid', 'SOLIDIFY')
    s.thickness, s.offset, s.use_even_offset = WALL, -1, True
    C.bevel(shell, 1.4 * MM, 5)
    shell.data.materials.append(buckram)
    turn = Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))  # outline x runs along the box
    t = 0.6 * MM
    iw, idp = W - 2 * WALL, D - 2 * WALL
    prism('LinerF', rect(iw, HF - 6 * MM), t, root, liner, Matrix.Translation((0, -idp / 2 + t, WALL)))
    prism('LinerR', rect(iw, HR - 6 * MM), t, root, liner, Matrix.Translation((0, idp / 2, WALL)))
    for sx in (-1, 1):
        prism('LinerS', [(-idp / 2, WALL), (idp / 2, WALL), (idp / 2, HR - 3 * MM), (-idp / 2, HF - 3 * MM)], t, root, liner,
              Matrix.Translation((sx * iw / 2 + (t if sx < 0 else 0), 0, 0)) @ turn)
    block('LinerB', (iw, idp, t), (0, 0, WALL + t / 2), root, liner)

    # Leather over the rim.
    e = 2 * MM
    binding(root, (-W / 2 + e, -D / 2 + WALL / 2, HF), (W / 2 - e, -D / 2 + WALL / 2, HF), leather, waxed)
    binding(root, (-W / 2 + e, D / 2 - WALL / 2, HR), (W / 2 - e, D / 2 - WALL / 2, HR), leather, waxed)
    for sx in (-1, 1):
        x = sx * (W / 2 - WALL / 2)
        binding(root, (x, -D / 2 + e, rim(-D / 2 + e)), (x, D / 2 - e, rim(D / 2 - e)), leather, waxed)

    for sx in (-1, 1):
        guard(root, sx, -1, HF + 1.4 * MM, True, 27 * MM, brass, 'GuardF')
        guard(root, sx, 1, HR + 1.4 * MM, True, 27 * MM, brass, 'GuardR')
        for sy in (-1, 1):
            guard(root, sx, sy, 0.0, False, 22 * MM, brass, 'GuardB')

    # Steel rails the folders hang on, standing off the sloping walls on spacers, below the leather.
    a = math.atan(SLOPE)
    run = (D - 2 * WALL - 3 * MM) / math.cos(a)
    for sx in (-1, 1):
        rx = sx * (iw / 2 - RAIL)
        block('Rail', (1.8 * MM, run, 8 * MM), (rx, 0, rim(0) - RAILTOP - 4 * MM), root, steel, 0.5 * MM, 3, (a, 0, 0))
        for y in (-0.40, 0.0, 0.40):
            yy = y * (D - 2 * WALL)
            block('Spacer', (RAIL, 7 * MM, 5 * MM), (sx * (iw / 2 - RAIL / 2), yy, rim(yy) - RAILTOP - 5.4 * MM), root, steel, 0.5 * MM, 2, (a, 0, 0))

    # The catalogue pull on the front: a label frame and a cup from one casting.
    fy, lz = -D / 2, HF * 0.665
    prism('LabelCard', rounded(94 * MM, 29 * MM, 1 * MM), 0.5 * MM, root, white, Matrix.Translation((0, fy, lz)))
    prism('LabelFrame', rounded(103 * MM, 38 * MM, 4.5 * MM), 2.6 * MM, root, brass, Matrix.Translation((0, fy + 0.1 * MM, lz)), 0.9 * MM, 4, rounded(90 * MM, 25 * MM, 1.6 * MM))
    for sx in (-1, 1):
        for sz in (-1, 1):
            dome('FrameNail', 1.7 * MM, 1.1 * MM, root, brass, (sx * 47.6 * MM, fy - 2.45 * MM, lz + sz * 15.2 * MM), (math.pi / 2, 0, 0))
    words('A – Z', 12.5 * MM, (0, fy - 0.56 * MM, lz + 2.6 * MM), root, ink, WIDE)
    for k, (hexc, _, _) in enumerate(FOLDERS):  # one dot for each folder behind it
        dot = [(2.1 * MM * math.cos(math.tau * i / 32), 2.1 * MM * math.sin(math.tau * i / 32)) for i in range(32)]
        prism('Dot', dot, 0.05 * MM, root, C.principled(f'Dot{k}', srgb(hexc), 0.6), Matrix.Translation(((k - 3.5) * 7.2 * MM, fy - 0.52 * MM, lz - 7.6 * MM)))
    bm = bmesh.new()
    ca, cb, cc, nu, nv = 27 * MM, 14.5 * MM, 19 * MM, 48, 20
    grid = [[bm.verts.new((ca * math.cos(math.pi * i / nu) * math.cos(math.pi / 2 * j / nv), -cb * math.sin(math.pi / 2 * j / nv), cc * math.sin(math.pi * i / nu) * math.cos(math.pi / 2 * j / nv)))
             for i in range(nu + 1)] for j in range(nv)]
    pole = bm.verts.new((0, -cb, 0))
    for p, q in zip(grid, grid[1:]):
        for i in range(nu):
            bm.faces.new((p[i], p[i + 1], q[i + 1], q[i]))
    for i in range(nu):
        bm.faces.new((grid[-1][i], grid[-1][i + 1], pole))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.normal.y for f in bm.faces) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    cup = C.mesh_object('Cup', bm, root)
    cup.location = (0, fy - 0.6 * MM, lz - 38 * MM)
    s = cup.modifiers.new('Solid', 'SOLIDIFY')
    s.thickness, s.offset = 1.5 * MM, -1
    C.bevel(cup, 0.5 * MM, 3, 50)
    cup.data.materials.append(brass)
    lip = [(x, z) for x, z in [(ca * 1.13 * math.cos(math.pi * i / 40), cc * 1.17 * math.sin(math.pi * i / 40)) for i in range(41)]]
    prism('CupPlate', lip, 1.6 * MM, root, brass, Matrix.Translation((0, fy + 0.1 * MM, lz - 38 * MM)), 0.6 * MM, 3)
    prism('CupDark', [(x * 0.84, z * 0.8) for x, z in lip], 0.3 * MM, root, dark, Matrix.Translation((0, fy - 1.5 * MM, lz - 38 * MM)))

    # Hanging folders: two card sides each, a steel rod in the fold of each top edge, a plastic tab on the front side.
    fw = iw - 2 * (RAIL + 5.5 * MM)
    hx, hr, hz = fw / 2, iw / 2 - RAIL, -(1.0 * MM + RAILTOP)      # edge of the card, middle of the rail, top of the rail; from the fold
    hook = [(hx - 4 * MM, hz + 0.3 * MM), (hr + 1.2 * MM, hz + 0.3 * MM), (hr + 1.2 * MM, hz - 4.5 * MM), (hr + 2.7 * MM, hz - 4.5 * MM), (hr + 2.7 * MM, hz + 2.0 * MM), (hr + 1.5 * MM, hz + 3.2 * MM), (hx - 4 * MM, hz + 3.2 * MM)]
    rnd = random.Random(11)
    for k, (hexc, name, across) in enumerate(FOLDERS):
        card = card_mat(f'Card{k}', srgb(hexc), 0.60, 0.09)
        plastic = C.principled(f'TabPlastic{k}', tuple(c * 0.75 for c in srgb(hexc)), 0.34, Specular_IOR_Level=0.35)
        h = rim(min(REST[k], -90 + 18.5 * k) * MM) - WALL - 9 * MM      # clear of the floor where the rail is lowest
        for sgn in (-1, 1):
            u = empty(f'Leaf{k}{"F" if sgn < 0 else "B"}', root)
            UNITS.append((u, k, sgn))
            leaf_mesh('CardSide', fw, h, u, card, k * 10 + sgn)
            block('Fold', (fw, 2.1 * MM, 11 * MM), (0, 0, -4.2 * MM), u, card, 0.95 * MM, 4)
            for sx in (-1, 1):
                prism('Hook', [(sx * x, z) for x, z in hook], 1.2 * MM, u, steel, Matrix.Translation((0, 0.6 * MM, 0)), 0.3 * MM, 2)
            if sgn < 0:
                tab = empty('Tab', u, (across * fw * 0.98, -0.6 * MM, 1.6 * MM))
                tab.rotation_euler.x = math.radians(-20)
                tw, th = 66 * MM, 18.5 * MM
                if abs(across) > 0.2:
                    tab.location.x = math.copysign(fw / 2 - tw / 2 - 7 * MM, across)
                prism('TabHolder', rounded(tw, th + 6 * MM, 2.6 * MM), 1.9 * MM, tab, plastic, Matrix.Translation((0, 0.95 * MM, th / 2 - 3 * MM)), 0.6 * MM, 4)
                prism('TabCard', rounded(tw - 6 * MM, th - 4.4 * MM, 1.2 * MM), 0.5 * MM, tab, white, Matrix.Translation((0, -0.70 * MM, th / 2 + 0.5 * MM)), 0.12 * MM, 2)
                size = min(8.6 * MM, (tw - 11 * MM) / (len(name) * 0.70))
                words(name, size, (0, -1.28 * MM, th / 2 + 0.6 * MM), tab, ink, WIDE)
            elif k in (0, 1, 2, 5, 6, 7):  # what is filed in it, standing a little proud
                for i in range(3):
                    pw = rnd.uniform(176, 206) * MM
                    up = rnd.uniform(3.5, 9.5) * MM
                    p = leaf_mesh('Filed', pw, h * 0.9 + up, u, white, 400 + k * 7 + i, 0.4 * MM, 0.25 * MM)
                    p.location = (rnd.uniform(-22, 22) * MM, (-1.7 - 0.55 * i) * MM, up)
                    p.rotation_euler.y = math.radians(rnd.uniform(-0.9, 0.9))

    doc = empty('Document', root)
    front = sheet_mat('PagePrinted', page_image())
    page('Page', doc, front, white, 1.3 * MM)
    under = page('PageUnder', doc, white, white, 1.3 * MM)
    under.location = (1.6 * MM, 1.0 * MM, -1.2 * MM)
    under.rotation_euler.y = math.radians(0.7)
    act(0)
    return root


def act(t):
    """A finger runs through the box as through a card index. In front of it the folders wait leaning back, behind it they
    have dropped forward, and the one wide gap travels between them from front to back. Then they part around the page."""
    n = len(FOLDERS)
    at = -0.75 + (n + 0.2) * (part(t, 0.03, 0.50) ** 1.05)            # which folder the finger is at
    hold = ease(part(t, 0.0, 0.13)) * 0.92
    done = ease(part(t, 0.44, 0.78))
    ys, lean = [], []
    for k in range(n):
        passed = ease(part(at - k, -0.55, 0.55))
        riffled = (-90 + 18.5 * k) * passed + (86.5 - 18.5 * (n - 1 - k)) * (1 - passed)
        y = REST[k] + (riffled - REST[k]) * hold
        y += (OPEN[k] - y) * done
        ys.append(y)
        # the card hangs from its rod and its foot stays behind, so every slide of the top is a lean
        shake = swing(part(t, 0.07 + 0.056 * k, 0.55 + 0.056 * k), 2.0, 3.0)
        lean.append(shake * 2.4)
    wide = 33 * ease(part(t, 0.38, 0.68))
    gap = [GAP + (wide if k == DOC else 0.0) for k in range(n)]
    low, high = [y - g / 2 for y, g in zip(ys, gap)], [y + g / 2 for y, g in zip(ys, gap)]
    for k in range(DOC + 1, n):     # never through one another, nor through the ends of the box
        push = max(0.0, high[k - 1] + 6.0 - low[k])
        low[k], high[k] = low[k] + push, high[k] + push
    for k in range(DOC - 1, -1, -1):
        push = max(0.0, high[k] + 6.0 - low[k + 1])
        low[k], high[k] = low[k] - push, high[k] - push
    angle = {}
    for u, k, sgn in UNITS:
        y = (low if sgn < 0 else high)[k]
        top = (low[k] + high[k]) / 2
        foot = REST[k] + 0.30 * (top - REST[k]) + (3.8 if k == DOC else 2.4) * sgn
        h = (rim(REST[k] * MM) - WALL) / MM - 12
        angle[k, sgn] = math.atan2(foot - y, h) + math.radians(lean[k])
        u.location = (0, y * MM, rim(y * MM) + 1.0 * MM)
        u.rotation_euler.x = angle[k, sgn]

    # The page: a small dip, up, a little past, and back; then it leans to the visitor.
    doc = bpy.data.objects['Document']
    up = ease(part(t, 0.42, 0.84))
    dip = math.sin(math.pi * part(t, 0.24, 0.50)) ** 2
    late = swing(part(t, 0.74, 1.0), 1.5, 2.4)
    turn = ease(part(t, 0.56, 0.94))
    y = (low[DOC] + high[DOC]) / 2
    base = WALL / MM + 1.5
    hang = (angle[DOC, -1] + angle[DOC, 1]) / 2 * (1 - up)      # it swings with its folder until it is out
    drop = rim(y * MM) / MM + 1.0 - (base + 7.2)
    doc.location = (23 * MM, (y - 1.0 - 2.0 * turn + drop * math.sin(hang)) * MM, (base + 7.2 + drop * (1 - math.cos(hang)) - 3.2 * dip + 117 * up + 5.0 * late) * MM)
    doc.rotation_euler = (hang + math.radians(-11.5 * turn - 1.6 * late), math.radians(1.0 - 1.6 * turn + 0.8 * late), math.radians(-9 * turn - 1.2 * late))


# ---------------------------------------------------------------- light

def card(name, loc, target, size, strength, color=(1, 1, 1)):
    """A white card seen only by shiny things."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0], size[1], 1))
    ob = C.mesh_object(name, bm, smooth=False)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    C.assign(ob, C.emission('Mat' + name, color, strength))
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False
    return ob


def fade(ob, axis, a, b, low, soft=0.0):
    """Gives a card a gradient: `low` of its strength at a, all of it at b, measured along its own x (0) or y (1), from -0.5 to 0.5.
    With `soft`, its edges melt away over that part of its width."""
    g = Nodes(ob.data.materials[0])
    xyz = g.node('SeparateXYZ', Vector=g.node('TexCoord').outputs['Generated'])
    k = g.node('MapRange', {'interpolation_type': 'SMOOTHERSTEP'}, Value=g.math('SUBTRACT', xyz.outputs[axis], 0.5), From_Min=a, From_Max=b, To_Min=low, To_Max=1.0).outputs[0]
    if soft:
        for i in (0, 1):
            rim_ = g.math('SUBTRACT', 0.5, g.math('ABSOLUTE', g.math('SUBTRACT', xyz.outputs[i], 0.5)))
            k = g.math('MULTIPLY', k, g.node('MapRange', {'interpolation_type': 'SMOOTHERSTEP'}, Value=rim_, From_Min=0.0, From_Max=soft).outputs[0])
    g.out(Emission_Strength=g.math('MULTIPLY', k, g.bsdf.inputs['Emission Strength'].default_value), Specular_IOR_Level=0.0)
    return ob


def only(light, receivers=(), spared=(), unblocked=()):
    """Light linking: a lamp that reaches only `receivers`, or all but `spared`, and is not blocked by `unblocked`."""
    for slot, obs, state in (('receiver_collection', receivers, 'INCLUDE'), ('receiver_collection', spared, 'EXCLUDE'), ('blocker_collection', unblocked, 'EXCLUDE')):
        if obs:
            col = bpy.data.collections.new(light.name + slot)
            for ob in obs:
                col.objects.link(ob)
            setattr(light.light_linking, slot, col)
            for c in col.collection_objects:
                c.light_linking.link_state = state


def ground_shadow(r, centre, strength, unblocked=()):
    """A wide lamp straight above, for the paper alone: it is what draws the close dark line where a thing stands on it."""
    paper = bpy.data.objects['Catcher']
    top = C.area_light('Contact', Vector((centre[0], centre[1], 4.0 * r)), Vector((centre[0], centre[1], 0)), 5.5 * r, strength * 1500 * r * r)
    top.visible_camera = False
    top.visible_glossy = top.visible_transmission = False
    only(top, (paper,))
    if unblocked:       # the same key for the paper, without the shadow of small parts that stand off the front
        key = bpy.data.objects['Key']
        twin = C.link(key.copy())
        twin.data = key.data.copy()
        twin.name = 'KeyPaper'
        twin.visible_camera = twin.visible_glossy = twin.visible_transmission = False
        only(key, spared=(paper,))
        only(twin, (paper,), unblocked=unblocked)


def lights(scene, r):
    mid = (0, 0, 0.1)
    card('CardFront', (1.6 * r, -5.5 * r, 1.4 * r), mid, (3.2 * r, 2.2 * r), 1.5, (1.0, 0.93, 0.82))
    # Lies on the paper, for brass alone: upright metal would otherwise show nothing but the green it stands on.
    # Dimmer close by, where the box darkens its own floor.
    floor = fade(card('CardFloor', (0, 0, 0.0005), (0, 0, 1), (9.0 * r, 9.0 * r), 1.25, (1.0, 0.84, 0.60)), 1, -0.12, -0.42, 0.42)
    floor.rotation_euler = (0, 0, 0)
    g = Nodes(floor.data.materials[0])      # uneven, as a room is: flat plates would otherwise show one flat tone
    was = g.bsdf.inputs['Emission Strength'].links[0].from_socket
    g.out(Emission_Strength=g.math('MULTIPLY', was, g.range(g.noise(g.coord(), 13.0, 2.0), 0.34, 0.66, 0.45, 1.45)))
    card('CardBack', (0, 6.5 * r, 3.0 * r), mid, (9.0 * r, 1.6 * r), 0.8, (1.0, 0.93, 0.82))
    card('CardLeft', (-5.5 * r, -2.2 * r, 2.2 * r), mid, (2.0 * r, 3.6 * r), 1.7, (1.0, 0.95, 0.88))
    ground_shadow(r, (0, 0), 0.55, [o for o in bpy.data.objects if o.name.startswith(('Cup', 'LabelFrame', 'FrameNail'))])
