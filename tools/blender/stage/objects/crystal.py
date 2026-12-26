"""Earnings: a solid crystal ball on a turned brass stand, with a small stock chart glowing inside it.

Rest: the candlesticks lie low in a wisp of violet mist, with a little light in them. Action: the ball rocks in its cup,
light gathers, the candles climb one after another with a line of light through them, and the last one cannot decide
between up and down.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix, noise
import common as C
from kit import clamp, ease, part, spring, swing

MM = 0.001
R = 50 * MM                      # the ball
ZC = 100 * MM                    # its centre
SEAT = 30 * MM                   # radius of the rim it rests on
CAMERA = dict(yaw=16, pitch=12, lens=100)
KEY, FILL, RIM, WORLD = 0.9, 0.7, 1.1, 1.0

MINT, CORAL = (0.10, 1.0, 0.50), (1.0, 0.15, 0.09)
# x, then at the end: open, close, low, high (mm from the ball's centre). The last one is the question.
CANDLES = [(-19.0, -16.5, -8.0, -20.5, -3.5), (-11.4, -4.5, -10.5, -14.5, 0.0), (-3.8, -9.0, 2.5, -13.0, 7.0),
           (3.8, -0.5, 8.0, -4.5, 12.5), (11.4, 11.0, 4.5, 0.0, 15.0), (19.0, 4.0, 13.5, -1.0, 18.0)]
UP = [True, False, True, True, False, None]
# At rest: the middle, half the body, and the wick below and above it.
REST = [(-13.0, 3.6, 3.4, 4.2), (-11.0, 5.4, 3.2, 3.6), (-13.6, 2.8, 3.4, 4.6), (-10.8, 4.8, 4.2, 3.4), (-12.6, 5.8, 3.0, 4.4), (-11.4, 4.2, 3.6, 4.4)]
BODY = 4.0
DEEP = [4.0 + 0.012 * c[0] ** 2 for c in CANDLES]      # they stand a little behind the middle, the outer ones more: the ball bends them
S = {}                           # what act() moves


# --- materials ---------------------------------------------------------------------------------------------------

def bsdf_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def chain(nt, *names):
    return [nt.nodes.new('ShaderNode' + n) for n in names]


def math_node(nt, op, a, b=None, c=None):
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


def glass():
    """Clear crystal, a little blue in the thick of it. Its shadow is light in the middle and dense at the rim."""
    mat = C.principled('Crystal', (0.965, 0.975, 1.0), 0.0, 0.0, Transmission_Weight=1.0, IOR=1.52)
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    path, clear, mix, lw, ramp = chain(nt, 'LightPath', 'BsdfTransparent', 'MixShader', 'LayerWeight', 'ValToRGB')
    lw.inputs['Blend'].default_value = 0.5
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.25, (0.93, 0.93, 0.98, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.92, (0.30, 0.28, 0.42, 1)
    nt.links.new(lw.outputs['Facing'], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], clear.inputs[0])
    through = math_node(nt, 'MAXIMUM', path.outputs['Is Shadow Ray'], path.outputs['Is Diffuse Ray'])
    nt.links.new(through, mix.inputs[0])
    nt.links.new(bsdf_of(mat).outputs[0], mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return mat


def brass():
    """Lathe-turned, polished, a little darker where a cloth never reaches."""
    mat = C.principled('TurnedBrass', (0.86, 0.60, 0.25), 0.17, 1.0)
    nt, b = mat.node_tree, bsdf_of(mat)
    coord, sep, comb, rings, cloud, ao, tone, bump = chain(
        nt, 'TexCoord', 'SeparateXYZ', 'CombineXYZ', 'TexNoise', 'TexNoise', 'AmbientOcclusion', 'ValToRGB', 'Bump')
    nt.links.new(coord.outputs['Object'], sep.inputs[0])
    rad = math_node(nt, 'SQRT', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', sep.outputs[0], sep.outputs[0]),
                                          math_node(nt, 'MULTIPLY', sep.outputs[1], sep.outputs[1])))
    nt.links.new(rad, comb.inputs[0])
    nt.links.new(sep.outputs[2], comb.inputs[2])
    rings.inputs['Scale'].default_value, rings.inputs['Detail'].default_value = 1900, 3
    nt.links.new(comb.outputs[0], rings.inputs['Vector'])
    cloud.inputs['Scale'].default_value, cloud.inputs['Detail'].default_value = 120, 7
    nt.links.new(coord.outputs['Object'], cloud.inputs['Vector'])
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.16, 0.00003
    nt.links.new(rings.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs[0], b.inputs['Normal'])
    rough = math_node(nt, 'MULTIPLY_ADD', cloud.outputs[0], 0.16, 0.08)
    nt.links.new(rough, b.inputs['Roughness'])
    ao.samples, ao.only_local = 6, True
    ao.inputs['Distance'].default_value = 3.0 * MM
    worn = math_node(nt, 'MULTIPLY_ADD', cloud.outputs[0], 0.35, math_node(nt, 'MULTIPLY', ao.outputs['AO'], 0.82))
    el = tone.color_ramp.elements
    el[0].position, el[0].color = 0.38, (0.20, 0.095, 0.030, 1)
    el[1].position, el[1].color = 0.92, (0.90, 0.64, 0.27, 1)
    mid = tone.color_ramp.elements.new(0.62)
    mid.color = (0.62, 0.38, 0.13, 1)
    nt.links.new(worn, tone.inputs[0])
    nt.links.new(tone.outputs[0], b.inputs['Base Color'])
    return mat


def light_mat(name):
    """Coloured glass with light in it: its strength and colours are set by act()."""
    mat = C.principled(name, (0.1, 0.1, 0.1), 0.22, 0.0, Emission_Strength=0.3)
    nt, b = mat.node_tree, bsdf_of(mat)
    coord, sep, ramp = chain(nt, 'TexCoord', 'SeparateXYZ', 'ValToRGB')
    nt.links.new(coord.outputs['Generated'], sep.inputs[0])
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.44, 0.56
    nt.links.new(ramp.outputs[0], b.inputs['Emission Color'])
    dim = nt.nodes.new('ShaderNodeVectorMath')
    dim.operation = 'SCALE'
    dim.inputs['Scale'].default_value = 0.30
    nt.links.new(ramp.outputs[0], dim.inputs[0])
    nt.links.new(dim.outputs[0], b.inputs['Base Color'])
    # Light in the core of each face, deep colour at its edges: how near the point is to an edge is the second
    # largest of its three distances from the middle.
    level = nt.nodes.new('ShaderNodeValue')
    q = [math_node(nt, 'ABSOLUTE', math_node(nt, 'MULTIPLY_ADD', v, 2.0, -1.0)) for v in sep.outputs]
    edge = math_node(nt, 'MAXIMUM', math_node(nt, 'MINIMUM', q[0], q[1]), math_node(nt, 'MINIMUM', math_node(nt, 'MAXIMUM', q[0], q[1]), q[2]))
    core = math_node(nt, 'MULTIPLY_ADD', math_node(nt, 'POWER', edge, 5.0), -0.55, 1.18)
    nt.links.new(math_node(nt, 'MULTIPLY', level.outputs[0], core), b.inputs['Emission Strength'])
    return mat, ramp.color_ramp, level.outputs[0]


def mist_mat():
    """Mist that glows and scatters nothing (so it costs little): violet wisps, and a halo about each candle."""
    mat = bpy.data.materials.new('Mist')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, emit, coord, warp, wisp, mapping, sep, add = chain(
        nt, 'OutputMaterial', 'Emission', 'TexCoord', 'TexNoise', 'TexNoise', 'Mapping', 'SeparateXYZ', 'VectorMath')
    nt.links.new(emit.outputs[0], out.inputs['Volume'])
    nt.links.new(coord.outputs['Object'], sep.inputs[0])      # in millimetres: the mist's own mesh is built so
    x, y, z = sep.outputs
    nt.links.new(coord.outputs['Object'], mapping.inputs[0])
    mapping.inputs['Scale'].default_value = (0.045, 0.06, 0.10)
    warp.inputs['Scale'].default_value, warp.inputs['Detail'].default_value = 0.9, 1
    nt.links.new(mapping.outputs[0], warp.inputs['Vector'])
    add.operation = 'MULTIPLY_ADD'
    nt.links.new(warp.outputs['Color'], add.inputs[0])
    add.inputs[1].default_value = (2.6, 2.6, 1.8)
    nt.links.new(mapping.outputs[0], add.inputs[2])
    wisp.inputs['Scale'].default_value, wisp.inputs['Detail'].default_value, wisp.inputs['Roughness'].default_value = 1.15, 4, 0.55
    nt.links.new(add.outputs[0], wisp.inputs['Vector'])
    # Densest low in the ball, gone before its skin.
    high = nt.nodes.new('ShaderNodeValue')
    high.outputs[0].default_value = -9
    dz = math_node(nt, 'DIVIDE', math_node(nt, 'SUBTRACT', z, high.outputs[0]), 11.0)
    dx = math_node(nt, 'DIVIDE', x, 21.0)
    dy = math_node(nt, 'DIVIDE', math_node(nt, 'SUBTRACT', y, 12.0), 11.0)      # behind the candles
    d2 = math_node(nt, 'ADD', math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', dx, dx), math_node(nt, 'MULTIPLY', dy, dy)), math_node(nt, 'MULTIPLY', dz, dz))
    fall = math_node(nt, 'EXPONENT', math_node(nt, 'MULTIPLY', d2, -1.2))
    torn = nt.nodes.new('ShaderNodeMapRange')
    torn.interpolation_type = 'SMOOTHSTEP'
    torn.inputs['From Min'].default_value, torn.inputs['From Max'].default_value = 0.47, 0.72
    nt.links.new(wisp.outputs[0], torn.inputs[0])
    level = nt.nodes.new('ShaderNodeValue')
    dens = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', fall, torn.outputs[0]), level.outputs[0])
    total = nt.nodes.new('ShaderNodeVectorMath')
    total.operation = 'SCALE'
    total.inputs[0].default_value = (0.50, 0.30, 1.0)
    nt.links.new(dens, total.inputs['Scale'])
    nt.links.new(total.outputs[0], emit.inputs[0])
    emit.inputs[1].default_value = 1 / MM              # the rest is reckoned per millimetre
    return mat, level.outputs[0], high.outputs[0]


def halo_mat(name, power):
    """A glow round something: light added to what is behind it, most in the middle and nothing at the outline."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, emit, clear, add, lw, geo, level = chain(nt, 'OutputMaterial', 'Emission', 'BsdfTransparent', 'AddShader', 'LayerWeight', 'NewGeometry', 'Value')
    lw.inputs['Blend'].default_value = 0.5
    face = math_node(nt, 'POWER', math_node(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), power)
    front = math_node(nt, 'SUBTRACT', 1.0, geo.outputs['Backfacing'])
    nt.links.new(math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', face, front), level.outputs[0]), emit.inputs[1])
    nt.links.new(emit.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    coord, sep, ramp = chain(nt, 'TexCoord', 'SeparateXYZ', 'ValToRGB')      # its own colour below and above
    nt.links.new(coord.outputs['Generated'], sep.inputs[0])
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.42, 0.58
    nt.links.new(ramp.outputs[0], emit.inputs[0])
    return mat, ramp.color_ramp, level.outputs[0]


# --- the stand ---------------------------------------------------------------------------------------------------

def arc(cx, cz, r, a0, a1, n=14, rz=None):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + (rz or r) * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def turned(name, profile, parent, mat, steps=256, width=0.18):
    ob = C.lathe(name, [(max(0.0, r) * MM, z * MM) for r, z in profile], steps, parent)
    C.bevel(ob, width * MM, 3, 32)
    return C.assign(ob, mat)


def gadrooned(name, profile, lobes, depth, parent, mat, per=20):
    """A turned shape whose (radius, height, weight) profile swells into lobes where the weight is above nothing."""
    steps = lobes * per
    pts = [Vector((r, z)) for r, z, _ in profile]
    bm = bmesh.new()
    rows = []
    for i, (r, z, w) in enumerate(profile):
        tan = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        nor = Vector((tan.y, -tan.x))
        row = []
        for k in range(steps):
            ph = math.tau * k / steps
            q = pts[i] + nor * depth * w * abs(math.cos(lobes * ph / 2)) ** 0.7
            row.append(bm.verts.new((q.x * MM * math.cos(ph), q.x * MM * math.sin(ph), q.y * MM)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(steps):
            bm.faces.new((a[k], a[(k + 1) % steps], b[(k + 1) % steps], b[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return C.assign(C.mesh_object(name, bm, parent), mat)


def swell(u, a=0.05, b=0.95):
    return math.sin(math.pi * clamp((u - a) / (b - a))) ** 0.45 if a < u < b else 0.0


def cup(parent, mat):
    """The bowl under the ball: gadrooned outside, a plain sphere inside."""
    n = 44
    prof = []
    for i in range(n + 1):
        a = math.pi / 2 * (1 - i / n) * 0.93
        u = i / n
        prof.append((30.2 * math.cos(a) ** 0.9, 57.4 - 12.6 * math.sin(a), swell(u) * (0.35 + 0.65 * u)))
    for i in range(31):
        a = math.asin(30.2 / 51.2) * (1 - i / 30)
        prof.append((51.2 * math.sin(a), 100.0 - 51.2 * math.cos(a), 0.0))
    return gadrooned('Cup', prof, 24, 1.9, parent, mat)


def leg(name, angle, parent, mat):
    """An S-scroll: out from the hub, down to the table, and curled up on itself."""
    path = []
    p = [Vector(v) for v in ((7.0, 22.4), (35.0, 32.0), (19.0, 1.9), (42.0, 1.9))]
    for i in range(56):
        t = i / 56
        path.append(p[0] * (1 - t) ** 3 + p[1] * 3 * t * (1 - t) ** 2 + p[2] * 3 * t * t * (1 - t) + p[3] * t ** 3)
    cen, r0, turn = Vector((42.0, 8.9)), 7.0, 1.72
    for i in range(110):
        u = i / 109
        a = -math.pi / 2 + math.tau * turn * u
        path.append(cen + Vector((math.cos(a), math.sin(a))) * r0 * math.exp(-1.42 * u))
    n = len(path)
    bm = bmesh.new()
    rows = []
    length = [0.0]
    for a, b in zip(path, path[1:]):
        length.append(length[-1] + (b - a).length)

    def reed(x):
        """The strap's section: a bold reed down the middle, a quirk, and a small bead at each edge."""
        x = abs(x)
        if x < 0.44:
            return 0.52 + 0.55 * math.sqrt(1 - (x / 0.44) ** 2)
        if x < 0.62:
            return 0.50
        return 0.50 + 0.30 * math.sqrt(max(0.0, 1 - ((x - 0.81) / 0.19) ** 2))
    half = [-1 + 2 * i / 44 for i in range(45)]
    ring = [(x, reed(x)) for x in half] + [(x, -reed(x)) for x in reversed(half)]
    sect = len(ring)
    for i, q in enumerate(path):
        tan = (path[min(n - 1, i + 1)] - path[max(0, i - 1)]).normalized()
        nor = Vector((-tan.y, tan.x))
        u = length[i] / length[-1]
        thick = 2.05 - 1.05 * u
        wide = 4.7 - 1.5 * math.sin(math.pi * clamp(u / 0.6)) - 0.5 * ease(part(u, 0.6, 1))
        rows.append([bm.verts.new(((q.x + nor.x * h * thick) * MM, x * wide * MM, (q.y + nor.y * h * thick) * MM)) for x, h in ring])
    for a, b in zip(rows, rows[1:]):
        for k in range(sect):
            bm.faces.new((a[k], a[(k + 1) % sect], b[(k + 1) % sect], b[k]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    # The eye of the scroll: a turned button on each side.
    eye = C.lathe(name + 'Eye', [(r * MM, z * MM) for r, z in
                  [(0, -5.6), *arc(0, -4.8, 1.25, -80, 0, 6, 0.8), (1.9, -4.7), (2.15, -4.45), (2.15, 4.45), (1.9, 4.7), *arc(0, 4.8, 1.25, 0, 80, 6, 0.8), (0, 5.6)]], 48, ob)
    eye.location = (cen.x * MM, 0, cen.y * MM)
    eye.rotation_euler = (math.pi / 2, 0, 0)
    for o in (ob, eye):
        C.assign(o, mat)
    ob.rotation_euler = (0, 0, angle)
    return ob


def stand(root):
    mat = brass()
    # Drop finial, hub, plate, waist, knop.
    turned('Stem', [(0, 9.2), *arc(0, 11.6, 2.5, -80, 40, 12), (1.3, 14.4), (1.3, 15.2), *arc(2.6, 16.2, 1.0, -90, 90, 10),
                    (2.6, 17.4), *arc(11.2, 17.4, 8.0, 180, 97, 14, 3.4)[1:], (11.8, 20.8), (12.2, 21.3), (12.2, 26.6), (12.8, 27.2),
                    *arc(16.0, 28.5, 1.3, -90, 90, 14), (15.6, 30.0), (15.6, 30.5), (0, 30.6)], root, mat)
    dome = [(15.6 * math.cos(a) ** 0.8 + 0.001, 30.4 + 6.6 * math.sin(a), swell(i / 40, 0.03, 0.9) * (1 - 0.55 * i / 40)) for i, a in ((i, math.radians(66) * i / 40) for i in range(41))]
    gadrooned('Dome', dome, 18, 1.35, root, mat)
    turned('Knop', [(0, 35.8), (8.4, 35.8), *arc(8.0, 37.0, 0.9, -90, 90, 10), (6.4, 38.1), (5.9, 38.6), *arc(6.6, 40.6, 3.0, -72, 72, 18, 1.7), (5.9, 42.6),
                    (5.6, 43.2), (5.8, 44.0), *arc(8.0, 45.0, 0.8, -90, 90, 10), (0, 45.9)], root, mat)
    cup(root, mat)
    # The rim: two fillets with a string of pearls between them, and a plain lip the ball sits on.
    turned('CupRim', [(30.3, 58.3), (30.3, 57.6), (31.6, 56.6), *arc(33.2, 57.0, 1.1, -90, 60, 10), (33.4, 58.4), (32.8, 58.8), (32.8, 62.1), (34.2, 62.3),
                   *arc(35.45, 63.2, 0.9, -100, 175, 18), (33.7, 62.4), (32.3, 61.4), (31.2, 60.4), (30.3, 58.3)], root, mat, 256, 0.14)
    bm = bmesh.new()
    count = 54
    for i in range(count):
        a = math.tau * i / count
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.78 * MM,
                                  matrix=Matrix.Translation((34.0 * MM * math.cos(a), 34.0 * MM * math.sin(a), 60.4 * MM)))
    C.assign(C.mesh_object('Pearls', bm, root), mat)
    # The ball would mirror a foot as a crumb of sparkles just over the rim: mirrored that sharply, the legs are not there.
    legs = mat.copy()
    legs.name = 'BrassLegs'
    nt = legs.node_tree
    path, clear, mix_ = chain(nt, 'LightPath', 'BsdfTransparent', 'MixShader')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    nt.links.new(path.outputs['Is Singular Ray'], mix_.inputs[0])
    nt.links.new(bsdf_of(legs).outputs[0], mix_.inputs[1])
    nt.links.new(clear.outputs[0], mix_.inputs[2])
    nt.links.new(mix_.outputs[0], out.inputs['Surface'])
    for i in range(3):
        leg(f'Leg{i}', math.radians(-90 + 120 * i), root, legs)


# --- the chart in the ball ---------------------------------------------------------------------------------------

def rounded_bar(name, parent, w, r):
    """A square bar of unit height whose ends act() moves: its rounded edges keep their shape at every height."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(w, w, 10 * w))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=5, profile=0.5, affect='EDGES')
    ob = C.mesh_object(name, bm, parent)
    base = []
    for v in ob.data.vertices:
        top = v.co.z > 0
        base.append((v.co.x, v.co.y, v.co.z - (5 * w if top else -5 * w), top))
    ob['w'] = w
    return ob, base


def capsule(name, parent, r):
    """A long soft shape about a candle, for its halo; act() stretches it with the candle."""
    prof = [(r * math.sin(math.radians(a)), -r * math.cos(math.radians(a))) for a in range(0, 91, 5)]
    prof += [(x, 10 - z) for x, z in reversed(prof)]
    ob = C.lathe(name, prof, 48, parent)
    return ob, [(v.co.x, v.co.y, v.co.z - (10 if v.co.z > 5 else 0), v.co.z > 5) for v in ob.data.vertices]


def stretch(ob, base, lo, hi):
    co = []
    for x, y, z, top in base:
        co += (x, y, z + (hi if top else lo))
    ob.data.vertices.foreach_set('co', co)
    ob.data.update()


def unseen(ob):
    """Not mirrored in the back of the ball, where its ghost would hang, and no shadow."""
    ob.visible_shadow = ob.visible_glossy = ob.visible_diffuse = False


def build(scene):
    scene.cycles.volume_biased = True                 # plain ray marching: the mist only glows, so nothing is lost
    scene.cycles.volume_step_rate = 0.5
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    S.clear()
    root = C.link(bpy.data.objects.new('crystal', None))
    stand(root)

    ball = C.link(bpy.data.objects.new('BallCentre', None), root)
    ball.location = (0, 0, ZC)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=7, radius=R)
    clear = glass()
    C.assign(C.mesh_object('Ball', bm, ball), clear)

    inside = C.link(bpy.data.objects.new('Inside', None), ball)
    inside.scale = (MM, MM, MM)                       # from here in, millimetres
    # Three bubbles the glassblower left: air in glass, so the light bends the other way.
    air = C.principled('Air', (1, 1, 1), 0.0, 0.0, Transmission_Weight=1.0, IOR=1 / 1.52)
    for i, (x, y, z, r) in enumerate([(-23, -4, 8.5, 0.95), (-20.5, -2, 12.5, 0.5), (21.5, -6, -8, 0.75)]):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=r)
        b = C.assign(C.mesh_object(f'Bubble{i}', bm, inside), air)
        b.location = (x, y, z)
        b.visible_shadow = False

    S['candles'] = []
    for i, c in enumerate(CANDLES):
        mat, ramp, level = light_mat(f'Candle{i}')
        body, bb = rounded_bar(f'Body{i}', inside, BODY, 0.26)
        wick, wb = rounded_bar(f'Wick{i}', inside, 0.80, 0.25)
        for o in (body, wick):
            o.location = (c[0], DEEP[i], 0)
            C.assign(o, mat)
            unseen(o)
        halo, hb = capsule(f'Halo{i}', inside, 5.2)
        halo.location = (c[0], DEEP[i], 0)
        glow, tint, strength = halo_mat(f'HaloLight{i}', 3.4)
        C.assign(halo, glow)
        unseen(halo)
        S['candles'].append((body, bb, wick, wb, ramp, level, halo, hb, tint, strength))

    # The line of light through them, and the glow it has.
    line_mat = C.emission('LineLight', (1.0, 0.84, 0.58), 3.0)
    glow, tint, S['line_glow'] = halo_mat('LineHalo', 3.0)
    for el in tint.elements:
        el.color = (1.0, 0.72, 0.42, 1)
    S['lines'] = []
    for name, thick, mat in (('Line', 0.26, line_mat), ('LineGlow', 1.7, glow)):
        cu = bpy.data.curves.new(name, 'CURVE')
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u, cu.use_fill_caps = '3D', thick, 6, 16, False
        cu.splines.new('BEZIER').bezier_points.add(len(CANDLES) - 1)
        cu.materials.append(mat)
        line = C.link(bpy.data.objects.new(name, cu), inside)
        unseen(line)
        S['lines'].append(line)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.8)
    dot = C.assign(C.mesh_object('Dot', bm, inside), line_mat)
    unseen(dot)
    S['dot'] = dot

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=33.0)
    mat, S['mist'], S['mist_high'] = mist_mat()
    mist = C.assign(C.mesh_object('Mist', bm, inside), mat)
    unseen(mist)

    # What the lit chart throws on the brass: the first of it mint, the last of it coral.
    S['glows'] = []
    for name, x, colour in (('GlowMint', -20, (0.12, 1.0, 0.52)), ('GlowCoral', 20, (1.0, 0.20, 0.13))):
        li = bpy.data.lights.new(name, 'POINT')
        li.shadow_soft_size, li.color = 9 * MM, colour
        glow = C.link(bpy.data.objects.new(name, li), root)
        glow.location = (x * MM, -48 * MM, ZC - 22 * MM)
        glow.visible_camera = glow.visible_transmission = False
        S['glows'].append(li)
    S.update(ball=ball, inside=inside)
    act(0)
    return root


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def act(t):
    # The ball stays in its cup and rocks there about its own middle; what is in it leans with it.
    push = -math.sin(math.pi * part(t, 0.0, 0.12)) * 0.35
    lean = math.radians(11) * (push + swing(part(t, 0.06, 0.78), 2.25, 2.4))
    S['ball'].rotation_euler = (lean * 0.45, lean, 0)

    gather = ease(part(t, 0.05, 0.6))
    S['mist'].default_value = 0.085 + 0.030 * math.sin(math.pi * part(t, 0.05, 0.65)) - 0.012 * gather
    S['mist_high'].default_value = -9 + 7 * gather
    tops, light = [], [0.0, 0.0]
    for i, (c, up, rest, (body, bb, wick, wb, ramp, level, halo, hb, tint, strength)) in enumerate(zip(CANDLES, UP, REST, S['candles'])):
        a = 0.14 + 0.095 * i
        k = spring(part(t, a, a + 0.42), turns=1.3)
        x, op, cl, lo, hi = c
        doubt = 0.0
        if up is None:                                # up? down? It settles between the two.
            f = part(t, a + 0.12, 1.0)
            doubt = math.cos(f * math.tau * 2.75) * (1 - ease(f)) if 0 < f else 0.0
            op, cl, lo, hi = (v + 4.2 * doubt * k for v in (op, cl, lo, hi))
        b0, b1 = sorted((op, cl))
        r0, rh, below, above = rest
        w0, w1 = r0 - rh - below, r0 + rh + above
        b0, b1 = r0 - rh + (b0 - r0 + rh) * k, r0 + rh + (b1 - r0 - rh) * k
        lo, hi = w0 + (lo - w0) * k, w1 + (hi - w1) * k
        stretch(body, bb, b0, max(b1, b0 + 1.6))
        stretch(wick, wb, min(lo, b0 - 0.6), max(hi, b1 + 0.6))
        stretch(halo, hb, b0 - 0.6, b1 + 0.6)
        if up is None:
            both = ease(part(t, a + 0.30, 1.0)) if t > a else 1.0
            now = mix(CORAL, MINT, 0.5 + 0.5 * clamp(doubt * 4, -1, 1))
            top, bottom = mix(now, MINT, both), mix(now, CORAL, both)
        else:
            top = bottom = MINT if up else CORAL
        ramp.elements[1].color, ramp.elements[0].color = (*top, 1), (*bottom, 1)
        flash = math.sin(math.pi * part(t, a, a + 0.34))
        lit = ease(part(t, a - 0.03, a + 0.25))
        level.default_value = 0.38 + 0.74 * lit + 0.5 * flash
        tint.elements[1].color, tint.elements[0].color = (*top, 1), (*bottom, 1)
        strength.default_value = 0.10 + 0.42 * lit + 0.25 * flash
        light[0 if i < 3 else 1] += lit / 3
        tops.append(Vector((x, DEEP[i], (b0 + b1) / 2)))

    # The line runs through the candles, from middle to middle.
    for line in S['lines']:
        bez = line.data.splines[0].bezier_points
        for i, (b, p) in enumerate(zip(bez, tops)):
            d = (tops[min(len(tops) - 1, i + 1)] - tops[max(0, i - 1)]) / 6
            b.handle_left_type = b.handle_right_type = 'FREE'
            b.co, b.handle_left, b.handle_right = p, p - d, p + d
    run = ease(part(t, 0.30, 0.80))
    s = run * (len(tops) - 1)
    j = min(len(tops) - 2, int(s))
    u = s - j
    for line in S['lines']:
        line.data.bevel_factor_end = max(run, 0.001)
        line.hide_render = run <= 0.002
    S['dot'].hide_render = run <= 0.002 or run >= 0.998
    b0, b1 = bez[j], bez[j + 1]
    S['dot'].location = b0.co * (1 - u) ** 3 + b0.handle_right * 3 * u * (1 - u) ** 2 + b1.handle_left * 3 * u * u * (1 - u) + b1.co * u ** 3
    S['line_glow'].default_value = 0.60
    for li, k in zip(S['glows'], light):
        li.energy = 0.0006 + 0.03 * k
    for name, k in zip(('EdgeMint', 'EdgeCoral'), light):  # and on the edges of the glass (these cards are the studio's, made later)
        if name in S:
            S[name].default_value = 0.1 + 6.0 * k


def card(name, loc, target, size, strength, color=(1, 1, 1), glossy=True, through=True, soft=(0.12, 0.12), fall=0.0, glass=1.0):
    """A softbox seen only in reflections, or only through the glass; its light fades toward its edges."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    ob = C.mesh_object(name, bm, smooth=False)
    ob.scale = (*size, 1)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    mat = bpy.data.materials.new('Mat' + name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, emit, coord, sep, clear, add, level = chain(nt, 'OutputMaterial', 'Emission', 'TexCoord', 'SeparateXYZ', 'BsdfTransparent', 'AddShader', 'Value')
    nt.links.new(coord.outputs['Object'], sep.inputs[0])
    k = []
    for axis in (0, 1):
        f = nt.nodes.new('ShaderNodeMapRange')
        f.interpolation_type = 'SMOOTHERSTEP'
        f.inputs['From Min'].default_value, f.inputs['From Max'].default_value = 0.5, 0.5 - soft[axis]
        nt.links.new(math_node(nt, 'ABSOLUTE', sep.outputs[axis]), f.inputs[0])
        k.append(f.outputs[0])
    grade = math_node(nt, 'MULTIPLY_ADD', sep.outputs[1], fall, 1.0 - abs(fall) / 2)      # brighter toward its top
    level.outputs[0].default_value = strength
    path, = chain(nt, 'LightPath')                    # a card can be brighter in the glass, which mirrors little, than in the brass
    grade = math_node(nt, 'MULTIPLY', grade, math_node(nt, 'MULTIPLY_ADD', path.outputs['Is Singular Ray'], glass - 1.0, 1.0))
    emit.inputs[0].default_value = (*color, 1)
    nt.links.new(math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', k[0], k[1]), grade), level.outputs[0]), emit.inputs[1])
    # Light added to what is behind the card, so its faded edges are clear and not black.
    nt.links.new(emit.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    C.assign(ob, mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False
    ob.visible_glossy, ob.visible_transmission = glossy, through
    return level.outputs[0]


def glow_only(name, ob, source, stops, paper, scale=1.0):
    """Light of the paper's own colour, by a ramp of how much; seen only through the glass."""
    mat = bpy.data.materials.new('Mat' + name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, emit, coord, sep, ramp, length = chain(nt, 'OutputMaterial', 'Emission', 'TexCoord', 'SeparateXYZ', 'ValToRGB', 'VectorMath')
    length.operation = 'LENGTH'
    nt.links.new(coord.outputs['Object'], sep.inputs[0])
    nt.links.new(coord.outputs['Object'], length.inputs[0])
    nt.links.new(math_node(nt, 'MULTIPLY_ADD', sep.outputs[2], 0.5, 0.5) if source == 'up' else math_node(nt, 'MULTIPLY', length.outputs['Value'], scale), ramp.inputs[0])
    ramp.color_ramp.interpolation = 'EASE'
    while len(ramp.color_ramp.elements) < len(stops):
        ramp.color_ramp.elements.new(0.5)
    for el, (at, v) in zip(ramp.color_ramp.elements, stops):
        el.position, el.color = at, (*(min(1.0, c * v) for c in paper), 1)
    nt.links.new(ramp.outputs[0], emit.inputs[0])
    nt.links.new(emit.outputs[0], out.inputs[0])
    C.assign(ob, mat)
    for ray in ('camera', 'shadow', 'diffuse', 'glossy'):
        setattr(ob, 'visible_' + ray, False)


def surround(r, paper):
    """The room behind the ball, which only the ball sees: the lit paper as far as its horizon, and dusk over it."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=48, radius=1.0)
    ob = C.mesh_object('Surround', bm)
    ob.scale = (24 * r,) * 3
    glow_only('Surround', ob, 'up', [(0.0, 0.9), (0.50, 0.20), (0.60, 0.13), (0.74, 0.40), (0.90, 1.2)], paper)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=24 * r)
    ob = C.mesh_object('PaperInGlass', bm, smooth=False)
    glow_only('PaperInGlass', ob, 'out', [(0.0, 0.55), (0.10, 0.85), (0.30, 1.55), (1.0, 1.9)], paper, 1 / (12 * r))


def spare(light, *obs):
    """These objects neither get this light nor mirror it."""
    link = bpy.data.objects[light].light_linking
    if not link.receiver_collection:
        link.receiver_collection = bpy.data.collections.new('NotBy' + light)
    group = link.receiver_collection
    for ob in obs:
        group.objects.link(ob)
    for member in group.collection_objects:
        member.light_linking.link_state = 'EXCLUDE'


def in_the_glass(root):
    """The rim of the cup as the ball shows it, bent and upside down along its lower edge. A real ball does this with
    what stands behind it; here a larger rim hangs there, that only the glass sees."""
    group = C.link(bpy.data.objects.new('RimInGlass', None), root)
    group.location, group.scale = (0, 0, ZC - 214 * MM), (4.0, 4.0, 4.0)
    mat = C.principled('BrassInGlass', (0.62, 0.33, 0.09), 0.30, 1.0, Emission_Color=(0.80, 0.36, 0.08), Emission_Strength=0.10)
    for name in ('CupRim',):
        ob = C.assign(C.link(bpy.data.objects.new(name + 'InGlass', bpy.data.objects[name].data.copy()), group), mat)
        for ray in ('camera', 'shadow', 'diffuse', 'glossy'):
            setattr(ob, 'visible_' + ray, False)
        for li in ('Rim', 'Key'):
            spare(li, ob)


def fade_shadow(near, far):
    """The shadow is gone before the picture's left and right edges."""
    nt = bpy.data.materials['MatCatcher'].node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    clear, mix, geo, sep, f = chain(nt, 'BsdfTransparent', 'MixShader', 'NewGeometry', 'SeparateXYZ', 'MapRange')
    f.interpolation_type = 'SMOOTHERSTEP'
    f.inputs['From Min'].default_value, f.inputs['From Max'].default_value = near, far
    nt.links.new(geo.outputs['Position'], sep.inputs[0])
    nt.links.new(math_node(nt, 'ABSOLUTE', sep.outputs[0]), f.inputs[0])
    nt.links.new(f.outputs[0], mix.inputs[0])
    nt.links.new(bsdf_of(bpy.data.materials['MatCatcher']).outputs[0], mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])


def lights(scene, r):
    c = Vector((0, 0, ZC))
    get = bpy.data.objects
    paper = tuple(bsdf_of(bpy.data.materials['MatPaper']).inputs['Base Color'].default_value)[:3]
    get['Paper'].visible_transmission = False
    surround(r, paper)
    in_the_glass(get['crystal'])
    fade_shadow(28 * MM, 86 * MM)
    get['Key'].location = c + Vector((-3.0, -3.6, 8.2)) * r      # higher than usual: a shorter shadow
    get['Key'].rotation_euler = (c - get['Key'].location).to_track_quat('-Z', 'Y').to_euler()
    glass_parts = [get['Ball'], *(o for o in get if o.name.startswith('Bubble'))]
    for li in ('Key', 'Fill', 'Rim'):                 # their hard square mirror images are not wanted in the ball: cards stand in
        get[li].visible_transmission = False
        spare(li, *glass_parts)
    for li in ('GlowMint', 'GlowCoral'):
        spare(li, *glass_parts)
    for ob in get['crystal'].children:                # seen by way of two or three turns in the glass the stand is only specks
        for o in (ob, *ob.children):
            if o.type == 'MESH' and ob.name not in ('BallCentre', 'RimInGlass'):
                o.visible_transmission = False
    # The window: one tall soft light, brighter at its top.
    card('Window', c + Vector((-4.6, -5.0, 6.2)) * r, c, (3.0 * r, 8.0 * r), 3.0, (1.0, 0.985, 0.96), through=False, soft=(0.22, 0.30), fall=0.9, glass=13)
    # Long feathered edges, left and right, along the rim of the ball.
    card('EdgeLeft', c + Vector((-4.6, 2.6, 2.6)) * r, c, (1.6 * r, 8.4 * r), 2.0, (0.80, 0.82, 1.0), through=False, soft=(0.5, 0.5), glass=3)
    card('EdgeRight', c + Vector((4.8, 1.8, 2.8)) * r, c, (1.4 * r, 8.4 * r), 2.0, (0.92, 0.95, 1.0), through=False, soft=(0.5, 0.5), glass=2.5)
    S['EdgeMint'] = card('EdgeMint', c + Vector((-3.2, 3.6, 1.7)) * r, c, (2.4 * r, 5.6 * r), 0.0, MINT, through=False, soft=(0.5, 0.5))
    S['EdgeCoral'] = card('EdgeCoral', c + Vector((3.2, 3.6, 1.7)) * r, c, (2.4 * r, 5.6 * r), 0.0, CORAL, through=False, soft=(0.5, 0.5))
    card('RimCard', c + Vector((3.0, 5.2, 3.6)) * r, c, (4.5 * r, 3.2 * r), 5.0, soft=(0.5, 0.5), through=False)
    # The table in front, warm, for the underside of the cup.
    card('Bounce', (-0.5 * r, -0.8 * r, 0.5 * MM), (-0.5 * r, -0.8 * r, 1), (3.8 * r, 3.0 * r), 0.75, (1.0, 0.82, 0.58), through=False, soft=(0.5, 0.5))
    card('Low', c + Vector((-2.0, -4.5, -0.6)) * r, c, (3.0 * r, 0.6 * r), 1.6, (1.0, 0.93, 0.85), through=False, soft=(0.45, 0.45))
