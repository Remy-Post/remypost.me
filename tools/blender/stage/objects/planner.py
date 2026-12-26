"""Course Hub: a tear-off day planner on a folded steel easel. Pressed, today's sheet tears off from its lower corner
upward, sails out and comes to rest on the desk; tomorrow is there with its own plan, and its first item gets ticked."""
import math, os
import bpy, bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector, noise
import common as C
from kit import clamp, ease, part

MM = 0.001
FONTS = os.path.join(C.HERE, '..', 'fonts')
WIDE = os.path.join(FONTS, 'Archivo-Wide-600.ttf')
MID = os.path.join(FONTS, 'Archivo-Wide-560.ttf')
REG = os.path.join(FONTS, 'Archivo-Regular-500.ttf')

W, H = 100.0, 134.0        # a leaf of the block, mm
PERF = 116.5               # the perforation, up from the foot of the leaf
DEPTH = 15.0               # the block's thickness
LEAN = math.radians(17)
FOOT = Vector((0, -10, 9.5))   # where the foot of the block's face stands, mm
NX, NZ = 100, 72           # cells of a sheet that bends
CREAM = (0.90, 0.888, 0.852)

CAMERA = dict(yaw=15, pitch=15)
FILL, WORLD = 1.25, 1.1
MARK = -122.0
TRAY = -38.0               # the front of the pen tray

ACT = {}


# ---------------------------------------------------------------- materials

def bsdf_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def noise_node(nt, vec, scale, detail=5, stretch=None, rough=0.6):
    if stretch:
        m = nt.nodes.new('ShaderNodeMapping')
        m.inputs['Scale'].default_value = stretch
        nt.links.new(vec, m.inputs['Vector'])
        vec = m.outputs['Vector']
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, rough
    nt.links.new(vec, n.inputs['Vector'])
    return n.outputs['Fac']


def remap(nt, fac, lo, hi, a=0.3, b=0.7):
    r = nt.nodes.new('ShaderNodeMapRange')
    r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = a, b
    r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = lo, hi
    nt.links.new(fac, r.inputs['Value'])
    return r.outputs['Result']


def bump(nt, height, strength, dist, normal=None):
    b = nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = strength, dist
    nt.links.new(height, b.inputs['Height'])
    if normal:
        nt.links.new(normal, b.inputs['Normal'])
    return b.outputs['Normal']


def paper_mat(name, color, uv=True, through=0.16):
    """Uncoated paper: fibres, a cloudy formation, and some light that comes through it."""
    mat = C.principled(name, color, 0.86, Specular_IOR_Level=0.3, Sheen_Weight=0.15)
    nt = mat.node_tree
    bs = bsdf_of(mat)
    co = nt.nodes.new('ShaderNodeTexCoord').outputs['UV' if uv else 'Object']
    fibre = noise_node(nt, co, 2600, 6, (1, 0.35, 1))
    cloud = noise_node(nt, co, 90, 4)
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (*[c * 0.965 for c in color], 1)
    mix.inputs[7].default_value = (*color, 1)
    nt.links.new(remap(nt, cloud, 0, 1), mix.inputs[0])
    nt.links.new(mix.outputs[2], bs.inputs['Base Color'])
    nrm = bump(nt, fibre, 0.22, 0.00006)
    nt.links.new(nrm, bs.inputs['Normal'])
    if through:
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        tr, ms = nt.nodes.new('ShaderNodeBsdfTranslucent'), nt.nodes.new('ShaderNodeMixShader')
        tr.inputs['Color'].default_value = (color[0], color[1] * 0.95, color[2] * 0.85, 1)
        ms.inputs[0].default_value = through
        ms.name = 'Through'
        nt.links.new(bs.outputs[0], ms.inputs[1])
        nt.links.new(tr.outputs[0], ms.inputs[2])
        nt.links.new(ms.outputs[0], out.inputs['Surface'])
    return mat


