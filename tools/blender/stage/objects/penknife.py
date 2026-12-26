"""ThePMUI: a pocket multitool in ink-violet lacquer, one tool for everything. It stands on its round end and its corkscrew, like a
picture on its easel leg. Pressed, the corkscrew levers it a little higher while the tools fan out one after another; the scissors land last, and snip.

The knife is built flat, in millimetres: x along the handle, y toward the side the tools open to, z toward the viewer.
A tool is built from its pivot: u along the tool, v from its cutting side to its back (the back shows when it is folded).
"""
import math
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, part

CAMERA = dict(yaw=-14, pitch=16, lens=90)
MM = 0.001
CORE, R_LINER, R_SCALE = 35.0, 12.75, 12.45      # the handle is a stadium: a line of 2 x CORE, and a radius around it
SCALE_H, LINER, LAYER = 3.9, 0.7, 2.8
PIVOT_Y = 1.4
TANG = 9.3       # the round heel of every tool
SPINE = 12.4     # and the height of every folded back over its pivot
CORK_AT = (0.0, -9.35)
CORK_LEN = 37.5
WINDOW, LOBE = 9.0, -32      # how bright the windows in the lacquer are, and where round the front the steel's light is fullest


def layer(i):
    """The middle of tool layer i, 0 in front."""
    return (4 * LAYER + 5 * LINER) / 2 - LINER - LAYER / 2 - i * (LAYER + LINER)


def smooth(x, a, b):
    return ease(part(x, a, b))


# ---------------------------------------------------------------- materials

def nodes(mat):
    nt = mat.node_tree
    return nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')


def steel(name, color=(0.70, 0.71, 0.73), rough=0.2, streak=(90, 4200, 90), amount=0.09, bump=0.05, edge=0.14, cloudy=1.0):
    """Ground steel: fine lines one way, a slow cloudiness over them, and edges that are never quite sharp."""
    mat = C.principled(name, color, rough, 1.0)
    nt, bsdf = nodes(mat)
    new, tie = nt.nodes.new, nt.links.new
    coord, turn = new('ShaderNodeTexCoord'), new('ShaderNodeMapping')
    turn.inputs['Scale'].default_value = streak
    lines, cloud = new('ShaderNodeTexNoise'), new('ShaderNodeTexNoise')
    lines.inputs['Scale'].default_value, lines.inputs['Detail'].default_value = 1.0, 5
    cloud.inputs['Scale'].default_value, cloud.inputs['Detail'].default_value = 130, 3
    tie(coord.outputs['Object'], turn.inputs[0])
    tie(turn.outputs[0], lines.inputs['Vector'])
    tie(coord.outputs['Object'], cloud.inputs['Vector'])
    a, b = new('ShaderNodeMapRange'), new('ShaderNodeMapRange')
    a.inputs['From Min'].default_value, a.inputs['From Max'].default_value = 0.3, 0.7
    a.inputs['To Min'].default_value, a.inputs['To Max'].default_value = max(0.03, rough - amount), rough + amount
    b.inputs['From Min'].default_value, b.inputs['From Max'].default_value = 0.35, 0.7
    b.inputs['To Min'].default_value, b.inputs['To Max'].default_value = -0.02 * cloudy, 0.05 * cloudy
    tie(lines.outputs[0], a.inputs[0])
    tie(cloud.outputs[0], b.inputs[0])
    add = new('ShaderNodeMath')
    tie(a.outputs[0], add.inputs[0])
    tie(b.outputs[0], add.inputs[1])
    tie(add.outputs[0], bsdf.inputs['Roughness'])
    bev, bmp = new('ShaderNodeBevel'), new('ShaderNodeBump')
    bev.samples = 6
    bev.inputs['Radius'].default_value = edge * MM
    bmp.inputs['Strength'].default_value, bmp.inputs['Distance'].default_value = bump, 0.02 * MM
    tie(lines.outputs[0], bmp.inputs['Height'])
    if edge:
        tie(bev.outputs[0], bmp.inputs['Normal'])
    tie(bmp.outputs[0], bsdf.inputs['Normal'])
    return mat


def materials():
    m = {
        'flat': steel('SteelFlat', (0.72, 0.73, 0.75), 0.2, (110, 6500, 110), 0.05, 0.04, cloudy=0),
        'grind': steel('SteelGrind', (0.80, 0.81, 0.83), 0.15, (4600, 90, 90), 0.025, 0.016, 0.05, cloudy=0),
        'edge': steel('SteelEdge', (0.93, 0.94, 0.95), 0.07, amount=0.02, bump=0.0, edge=0, cloudy=0),
        'nick': steel('SteelNick', (0.6, 0.61, 0.63), 0.24, (110, 3800, 110), 0.06, 0.04, 0.08),
        'liner': steel('SteelLiner', (0.80, 0.81, 0.83), 0.13, (60, 60, 9000), 0.05, 0.03),
        'spring': steel('SteelSpring', (0.62, 0.63, 0.65), 0.25, (60, 60, 7000), 0.08, 0.05),
        'wire': steel('SteelWire', (0.68, 0.69, 0.71), 0.29, (150, 150, 150), 0.02, 0.0, 0),
        'spark': steel('SteelSpark', (0.90, 0.91, 0.93), 0.11, (3600, 140, 140), 0.04, 0.03, 0.03, cloudy=0),
        'brass': steel('Brass', (0.86, 0.60, 0.24), 0.17, (900, 900, 900), 0.06, 0.02, 0.08),
        'etch': C.principled('Etch', (0.10, 0.10, 0.12), 0.55, 0.6),
        'bed': C.principled('Bed', (0.004, 0.002, 0.012), 0.45),
        'lens': C.principled('Lens', (0.97, 1.0, 0.99), 0.0, Transmission_Weight=1.0, IOR=1.8),
    }
    scale = C.principled('Scale', (0.03, 0.012, 0.2), 0.34, Coat_Weight=1.0, Coat_Roughness=0.008, Coat_IOR=1.62, Specular_IOR_Level=0.05)
    nt, bsdf = nodes(scale)
    new, tie = nt.nodes.new, nt.links.new
    coord, cloud, ramp = new('ShaderNodeTexCoord'), new('ShaderNodeTexNoise'), new('ShaderNodeValToRGB')
    cloud.inputs['Scale'].default_value, cloud.inputs['Detail'].default_value = 60, 4
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.75
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (0.016, 0.005, 0.125, 1), (0.027, 0.009, 0.19, 1)
    tie(coord.outputs['Object'], cloud.inputs['Vector'])
    tie(cloud.outputs[0], ramp.inputs[0])
    tie(ramp.outputs[0], bsdf.inputs['Base Color'])
    m['scale'] = scale
    return m


