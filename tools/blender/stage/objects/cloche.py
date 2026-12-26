"""Restaurant Review App: a silver cloche on a gold-lined porcelain plate, with the verdict on a low plaque in front of it: four stars and an
empty one. Pressed, the dome lifts, tips back to show its mirror and the dessert it kept, and the fifth star fills with gold."""
import math, random
import bpy, bmesh
from mathutils import Matrix, Vector
import common as C
from kit import ease, part, spring

CAMERA = dict(yaw=-6, pitch=15, lens=95)
KEY, FILL, RIM, WORLD = 0.85, 1.5, 0.0, 0.9
MM = 0.001
WELL = 10.0           # the flat floor of the plate
SEAT = WELL + 0.05    # where the dome's rim stands on it
R, TALL = 104, 92     # the dome
LIFT = 112


# ---------------------------------------------------------------- shapes (in millimetres)

def empty(name, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = C.link(bpy.data.objects.new(name, None), parent)
    ob.location, ob.rotation_euler = [v * MM for v in loc], rot
    return ob


def flowing(points, per=8):
    """A smooth line through the points of a profile (centripetal Catmull-Rom), so that nothing turned from it shows a facet."""
    p = [Vector((r, z)) for r, z in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for p0, p1, p2, p3 in zip(p, p[1:], p[2:], p[3:]):
        t0 = 0.0
        t1 = t0 + max(1e-6, (p1 - p0).length ** 0.5)
        t2 = t1 + max(1e-6, (p2 - p1).length ** 0.5)
        t3 = t2 + max(1e-6, (p3 - p2).length ** 0.5)
        for k in range(per):
            t = t1 + (t2 - t1) * k / per
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            c = (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2
            out.append((max(0.0, c.x), c.y))
    return out + [tuple(points[-1])]


def turned(name, profile, mat, parent, loc=(0, 0, 0), steps=256, flow=8):
    line = flowing(profile, flow) if flow else profile
    verts, faces, rows = [], [], []
    ring = [(math.cos(math.tau * k / steps), math.sin(math.tau * k / steps)) for k in range(steps)]
    for r, z in line:
        if r < 1e-4:
            rows.append([len(verts)] * steps)
            verts.append((0, 0, z * MM))
        else:
            rows.append(range(len(verts), len(verts) + steps))
            verts += [(r * MM * c, r * MM * s, z * MM) for c, s in ring]
    for a, b in zip(rows, rows[1:]):
        for k in range(steps):
            j = (k + 1) % steps
            face = list(dict.fromkeys((a[k], a[j], b[j], b[k])))
            if len(face) > 2:
                faces.append(face)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bpy.data.meshes.remove(me)
    ob = C.mesh_object(name, bm, parent)
    ob.location = [v * MM for v in loc]
    return C.assign(ob, mat)


def slab(name, w, h, r, depth, mat, parent, edge=0.3, seg=10):
    """A rounded card standing on its lower edge, its face toward the front."""
    bm = bmesh.new()
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h - r, 0), (-w / 2 + r, h - r, 90), (-w / 2 + r, r, 180), (w / 2 - r, r, 270)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * k / seg)), cz + r * math.sin(math.radians(a0 + 90 * k / seg))) for k in range(seg + 1)]
    f = bm.faces.new([bm.verts.new((x * MM, 0, z * MM)) for x, z in pts])
    g = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=[v for v in g['geom'] if isinstance(v, bmesh.types.BMVert)], vec=(0, depth * MM, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    return C.assign(C.bevel(ob, edge * MM, 3, 40), mat)


def bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


# ---------------------------------------------------------------- materials

def materials():
    m = {}
    m['silver'] = C.roughness_breakup(C.principled('Silver', (0.87, 0.865, 0.855), 0.03, 1.0), scale=22, amount=0.018)
    m['inside'] = C.roughness_breakup(C.principled('SilverInside', (0.84, 0.835, 0.82), 0.06, 1.0), scale=30, amount=0.02)
    m['satin'] = C.roughness_breakup(C.principled('SilverSatin', (0.80, 0.80, 0.79), 0.24, 1.0), scale=300, amount=0.05)
    m['lip'] = C.principled('SilverLip', (0.80, 0.80, 0.79), 0.20, 0.9)
    m['porcelain'] = C.roughness_breakup(C.principled('Porcelain', (0.84, 0.822, 0.785), 0.30, 0.0, Coat_Weight=1.0, Coat_Roughness=0.008, Coat_IOR=1.52,
                                                     Subsurface_Weight=0.25, Subsurface_Scale=0.004, Subsurface_Radius=(1.0, 0.8, 0.6)), scale=25, amount=0.05)
    m['gold'] = C.roughness_breakup(C.principled('Gold', (1.0, 0.70, 0.27), 0.17, 1.0, Emission_Color=(1.0, 0.55, 0.12), Emission_Strength=0.07), scale=160, amount=0.02)
    m['foil'] = C.principled('Foil', (1.0, 0.68, 0.22), 0.15, 1.0, Emission_Color=(1.0, 0.55, 0.10), Emission_Strength=0.05)
    m['rising'] = rising('FoilRising', m['foil'])
    m['shade'] = shade('SeatShade', R + 3.6, R + 11)
    m['oxide'] = C.principled('SilverBlack', (0.17, 0.17, 0.172), 0.45, 1.0)
    m['card'] = C.principled('Card', (0.008, 0.010, 0.015), 0.42, 0.0, Specular_IOR_Level=0.22)
    m['glaze'] = C.principled('Glaze', (0.36, 0.006, 0.014), 0.10, 0.0, Coat_Weight=1.0, Coat_Roughness=0.015, Subsurface_Weight=0.35, Subsurface_Scale=0.004,
                              Subsurface_Radius=(1.0, 0.15, 0.1))
    m['berry'] = C.principled('Berry', (0.60, 0.014, 0.045), 0.30, 0.0, Coat_Weight=0.35, Coat_Roughness=0.14, Subsurface_Weight=0.9, Subsurface_Scale=0.0045,
                              Subsurface_Radius=(1.0, 0.16, 0.14))
    m['hair'] = C.principled('BerryHair', (0.75, 0.42, 0.30), 0.5)
    m['cream'] = C.principled('Cream', (0.89, 0.70, 0.51), 0.36, 0.0, Subsurface_Weight=0.85, Subsurface_Scale=0.0055, Subsurface_Radius=(1.0, 0.72, 0.42), Coat_Weight=0.12, Coat_Roughness=0.25)
    m['biscuit'] = C.roughness_breakup(C.principled('Biscuit', (0.46, 0.22, 0.075), 0.85), scale=420, amount=0.1, bump=0.55)
    m['leaf'] = C.principled('Mint', (0.055, 0.24, 0.045), 0.42, 0.0, Subsurface_Weight=0.3, Subsurface_Scale=0.002, Subsurface_Radius=(0.4, 1.0, 0.2), Coat_Weight=0.25)
    return m


def shade(name, r0, r1):
    """A soft dark ring, full at the radius r0 and gone at r1. `Power` turns it up."""
    mat = C.principled(name, (0.018, 0.017, 0.016), 0.9, 0.0, Specular_IOR_Level=0.0)
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    coord, far, fade, curve, power, clear, mix = (N('ShaderNode' + k) for k in ('TexCoord', 'VectorMath', 'MapRange', 'Math', 'Math', 'BsdfTransparent', 'MixShader'))
    far.operation, curve.operation, power.operation, power.name = 'LENGTH', 'POWER', 'MULTIPLY', 'Power'
    fade.inputs['From Min'].default_value, fade.inputs['From Max'].default_value = r1 * MM, r0 * MM
    curve.inputs[1].default_value = 2.2
    L(coord.outputs['Object'], far.inputs[0]), L(far.outputs['Value'], fade.inputs['Value']), L(fade.outputs[0], curve.inputs[0]), L(curve.outputs[0], power.inputs[0])
    L(power.outputs[0], mix.inputs[0]), L(clear.outputs[0], mix.inputs[1]), L(bsdf(mat).outputs[0], mix.inputs[2]), L(mix.outputs[0], out.inputs[0])
    return mat


def rising(name, foil):
    """The gold of the fifth star, there only up to a height that `Level` gives (0 to 1): it fills its outline like a glass."""
    mat = foil.copy()
    mat.name = name
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    coord, sep, level, edge, clear, mix = (N('ShaderNode' + k) for k in ('TexCoord', 'SeparateXYZ', 'Math', 'MapRange', 'BsdfTransparent', 'MixShader'))
    level.name, level.operation = 'Level', 'SUBTRACT'
    edge.inputs['From Min'].default_value, edge.inputs['From Max'].default_value = 0.0, 0.03
    L(coord.outputs['Generated'], sep.inputs[0]), L(sep.outputs['Z'], level.inputs[1]), L(level.outputs[0], edge.inputs['Value'])
    L(edge.outputs[0], mix.inputs[0]), L(clear.outputs[0], mix.inputs[1]), L(bsdf(mat).outputs[0], mix.inputs[2]), L(mix.outputs[0], out.inputs[0])
    return mat


# ---------------------------------------------------------------- the table

def build(scene):
    random.seed(4)
    m = materials()
    root = empty('cloche', None)
    plate(root, m)
    dome(empty('DomePivot', root, (0, 0, SEAT)), m)
    sweet = empty('Dessert', root, (0, 4, WELL + 0.1))
    sweet.scale = (1.36,) * 3
    dessert(sweet, m)
    card(empty('CardPivot', root, (0, -188, 0)), m)
    return root


def surface(r):
    """The height of the plate's face: a flat floor, one shoulder, a straight flank."""
    a, b, steep = 111.0, 127.0, 0.33
    if r <= a:
        return WELL
    u = min(1.0, (r - a) / (b - a))
    return WELL + steep * ((b - a) * (u ** 3 - u ** 4 / 2) + max(0.0, r - b))


def plate(root, m):
    lip, k = 149.6, 1.55
    top = surface(lip)
    face = [(r, surface(r)) for r in [0, 30, 60, 90, 105, *(111 + 0.5 * i for i in range(33)), *(130 + 1.5 * i for i in range(13)), lip - 0.4]]
    edge = [(lip + k * math.sin(math.radians(a)), top - k + k * math.cos(math.radians(a))) for a in range(0, 151, 6)]
    under = [(140, surface(140) - 3.6), (128, surface(128) - 4.2), (118, surface(118) - 4.6), (108, 5.3), (98, 4.6), (92.5, 4.0), (91, 2.0), (90.2, 0.5), (89, 0), (86.5, 0), (85.4, 0.5), (84.6, 2.0), (83, 4.2), (78, 5.0), (40, 5.0), (0, 5.0)]
    turned('Plate', face + edge + flowing([edge[-1], *under], 6), m['porcelain'], root, steps=360, flow=0)
    # Gold on the crest of the lip, and a hairline inside it, laid on the glaze.
    turned('GoldLip', [(lip + (k + 0.07) * math.sin(math.radians(a)), top - k + (k + 0.07) * math.cos(math.radians(a))) for a in range(-14, 75, 4)], m['gold'], root, steps=360, flow=0)
    # The shade right under the dome's rim, which so bright a glaze would swallow. It goes as the dome leaves.
    turned('Seat', [(r, surface(r) + 0.04) for r in range(R - 6, R + 14)], m['shade'], root, steps=360, flow=0).visible_shadow = False
    turned('GoldHair', [(r, surface(r) + 0.05) for r in (138.6, 138.9, 139.2, 139.5)], m['gold'], root, steps=360, flow=0)


def dome(d, m):
    # Outer skin, from the crown down to the rolled rim; the mirror inside is a second skin.
    arc = [(R * math.sin(a) ** 0.94, 5 + TALL * math.cos(a) ** 0.90) for a in (math.pi / 2 * i / 90 for i in range(91))]
    skin = [(0, 5 + TALL), *arc[1:-1], (R, 5), (R, 4)]
    turned('Dome', skin, m['silver'], d, steps=320, flow=0)
    turned('DomeInside', [(max(0, r - 1.5 * min(1, r / 20)), z - 1.5) for r, z in skin[:-2]] + [(R - 1.5, 5)], m['inside'], d, steps=320, flow=0)
    # The rim, rolled over from inside to outside in one piece (not named Rim: that is a lamp of the studio's); above it a string of beads in a blackened groove.
    turned('Brim', [(R - 1.3, 10.2), (R - 1.75, 8.4), (R - 2.1, 6.0), (R - 2.1, 3.2), (R - 1.3, 1.1), (R + 0.2, 0.15), (R + 1.8, 0.0), (R + 3.9, 0.5), (R + 5.0, 1.9), (R + 4.8, 3.4), (R + 3.6, 4.5), (R + 1.8, 4.9), (R + 0.2, 5.0)],
           m['lip'], d, steps=320, flow=8)
    turned('Groove', [(R - 0.3, 4.6), (R + 0.35, 4.9), (R + 0.35, 13.9), (R - 0.3, 14.2)], m['oxide'], d, steps=320, flow=0)
    turned('Step', [(R - 0.3, 13.5), (R + 1.8, 13.6), (R + 2.7, 14.2), (R + 2.3, 15.1), (R + 0.6, 15.8), (R - 1.2, 16.6)], m['satin'], d, steps=320, flow=6)
    bead = bpy.data.meshes.new('Bead')
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=2.05 * MM)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(bead)
    bm.free()
    bead.materials.append(m['silver'])
    n = 146
    for i in range(n):
        a = math.tau * i / n
        ob = C.link(bpy.data.objects.new('Bead', bead), d)
        ob.location = ((R + 2.5) * MM * math.cos(a), (R + 2.5) * MM * math.sin(a), 9.2 * MM)
    # The knob on its stepped boss.
    top = 5 + TALL
    turned('Boss', [(24, -3.2), (24.4, -1.9), (23.4, -0.9), (20.4, -0.3), (18.6, 0.8), (17.8, 2.2), (15.8, 2.9), (13.4, 3.5), (10, 5.2), (7.2, 8.6), (6.0, 12.6), (6.3, 15.4), (8.6, 17.0), (9.2, 18.2), (8.4, 19.4),
                    (7.2, 20.2), (7.6, 21.2), (11.6, 23.4), (14.9, 27.6), (15.8, 32.4), (14.4, 37.4), (10.6, 41.4), (6.4, 43.2), (4.4, 43.9), (3.6, 45.2), (2.2, 46.4), (0, 46.8)],
           m['silver'], d, (0, 0, top), steps=224, flow=9)