def leaf_mat(name, color, through=0.13):
    """One thin leaf, a shell with an inside: light that enters it is scattered once and comes out at the back, the same cream.
    'Through' is how much of it does, 'Dim' how much of the light it gives back, 'Thin' how much of the light its shadow lets by; act() sets both."""
    mat = paper_mat(name, color, through=through)
    nt, bs = mat.node_tree, bsdf_of(mat)
    bs.inputs['Specular IOR Level'].default_value = 0.12
    N, L = nt.nodes.new, nt.links.new
    tr = next(n for n in nt.nodes if n.type == 'BSDF_TRANSLUCENT')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    dim, thin = N('ShaderNodeValue'), N('ShaderNodeValue')
    dim.name, thin.name = 'Dim', 'Thin'
    dim.outputs[0].default_value, thin.outputs[0].default_value = 1.0, 0.0
    scale, white = N('ShaderNodeVectorMath'), N('ShaderNodeVectorMath')
    scale.operation = white.operation = 'SCALE'
    L(bs.inputs['Base Color'].links[0].from_socket, scale.inputs[0]); L(dim.outputs[0], scale.inputs['Scale']); L(scale.outputs[0], bs.inputs['Base Color'])
    white.inputs[0].default_value = (0.90, 0.93, 0.97)
    L(dim.outputs[0], white.inputs['Scale']); L(white.outputs[0], tr.inputs['Color'])
    geo, path, clear, mix, mul, most = N('ShaderNodeNewGeometry'), N('ShaderNodeLightPath'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeMixShader'), N('ShaderNodeMath'), N('ShaderNodeMath')
    mul.operation, most.operation = 'MULTIPLY', 'MAXIMUM'
    L(path.outputs['Is Shadow Ray'], mul.inputs[0]); L(thin.outputs[0], mul.inputs[1])
    L(mul.outputs[0], most.inputs[0]); L(geo.outputs['Backfacing'], most.inputs[1])
    whole = out.inputs['Surface'].links[0].from_socket
    L(most.outputs[0], mix.inputs[0]); L(whole, mix.inputs[1]); L(clear.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    return mat


def tint_mat(name, color):
    """Only filters what is behind it."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, clear = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value = (*color, 1)
    nt.links.new(clear.outputs[0], out.inputs[0])
    return mat


def powder_mat(name, color):
    """Powder-coated steel: the fine orange peel of the baked coat."""
    mat = C.principled(name, color, 0.44, Specular_IOR_Level=0.55)
    nt, bs = mat.node_tree, bsdf_of(mat)
    co = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    grain = noise_node(nt, co, 2400, 3)
    peel = noise_node(nt, co, 700, 2)
    nt.links.new(remap(nt, grain, 0.36, 0.54), bs.inputs['Roughness'])
    nt.links.new(bump(nt, grain, 0.20, 0.00012, bump(nt, peel, 0.10, 0.0002)), bs.inputs['Normal'])
    return mat


def brushed_mat(name, color, rough, stretch, scale=900, strength=0.12):
    mat = C.principled(name, color, rough, 1.0)
    nt, bs = mat.node_tree, bsdf_of(mat)
    co = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    streak = noise_node(nt, co, scale, 5, stretch, 0.7)
    broad = noise_node(nt, co, 45, 3)
    m = nt.nodes.new('ShaderNodeMath')
    m.operation = 'ADD'
    nt.links.new(remap(nt, streak, rough - 0.09, rough + 0.11), m.inputs[0])
    nt.links.new(remap(nt, broad, -0.03, 0.05), m.inputs[1])
    nt.links.new(m.outputs[0], bs.inputs['Roughness'])
    nt.links.new(bump(nt, streak, strength, 0.00004), bs.inputs['Normal'])
    return mat


# ---------------------------------------------------------------- shapes (all in mm, scaled at the end)

def grid_mesh(name, P, parent, mats, closed_u=False, smooth=True):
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
    ob = C.link(bpy.data.objects.new(name, me), parent)
    for m in mats:
        me.materials.append(m)
    return ob


def box(name, size, loc, parent, mat, bev=0.0, seg=3, edge=None, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=[s * MM for s in size])
    ob = C.mesh_object(name, bm, parent)
    ob.location = Vector(loc) * MM
    if rot:
        ob.rotation_euler = rot
    ob.data.materials.append(mat)
    if bev:
        C.bevel(ob, bev * MM, seg, 40)
        if edge:
            ob.data.materials.append(edge)
            ob.modifiers['Bevel'].material = 1
    return ob


def turned(name, profile, parent, mat, steps=96):
    """A turned part: (radius, height) in mm about its own Z."""
    ob = C.lathe(name, [(r * MM, z * MM) for r, z in profile], steps, parent)
    ob.data.materials.append(mat)
    m = ob.modifiers.new('Edge', 'EDGE_SPLIT')
    m.split_angle = math.radians(32)
    return ob


def knurled(name, r, z0, z1, teeth, depth, parent, mat, pitch=None):
    """A diamond-knurled sleeve about Z."""
    n = teeth * 8
    pitch = pitch or math.tau * r / teeth
    rows = max(8, int((z1 - z0) / pitch * 8))
    phi = np.arange(n) / n
    z = np.linspace(z0, z1, rows + 1)
    ph, zz = np.meshgrid(phi, z)
    tri = lambda v: np.abs((v % 1.0) * 2 - 1)
    cut = np.minimum(tri(ph * teeth + zz / pitch / 2), tri(ph * teeth - zz / pitch / 2))
    fade = np.clip(np.minimum(zz - z0, z1 - zz) / 0.5, 0, 1)
    rad = r - depth * (1 - np.clip(cut * 1.7, 0, 1)) * fade - 0.18 * (1 - fade)
    P = np.stack([rad * np.cos(ph * math.tau), rad * np.sin(ph * math.tau), zz], -1)
    return grid_mesh(name, P, parent, [mat], closed_u=True)


def folded(name, corners, radii, width, thick, r_start, r_end, parent, mat, x0=0.0):
    """A plate folded from one sheet of steel. corners: its (y, z) line; radii: of each fold; r_start, r_end: its rounded corners."""
    pts = [Vector(c) for c in corners]
    path = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        u, v = (a - b).normalized(), (c - b).normalized()
        half = u.angle(v) / 2
        cut = radii[i - 1] / math.tan(half)
        mid = b + (u + v).normalized() * radii[i - 1] / math.sin(half)
        p, q = b + u * cut - mid, b + v * cut - mid
        turn = p.angle_signed(q)
        n = max(6, int(abs(turn) / 0.09))
        for k in range(n + 1):
            w = p.copy()
            w.rotate(Matrix.Rotation(-turn * k / n, 2))
            path.append(mid + w)
    path.append(pts[-1])
    fine = [path[0]]
    total = sum((q - p).length for p, q in zip(path, path[1:]))
    run = 0.0
    marks = [r * (1 - math.cos(math.pi / 2 * k / 10)) for r in (r_start,) for k in range(1, 11)] if r_start else []
    marks += [total - r_end * (1 - math.cos(math.pi / 2 * k / 10)) for k in range(0, 11)] if r_end else []
    out, at = [path[0]], [0.0]
    for p, q in zip(path, path[1:]):
        L = (q - p).length
        for m in sorted(x for x in marks if run + 0.01 < x < run + L - 0.01):
            out.append(p.lerp(q, (m - run) / L))
            at.append(m)
        run += L
        out.append(q)
        at.append(run)
    rows = []
    for p, s in zip(out, at):
        inset = 0.0
        if r_start and s < r_start:
            inset = r_start - math.sqrt(max(0, r_start ** 2 - (r_start - s) ** 2))
        if r_end and total - s < r_end:
            inset = r_end - math.sqrt(max(0, r_end ** 2 - (r_end - total + s) ** 2))
        half = width / 2 - inset
        rows.append([(x0 + sx * half, p.x, p.y) for sx in (-1, 1)])
    ob = grid_mesh(name, np.array(rows), parent, [mat])
    so = ob.modifiers.new('Thick', 'SOLIDIFY')
    so.thickness, so.offset, so.use_even_offset = thick * MM, 0, True
    C.bevel(ob, min(0.6, thick * 0.3) * MM, 3, 50)
    return ob


# ---------------------------------------------------------------- a sheet that bends

LONG = math.hypot(W, PERF)
S_AXIS = np.linspace(-260, 260, 1041)      # along the bend, mm from the middle of the sheet
ZMID = PERF / 2


def torn(x, seed, amount=1.0):
    """The ragged edge a perforation leaves: small teeth, and longer pulls of fibre."""
    x = np.asarray(x, dtype=float)
    n = np.array([noise.noise((v * 0.9, seed * 7.3, 0)) * 0.30 + noise.noise((v * 0.13, seed * 3.1, 5)) * 0.45 for v in x.ravel()]).reshape(x.shape)
    return amount * (n + 0.16 * np.abs(np.sin(x * math.pi / 1.6)))


def ramp(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


class Sheet:
    """Paper that is only ever bent, never stretched: a bend angle along one direction in its plane, and a frame for its middle."""

    def __init__(self, name, parent, paper, inks, draw, seed, ghost=None):
        self.x = np.linspace(-W / 2, W / 2, NX + 1)
        self.z = np.linspace(0, PERF, NZ + 1)
        self.gx, self.gz = np.meshgrid(self.x, self.z)
        self.flat_z = self.gz.copy()
        lift = torn(self.x, seed)
        self.gz = self.gz + lift[None, :] * np.clip((self.flat_z - (PERF - 4)) / 4, 0, 1)
        # Handled paper is never quite flat.
        near = np.clip((PERF - self.flat_z) / 30, 0, 1)
        self.wave = near * np.array([[0.10 + 0.22 * noise.noise((a / 34, b / 42, seed)) for a in self.x] for b in self.z])
        r, c = NZ + 1, NX + 1
        idx = np.arange(r * c).reshape(r, c)
        q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
        back = q[:, ::-1] + r * c
        ring = np.concatenate([idx[0, :], idx[1:, -1], idx[-1, -2::-1], idx[-2:0:-1, 0]])
        nxt = np.roll(ring, -1)
        rim = np.stack([nxt, ring, ring + r * c, nxt + r * c], -1)
        faces = np.concatenate([q, back, rim])
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.zeros((2 * r * c, 3)).tolist(), [], faces.tolist())
        me.update()
        me.shade_smooth()
        uv = me.uv_layers.new(name='UVMap')
        vi = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get('vertex_index', vi)
        flat = np.stack([self.gx, self.gz], -1).reshape(-1, 2) * MM
        flat = np.concatenate([flat, flat + 0.3])
        uv.data.foreach_set('uv', flat[vi].astype(np.float32).ravel())
        sharp = me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')
        ev = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.edges.foreach_get('vertices', ev)
        ev = ev.reshape(-1, 2)
        on = np.zeros(2 * r * c, dtype=bool)
        on[ring] = on[ring + r * c] = True
        both = on[ev].all(1)
        along = np.zeros(len(ev), dtype=bool)
        pair = {tuple(sorted(p)) for p in np.concatenate([np.stack([ring, nxt], -1), np.stack([ring, nxt], -1) + r * c]).tolist()}
        for k in np.nonzero(both)[0]:
            along[k] = tuple(sorted(ev[k].tolist())) in pair
        sharp.data.foreach_set('value', along)
        me.materials.append(paper)
        self.me = me
        self.ob = C.link(bpy.data.objects.new(name, me), parent)
        self.ink(name, parent, inks, draw, ghost)

    def ink(self, name, parent, inks, draw, ghost):
        """The print as real shapes, cut along the sheet's own cells so that it bends with it."""
        bm = bmesh.new()
        draw(Press(bm))
        for v in self.x[2:-1:2]:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(v, 0, 0), plane_no=(1, 0, 0))
        for v in self.z[2:-1:2]:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(0, v, 0), plane_no=(0, 1, 0))
        me = bpy.data.meshes.new(name + 'Ink')
        bm.to_mesh(me)
        bm.free()
        for m in inks:
            me.materials.append(m)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        fx, fz = (co[:, 0] + W / 2) / W * NX, co[:, 1] / PERF * NZ
        self.ci, self.cj = np.clip(fx.astype(int), 0, NX - 1), np.clip(fz.astype(int), 0, NZ - 1)
        self.fx, self.fz, self.over = fx - self.ci, fz - self.cj, co[:, 2]
        self.ime = me
        me.shade_smooth()
        ob = C.link(bpy.data.objects.new(name + 'Ink', me), parent)
        ob.visible_shadow = False
        self.ghost = None
        if ghost:              # the print as it shows, faintly, through the back of the paper
            self.ghost = me.copy()
            self.ghost.materials.clear()
            self.ghost.materials.append(ghost)
            self.ghost.polygons.foreach_set('material_index', np.zeros(len(me.polygons), dtype=np.int32))
            ob = C.link(bpy.data.objects.new(name + 'Ghost', self.ghost), parent)
            ob.visible_shadow = False

    def pose(self, st, depth=0.0, floor=False, curls=(), twist=0.0, size=1.0):
        """st: middle (Vector, mm), turn (Matrix 3x3 whose columns are the sheet's right, up and face), bend (angles over S_AXIS), heading of the bend.
        curls: corners that roll up on their own, each (heading, how far from the middle it starts, over what width, angle)."""
        c, m, bend, head = st
        gx, gy, go = self.gx * size, (self.gz - ZMID) * size, -(depth + self.wave)
        x0, y0 = gx, gy
        for h, front, width, angle in curls:
            if abs(angle) < 1e-4:
                continue
            u = np.linspace(0, 140, 561)
            th = angle * ramp(u / width)
            f = np.concatenate([[0], np.cumsum((np.cos(th[1:]) + np.cos(th[:-1])) / 2 * 0.25)])
            g = np.concatenate([[0], np.cumsum((np.sin(th[1:]) + np.sin(th[:-1])) / 2 * 0.25)])
            s = np.clip(x0 * math.cos(h) + y0 * math.sin(h) - front, 0, 140)
            over = np.interp(s, u, f) - s
            gx, gy, go = gx + over * math.cos(h), gy + over * math.sin(h), go + np.interp(s, u, g)
        if twist:
            go = go + twist * (x0 / 50) * (y0 / 58)
        d, a = np.array([math.cos(head), math.sin(head)]), np.array([-math.sin(head), math.cos(head)])
        step = S_AXIS[1] - S_AXIS[0]
        mid = len(S_AXIS) // 2
        th = bend - bend[mid]
        cum = lambda f: np.concatenate([[0], np.cumsum((f[1:] + f[:-1]) / 2 * step)])
        along, out = cum(np.cos(th)), cum(np.sin(th))
        along, out = along - along[mid], out - out[mid]
        s = gx * d[0] + gy * d[1]
        t = gx * a[0] + gy * a[1]
        f, g = np.interp(s, S_AXIS, along), np.interp(s, S_AXIS, out)
        ang = np.interp(s, S_AXIS, th)
        f, g = f - np.sin(ang) * go, g + np.cos(ang) * go
        P = np.stack([d[0] * f + a[0] * t, d[1] * f + a[1] * t, g], -1) @ np.array(m).T + np.array(c)
        N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        if floor:
            low = P[..., 2].min()
            P[..., 2] += max(0.0, 0.2 - low)
        v = np.concatenate([P, P - N * 0.14]).reshape(-1, 3) * MM
        self.me.vertices.foreach_set('co', v.astype(np.float32).ravel())
        self.me.update()
        ci, cj, fx, fz = self.ci, self.cj, self.fx[:, None], self.fz[:, None]
        mixin = lambda A: (A[cj, ci] * (1 - fx) + A[cj, ci + 1] * fx) * (1 - fz) + (A[cj + 1, ci] * (1 - fx) + A[cj + 1, ci + 1] * fx) * fz
        self.where = (P, N)
        base, nor = mixin(P), mixin(N)
        self.ime.vertices.foreach_set('co', ((base + nor * (0.035 + self.over[:, None])) * MM).astype(np.float32).ravel())
        self.ime.update()
        if self.ghost:
            self.ghost.vertices.foreach_set('co', ((base - nor * 0.19) * MM).astype(np.float32).ravel())
            self.ghost.update()

    def at(self, x, z):
        """A point of the sheet as it lies now, and its face there."""
        P, N = self.where
        fx, fz = (x + W / 2) / W * NX, z / PERF * NZ
        i, j = int(clamp(fx, 0, NX - 1)), int(clamp(fz, 0, NZ - 1))
        u, v = fx - i, fz - j
        mixin = lambda A: (A[j, i] * (1 - u) + A[j, i + 1] * u) * (1 - v) + (A[j + 1, i] * (1 - u) + A[j + 1, i + 1] * u) * v
        return mixin(P), mixin(N)