# ---------------------------------------------------------------- shapes

def fillet(points, step=8):
    """A polygon of (x, y, radius) with its corners rounded; step is degrees per piece of arc."""
    out, n = [], len(points)
    for i in range(n):
        p = Vector(points[i][:2])
        r = points[i][2] if len(points[i]) > 2 else 0
        a, b = Vector(points[i - 1][:2]) - p, Vector(points[(i + 1) % n][:2]) - p
        la, lb = a.length, b.length
        a, b = a / la, b / lb
        ang = math.acos(clamp(a.dot(b), -1, 1))
        if r <= 0 or ang > math.pi - 0.01:
            out.append(p)
            continue
        cut = min(r / math.tan(ang / 2), la * 0.499, lb * 0.499)
        r = cut * math.tan(ang / 2)
        centre = p + (a + b).normalized() * (r / math.sin(ang / 2))
        s, e = p + a * cut - centre, p + b * cut - centre
        sweep = math.atan2(s.x * e.y - s.y * e.x, s.dot(e))
        k = max(2, int(abs(math.degrees(sweep)) / step))
        for j in range(k + 1):
            c, d = math.cos(sweep * j / k), math.sin(sweep * j / k)
            out.append(centre + Vector((s.x * c - s.y * d, s.x * d + s.y * c)))
    return out


def circle(cx, cy, r, n=72):
    return [Vector((cx + r * math.cos(math.tau * i / n), cy + r * math.sin(math.tau * i / n))) for i in range(n)]


def bake(ob):
    """The object with its modifiers (or its curve) made into one plain mesh."""
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    mats = [s.material for s in ob.material_slots]
    name, parent, basis = ob.name, ob.parent, ob.matrix_basis.copy()
    bpy.data.objects.remove(ob)
    new = bpy.data.objects.new(name, me)
    which = [p.material_index for p in me.polygons]
    me.materials.clear()      # this forgets which face has which
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', which)
    C.link(new, parent)
    new.matrix_basis = basis
    return new


def shade(ob, angle=26, flat=False):
    me = ob.data
    if flat:        # one face to one plane, so that it stays a plane in the light
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.4), verts=bm.verts, edges=bm.edges, delimit={'MATERIAL'})
        bm.to_mesh(me)
        bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(angle))
    w = ob.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
    w.keep_sharp, w.weight = True, 100
    return ob


def plate(name, outline, thick, mat, parent, holes=(), soft=0.18, z=0.0, flip=1, cuts=()):
    """A flat part cut from sheet: an outline with holes, its edges rounded over by `soft`."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.fill_mode = '2D', 'BOTH'
    for loop in (outline, *holes):
        sp = cu.splines.new('POLY')
        sp.points.add(len(loop) - 1)
        for pt, p in zip(sp.points, loop):
            pt.co = (p[0] * MM, p[1] * flip * MM, 0, 1)
        sp.use_cyclic_u = True
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = (thick / 2 - soft) * MM, soft * MM, 2, -soft * MM
    ob = C.link(bpy.data.objects.new(name, cu), parent)
    cu.materials.append(mat)
    ob = bake(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.location.z = z * MM
    for c in cuts:
        ob = cut(ob, c)
    return shade(ob, flat=True)


def cut(ob, cutter):
    m = ob.modifiers.new('Cut', 'BOOLEAN')
    m.operation, m.object, m.solver, m.material_mode = 'DIFFERENCE', cutter, 'MANIFOLD', 'TRANSFER'
    bpy.context.view_layer.update()
    ob = bake(ob)
    for f in cutter.data.materials:
        if f and f.name not in [x.name for x in ob.data.materials if x]:
            ob.data.materials.append(f)
    bpy.data.objects.remove(cutter)
    return ob


def loft(name, rows, mats, mat, parent, close=True):
    """Rows of (x, y, z) in mm, joined; mats is the material of each strip."""
    bm = bmesh.new()
    vs = [[bm.verts.new((x * MM, y * MM, z * MM)) for x, y, z in row] for row in rows]
    n = len(rows[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n if close else n - 1):
            f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
            f.material_index = mats[i] if mats else 0
    if close:
        bm.faces.new(vs[0][::-1])
        bm.faces.new(vs[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    for m in mat:
        ob.data.materials.append(m)
    return ob


def nick(u, v, length, height, top, parent, flip, mat, deep=0.75):
    """The cutter of a nail nick: a half moon, deepest along its straight side, which is toward the tool's back."""
    n, rows = 40, []
    for i in range(n + 1):
        s = -1 + 2 * i / n
        h = (1 - s * s) ** 0.62 * height + 1e-3
        x = u + s * length / 2
        rows.append([(x, (v - h) * flip, top + 0.03), (x, v * flip, top - deep * h / height), (x, v * flip, top + 0.03)])
    return loft('Nick', rows, None, [mat], parent)


def wedge(p, q, width, side, z0, z1, parent, flip, mat):
    """The cutter of a ground facet along the line p to q: from z0 at `width` in from the line down to z1 on it (z1 past the sheet's face)."""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    n = Vector((-d.y, d.x)) * side
    s = 1 if z0 > 0 else -1
    rows = []
    for e in (p, q):
        a, b = e + n * width, e - n * 3
        k = (z0 - z1) / width
        rows.append([(a.x, a.y * flip, z0), (b.x, b.y * flip, z1 - k * 3), (b.x, b.y * flip, z0 + s * 3), (a.x, a.y * flip, z0 + s * 3)])
    return loft('Wedge', rows, None, [mat], parent)