def card(at, m):
    """A low desk plaque: a satin silver wedge, and on its slope a black plate with five gold outlines, four of them full."""
    w, tilt = 124, math.radians(46)
    prof = [(-13.6, 0.5), (-13.9, 1.6), (-13.4, 3.6), (11.2, 27.4), (12.8, 27.8), (13.8, 26.6), (15.8, 1.0), (15.2, 0.2), (-12.8, 0.0)]
    bm = bmesh.new()
    rows = [[bm.verts.new((x * MM, y * MM, z * MM)) for y, z in prof] for x in (-w / 2, w / 2)]
    for k in range(len(prof)):
        bm.faces.new((rows[0][k], rows[0][(k + 1) % len(prof)], rows[1][(k + 1) % len(prof)], rows[1][k]))
    bm.faces.new(rows[0]), bm.faces.new(rows[1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    C.assign(C.bevel(C.mesh_object('CardFoot', bm, at), 0.7 * MM, 4, 25), m['satin'])

    lean = empty('CardLean', at, (0, -12.6, 4.4), (-tilt, 0, 0))
    h = 31.4
    slab('Card', w - 4.4, h, 2.4, 1.2, m['card'], lean).location.y = -0.7 * MM
    for i in range(5):
        x, z = (i - 2) * 21.8, h / 2 - 0.9
        for part_, mat in ((outline(f'Outline{i}', 10.9, lean), m['gold']), (star(f'Star{i}', 10.9 * 0.80, lean), m['rising' if i == 4 else 'foil'])):
            C.assign(part_, mat).location = (x * MM, -0.76 * MM, z * MM)
    # The dome does not mirror it: its back would be a hard dark block there.
    for ob in (*at.children, *lean.children):
        ob.visible_glossy = False


def outline(name, r, parent, inner=0.80, depth=0.9):
    """The contour of a star, a raised gold line."""
    bm = bmesh.new()
    ring = lambda q, y: [bm.verts.new(((q if k % 2 == 0 else q * 0.42) * math.sin(math.pi * k / 5) * MM, y * MM, (q if k % 2 == 0 else q * 0.42) * math.cos(math.pi * k / 5) * MM)) for k in range(10)]
    rows = [ring(r, 0), ring(r, -depth), ring(r * inner, -depth), ring(r * inner, 0)]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for k in range(10):
            bm.faces.new((a[k], a[(k + 1) % 10], b[(k + 1) % 10], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return C.bevel(C.mesh_object(name, bm, parent, smooth=False), 0.2 * MM, 3, 20)


def star(name, r, parent, rise=2.6, edge=0.7):
    """A struck star: ten facets rising to the middle, so that each point has a light side and a dark one."""
    bm = bmesh.new()
    line = [((r if k % 2 == 0 else r * 0.42) * math.sin(math.pi * k / 5), (r if k % 2 == 0 else r * 0.42) * math.cos(math.pi * k / 5)) for k in range(10)]
    low = [bm.verts.new((x * MM, 0, z * MM)) for x, z in line]
    high = [bm.verts.new((x * MM, -edge * MM, z * MM)) for x, z in line]
    tip = bm.verts.new((0, -rise * MM, 0))
    for k in range(10):
        j = (k + 1) % 10
        bm.faces.new((low[k], low[j], high[j], high[k])), bm.faces.new((high[k], high[j], tip))
    bm.faces.new(low)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return C.bevel(C.mesh_object(name, bm, parent, smooth=False), 0.14 * MM, 2, 8)


def dessert(at, m):
    """A raspberry dome in mirror glaze on a biscuit, with cream, a raspberry and mint."""
    turned('Biscuit', [(0, 0), (33, 0), (35.4, 0.8), (36, 2.6), (35.6, 4.8), (34, 5.8), (0, 6)], m['biscuit'], at, steps=160, flow=5)
    bowl = [(30.4 * math.sin(a) ** 0.94, 9.2 + 29.2 * math.cos(a) ** 0.93) for a in (math.pi / 2 * i / 48 for i in range(49))]
    turned('Glaze', bowl[:-1] + flowing([(30.4, 9.2), (31.0, 7.7), (32.3, 6.6), (32.2, 5.9), (31.2, 5.7), (28, 5.7)], 8), m['glaze'], at, steps=256, flow=0)
    # Piped cream round the foot.
    for k in range(13):
        a = math.tau * k / 13 + 0.2 + random.uniform(-0.03, 0.03)
        size = random.uniform(0.90, 1.10)
        kiss = piped(at, m['cream'], 6.9 * size, 11.8 * size * random.uniform(0.90, 1.12), twist=random.uniform(1.2, 2.6), lean=random.uniform(0.6, 2.2))
        kiss.location = (39.0 * MM * math.cos(a), 39.0 * MM * math.sin(a), 0.1 * MM)
        kiss.rotation_euler = (random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), random.uniform(0, 6))
    # The raspberry: a crown of small drupes, no two alike, with the fine hairs that stand between them.
    bm = bmesh.new()
    core = Matrix.Diagonal((8.0, 8.0, 10.2, 1))
    n, hairs = 54, []
    for i in range(n):
        z = 1 - 1.86 * (i + 0.5) / n
        a = i * 2.39996 + random.uniform(-0.09, 0.09)
        s = math.sqrt(1 - z * z)
        way = Vector((s * math.cos(a), s * math.sin(a), z))
        p = core @ way
        p.x *= 1 - 0.16 * (z > 0) * z
        p.y *= 1 - 0.16 * (z > 0) * z
        p *= random.uniform(0.96, 1.04)
        fat = Matrix.Diagonal((random.uniform(0.90, 1.10), random.uniform(0.90, 1.10), random.uniform(0.92, 1.12), 1))
        turn = way.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=(2.45 + random.uniform(-0.28, 0.22)) * MM, matrix=Matrix.Translation(p * MM) @ turn @ fat)
        for _ in range(3):
            side = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).cross(way).normalized()
            foot = p + way * 1.5 + side * 1.7
            hairs.append((foot, foot + way * 0.8 + side * 0.25, foot + way * 1.35 + side * random.uniform(0.4, 1.2) + Vector((0, 0, random.uniform(-0.5, 0.5)))))
    berry = C.assign(C.mesh_object('Berry', bm, at), m['berry'])
    berry.location, berry.rotation_euler = (0.5 * MM, -1 * MM, 47.4 * MM), (0.12, 0.2, 0)
    fuzz = bpy.data.curves.new('BerryHair', 'CURVE')
    fuzz.dimensions, fuzz.bevel_depth, fuzz.bevel_resolution = '3D', 0.055 * MM, 1
    for line in hairs:
        sp = fuzz.splines.new('POLY')
        sp.points.add(2)
        for q, v, thick in zip(sp.points, line, (1.0, 0.8, 0.35)):
            q.co, q.radius = (*(v * MM), 1), thick
    fuzz.materials.append(m['hair'])
    C.link(bpy.data.objects.new('BerryHair', fuzz), berry)
    for turn, tilt, size, x, y in ((2.5, 0.42, 21, -6.5, 3.5), (0.7, 0.55, 17, 7.0, 4.5)):
        lf = leaf(at, m['leaf'], size)
        lf.matrix_local = Matrix.Translation((x * MM, y * MM, 38.2 * MM)) @ Matrix.Rotation(turn, 4, 'Z') @ Matrix.Rotation(-tilt, 4, 'Y')
    # Drops of coulis on the plate, smaller and smaller.
    for k in range(7):
        a, r = math.radians(-128 - k * 10), 54
        q = 3.8 - k * 0.42
        turned('Coulis', [(0, q * 0.36), (q * 0.5, q * 0.32), (q * 0.86, q * 0.18), (q, 0.02), (q * 0.9, -0.15)], m['glaze'], at, (r * math.cos(a), r * math.sin(a), 0), steps=48, flow=5)


def piped(parent, mat, r, h, twist=1.9, lean=0.0):
    bm = bmesh.new()
    ribs, per, levels = 7, 14, 30
    rows = []
    for j in range(levels):
        v = j / (levels - 1)
        rad = r * (math.cos(v * math.pi / 2) ** 0.75) * (1 + 0.10 * math.sin(v * math.pi * 3.2)) + 0.12
        row = []
        for i in range(ribs * per):
            a = math.tau * i / (ribs * per)
            k = rad * (1 - 0.30 * (1 - v ** 3) * (0.5 + 0.5 * math.cos(ribs * a)) ** 2.2)
            row.append(bm.verts.new(((k * math.cos(a + v * twist) + lean * v ** 3) * MM, k * math.sin(a + v * twist) * MM, h * v ** 0.86 * MM)))
        rows.append(row)
    n = ribs * per
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return C.assign(C.mesh_object('Kiss', bm, parent), mat)


def leaf(parent, mat, size):
    """A mint leaf along +X: toothed edge, sunk veins, curled."""
    bm = bmesh.new()
    nu, nv = 64, 24
    rows = []
    for i in range(nu + 1):
        u = i / nu
        half = size * 0.31 * math.sin(math.pi * u ** 0.78) ** 0.8 * (1 + 0.10 * ((u * 9) % 1.0)) if 0 < u < 1 else 0.02
        row = []
        for j in range(nv + 1):
            v = 2 * j / nv - 1
            vein = math.exp(-(v * 9) ** 2) + 0.55 * math.exp(-(((u * 6 - abs(v) * 1.5) % 1.0 - 0.5) * 6) ** 2) * (1 - abs(v) * 0.4)
            z = 0.10 * size * (abs(v) ** 1.6) - 0.022 * size * vein + size * 0.22 * math.sin(math.pi * u * 0.9) - size * 0.20 * u * u
            row.append(bm.verts.new((u * size * MM, v * half * MM, z * MM)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for j in range(nv):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    ob = C.mesh_object('Leaf', bm, parent)
    sol = ob.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = 0.35 * MM
    return C.assign(ob, mat)


# ---------------------------------------------------------------- light and motion

def softbox(name, loc, aim, size, strength, tint, fade=0.35):
    """A card with soft edges: on polished silver a hard-edged one looks like a window in a computer picture."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    ob = C.mesh_object(name, bm, smooth=False)
    ob.scale = (size[0], size[1], 1)
    ob.location = loc
    ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    mat = C.emission('Mat' + name, tint, strength)
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    coord, sep = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ')
    L(coord.outputs['Object'], sep.inputs[0])
    parts = []
    for ax in ('X', 'Y'):
        far, ramp = N('ShaderNodeMath'), N('ShaderNodeMapRange')
        far.operation = 'ABSOLUTE'
        ramp.interpolation_type = 'SMOOTHERSTEP'
        ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = 0.5, 0.5 - fade
        L(sep.outputs[ax], far.inputs[0]), L(far.outputs[0], ramp.inputs['Value'])
        parts.append(ramp.outputs[0])
    both, force = N('ShaderNodeMath'), N('ShaderNodeMath')
    both.operation = force.operation = 'MULTIPLY'
    force.inputs[1].default_value = strength
    L(parts[0], both.inputs[0]), L(parts[1], both.inputs[1]), L(both.outputs[0], force.inputs[0])
    L(force.outputs[0], bsdf(mat).inputs['Emission Strength'])
    # Where it fades out there is nothing, not a black card.
    clear, mix = N('ShaderNodeBsdfTransparent'), N('ShaderNodeMixShader')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    L(both.outputs[0], mix.inputs[0]), L(clear.outputs[0], mix.inputs[1]), L(bsdf(mat).outputs[0], mix.inputs[2]), L(mix.outputs[0], out.inputs[0])
    C.assign(ob, mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False
    return ob


def fading(catcher):
    """The shadow thins out before the edge of the picture, wherever the object throws it."""
    nt = catcher.data.materials[0].node_tree
    N, L = nt.nodes.new, nt.links.new
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    coord, sep, clear, mix = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeMixShader')
    L(coord.outputs['Window'], sep.inputs[0])
    kept = None
    for axis, flip in (('X', False), ('X', True), ('Y', False)):
        n = N('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHERSTEP'
        n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = (0.985, 0.72) if flip else (0.015, 0.28 if axis == 'X' else 0.18)
        L(sep.outputs[axis], n.inputs['Value'])
        if kept is None:
            kept = n.outputs[0]
        else:
            both = N('ShaderNodeMath')
            both.operation = 'MULTIPLY'
            L(kept, both.inputs[0]), L(n.outputs[0], both.inputs[1])
            kept = both.outputs[0]
    # Only to the eye: for the light it stays whole, and keeps the paper under it dim in the enamel and the brass.
    path, seen, whole = N('ShaderNodeLightPath'), N('ShaderNodeMath'), N('ShaderNodeMath')
    seen.operation, seen.inputs[0].default_value = 'SUBTRACT', 1.0
    whole.operation = 'MAXIMUM'
    L(path.outputs['Is Camera Ray'], seen.inputs[1]), L(kept, whole.inputs[0]), L(seen.outputs[0], whole.inputs[1])
    L(whole.outputs[0], mix.inputs[0]), L(clear.outputs[0], mix.inputs[1]), L(bsdf(catcher.data.materials[0]).outputs[0], mix.inputs[2]), L(mix.outputs[0], out.inputs[0])


def lights(scene, r):
    for li in ('Key', 'Fill', 'Rim'):
        bpy.data.objects[li].visible_glossy = False
    # A high, broad sun: what the raised dome throws stays soft, and near.
    key, f = bpy.data.objects['Key'], Vector((0, 0, 0.35 * r))
    key.location, key.data.size = f + Vector((-2.2 * r, -3.4 * r, 8.6 * r)), 8 * r
    key.rotation_euler = (f - key.location).to_track_quat('-Z', 'Y').to_euler()
    fading(bpy.data.objects['Catcher'])
    # Two small lamps for the gold stars alone: each facet has one to answer to.
    gilt = bpy.data.collections.new('Gilt')
    for ob in bpy.data.objects:
        if ob.name.startswith(('Star', 'Outline')):
            gilt.objects.link(ob)
    foot = bpy.data.objects['CardPivot'].matrix_world.translation
    for name, way, power in (('GiltRight', (2.6, -2.4, 2.0), 46), ('GiltLeft', (-2.8, 0.6, 2.2), 36), ('GiltTop', (0.5, -0.5, 3.6), 42)):
        li = C.area_light(name, foot + Vector(way) * r, foot, 1.3 * r, power * r * r, (1.0, 0.93, 0.82))
        li.visible_camera = False
        li.light_linking.receiver_collection = gilt
    # And a low one for the rim, which looks down at dark paper when the dome is up.
    brim = bpy.data.collections.new('BrimLit')
    for name in ('Brim', 'Groove', 'Step'):
        brim.objects.link(bpy.data.objects[name])
    li = C.area_light('BrimLight', (0, -4.6 * r, 0.1 * r), (0, 0, 0.8 * r), 3.4 * r, 0.0, (1.0, 0.98, 0.95), size_y=1.6 * r)
    li['full'] = 110 * r * r           # act() turns both up as the dome rises
    li.visible_camera = False
    li.light_linking.receiver_collection = brim
    li = C.area_light('BrimBelow', (0, -2.6 * r, -2.2 * r), (0, 0.2 * r, 0.8 * r), 4.5 * r, 0.0, (0.96, 1.0, 0.97))
    li['full'] = 120 * r * r
    li.visible_camera = False
    li.light_linking.receiver_collection = li.light_linking.blocker_collection = brim
    aim = (0, 0, 0.35 * r)
    softbox('BoxKey', (-3.4 * r, -3.2 * r, 3.4 * r), aim, (6.4 * r, 7.6 * r), 2.3, (1.0, 0.98, 0.95), 0.46)
    softbox('BoxRight', (4.6 * r, -2.0 * r, 1.9 * r), aim, (2.4 * r, 7.0 * r), 2.2, (0.95, 0.98, 1.0), 0.4)
    softbox('BoxBack', (0.6 * r, 4.4 * r, 3.0 * r), aim, (7.0 * r, 2.2 * r), 1.7, (1, 1, 1), 0.5)
    softbox('BoxTop', (0.3 * r, -1.0 * r, 5.4 * r), aim, (6.4 * r, 1.1 * r), 2.4, (1, 1, 1), 0.4)
    softbox('BoxFront', (-1.0 * r, -5.0 * r, 0.95 * r), aim, (7.0 * r, 2.6 * r), 2.2, (1.0, 0.94, 0.83), 0.5)


def act(t):
    O = bpy.data.objects
    d = O['DomePivot']
    # The front of the rim lets go first, then the whole dome rises and tips back, and hangs a moment, swaying.
    loose = ease(part(t, 0.0, 0.16))
    lift = 1 - (1 - ease(part(t, 0.06, 0.74))) ** 1.25
    tip = ease(part(t, 0.20, 0.86))
    p = part(t, 0.40, 1.0)
    sway = math.sin(2.0 * math.tau * p) * (1 - p) ** 1.6
    a = math.radians(-3.2 * loose - 34 * tip + 2.6 * sway)
    # Turning about the back of the rim while loose, about the middle once it is up.
    back = (R + 4) * MM * (1 - lift)
    d.location = (0, back * (1 - math.cos(a)) + 50 * MM * tip, SEAT * MM - back * math.sin(a) + LIFT * MM * lift)
    d.rotation_euler = (a, math.radians(3.4 * sway), 0)
    for name in ('BrimLight', 'BrimBelow'):
        if name in O:
            O[name].data.energy = O[name]['full'] * tip
    bpy.data.materials['SeatShade'].node_tree.nodes['Power'].inputs[1].default_value = 0.88 * (1 - ease(part(t, 0.03, 0.24)))
    # The fifth star: gold rises in its outline, then swells to its facets.
    s = part(t, 0.50, 0.82)
    M = bpy.data.materials['FoilRising'].node_tree.nodes['Level']
    M.inputs[0].default_value = -0.01 + 1.06 * ease(s)
    O['Star4'].scale.y = 0.30 + 0.70 * spring(part(t, 0.70, 1.0), turns=1.2)
    O['Star4'].hide_render = s <= 0