class Press:
    """Lays type and rules into one mesh, x across and y up the sheet, in mm; z is a hair of ink."""

    def __init__(self, bm):
        self.bm = bm

    def type(self, body, size, x, y, ink, font=REG, align='LEFT', spacing=1.0):
        cu = bpy.data.curves.new('type', 'FONT')
        cu.body, cu.size, cu.align_x, cu.align_y = body, size, align, 'BOTTOM_BASELINE'
        cu.font = bpy.data.fonts.load(font, check_existing=True)
        cu.space_character = spacing
        cu.resolution_u = 24 if size > 20 else 6
        ob = C.link(bpy.data.objects.new('type', cu))
        ob.location = (x, y, 0)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.transform(ob.matrix_world)
        n = len(self.bm.faces)
        self.bm.from_mesh(me)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n:]:
            f.material_index = ink
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)

    def shape(self, pts, ink, over=0.0):
        f = self.bm.faces.new([self.bm.verts.new((x, y, over)) for x, y in pts])
        f.material_index = ink
        if f.calc_area() and self._sign(pts) < 0:
            f.normal_flip()

    @staticmethod
    def _sign(p):
        return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))

    def rule(self, x0, x1, y, w, ink):
        self.shape([(x0, y - w / 2), (x1, y - w / 2), (x1, y + w / 2), (x0, y + w / 2)], ink)

    def dot(self, x, y, r, ink):
        self.shape([(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0, math.tau, 28, endpoint=False)], ink)

    def square(self, x, y, s, w, ink):
        for x0, x1, yy in ((x - s, x + s, y - s), (x - s, x + s, y + s)):
            self.rule(x0 - w / 2, x1 + w / 2, yy, w, ink)
        for xx in (x - s, x + s):
            self.shape([(xx - w / 2, y - s), (xx + w / 2, y - s), (xx + w / 2, y + s), (xx - w / 2, y + s)], ink)