# ---------------------------------------------------------------- the handle

def stadium(r, n=48, m=40):
    pts = [(CORE + r * math.cos(a), r * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, n)]
    pts += [(CORE * (1 - 2 * i / m), r) for i in range(1, m)]
    pts += [(-CORE + r * math.cos(a), r * math.sin(a)) for a in np.linspace(math.pi / 2, 3 * math.pi / 2, n)]
    pts += [(-CORE * (1 - 2 * i / m), -r) for i in range(1, m)]
    return pts


def dome(rho):
    """How high a scale stands over its liner, at rho from the middle line: crowned all the way across, and rolled over at the rim."""
    q = min(rho / R_SCALE, 1.0)
    return 0.9 + 1.0 * (1 - q * q) + (SCALE_H - 1.9) * (1 - q ** 4.2) ** 0.52


def scale(name, parent, m, side):
    z0 = side * (4 * LAYER + 5 * LINER) / 2
    rhos = R_SCALE * (1 - np.linspace(0, 1, 60) ** 2.2)
    rows = [[(x, y, z0) for x, y in stadium(R_SCALE - 0.12, 64, 60)], [(x, y, z0 + side * 0.12) for x, y in stadium(R_SCALE, 64, 60)]]
    for rho in rhos:
        rows.append([(x, y, z0 + side * dome(rho)) for x, y in stadium(rho, 64, 60)])
    bm = bmesh.new()
    vs = [[bm.verts.new(Vector(p) * MM) for p in row] for row in rows]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a)):
            bm.faces.new((a[i], a[(i + 1) % len(a)], b[(i + 1) % len(a)], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    ob.data.materials.append(m['scale'])
    return ob


def spark(parent, m, cx, cy, size):
    """The maker's mark: a four-pointed spark of steel let into the scale, cut in eight facets that meet in ridges, with a polished chamfer round it."""
    z0 = (4 * LAYER + 5 * LINER) / 2
    n, p = 720, 0.56
    ring = []
    for i in range(n):
        a = math.tau * i / n
        ring.append((math.cos(a), math.sin(a), size / (abs(math.cos(a)) ** p + abs(math.sin(a)) ** p) ** (1 / p)))      # a superellipse with p < 1

    def solid(name, rows, mats, mat):
        bm = bmesh.new()
        vs = [[bm.verts.new(Vector((cx + x, cy + y, z0 + dome(abs(y)) + h)) * MM) for x, y, h in row] for row in rows]
        for a, b, k in zip(vs, vs[1:], mats):
            for i in range(n):
                f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
                f.material_index = k
        for j in range(3, len(vs) - 1):      # the ridges and the valleys stay crisp
            for i in range(0, n, n // 8):
                e = bm.edges.get((vs[j][i], vs[j + 1][i]))
                if e:
                    e.smooth = False
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = C.mesh_object(name, bm, parent)
        for x in mat:
            ob.data.materials.append(x)
        keep = [e.use_edge_sharp for e in ob.data.edges]
        sides = {}
        for q in ob.data.polygons:
            for k in q.edge_keys:
                sides.setdefault(k, set()).add(q.material_index)
        ob.data.edges.foreach_set('use_edge_sharp', [k or len(sides[e.key]) > 1 for k, e in zip(keep, ob.data.edges)])
        return ob

    def row(inset, lift, grow=0.0):
        out = []
        for c, s, r in ring:
            q = Vector((c * r, s * r))
            near = min(abs(q.x), abs(q.y))      # a line set in from the outline by the same width all round
            if inset > 0:
                k = max(0.0, 1 - inset / max(0.25, (r * 0.42 if near > 0.8 else 0.5 + near * 1.2)))
                k = max(k, 0.86)
                q = q * k
            if grow:
                q = q + Vector((c, s)) * grow * (1.0 + 1.6 * abs(abs(c) - abs(s)) ** 6)
            out.append((q.x, q.y, lift))
        return out
    solid('SparkBed', [row(0, -0.5, 0.17), row(0, 0.02, 0.17), [(0.0, 0.0, 0.02)] * n], [0, 0], [m['bed']])
    inner = row(0.36, 0.26)
    solid('Spark', [row(0, -0.5), row(0, 0.05), inner] + [[(x * (1 - k), y * (1 - k), 0.26 + 0.62 * k) for x, y, _ in inner] for k in np.linspace(0.05, 1, 16)],
          [0, 1] + [0] * 16, [m['spark'], m['edge']])


def rivet(name, x, y, side, parent, m):
    z = (4 * LAYER + 5 * LINER) / 2 + dome(abs(y))
    ob = C.lathe(name, [(r * MM, h * MM) for r, h in [(0, 0.62), (0.7, 0.60), (1.3, 0.50), (1.75, 0.32), (1.95, 0.12), (1.98, 0.0), (2.0, -0.02),
                                                      (2.15, -0.02), (2.2, 0.10), (2.45, 0.13), (2.62, 0.06), (2.68, -0.05), (2.68, -0.9), (0, -0.9)]], 72, parent)
    ob.data.materials.append(m['brass'])
    ob.location = (x * MM, y * MM, side * z * MM)
    if side < 0:
        ob.rotation_euler.x = math.pi
    return shade(ob, 40)


# How far each folding tool opens: name, layer, on the right pivot, at rest, at the end (degrees from folded)
TOOLS = dict(Blade=(0, True, 100, 153), Small=(1, False, 48, 76), Opener=(1, True, 0, 84), Scissors=(2, True, 0, 119), Saw=(3, True, 0, 56), Lens=(3, False, 0, 131))


def handle(body, m):
    top = (4 * LAYER + 5 * LINER) / 2
    arc = lambda a, b, cx, cy, r, n=40: [Vector((cx + r * math.cos(t), cy + r * math.sin(t))) for t in np.linspace(math.radians(a), math.radians(b), n)]
    for i in range(5):
        out = [Vector(p) for p in stadium(R_LINER)]
        if i == 2:      # the middle liner makes room for the corkscrew
            r = R_LINER
            out = arc(-52, 90, CORE, 0, r) + arc(90, 270, -CORE, 0, r, 70) + [Vector((-6, -r)), Vector((-5, -6.2)), Vector((40, -6.2))]
        plate(f'Liner{i}', out, LINER, m['liner'], body, z=top - LINER / 2 - i * (LINER + LAYER), soft=0.13)
    # One back spring to a layer: it runs along the bottom and up round both ends, as far as the tools' heels leave it room.
    for i in range(4):
        reach = {True: 90, False: 90}
        for at, right, _, end in TOOLS.values():
            if at == i:
                reach[right] = 180 - end - 68
        ro, ri = R_LINER - 0.16, TANG + 0.25
        a, b = reach[True], reach[False]
        deep = -139 if i in (1, 2) else -90
        out = arc(-90, a, CORE, 0, ro)
        out += arc(a, deep, CORE, PIVOT_Y, ri)
        out += [Vector((-p.x, p.y)) for p in arc(deep, b, CORE, PIVOT_Y, ri)]
        out += [Vector((-p.x, p.y)) for p in arc(b, -90, CORE, 0, ro)]
        if i in (1, 2):
            out += [Vector((-6.5, -ro)), Vector((-5.5, -6.3)), Vector((29, -6.3)), Vector((30, -ro))]
        plate(f'Spring{i}', out, LAYER - 0.03, m['spring'], body, z=layer(i), soft=0.09)
    for side in (1, -1):
        scale('ScaleFront' if side > 0 else 'ScaleBack', body, m, side)
        for x in (-CORE, CORE):
            rivet('Rivet', x, 0.0, side, body, m)
    spark(body, m, 0.0, 0.0, 9.2)


# ---------------------------------------------------------------- the tools

def crease(ob, angle=26):
    """Smooth inside each ground face, sharp where two meet."""
    me = ob.data
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(angle))
    sides = {}
    for q in me.polygons:
        flat = abs(q.normal.z) > 0.99995      # a true flat stays one plane in the light, whatever is cut into it
        for k in q.edge_keys:
            sides.setdefault(k, set()).add((q.material_index, flat))
    for e in me.edges:
        if len(sides.get(e.key, ())) > 1:
            e.use_edge_sharp = True
    return ob


def heel(u, r=TANG):
    return math.sqrt(max(0.0, r * r - u * u))


def rise(u, a, b, lo, hi):
    return lo + (hi - lo) * smooth(u, a, b)


def knife_blade(name, parent, m, flip, length, belly, tip, thick, share, notch, nail):
    """A spear-point blade: true flats, a flat grind that starts at a crisp plunge line and runs out into the spine before the point,
    and a narrow polished cutting edge along the whole belly. nail is where the nail nick is, and how long."""
    half, cr, ed, lean, fil = thick / 2, 0.3, 1.15, 2.0, 1.5
    zb = 0.30                                   # half the thickness behind the cutting edge
    uc = length * 0.72                          # where the grind meets the spine
    up = notch + 1.4                            # where the plunge line leaves the edge
    vs = lambda u: rise(u, 0, 10, heel(min(u, 5)), SPINE) if u < 10 else SPINE - (SPINE - tip) * part(u, length * 0.46, length) ** 2.1

    def ve(u):
        if u < notch:
            return max(-heel(u), -6.2) + (belly - 1.2 - max(-heel(u), -6.2)) * smooth(u, 3, notch - 0.8)
        return rise(u, notch, notch + 1.1, belly - 1.2, belly) + (tip - belly) * part(u, length * 0.50, length) ** 2.5
    tall = lambda u: vs(u) - ve(u)
    ridge = lambda u: vs(u) - cr * min(1, tall(u) / 3)
    edge = lambda u: ed * min(1, tall(u) / 6)

    def vg(u):
        k = share + (1 - share) * ease(part(u, length * 0.45, uc)) if u < uc else 1
        lo = ve(u) + edge(u)
        return lo + (ridge(u) - lo) * k
    zt = lambda u: half if u <= uc else half - (half - 0.05) * part(u, uc, length) ** 1.6
    zg = lambda u: zb * (zt(u) / half) ** 0.7

    bm = bmesh.new()
    seen = {}

    def V(u, v, z):
        z = 0.0 if u > length - 1e-5 else z      # one point at the point
        key = (round(u, 4), round(v, 4), round(z, 4) + 0.0)
        if key not in seen:
            seen[key] = bm.verts.new((u * MM, v * flip * MM, z * MM))
        return seen[key]

    def F(pts, mat):
        vv = []
        for p in pts:
            q = V(*p)
            if q not in vv:
                vv.append(q)
        if len(vv) > 2:
            bm.faces.new(vv).material_index = mat

    S = np.linspace(0, 1, 13)
    J = 10
    T = np.concatenate([np.linspace(0, 0.8, 90)[1:], 0.8 + 0.2 * np.sin(np.linspace(0, math.pi / 2, 80))[1:]])
    start = lambda s: up + lean * s ** 1.6

    def column(j, s, side):
        u0 = start(s)
        if j <= J:
            u, f = u0 + fil * j / J, math.sin(math.pi / 2 * j / J)
        else:
            t = T[j - J - 1]
            a = u0 + fil
            u, f = a + (uc - a) * t / 0.8 if t <= 0.8 else uc + (length - uc) * (t - 0.8) / 0.2, 1.0
        lo = ve(u) + edge(u)
        z = zg(u) + (zt(u) - zg(u)) * s
        return u, lo + (vg(u) - lo) * s, side * (half - (half - z) * f), f
    cols = J + 1 + len(T)
    top = [column(j, 1.0, 1)[0] for j in range(cols)]
    for side in (1, -1):
        for j in range(cols - 1):
            for a, b in zip(S, S[1:]):
                F([column(j, a, side)[:3], column(j + 1, a, side)[:3], column(j + 1, b, side)[:3], column(j, b, side)[:3]], 1)
            # the cutting edge itself
            p, q = column(j, 0.0, side), column(j + 1, 0.0, side)
            F([p[:3], q[:3], (q[0], ve(q[0]), side * half * (1 - q[3])), (p[0], ve(p[0]), side * half * (1 - p[3]))], 2)
    for j in range(J):      # and the heel of it, where the plunge has not yet come down to an edge
        p, q = column(j, 0.0, 1), column(j + 1, 0.0, 1)
        hp, hq = half * (1 - p[3]), half * (1 - q[3])
        F([(p[0], ve(p[0]), hp), (q[0], ve(q[0]), hq), (q[0], ve(q[0]), -hq), (p[0], ve(p[0]), -hp)], 2)
    back = sorted({*[u for u in top if u >= uc - 1e-6], *np.linspace(0, uc, 90)})
    back = [u for i, u in enumerate(back) if i == 0 or u - back[i - 1] > 1e-3]
    low = list(np.linspace(0, start(0), 40))
    turn = [math.radians(a) for a in np.linspace(90, 270, 50)]
    inner = [(u, ridge(u)) for u in reversed(back)] + [((TANG - cr) * math.cos(a), (TANG - cr) * math.sin(a)) for a in turn[1:-1]]
    outer = [(u, vs(u)) for u in reversed(back)] + [(TANG * math.cos(a), TANG * math.sin(a)) for a in turn[1:-1]]
    soft = lambda u: cr * (1 - part(u, start(0) - 1.5, start(0)))
    inner += [(u, ve(u) + soft(u)) for u in low]
    outer += [(u, ve(u)) for u in low]
    zs = [(zt(p[0]) if p[0] > 0 else half) for p in outer]
    drop = [min(cr, z * 0.5) * (soft(p[0]) / cr if i >= len(outer) - len(low) else 1) for i, (p, z) in enumerate(zip(outer, zs))]
    for i in range(len(outer) - 1):
        a, b, c, d = inner[i], inner[i + 1], outer[i + 1], outer[i]
        for side in (1, -1):
            F([(*a, side * zs[i]), (*b, side * zs[i + 1]), (*c, side * (zs[i + 1] - drop[i + 1])), (*d, side * (zs[i] - drop[i]))], 0)
        F([(*d, zs[i] - drop[i]), (*c, zs[i + 1] - drop[i + 1]), (*c, -(zs[i + 1] - drop[i + 1])), (*d, -(zs[i] - drop[i]))], 0)
    k = next(i for i, p in enumerate(inner) if p[0] <= uc + 1e-6)
    for side in (1, -1):
        loop = [(*p, side * half) for p in inner[k:]] + [column(0, s, side)[:3] for s in S] + [column(j, 1.0, side)[:3] for j in range(1, cols) if top[j] < uc - 1e-6]
        F(loop, 0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    loose = [e for e in bm.edges if len(e.link_faces) != 2]
    if loose:
        print('[stage] line: open edges in', name, len(loose), [tuple(round(x / MM, 2) for x in e.verts[0].co) for e in loose[:6]])
    ob = C.mesh_object(name, bm, parent)
    for x in ('flat', 'grind', 'edge', 'nick'):
        ob.data.materials.append(m[x])
    ob = cut(ob, nick(nail[0], SPINE - 1.4, nail[1], 1.9, half, parent, flip, m['nick']))
    return crease(ob)


def bar(name, parent, m, flip, us, lo, hi, thick, z, bevel=None):
    """A flat part whose outline is two lines over u, chamfered all round; bevel(u) is (width at the low side, width at the high side) of a ground edge."""
    half, rows, idx = thick / 2, [], None
    for u in us:
        a, b = lo(u), hi(u)
        w = max(b - a, 0)
        s = max(min(0.16, w * 0.3), 1e-4)
        g0, g1 = (min(g, w * 0.45) for g in (bevel(u) if bevel else (0, 0)))
        down = lambda g: half - s - (1.75 * half - s) * smooth(g, 0.4 * s, 2.5 * s)      # how deep the ground edge goes
        low = [(a + max(g0, s), half), (a, down(g0))]
        high = [(b, down(g1)), (b - max(g1, s), half)]
        rows.append([(u, v * flip, z + q) for v, q in low + [(a, -half + s * 0.5), (a + s, -half), (b - s, -half), (b, -half + s * 0.5)] + high])
    ob = loft(name, rows, [1 if bevel else 0, 0, 0, 0, 0, 0, 1 if bevel else 0, 0], [m['flat'], m['edge']], parent)
    return crease(ob, 20)


def etch(body, size, u, v, z, parent, m, turn, name='Etch'):
    ob = C.text_mesh(name, body, size * MM, C.os.path.join(C.HERE, '..', 'fonts', 'Archivo-Wide-600.ttf'), parent=parent)
    ob.location = (u * MM, v * MM, (z + 0.012) * MM)
    ob.rotation_euler.z = turn
    ob.data.materials.append(m['etch'])
    return ob


def ticks(name, marks, z, parent, m):
    bm = bmesh.new()
    for u0, v0, u1, v1 in marks:
        bm.faces.new([bm.verts.new((x * MM, y * MM, (z + 0.012) * MM)) for x, y in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])
    ob = C.mesh_object(name, bm, parent, smooth=False)
    ob.data.materials.append(m['etch'])
    return ob


def pivot(name, body, right, i):
    ob = C.link(bpy.data.objects.new(name, None), body)
    ob.location = ((CORE if right else -CORE) * MM, PIVOT_Y * MM, layer(i) * MM)
    return ob


BACK = [(3.5, 9.7, 7), (-TANG, TANG, TANG - 0.05)]      # how every back runs down to its heel
HEEL = [(-TANG, -TANG, TANG - 0.05), (4.0, -9.0, 4)]


def opener(parent, m, flip):
    t = 2.6
    out = fillet([*HEEL, (9.5, 2.6, 5), (15.0, 2.4, 1.2), (15.4, 7.0, 1.9), (21.0, 7.6, 1.7), (19.9, 1.3, 0.45), (23.6, 0.2, 2.2), (26.2, 4.2, 2.5),
                  (34.0, 4.4, 0.3), (34.0, 11.6, 0.3), (28.5, SPINE, 6), (11, SPINE, 12), *BACK], 5)
    cuts = [wedge((34.0, -12), (34.0, 22), 7.0, 1, s * t / 2, s * 0.34, parent, flip, m['grind']) for s in (1, -1)]
    cuts.append(nick(18.5, SPINE - 1.1, 8, 1.8, t / 2, parent, flip, m['nick']))
    crease(plate('Opener', out, t, m['flat'], parent, flip=flip, cuts=cuts, soft=0.2))


def saw(parent, m, flip):
    t = 2.3
    teeth, u = [], 9.5
    while u < 33.0:
        teeth += [(u, 3.4), (u + 0.95, 1.4), (u + 1.15, 1.4)]
        u += 1.75
    out = fillet([*HEEL, (8.0, 3.4, 2.5)], 5) + [Vector(p) for p in teeth] + \
        fillet([(35.0, 3.0, 0.4), (36.4, 7.0, 2.5), (32.0, SPINE, 6), (11, SPINE, 12), *BACK], 5)
    side = [wedge((7.0, 1.4), (42, 1.4), 4.6, 1, s * t / 2, s * 0.42, parent, flip, m['grind']) for s in (1, -1)]
    crease(plate('Saw', out, t, m['flat'], parent, flip=flip, cuts=side + [nick(19, SPINE - 1.1, 8.5, 1.8, t / 2, parent, flip, m['nick'])], soft=0.12))


SCREW = (27.0, 6.2)


def scissors(parent, m, flip):
    """Two halves on a brass screw, and the leaf spring that pushes them apart. The half in front turns: its lever is on the cutting side, its blade on the back's."""
    t, (sx, sy), end = 1.24, SCREW, 55.0
    zb, zf = -0.66, 0.66
    us = np.concatenate([-TANG * np.cos(np.linspace(0, math.pi / 2, 24)), np.linspace(0.4, 36, 110), end - (end - 36.2) * (1 - np.sin(np.linspace(0, math.pi / 2, 70)))])
    belly = lambda u: 0.3 + 6.1 * part(u, 36, end) ** 2.2
    lo = lambda u: -heel(u) if u < 0 else rise(u, 0, 9, -TANG, 7.6) if u < 14 else rise(u, 19, 30, 7.6, 0.3) if u < 33 else belly(u)
    hi = lambda u: heel(u) if u < 0 else rise(u, 0, 10, TANG, SPINE) if u < 20 else rise(u, 21.5, 31, SPINE, 6.3) if u < 33 else 6.3 + 0.12 * part(u, 33, end)
    bar('ScissorsFixed', parent, m, flip, us, lo, hi, t, zb, lambda u: (0, 1.1 * smooth(u, 30, 40)))
    turn = C.link(bpy.data.objects.new('ScissorsTurn', None), parent)
    turn.location = (sx * MM, sy * flip * MM, 0)
    first = 8.0
    us = np.concatenate([first + 3 * (1 - np.cos(np.linspace(0, math.pi / 2, 16))), np.linspace(11.3, 36, 90), end - (end - 36.2) * (1 - np.sin(np.linspace(0, math.pi / 2, 70)))])
    round_ = lambda u: 2.0 * (1 - math.sqrt(max(0.0, 1 - (1 - part(u, first, first + 3)) ** 2)))
    lo = lambda u: rise(u, 19, 30.5, -2.4, 6.1) + round_(u) if u < 33 else 6.1 + 0.18 * part(u, 33, end)
    hi = lambda u: rise(u, 18, 29, 1.6, SPINE) - round_(u) if u < 36 else SPINE - (SPINE - 6.3) * part(u, 36, end) ** 2.2
    bar('ScissorsArm', turn, m, flip, us - sx, lambda u: lo(u + sx) - sy, lambda u: hi(u + sx) - sy, t, zf, lambda u: (1.3 * smooth(u + sx, 30, 40), 0))
    head = C.lathe('ScissorsScrew', [(r * MM, h * MM) for r, h in [(0, 0.55), (1.5, 0.5), (2.2, 0.34), (2.5, 0.08), (2.5, -0.3), (0, -0.3)]], 64, turn)
    head.data.materials.append(m['brass'])
    head.location.z = (zf + t / 2) * MM - 0.0001
    slot = bmesh.new()
    bmesh.ops.create_cube(slot, size=1)
    bmesh.ops.scale(slot, verts=slot.verts, vec=(6 * MM, 0.6 * MM, 0.7 * MM))
    bmesh.ops.translate(slot, verts=slot.verts, vec=(0, 0, 0.62 * MM))
    bmesh.ops.rotate(slot, verts=slot.verts, matrix=Matrix.Rotation(0.6, 3, 'Z'))
    sl = C.mesh_object('Slot', slot, turn, smooth=False)
    sl.location = head.location
    sl.data.materials.append(m['brass'])
    shade(cut(head, sl), 35)
    leaf = C.link(bpy.data.objects.new('ScissorsLeaf', None), parent)
    leaf.location = (21.0 * MM, 7.0 * flip * MM, 0)
    path = [(0, 0.1), (-3.5, -0.4), (-6.5, -1.6), (-9.5, -3.2), (-11.5, -5.0)]
    fine = [Vector((np.interp(k, range(5), [p[0] for p in path]), np.interp(k, range(5), [p[1] for p in path]))) for k in np.linspace(0, 4, 41)]
    for _ in range(6):
        fine = [fine[0]] + [(a + b * 2 + c) / 4 for a, b, c in zip(fine, fine[1:], fine[2:])] + [fine[-1]]
    plate('Leaf', [p + Vector((0, 0.3)) for p in fine] + [p - Vector((0, 0.3)) for p in reversed(fine)], 1.6, m['liner'], leaf, flip=flip, z=-0.3, soft=0.1)


def magnifier(parent, m, flip):
    """A lens in a brass seat, in a steel paddle whose back runs as straight as its neighbours'."""
    t, r = 2.6, 8.7
    c = (24.6, SPINE - r)
    arc = [Vector((c[0] + r * math.cos(a), c[1] + r * math.sin(a))) for a in np.linspace(math.radians(-118), math.radians(90), 90)]
    out = fillet([*HEEL, (10.5, -2.2, 6), (arc[0].x, arc[0].y, 3)], 5) + arc[1:] + fillet([(18, SPINE, 0), (11, SPINE, 12), *BACK], 5)[0:]
    plate('Magnifier', out, t, m['flat'], parent, holes=[circle(*c, 6.95, 96)], flip=flip, soft=0.3)
    rim = C.lathe('LensRim', [(q * MM, h * MM) for q, h in [(6.4, -0.95), (6.98, -1.0), (6.98, 1.0), (6.4, 0.95), (6.4, -0.95)]], 96, parent)
    rim.location = (c[0] * MM, c[1] * flip * MM, 0)
    rim.data.materials.append(m['brass'])
    shade(rim, 40)
    ob = C.lathe('LensGlass', [(q * MM, h * MM) for q, h in [(0, 1.35)] + [(q, 1.35 - 0.85 * (q / 6.7) ** 2) for q in np.linspace(0.5, 6.7, 24)] +
                               [(q, -1.35 + 0.85 * (q / 6.7) ** 2) for q in np.linspace(6.7, 0.5, 24)] + [(0, -1.35)]], 96, parent)
    ob.location = (c[0] * MM, c[1] * flip * MM, 0)
    ob.data.materials.append(m['lens'])
    ob.data.set_sharp_from_angle(angle=math.radians(40))


def corkscrew(body, m):
    """Wire wound five times round nothing, drawn to a point, on a steel eye that turns on a pin through the liners."""
    grip = C.link(bpy.data.objects.new('CorkPivot', None), body)
    grip.location = (CORK_AT[0] * MM, CORK_AT[1] * MM, 0)
    turns, start, rad, wire = 4.62, 8.0, 2.2, 1.08
    line = [Vector((x, 0, 0)) for x in np.linspace(1.5, start - 0.3, 8)]
    n = 420
    for i in range(n + 1):
        s = i / n
        a = math.tau * turns * s
        k = rad * smooth(s, 0, 0.09)
        line.append(Vector((start + (CORK_LEN - start) * s, k * math.sin(a), k * math.cos(a))))
    rows, sides, girth = [], 20, []
    total = len(line)
    up = Vector((0, 0, 1))
    for i, p in enumerate(line):
        d = (line[min(i + 1, total - 1)] - line[max(i - 1, 0)]).normalized()
        up = (up - d * up.dot(d)).normalized()
        q = d.cross(up)
        w = wire * (1 - part(i, total * 0.86, total - 1) ** 1.6 * 0.97)
        girth.append(w)
        rows.append([tuple(p + (up * math.cos(b) + q * math.sin(b)) * w) for b in [math.tau * j / sides for j in range(sides)]])
    loft('Worm', rows, None, [m['wire']], grip)
    eye = fillet([(-3.1, -3.0, 2.9), (3.4, -2.6, 2), (8.2, -1.15, 0.5), (8.2, 1.15, 0.5), (3.4, 2.6, 2), (-3.1, 3.0, 2.9)])
    plate('CorkEye', eye, 4.4, m['flat'], grip, soft=0.5)
    pin = C.lathe('CorkPin', [(0, 3.2 * MM), (1.3 * MM, 3.2 * MM), (1.3 * MM, -3.2 * MM), (0, -3.2 * MM)], 32, grip)
    pin.data.materials.append(m['brass'])
    return [(p.x, p.y, w) for p, w in zip(line, girth)][8::4] + [(line[-1].x, line[-1].y, girth[-1])]


# ---------------------------------------------------------------- the knife, and how it moves

WORM = []


def build(scene):
    m = materials()
    root = C.link(bpy.data.objects.new('Penknife', None))
    body = C.link(bpy.data.objects.new('Body', None), root)
    handle(body, m)
    # A tool on the right pivot is folded pointing left, so its back (v) is toward -y of its own; one on the left pivot, the other way.
    at = {name: pivot('Tool' + name, body, right, i) for name, (i, right, _, _) in TOOLS.items()}
    knife_blade('LargeBlade', at['Blade'], m, -1, 67.0, -2.4, 4.6, 2.6, 0.60, 9.5, (32.5, 11.0))
    etch('ThePMUI', 2.15, 19.3, -9.4, 1.3, at['Blade'], m, 0)
    knife_blade('SmallBlade', at['Small'], m, 1, 37.0, 1.0, 7.0, 2.4, 0.56, 9.0, (17.5, 7.5))
    opener(at['Opener'], m, -1)
    scissors(at['Scissors'], m, -1)
    saw(at['Saw'], m, -1)
    magnifier(at['Lens'], m, 1)
    WORM[:] = corkscrew(body, m)
    me = bpy.data.meshes.new('Room')      # points that draw nothing: at the end they keep a margin for the open tools and their shadow
    me.from_pydata([Vector(p) * MM for p in ROOM], [], [])
    C.link(bpy.data.objects.new('Room', me), root)
    return root


# In millimetres from the paper under the knife's middle.
ROOM = [(-76, 0, 0), (64, 0, 0), (0, 0, 112)]


def rear(phi):
    """The handle's slope when the corkscrew stands phi out of the handle: the worm and the round end are both on the paper."""
    c, s = math.cos(-phi), math.sin(-phi)
    worm = [(CORK_AT[0] + x * c - y * s, CORK_AT[1] + x * s + y * c, w) for x, y, w in WORM]

    def gap(th):
        return min(x * math.sin(th) + y * math.cos(th) - w for x, y, w in worm) + CORE * math.sin(th) + R_LINER
    if gap(0) >= 0:
        return 0.0
    lo, hi = 0.0, 1.2
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) < 0 else (lo, mid)
    return hi


def throw(t, a, b, start, end, wind=0.0, over=0.05):
    """A tool goes from one angle to another: a little back first, then faster and faster, as its spring takes it, past its stop, and home."""
    s = part(t, a, b)
    back = math.sin(math.pi * part(s, 0, 0.3)) ** 2 * wind
    go = part(s, 0.10, 0.68)
    e = go ** 1.7 * (1 + 0.35 * (1 - go))
    x = part(s, 0.68, 1)
    return start + (end - start) * (e + over * math.sin(math.tau * 0.9 * x) * (1 - x) ** 1.3) - back


CORK = (61, 77)      # how far the corkscrew stands out of the handle
SLIDE = 7.0         # and how far the knife goes to the right meanwhile, to stay in the middle


def act(t):
    ob = bpy.data.objects
    d = math.radians
    phi = d(throw(t, 0.0, 0.62, *CORK, 3.5, 0.06))
    th = rear(phi)
    # The round end rolls on the paper as the knife rises.
    ex, ez = -CORE - R_LINER * th + SLIDE * smooth(t, 0, 0.62), R_LINER
    cx, cz = ex + CORE * math.cos(th), ez + CORE * math.sin(th)
    ob['Body'].matrix_basis = Matrix.Translation((cx * MM, 0, cz * MM)) @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Rotation(th, 4, 'Z')
    ob['CorkPivot'].rotation_euler.z = -phi
    when = dict(Blade=(0.0, 0.46, 8), Small=(0.12, 0.52, 6), Saw=(0.22, 0.64, 0), Opener=(0.34, 0.76, 0), Lens=(0.44, 0.86, 0), Scissors=(0.52, 1.0, 0))
    for name, (_, right, a, b) in TOOLS.items():
        t0, t1, wind = when[name]
        turned = throw(t, t0, t1, a, b, wind, 0.06 if name == 'Scissors' else 0.04)
        ob['Tool' + name].rotation_euler = (0, 0, d(180 - turned if right else turned))
    snip = part(t, 0.78, 1.0)
    gape = -d(15) * (ease(part(t, 0.62, 0.80)) - 0.85 * math.sin(math.pi * part(snip, 0.15, 0.75)) ** 2)
    ob['ScissorsTurn'].rotation_euler.z = gape
    ob['ScissorsLeaf'].rotation_euler.z = gape * 0.8
    ob['Room'].scale = [max(1e-4, smooth(t, 0, 0.8))] * 3


# ---------------------------------------------------------------- what the steel sees

def lights(scene, r):
    """Flat steel is as good as what stands in front of it: a wall of soft white around the front whose light comes and goes slowly, so that each
    ground face takes one clean gradient of its own. The lacquer gets a row of tall windows with sharp edges, which only it sees."""
    centre = bpy.data.objects['Pivot'].location
    at0 = Vector((centre.x, centre.y, 0.5 * r))
    key = bpy.data.objects['Key']      # higher than usual, for a short shadow that stays under the knife
    key.location = at0 + Vector((0.5, -3.2, 9.0)) * r
    key.rotation_euler = (at0 - key.location).to_track_quat('-Z', 'Y').to_euler()
    key.data.size = 3.4 * r

    lacquer = bpy.data.collections.new('Lacquer')
    for name in ('ScaleFront', 'ScaleBack'):
        lacquer.objects.link(bpy.data.objects[name])
    for i in range(9):
        az = math.radians(-128 + 32 * i)
        low, high, dist = 0.16 * r, 0.95 * r, 2.35 * r
        width, height = 2 * dist * math.tan(math.radians(13.5)), high - low
        place = Vector((centre.x + dist * math.sin(az), centre.y - dist * math.cos(az), (low + high) / 2))
        lamp = C.area_light(f'Window{i}', place, (centre.x, centre.y, place.z), width, WINDOW * math.pi * width * height, (1.0, 0.99, 1.0), size_y=height)
        lamp.visible_camera = lamp.visible_diffuse = lamp.visible_transmission = False
        lamp.light_linking.receiver_collection = lacquer

    def around(deg):
        return 0.5 + 0.5 * math.cos(math.tau * (deg - LOBE) / 58)
    bm = bmesh.new()
    tone = bm.verts.layers.float.new('tone')
    n, k, rad = 250, 130, 2.6 * r
    grid = []
    for j in range(k + 1):
        h = j / k
        row = []
        for i in range(n + 1):
            deg = -125 + 250 * i / n
            az = math.radians(deg)
            v = bm.verts.new((centre.x + rad * math.sin(az), centre.y - rad * math.cos(az), h * 2.6 * r - 0.0002))
            soft = (0.16 + 0.84 * around(deg)) * (1 - 0.72 * smooth(h, 0.0, 0.50))
            tube = 1.5 * smooth(h, 0.655, 0.67) * (1 - smooth(h, 0.79, 0.805))      # one long tube all round, which draws the line along the edges
            hot = 0.0       # and two small hot ones, for the glass and the points
            for at in (-54, 32):
                hot = max(hot, 3.0 * (1 - smooth(abs(deg - at), 2, 6)) * smooth(h, 0.42, 0.48) * (1 - smooth(h, 0.54, 0.60)))
            v[tone] = max(soft * (1 - smooth(h, 0.5, 0.62)), tube, hot, 0.05)
            row.append(v)
        grid.append(row)
    for a, b in zip(grid, grid[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    # The paper in front of it, as metal sees it: white with only a breath of its colour, or the steel would look like holes in the picture.
    rings = [[bm.verts.new((centre.x + q * r * math.sin(a), centre.y - q * r * math.cos(a), 0.0002)) for a in np.linspace(math.radians(-125), math.radians(125), 121)]
             for q in np.linspace(0.02, 2.6, 48)]
    for j, row in enumerate(rings):
        for i, v in enumerate(row):
            far = smooth(j / 47, 0.05, 1.0)
            v[tone] = 0.27 * (1 - far) + (0.16 + 0.84 * around(-125 + 250 * i / 120)) * far
    for a, b in zip(rings, rings[1:]):
        for i in range(120):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    ob = C.mesh_object('Wall', bm)
    mat = C.emission('MatWall', (1.0, 0.99, 0.97), 1.0)
    nt, bsdf = nodes(mat)
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'tone'
    gain = nt.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    gain.inputs[1].default_value = 1.7
    nt.links.new(at.outputs['Fac'], gain.inputs[0])
    nt.links.new(gain.outputs[0], bsdf.inputs['Emission Strength'])
    bsdf.inputs['Specular IOR Level'].default_value = 0
    C.assign(ob, mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = ob.visible_transmission = False