INK, BLUE, GREY, RED, GREEN, PEN = range(6)
ROWS = [36.0, 28.4, 20.8, 13.2]
BOXX = 41.0


def tick_line(seed):
    """A tick as a hand draws it: a short stroke down, a long one up and past the box."""
    j = lambda k: noise.noise((seed * 5.1, k * 3.7, 1)) * 0.5
    a, b, c = (-2.3 + j(1), 0.6 + j(2)), (-0.5 + j(3), -1.8 + j(4)), (3.6 + j(5), 4.4 + j(6))
    pts = []
    for k in range(9):
        t = k / 8
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 0.25 * math.sin(math.pi * t)))
    for k in range(1, 21):
        t = k / 20
        pts.append((b[0] + (c[0] - b[0]) * t - 0.5 * math.sin(math.pi * t), b[1] + (c[1] - b[1]) * t - 0.35 * math.sin(math.pi * t)))
    n = len(pts)
    return [(x, y, 0.36 * (0.55 + 0.45 * min(1, k / 5)) * (1 if k < n * 0.6 else 1 - 0.65 * (k - n * 0.6) / (n * 0.4))) for k, (x, y) in enumerate(pts)]


def page(weekday, numeral, plan, ticked):
    def draw(p):
        p.type(weekday, 7.4, -43.5, 104.6, INK, MID, spacing=1.0)
        p.type('November', 7.4, 43.5, 104.6, INK, REG, 'RIGHT', 1.0)
        p.rule(-43.5, 43.5, 100.6, 0.75, INK)
        p.type(numeral, 69, 0.5 if numeral != '17' else 2.0, 48.9, BLUE, WIDE, 'CENTER', 0.93)
        p.rule(-43.5, 43.5, 44.2, 0.3, INK)
        for i, (y, (when, what, more, colour)) in enumerate(zip(ROWS, plan)):
            p.type(when, 4.5, -43.5, y - 1.2, INK, REG)
            p.dot(-26.2, y + 0.45, 1.45, colour)
            p.type(what, 4.5, -22.4, y - 1.2, INK, WIDE)
            p.type(more, 4.5, 34.0, y - 1.2, INK, REG, 'RIGHT')
            p.square(BOXX, y + 0.5, 2.15, 0.32, INK)
            if i < 3:
                p.rule(-43.5, 43.5, y - 3.5, 0.16, GREY)
            if i < ticked:
                line = tick_line(i + ord(numeral[1]))
                for (xa, ya, wa), (xb, yb, wb) in zip(line, line[1:]):
                    dx, dy = xb - xa, yb - ya
                    L = math.hypot(dx, dy)
                    nx, ny = -dy / L, dx / L
                    p.shape([(BOXX + xa - nx * wa, y + 0.5 + ya - ny * wa), (BOXX + xb - nx * wb, y + 0.5 + yb - ny * wb),
                             (BOXX + xb + nx * wb, y + 0.5 + yb + ny * wb), (BOXX + xa + nx * wa, y + 0.5 + ya + ny * wa)], PEN, 0.012)
    return draw


# ---------------------------------------------------------------- how the sheet moves

PAD = Matrix(((1, 0, 0), (0, math.sin(LEAN), -math.cos(LEAN)), (0, math.cos(LEAN), math.sin(LEAN)))).to_3x3()
# columns: right, up the sheet, out of its face
S0 = -(W / 2 * math.sin(math.radians(45)) + ZMID * math.cos(math.radians(45)))


def on_pad(x, z, out=0.0):
    return FOOT + PAD @ Vector((x, z, out))


def peel(front, angle, width, head, lift=0.0):
    """The sheet still held flat above a line, and bent off the block below it. front: how far that line is from the middle, along the bend."""
    bend = angle * ramp((S_AXIS - front) / width)
    mid = len(S_AXIS) // 2
    step = S_AXIS[1] - S_AXIS[0]
    k0 = int(np.searchsorted(S_AXIS, min(front, 0.0)))
    f, g = np.cos(bend[k0:mid + 1]), np.sin(bend[k0:mid + 1])
    along = S_AXIS[k0] + (np.sum((f[1:] + f[:-1]) / 2) * step if len(f) > 1 else 0)
    out = np.sum((g[1:] + g[:-1]) / 2) * step if len(g) > 1 else 0
    d = Vector((math.cos(head), math.sin(head), 0))
    th = bend[mid]
    axis = Vector((-math.sin(head), math.cos(head), 0))
    turn = Matrix.Rotation(-th, 3, axis)     # d goes toward the face
    if (turn @ d).z < 0:
        turn = Matrix.Rotation(th, 3, axis)
    c = Vector((0, ZMID, 0)) + d * along + Vector((0, 0, out + lift))
    return FOOT + PAD @ c, PAD @ turn, bend, head


def keyed(t, keys):
    """A smooth line through (time, values) keys."""
    ts = [k[0] for k in keys]
    vs = [np.array(k[1], dtype=float) for k in keys]
    t = clamp(t, ts[0], ts[-1])
    i = min(max(0, int(np.searchsorted(ts, t, side='right')) - 1), len(ts) - 2)

    def slope(k):
        if k == 0 or k == len(ts) - 1:
            return np.zeros_like(vs[0])
        return (vs[k + 1] - vs[k - 1]) / (ts[k + 1] - ts[k - 1])
    h = ts[i + 1] - ts[i]
    u = (t - ts[i]) / h
    return ((2 * u ** 3 - 3 * u ** 2 + 1) * vs[i] + (u ** 3 - 2 * u ** 2 + u) * h * slope(i)
            + (-2 * u ** 3 + 3 * u ** 2) * vs[i + 1] + (u ** 3 - u ** 2) * h * slope(i + 1))


FREE = 0.44     # the last fibre gives
CORNER = math.radians(225)   # toward the lower left corner
REACH = W / 2 * math.sqrt(0.5) + ZMID * math.sqrt(0.5)      # from the middle to that corner
DIM = 0.22
SMALL = 0.84    # it comes toward the camera, and is drawn a little smaller for it

# The bend: where it starts (from the middle, toward the corner), its angle, its width, its heading in degrees. It runs up the sheet as the
# sheet tears off, back down it in the air, and ends as the one corner that stays curled.
BEND = [(0.00, (REACH - 40, 0.62, 46, 225)),
        (0.09, (REACH - 32, 0.40, 46, 225)),
        (0.20, (REACH - 62, 1.55, 50, 226)),
        (0.32, (-6, 2.05, 62, 234)),
        (0.44, (-REACH - 4, 1.75, 84, 238)),
        (0.56, (-58, 2.10, 100, 236)),
        (0.70, (-22, 1.75, 78, 232)),
        (0.84, (8, 1.30, 58, 229)),
        (0.93, (26, 0.95, 44, 227)),
        (1.00, (29, 1.15, 40, 227))]
# In the air: its middle x, y, z; its turn about the upright, its pitch, its roll (degrees).
AIR = [(0.36, (4, -62, 104, 6, 42, 12)),
       (0.54, (-4, -78, 96, 2, 34, -14)),
       (0.68, (-14, -84, 62, -4, 24, -13)),
       (0.80, (-27, -84, 28, -7, 13, 9)),
       (0.90, (-31, -81, 5, -5, 3, -2)),
       (1.00, (-32, -80, 0, -4, 0, 0))]
REST = (math.radians(94), -15, 28, math.radians(17))      # it comes to rest with its head on the lip of the tray and the pen: the fold where it leaves the desk


def sheet_at(t):
    f, a, w, h = keyed(t, BEND)
    one = peel(f, a, w, math.radians(h), lift=0.0)
    if t <= FREE - 0.04:
        return one, False
    x, y, z, yaw, pitch, roll = keyed(t, AIR)
    m = Matrix.Rotation(math.radians(yaw), 3, 'Z') @ Matrix.Rotation(math.radians(pitch), 3, 'X') @ Matrix.Rotation(math.radians(roll), 3, 'Y')
    k = ease(part(t, FREE - 0.04, FREE + 0.13))
    turn = one[1].to_quaternion().slerp(m.to_quaternion(), k).to_matrix()
    return (one[0].lerp(Vector((x, y, z)), k), turn, one[2], one[3]), True


# ---------------------------------------------------------------- the object

def leaf_stack(parent, mats, count=64):
    """The block itself, leaf by leaf, none of them quite in line."""
    rng = np.random.default_rng(16)
    V, F = [], []
    y0 = 0.9
    pitch = (DEPTH - y0) / count
    xs = np.linspace(-W / 2, W / 2, 9)
    for k in range(count):
        dx, dz = rng.normal(0, 0.17), rng.normal(0, 0.13)
        if rng.random() < 0.08:
            dx, dz = dx * 2.6, dz * 2.2
        a = y0 + k * pitch
        thick = pitch * rng.uniform(0.62, 0.90)
        wave = rng.normal(0, 0.05, 3)
        n = len(V)
        for z in (0.0, H - 2):
            for yy in (a, a + thick):
                for x in xs:
                    u = x / W * 2
                    V.append((x + dx, yy + (wave[0] * u + wave[1] * u * u) * (1 if z == 0 else 0.3), z + dz + (0.05 * wave[2] * u if z == 0 else 0)))
        m = len(xs)
        ix = lambda zi, yi, i: n + zi * 2 * m + yi * m + i
        for i in range(m - 1):
            F += [(ix(0, 0, i), ix(0, 0, i + 1), ix(1, 0, i + 1), ix(1, 0, i)), (ix(0, 1, i + 1), ix(0, 1, i), ix(1, 1, i), ix(1, 1, i + 1)),
                  (ix(0, 1, i), ix(0, 1, i + 1), ix(0, 0, i + 1), ix(0, 0, i)), (ix(1, 0, i), ix(1, 0, i + 1), ix(1, 1, i + 1), ix(1, 1, i))]
        F += [(ix(0, 1, 0), ix(0, 0, 0), ix(1, 0, 0), ix(1, 1, 0)), (ix(0, 0, m - 1), ix(0, 1, m - 1), ix(1, 1, m - 1), ix(1, 0, m - 1))]
    me = bpy.data.meshes.new('Leaves')
    me.from_pydata([tuple(c * MM for c in v) for v in V], [], F)
    me.update()
    for m in mats:
        me.materials.append(m)
    per = len(F) // count
    kind = np.repeat(rng.choice(len(mats), count, p=(0.42, 0.24, 0.10, 0.24)), per)
    me.polygons.foreach_set('material_index', kind.astype(np.int32))
    return C.link(bpy.data.objects.new('Leaves', me), parent)


def stub(parent, mat, k, y, seed, drop=0.0, amount=1.0, bite=None):
    """What a day leaves under the clamp when it is torn off."""
    x = np.linspace(-W / 2, W / 2, 260)
    low = PERF + torn(x, seed, amount) + 0.05 + drop
    if bite:
        at, wide, deep = bite
        low = low + deep * np.exp(-((x - at) / wide) ** 2) * (1 + 0.35 * np.sin(x * 2.1 + seed))
    rows = []
    for u, out in ((1.0, 0.0), (0.7, 0.01), (0.45, 0.05), (0.2, 0.14), (0.0, 0.26)):
        z = low + (H - 2 - low) * u
        # They all lean the same way, the front ones a little more, so that no two of them cross.
        curl = out * (1 - y) * (0.55 + 0.9 * np.array([noise.noise((v * 0.06, 6.0, 3)) + 0.3 for v in x]).clip(0.1))
        rows.append(np.stack([x + 0.12 * math.sin(seed * 9), y - curl, z], -1))
    ob = grid_mesh(f'Stub{k}', np.array(rows)[::-1], parent, [mat], smooth=False)
    so = ob.modifiers.new('Thick', 'SOLIDIFY')
    so.thickness, so.offset = 0.10 * MM, 0
    return ob


def flag(parent, mat, clear, y, z, seed):
    """A plastic page flag: clear where it is stuck to its page, coloured where it stands out."""
    n = 14
    u = np.linspace(0, 1, n)
    x = W / 2 - 12 + u * 21.5
    sag = -1.0 * np.clip((u - 0.5) / 0.5, 0, 1) ** 2 * (1 + 0.5 * math.sin(seed * 4))
    rows = []
    for dz in (0, 9.5):
        rows.append(np.stack([x, y + sag * (1.0 if dz else 0.7), np.full(n, z + dz) + 0.25 * math.sin(seed) * u], -1))
    ob = grid_mesh('Flag', np.array(rows), parent, [clear, mat])
    for f in ob.data.polygons:
        f.material_index = 1
    so = ob.modifiers.new('Thick', 'SOLIDIFY')
    so.thickness, so.offset = 0.16 * MM, 0
    C.bevel(ob, 0.05 * MM, 1, 40)
    return ob


def pen(parent, lacquer, steel, bright, dark):
    p = C.link(bpy.data.objects.new('Pen', None), parent)
    # along +Z from the tip
    turned('PenPoint', [(0, 0), (0.32, 0.05), (0.42, 0.5), (0.55, 2.2), (1.05, 2.5), (1.15, 3.2), (3.35, 13.4), (3.6, 13.9), (3.6, 14.6), (0, 14.6)], p, bright)
    knurled('PenGrip', 4.15, 14.8, 40.0, 44, 0.26, p, steel)
    turned('PenGripCore', [(0, 14.5), (3.95, 14.5), (4.05, 14.8), (3.7, 15.2), (3.7, 39.6), (4.3, 40.0), (4.45, 40.4), (4.45, 41.6), (0, 41.6)], p, bright)
    turned('PenBarrel', [(0, 41.7), (4.25, 41.7), (4.42, 41.95), (4.55, 52), (4.6, 70), (4.55, 82), (4.45, 86.2), (4.3, 86.5), (0, 86.5)], p, lacquer, 128)
    turned('PenRing', [(0, 86.5), (4.55, 86.5), (4.7, 86.75), (4.7, 88.4), (4.55, 88.65), (0, 88.65)], p, bright)
    turned('PenEnd', [(0, 88.6), (4.4, 88.6), (4.42, 89), (4.2, 98.5), (3.95, 99.4), (3.3, 99.7), (0, 99.7)], p, lacquer, 128)
    turned('PenButton', [(0, 99.6), (2.35, 99.6), (2.35, 103.4), (2.1, 104.2), (1.4, 104.6), (0, 104.7)], p, bright)
    # The clip: a strip of spring steel that leaves the cap, bends, and comes back to the barrel.
    z = np.linspace(0, 1, 40)
    zz = 96.5 - z * 36
    out = 4.25 + 2.0 * np.clip(z / 0.10, 0, 1) ** 0.5 - 1.05 * np.clip((z - 0.12) / 0.75, 0, 1) + 0.95 * np.clip((z - 0.93) / 0.07, 0, 1) ** 2
    wide = 1.75 - 0.55 * z
    wide = np.where(z > 0.95, wide * np.sqrt(np.clip(1 - ((z - 0.95) / 0.052) ** 2, 0.02, 1)), wide)
    across = np.linspace(-1, 1, 9)
    P = np.stack([np.stack([w * across, o - 0.16 * across ** 2, np.full(9, h)], -1) for w, o, h in zip(wide, out, zz)])
    clip = grid_mesh('PenClip', P, p, [bright])
    so = clip.modifiers.new('Thick', 'SOLIDIFY')
    so.thickness, so.offset = 0.62 * MM, 1
    C.bevel(clip, 0.16 * MM, 2, 40)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.95 * MM)
    ball = C.mesh_object('PenClipBall', bm, p)
    ball.location = Vector((0, 4.95, 62.6)) * MM
    ball.data.materials.append(bright)
    return p


def build(scene):
    root = C.link(bpy.data.objects.new('Planner', None))
    paper, today_paper = leaf_mat('Paper', CREAM), leaf_mat('PaperToday', CREAM)
    ghost = tint_mat('Ghost', (0.76, 0.81, 0.95))
    leaves = [paper_mat('Leaves%d' % i, c, uv=False, through=0) for i, c in enumerate(((0.88, 0.86, 0.80), (0.80, 0.765, 0.69), (0.66, 0.615, 0.53), (0.90, 0.885, 0.84)))]
    scraps = paper_mat('Scraps', (0.93, 0.915, 0.875), uv=False, through=0.12)
    board = paper_mat('Board', (0.33, 0.25, 0.17), uv=False, through=0)
    ink = C.principled('Ink', (0.013, 0.014, 0.018), 0.55)
    blue = C.principled('InkBlue', (0.012, 0.055, 0.56), 0.48)
    grey = C.principled('InkGrey', (0.42, 0.43, 0.46), 0.7)
    red = C.principled('InkRed', (0.76, 0.055, 0.03), 0.5)
    green = C.principled('InkGreen', (0.01, 0.30, 0.15), 0.5)
    penink = C.principled('PenInk', (0.02, 0.05, 0.42), 0.32)
    for m in (ink, blue, grey, red, green):
        bsdf_of(m).inputs['Roughness'].default_value, bsdf_of(m).inputs['Specular IOR Level'].default_value = 0.85, 0.2
        bsdf_of(m).inputs['Specular IOR Level'].default_value = 0.08
    inks = [ink, blue, grey, red, green, penink]
    today_inks = [m.copy() for m in inks]
    ACT['paper'], ACT['inks'] = today_paper, [(m, tuple(bsdf_of(m).inputs['Base Color'].default_value)[:3]) for m in today_inks]
    steel = powder_mat('Powder', (0.020, 0.022, 0.027))
    alu = brushed_mat('Brushed', (0.36, 0.365, 0.38), 0.30, (0.012, 1, 1), 2200, 0.34)
    edge = C.principled('AluEdge', (0.83, 0.835, 0.84), 0.13, 1.0)
    bright = C.principled('Bright', (0.72, 0.725, 0.735), 0.11, 1.0)
    C.roughness_breakup(bright, scale=300, amount=0.04)
    satin = C.principled('Satin', (0.44, 0.445, 0.46), 0.25, 1.0)
    rubber = C.principled('Rubber', (0.022, 0.022, 0.023), 0.75)
    dark = C.principled('Dark', (0.01, 0.01, 0.01), 0.6)
    lacquer = C.principled('Lacquer', (0.012, 0.045, 0.36), 0.30, 0.35, Coat_Weight=1.0, Coat_Roughness=0.035)
    flags = [C.principled('Flag' + n, c, 0.42, Specular_IOR_Level=0.3)
             for n, c in (('Blue', (0.008, 0.05, 0.55)), ('Red', (0.72, 0.025, 0.018)), ('Green', (0.004, 0.24, 0.11)))]

    # The easel: two folded plates. One carries the block, the other is foot, pen tray and strut in one.
    cy, cz = math.sin(LEAN), math.cos(LEAN)

    def up(a, b):          # a: into the block, b: up it -> (y, z)
        return (FOOT.y + a * cz + b * cy, FOOT.z - a * cy + b * cz)
    back = DEPTH + 2.6
    folded('Rest', [up(-5.2, -2.2), up(back, -2.2), up(back, 147)], [2.6], 114, 2.0, 2.5, 9.0, root, steel)
    top = up(back + 2.1, 100)
    tail = (74.0, 3.4)
    folded('Foot', [(TRAY, 11.0), (TRAY - 2.7, 3.4), tail, up(back + 2.05, 103), up(back + 2.05, 122)], [4.2, 5.0, 6.0], 114, 2.0, 3.0, 9.0, root, steel)
    for sx in (-1, 1):       # rivets that join them, seen from behind
        for b in (109, 116):
            o = turned('Rivet', [(0, 0), (2.2, 0), (2.1, 0.5), (1.5, 1.05), (0, 1.3)], root, satin, 32)
            y, z = up(back + 3.05, b)
            o.matrix_world = Matrix.Translation(Vector((sx * 34, y, z)) * MM) @ Matrix.Rotation(-math.pi / 2 - LEAN, 4, 'X')
        for y in (TRAY + 7, 66):
            o = turned('Pad', [(0, 0), (4.8, 0), (5.2, 0.4), (5.2, 2.5), (0, 2.5)], root, rubber, 48)
            o.location = Vector((sx * 49, y, 0)) * MM

    # Everything on the rest leans with it.
    lean = C.link(bpy.data.objects.new('Lean', None), root)
    lean.location = FOOT * MM
    lean.rotation_euler = (-LEAN, 0, 0)
    leaf_stack(lean, leaves)
    box('Backing', (W + 0.6, 1.5, H - 1), (0, DEPTH + 0.8, (H - 1) / 2), lean, board, 0.15, 2)
    rng = [(0.35, None), (0.8, (-31, 6, 2.2)), (1.1, None), (1.7, (22, 10, 1.9)), (2.0, None), (2.5, (43, 8, 2.0)), (3.1, (-12, 16, 1.2))]
    for k, (drop, bite) in enumerate(rng):
        stub(lean, scraps, k, -0.18 - 0.24 * k, 3 + k, drop, 1.15, bite)
    stub(lean, scraps, 9, 0.02, 16, 0, 1.0)       # today's own
    stub(lean, scraps, 10, 0.36, 17)      # and tomorrow's

    # The clamp: a brushed bar with bright chamfers, drawn down by two knurled screws.
    zc = H - 4.5
    box('Clamp', (W + 9, DEPTH + 5.2, 14), (0, DEPTH / 2 - 0.2, zc), lean, alu, 1.1, 2, edge)
    for sx in (-1, 1):
        s = C.link(bpy.data.objects.new('Screw', None), lean)
        s.matrix_local = Matrix.Translation(Vector((sx * 39, -2.8, zc)) * MM) @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Rotation(0.4 * sx, 4, 'Z')
        turned('Washer', [(0, 0), (4.9, 0), (4.9, 0.45), (4.7, 0.65), (0, 0.65)], s, bright, 64)
        knurled('ScrewGrip', 4.3, 0.9, 5.0, 36, 0.30, s, satin)
        turned('ScrewCore', [(0, 0.6), (3.6, 0.6), (4.05, 0.95), (3.8, 1.3), (3.8, 4.7), (4.12, 5.0), (3.75, 5.5), (3.1, 5.62), (2.7, 5.45), (0, 5.35)], s, bright, 64)
        box('Slot', (6.9, 0.8, 0.8), (0, 0, 5.32), s, dark, 0.1, 2)

    for k, (y, z, m) in enumerate(((3.1, 88, flags[0]), (6.4, 73, flags[1]), (9.6, 58, flags[2]))):
        flag(lean, m, flags[0], y, z, k + 1)

    # Two days: the one that is done, and the next.
    today = page('Monday', '16', [('8:30', 'COMP 3415', 'Lab 4', BLUE), ('11:00', 'ECON 2010', 'Quiz 2', RED), ('14:30', 'MATH 1300', 'p. 84', GREEN), ('19:00', 'COMP 3415', 'A3', BLUE)], 4)
    tomorrow = page('Tuesday', '17', [('9:00', 'ECON 2010', 'Ch. 7', RED), ('12:30', 'COMP 3415', 'A3', BLUE), ('16:00', 'MATH 1300', 'Quiz 5', GREEN), ('20:00', 'ECON 2010', 'p. 112', RED)], 0)
    ACT['next'] = Sheet('Tomorrow', root, paper, inks, tomorrow, 17)
    ACT['top'] = Sheet('Today', root, today_paper, today_inks, today, 16, ghost)

    # The tick that is drawn when the sheet has gone.
    line = tick_line(4)
    me = bpy.data.meshes.new('Tick')
    n = len(line)
    me.from_pydata([(0, 0, 0)] * (2 * n), [], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])
    me.materials.append(penink)
    tick = C.link(bpy.data.objects.new('Tick', me), root)
    tick.visible_shadow = False
    ACT['tick'], ACT['line'] = tick, line

    p = pen(root, lacquer, satin, bright, dark)
    # It lies in the tray, against the front lip, clip up.
    p.matrix_world = Matrix.Translation(Vector((-52.5, TRAY + 4.6 + 2.6, 4.45 + 4.6)) * MM) @ Matrix.Rotation(math.radians(1.2), 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y') @ Matrix.Rotation(math.radians(140), 4, 'Z')
    # It turns about the middle of its place on the desk, the fallen sheet's included: this unseen mark, as far in front as the sheet comes to lie,
    # puts the axis there, and is gone once the axis stands.
    me = bpy.data.meshes.new('Mark')
    me.from_pydata([(0, MARK * MM, 0), (0.001, MARK * MM, 0), (0, MARK * MM, 0.001)], [], [(0, 1, 2)])
    ACT['mark'] = C.link(bpy.data.objects.new('Mark', me), root)
    act(0)
    return root


def act(t):
    ACT['mark'].hide_render = 'Pivot' in bpy.data.objects
    top, nxt = ACT['top'], ACT['next']
    st, free = sheet_at(t)
    air = part(t, FREE, 1)
    lean = ease(part(t, 0.70, 0.93)) + 0.10 * math.sin(math.pi * part(t, 0.90, 1.0))
    # In the air the corner that was torn last trails behind, bent back the other way.
    trail = -1.25 * math.sin(math.pi * part(t, 0.40, 0.86)) ** 1.5
    top.pose(st, 0.0 if free else 0.02, floor=free, curls=[(*REST[:3], REST[3] * lean), (math.radians(48), 12, 60, trail),
                                                                    (math.radians(-48), 44, 26, 0.62 * ease(part(t, 0.62, 0.90)))],
             twist=16 * math.sin(math.pi * air) * math.cos(2.6 * math.pi * air), size=1 + (SMALL - 1) * ease(part(t, 0.42, 0.85)))
    # Lying down it faces the light more squarely than on the block: it gives back that much less of it, and stays the same paper.
    down = ease(part(t, FREE, 0.86))
    nodes = ACT['paper'].node_tree.nodes
    nodes['Dim'].outputs[0].default_value = 1 - DIM * down
    nodes['Through'].inputs[0].default_value = 0.13 + 0.25 * ease(part(t, 0.02, 0.22)) - 0.10 * ease(part(t, 0.75, 1.0))
    nodes['Thin'].outputs[0].default_value = 0.62 * ease(part(t, 0.36, 0.56)) * (1 - ease(part(t, 0.70, 0.95)))
    for m, c in ACT['inks']:
        bsdf_of(m).inputs['Base Color'].default_value = (*[v * (1 - 1.5 * DIM * down) for v in c], 1)
    # The next sheet is drawn up a little by the one that leaves it, then falls back.
    puff = math.exp(-((t - 0.40) / 0.07) ** 2) - 0.35 * math.exp(-((t - 0.56) / 0.06) ** 2)
    nxt.pose(peel(REACH - 34, 0.30 + 0.30 * puff + 0.16 * ease(part(t, 0.3, 0.7)), 52, CORNER), 0.52)
    k = part(t, 0.84, 0.985)
    k = ease(k) * 0.6 + k * 0.4
    line, tick = ACT['line'], ACT['tick']
    tick.hide_render = k <= 0
    n = len(line)
    done = k * (n - 1)
    a, b = [], []
    for i in range(n):
        j = min(i, done)
        lo = int(min(j, n - 2))
        u = j - lo
        x, y, w = (line[lo][m] + (line[lo + 1][m] - line[lo][m]) * u for m in range(3))
        dx, dy = line[lo + 1][0] - line[lo][0], line[lo + 1][1] - line[lo][1]
        L = math.hypot(dx, dy)
        for s, to in ((-1, a), (1, b)):
            P, N = nxt.at(BOXX + x - dy / L * w * s, ROWS[0] + 0.5 + y + dx / L * w * s)
            to.append((P + N * 0.045) * MM)
    tick.data.vertices.foreach_set('co', np.array(a + b, dtype=np.float32).ravel())
    tick.data.update()


# ---------------------------------------------------------------- light

def paper_edge(sides):
    """The shadow thins out toward the edges of the picture, and is gone before it reaches them. sides: (axis, where it starts, where it is gone)."""
    mat = bpy.data.materials['MatCatcher']
    mat.cycles.emission_sampling = 'NONE'
    nt, bs = mat.node_tree, bsdf_of(mat)
    N, L = nt.nodes.new, nt.links.new
    sep = N('ShaderNodeSeparateXYZ')
    L(N('ShaderNodeTexCoord').outputs['Window'], sep.inputs[0])
    left = None
    for axis, at, gone in sides:
        edge = N('ShaderNodeMapRange')
        edge.interpolation_type = 'SMOOTHERSTEP'
        for k, v in (('From Min', at), ('From Max', gone), ('To Min', 1.0), ('To Max', 0.004)):
            edge.inputs[k].default_value = v
        L(sep.outputs[axis], edge.inputs['Value'])
        if left:
            both = N('ShaderNodeMath')
            both.operation = 'MULTIPLY'
            L(left, both.inputs[0]); L(edge.outputs['Result'], both.inputs[1])
            left = both.outputs[0]
        else:
            left = edge.outputs['Result']
    # The paper gets as much light of its own as dilutes the shadow to what is left of it.
    div, less = N('ShaderNodeMath'), N('ShaderNodeMath')
    div.operation, less.operation = 'DIVIDE', 'SUBTRACT'
    div.inputs[0].default_value = less.inputs[1].default_value = 1.0
    L(left, div.inputs[1]); L(div.outputs[0], less.inputs[0])
    bs.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    L(less.outputs[0], bs.inputs['Emission Strength'])


def lights(scene, r):
    paper_edge((('X', 0.78, 0.985), ('X', 0.14, 0.015), ('Y', 0.12, 0.012)))
    key, mid = bpy.data.objects['Key'], Vector((0, 0.01, 0.06))
    key.location = mid + Vector((-3.3, -5.0, 7.6)) * r       # higher than for the others: a shorter shadow
    key.rotation_euler = (mid - key.location).to_track_quat('-Z', 'Y').to_euler()


def check():
    """Does the loose sheet pass through anything? How far it stays from the block, the pen, its clip and the lip of the tray, in mm."""
    for i in range(14, 31):
        act(i / 30)
        P = ACT['top'].where[0].reshape(-1, 3)
        face = (P - np.array(FOOT)) @ np.array(PAD @ Vector((0, 0, 1)))
        on = lambda y0, y1, x0=-56, x1=56: P[(P[:, 1] > y0) & (P[:, 1] < y1) & (P[:, 0] > x0) & (P[:, 0] < x1)][:, 2]
        low = lambda z, top: round(float(z.min() - top), 1) if len(z) else '-'
        print('[f] near', i, 'block', round(float(face.min()), 1), 'lip', low(on(TRAY - 4, TRAY + 1), 12.2), 'pen', low(on(TRAY + 5, TRAY + 9), 13.7),
              'clip', low(on(TRAY + 1, TRAY + 6, 2, 46), 13.5), 'desk', round(float(P[:, 2].min()), 2), 'front', round(float(P[:, 1].min())), 'top', round(float(P[:, 2].max())))
