"""TheFinanceUI: a small desk safe in deep teal enamel. Pressed, the dial spins, the wheel turns, and the thick door swings open
on paper statements, gold coins and a chart that glows on a glass plate."""
import math, os, random
import bpy, bmesh
from mathutils import Matrix, Vector
import common as C
from kit import ease, part

CAMERA = dict(yaw=-24, pitch=12, lens=95)
FILL, RIM = 1.7, 0.75
MM = 0.001
FONT = os.path.join(C.HERE, '..', 'fonts', 'Archivo-Wide-600.ttf')
FACE = math.radians(90)             # turns a part made lying down to face the front

BODY_W, BODY_H, FRONT, BACK, FOOT = 270, 318, -115, 115, 22
MID = FOOT + BODY_H / 2             # height of the middle of the door
HINGE = (-124, -126)                # the door's upright axis
PLATE = -119.5                      # the door's front
PANEL = PLATE + 2.6                 # its sunk field, where the dial and the wheel stand
DIAL_Z, WHEEL_Z = MID + 59, MID - 51
SHELF = 166
FLOOR, ROOF = MID - 123, MID + 123  # of the room inside
OPEN = 104
AWAY = 62                           # the safe moves over by this much as the door opens, so that both states stand in the middle of the picture


# ---------------------------------------------------------------- shapes (all in millimetres)

def empty(name, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = C.link(bpy.data.objects.new(name, None), parent)
    ob.location, ob.rotation_euler = [v * MM for v in loc], rot
    return ob


def rrect(w, h, r, seg=12):
    r = max(0.01, min(r, w / 2, h / 2))
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / seg)), cy + r * math.sin(math.radians(a0 + 90 * k / seg))) for k in range(seg + 1)]
    return out


def loft(name, rings, mats, parent, centre_z=0.0, axis='Y', caps=(True, True), edge=0.0, seg=12):
    """Skin rounded rectangles (w, h, r, depth, material of the skin up to the next one) set one behind the other."""
    bm = bmesh.new()
    rows = []
    for w, h, r, d, *_ in rings:
        put = (lambda x, z: (x * MM, d * MM, (z + centre_z) * MM)) if axis == 'Y' else (lambda x, y: (x * MM, y * MM, d * MM))
        rows.append([bm.verts.new(put(x, z)) for x, z in rrect(w, h, r, seg)])
    n = len(rows[0])
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for k in range(n):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = rings[i][4] if len(rings[i]) > 4 else 0
    if caps[0]:
        bm.faces.new(rows[0]).material_index = rings[0][4] if len(rings[0]) > 4 else 0
    if caps[1]:
        bm.faces.new(rows[-1]).material_index = rings[-1][4] if len(rings[-1]) > 4 else 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    for m in mats:
        ob.data.materials.append(m)
    if edge:
        C.bevel(ob, edge * MM, 3, 30)
    return ob


def rounded(w, h, r, k, d0, d1, mat=0, steps=6, back=False):
    """Rings that round the edge of a loft by k: from its face at d0 to its full size at d1."""
    out = []
    for i in range(steps + 1):
        a = math.pi / 2 * i / steps
        s = k * (1 - math.sin(a))
        out.append((w - 2 * s, h - 2 * s, max(0.5, r - s), d0 + (d1 - d0) * (1 - math.cos(a)), mat))
    return out[::-1] if back else out


def box(name, size, loc, mat, parent, edge=0.6, rot=(0, 0, 0), segments=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=[s * MM for s in size])
    ob = C.mesh_object(name, bm, parent)
    ob.location, ob.rotation_euler = [v * MM for v in loc], rot
    if edge:
        C.bevel(ob, edge * MM, segments, 40)
    return C.assign(ob, mat)


def turned(name, profile, mat, parent, loc=(0, 0, 0), rot=(0, 0, 0), steps=128, edge=0.0):
    ob = C.lathe(name, [(r * MM, z * MM) for r, z in profile], steps, parent)
    ob.location, ob.rotation_euler = [v * MM for v in loc], rot
    if edge:
        C.bevel(ob, edge * MM, 3, 28)
    return C.assign(ob, mat)


def fluted(name, profile, flutes, mat, parent, per=8, sharp=1.0, loc=(0, 0, 0), rot=(0, 0, 0), edge=0.0):
    """A turned part whose radius waves round it: profile is (radius, height, depth of the flutes there)."""
    bm = bmesh.new()
    n = flutes * per
    rows = []
    for r, z, amp in profile:
        if r == 0:
            rows.append([bm.verts.new((0, 0, z * MM))])
            continue
        row = []
        for i in range(n):
            a = math.tau * i / n
            cut = (0.5 - 0.5 * math.cos(flutes * a)) ** sharp
            rr = (r - amp * cut) * MM
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z * MM)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    ob.location, ob.rotation_euler = [v * MM for v in loc], rot
    ob.data.set_sharp_from_angle(angle=math.radians(38))
    if edge:
        C.bevel(ob, edge * MM, 2, 50)
    return C.assign(ob, mat)


def rod(name, a, b, ra, rb, mat, parent, steps=48):
    """A round bar from a to b, thicker at one end if wanted."""
    a, b = Vector(a), Vector(b)
    h = (b - a).length
    k = min(ra, rb) * 0.12
    ob = turned(name, [(0, 0), (ra - k, 0), (ra, k), (rb, h - k), (rb - k, h), (0, h)], mat, parent, steps=steps)
    ob.matrix_local = Matrix.Translation(a * MM) @ (b - a).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    ob.data.set_sharp_from_angle(angle=math.radians(35))
    return ob


def wire(name, pts, r, mat, parent, matrix, cyclic=True, flat=1.0):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for p, (x, y) in zip(sp.points, pts):
        p.co = (x * MM, y * MM, 0, 1)
    sp.use_cyclic_u = cyclic
    cu.bevel_depth, cu.bevel_resolution = r * MM, 3
    ob = C.link(bpy.data.objects.new(name, cu), parent)
    ob.matrix_local = matrix @ Matrix.Diagonal((1, 1, flat, 1))
    cu.materials.append(mat)
    return ob


def notched(w, h, r, seg=10):
    """A frame line whose corners curve inward, as on old safes."""
    out = []
    for cx, cy, a0 in ((w / 2, h / 2, 270), (-w / 2, h / 2, 360), (-w / 2, -h / 2, 90), (w / 2, -h / 2, 180)):
        out += [(cx + r * math.cos(math.radians(a0 - 90 * k / seg)), cy + r * math.sin(math.radians(a0 - 90 * k / seg))) for k in range(seg + 1)]
    return out


def prism(name, line, z0, z1, mat, parent, edge=0.0):
    """A flat outline given thickness, from z0 to z1."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x * MM, y * MM, z0 * MM)) for x, y in line])
    g = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=[v for v in g['geom'] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, (z1 - z0) * MM))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent, smooth=False)
    if edge:
        C.bevel(ob, edge * MM, 2, 40)
    return C.assign(ob, mat)


def screw(parent, loc, rot, mat, dark, r=3.2, turn=0.0):
    s = empty('ScrewAt', parent, loc, rot)
    turned('Screw', [(0, 0.75), (r * 0.55, 0.68), (r * 0.9, 0.42), (r, 0.0), (r, -0.6)], mat, s, steps=40)
    box('Slot', (r * 1.72, r * 0.26, 0.5), (0, 0, 0.56), dark, s, edge=0, rot=(0, 0, turn))


# ---------------------------------------------------------------- materials

def bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


# Where hands, keys and years have rubbed the paint: a place on an edge, the way out from it, and the size of the rub along x, y, z.
RUBS = (((125.6, -112.6, 330.4), (0.55, -0.6, 0.58), (6.5, 6, 6.5)), ((105.6, -118.9, 51.4), (0.6, -0.55, -0.58), (6, 5.5, 6)),
        ((131.6, -111.4, 28.4), (0.6, -0.6, 0.5), (6.5, 6.5, 4.5)), ((-119, -113.4, 332.0), (-0.45, -0.65, 0.6), (6.5, 4.5, 4.5)))


def enamel(name, color, peel=0.10):
    """Sprayed enamel: orange peel in the gloss, a slightly uneven colour, and a few soft rubs on the outermost edges, through the primer to the steel."""
    mat = C.principled(name, color, 0.36, 0.0, Coat_Weight=0.6, Coat_Roughness=0.07, Coat_IOR=1.5)
    nt, b = mat.node_tree, bsdf(mat)
    N = lambda kind, **inputs: _node(nt, kind, inputs)
    L = nt.links.new

    def ramp(value, a, z, lo=0.0, hi=1.0, smooth=True):
        n = N('MapRange')
        n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
        for k, v in (('From Min', a), ('From Max', z), ('To Min', lo), ('To Max', hi)):
            n.inputs[k].default_value = v
        L(value, n.inputs['Value'])
        return n.outputs[0]

    coord = N('TexCoord').outputs['Object']
    peel_n = N('TexNoise', Scale=420.0, Detail=2.0, Roughness=0.4)
    broad = N('TexNoise', Scale=16.0, Detail=5.0)
    frayed = N('TexNoise', Scale=260.0, Detail=3.0, Roughness=0.55)
    for n in (peel_n, broad, frayed):
        L(coord, n.inputs['Vector'])
    bump = N('Bump', Strength=peel, Distance=0.0006)
    L(peel_n.outputs['Fac'], bump.inputs['Height'])
    L(bump.outputs['Normal'], b.inputs['Normal']), L(bump.outputs['Normal'], b.inputs['Coat Normal'])
    L(ramp(broad.outputs['Fac'], 0.3, 0.7, 0.045, 0.12, False), b.inputs['Coat Roughness'])
    # How near the nearest rub is: 1 at its rim, 0 in its middle. Its centre lies outside the metal, so that only the crest of the edge is touched.
    near = None
    for at, way, size in RUBS:
        k = Vector(way).normalized()
        c = [(p + w * 0.72 * min(size)) * MM for p, w in zip(at, k)]
        off, far = N('VectorMath'), N('VectorMath')
        off.operation, far.operation = 'SUBTRACT', 'LENGTH'
        off.inputs[1].default_value = c
        fit = N('VectorMath')
        fit.operation, fit.inputs[1].default_value = 'DIVIDE', [v * MM for v in size]
        L(coord, off.inputs[0]), L(off.outputs[0], fit.inputs[0]), L(fit.outputs[0], far.inputs[0])
        if near is None:
            near = far.outputs['Value']
        else:
            low = N('Math')
            low.operation = 'MINIMUM'
            L(near, low.inputs[0]), L(far.outputs['Value'], low.inputs[1])
            near = low.outputs[0]
    rough = N('Math')
    rough.operation = 'ADD'
    L(near, rough.inputs[0]), L(ramp(frayed.outputs['Fac'], 0.25, 0.75, -0.16, 0.16, False), rough.inputs[1])
    primer, steel = ramp(rough.outputs[0], 1.04, 0.90), ramp(rough.outputs[0], 0.92, 0.80)
    tone, mid, top = N('MixRGB'), N('MixRGB'), N('MixRGB')
    tone.inputs[1].default_value = (*[c * 0.86 for c in color], 1)
    tone.inputs[2].default_value = (*[c * 1.14 for c in color], 1)
    mid.inputs[2].default_value = (0.055, 0.115, 0.13, 1)
    top.inputs[2].default_value = (0.24, 0.245, 0.25, 1)
    L(broad.outputs['Fac'], tone.inputs[0])
    L(primer, mid.inputs[0]), L(tone.outputs[0], mid.inputs[1])
    L(steel, top.inputs[0]), L(mid.outputs[0], top.inputs[1])
    L(top.outputs[0], b.inputs['Base Color'])
    L(steel, b.inputs['Metallic'])
    L(ramp(primer, 0, 1, 0.6, 0.0), b.inputs['Coat Weight'])
    return mat


def machined(name, color, rough, along='Y'):
    """Milled steel: fine lines that run round the part, one beside the other along its depth."""
    mat = C.principled(name, color, rough, 1.0)
    nt, b = mat.node_tree, bsdf(mat)
    coord, stretch, lines, r = (nt.nodes.new('ShaderNode' + k) for k in ('TexCoord', 'Mapping', 'TexNoise', 'MapRange'))
    stretch.inputs['Scale'].default_value = [900 if a == along else 1.5 for a in 'XYZ']
    lines.inputs['Scale'].default_value, lines.inputs['Detail'].default_value = 1.0, 1.0
    r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = 0.3, 0.7
    r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = rough - 0.025, rough + 0.025
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.03, 0.0001
    L = nt.links.new
    L(coord.outputs['Object'], stretch.inputs['Vector']), L(stretch.outputs[0], lines.inputs['Vector'])
    L(lines.outputs['Fac'], r.inputs['Value']), L(r.outputs[0], b.inputs['Roughness'])
    L(lines.outputs['Fac'], bump.inputs['Height']), L(bump.outputs[0], b.inputs['Normal'])
    return mat


def pane(name):
    """Clear glass seen face on: the light goes straight through it, it mirrors a little, and one soft sheen crosses it."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = lambda kind, **inputs: _node(nt, kind, inputs)
    L = nt.links.new
    clear, mirror, sheen = N('BsdfTransparent'), N('BsdfGlossy', Roughness=0.0), N('Emission', Color=(1.0, 0.93, 0.84, 1))
    clear.inputs[0].default_value = (0.95, 0.985, 0.975, 1)
    fres, mix, add, out = N('Fresnel', IOR=1.45), N('MixShader'), N('AddShader'), N('OutputMaterial')
    coord, sep, slant, band = N('TexCoord'), N('SeparateXYZ'), N('Math'), N('ValToRGB')
    slant.operation = 'MULTIPLY_ADD'                     # a slanting line across the pane
    slant.inputs[1].default_value = 0.42
    L(coord.outputs['Generated'], sep.inputs[0]), L(sep.outputs['Z'], slant.inputs[0])
    slant_x = N('Math')
    slant_x.operation = 'SUBTRACT'
    L(sep.outputs['X'], slant_x.inputs[0]), L(slant.outputs[0], slant_x.inputs[1])
    L(slant_x.outputs[0], band.inputs[0])
    stops = [(0.0, 0.0), (0.02, 0.0), (0.05, 0.05), (0.17, 0.035), (0.20, 0.0), (0.225, 0.0), (0.24, 0.028), (0.27, 0.02), (0.285, 0.0)]
    while len(band.color_ramp.elements) < len(stops):
        band.color_ramp.elements.new(0.5)
    for el, (at, v) in zip(band.color_ramp.elements, stops):
        el.position, el.color = at, (v, v, v, 1)
    L(band.outputs[0], sheen.inputs['Strength'])
    less = N('Math')
    less.operation, less.inputs[1].default_value = 'MULTIPLY', 0.45
    L(fres.outputs[0], less.inputs[0]), L(less.outputs[0], mix.inputs[0]), L(clear.outputs[0], mix.inputs[1]), L(mirror.outputs[0], mix.inputs[2])
    L(mix.outputs[0], add.inputs[0]), L(sheen.outputs[0], add.inputs[1]), L(add.outputs[0], out.inputs[0])
    return mat


def hazed(name, tint, tall):
    """The light a bar leaves in the glass round it, gone a few millimetres away. `Power` turns it up."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = lambda kind, **inputs: _node(nt, kind, inputs)
    L = nt.links.new
    coord, sep, clear, glow, add, out = N('TexCoord'), N('SeparateXYZ'), N('BsdfTransparent'), N('Emission', Color=(*tint, 1)), N('AddShader'), N('OutputMaterial')
    L(coord.outputs['Object'], sep.inputs[0])
    off = []
    for axis, half in (('X', 4.7), ('Z', tall / 2)):
        size, past = N('Math'), N('Math')
        size.operation, past.operation = 'ABSOLUTE', 'SUBTRACT'
        past.inputs[1].default_value, past.use_clamp = (half - 1.0) * MM, True
        L(sep.outputs[axis], size.inputs[0]), L(size.outputs[0], past.inputs[0])
        off.append(past.outputs[0])
    far = N('Math')
    far.operation = 'POWER'
    both, fade, force = N('CombineXYZ'), N('MapRange'), N('Math')
    L(off[0], both.inputs[0]), L(off[1], both.inputs[1])
    length = N('VectorMath')
    length.operation = 'LENGTH'
    L(both.outputs[0], length.inputs[0])
    fade.inputs['From Min'].default_value, fade.inputs['From Max'].default_value = 8.0 * MM, 0.0
    L(length.outputs['Value'], fade.inputs['Value']), L(fade.outputs[0], far.inputs[0])
    far.inputs[1].default_value = 2.4
    force.operation, force.name = 'MULTIPLY', 'Power'
    L(far.outputs[0], force.inputs[0]), L(force.outputs[0], glow.inputs['Strength'])
    L(clear.outputs[0], add.inputs[0]), L(glow.outputs[0], add.inputs[1]), L(add.outputs[0], out.inputs[0])
    return mat


def alight(name, deep, bright):
    """A rod of light: hottest along its middle, deeper toward its sides and its foot. `Power` turns it up."""
    mat = C.principled(name, tuple(c * 0.25 for c in deep), 0.25, 0.0, Coat_Weight=0.5, Coat_Roughness=0.05)
    nt, b = mat.node_tree, bsdf(mat)
    N = lambda kind, **inputs: _node(nt, kind, inputs)
    L = nt.links.new
    coord, sep = N('TexCoord'), N('SeparateXYZ')
    core, up, both, mix, force = N('ValToRGB'), N('MapRange'), N('Math'), N('MixRGB'), N('Math')
    core.color_ramp.interpolation = 'EASE'
    core.color_ramp.elements.new(0.5)
    for el, (at, v) in zip(core.color_ramp.elements, ((0.0, 0.0), (0.5, 1.0), (1.0, 0.0))):
        el.position, el.color = at, (v, v, v, 1)
    up.inputs['To Min'].default_value, up.inputs['To Max'].default_value = 0.35, 1.0
    both.operation = force.operation = 'MULTIPLY'
    force.name = 'Power'
    mix.inputs[1].default_value, mix.inputs[2].default_value = (*deep, 1), (*bright, 1)
    L(coord.outputs['Generated'], sep.inputs[0]), L(sep.outputs['X'], core.inputs[0]), L(sep.outputs['Z'], up.inputs['Value'])
    L(core.outputs[0], both.inputs[0]), L(up.outputs[0], both.inputs[1])
    L(both.outputs[0], mix.inputs[0]), L(mix.outputs[0], b.inputs['Emission Color'])
    glow = N('MapRange')
    glow.inputs['To Min'].default_value, glow.inputs['To Max'].default_value = 0.55, 1.0
    L(both.outputs[0], glow.inputs['Value']), L(glow.outputs[0], force.inputs[0]), L(force.outputs[0], b.inputs['Emission Strength'])
    return mat


def _node(nt, kind, inputs):
    n = nt.nodes.new('ShaderNode' + kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def spun(mat, amount=0.75):
    """Turned metal: the fine circles of the lathe pull the highlights into a fan."""
    nt, b = mat.node_tree, bsdf(mat)
    tan = nt.nodes.new('ShaderNodeTangent')
    tan.direction_type, tan.axis = 'RADIAL', 'Z'
    b.inputs['Anisotropic'].default_value = amount
    nt.links.new(tan.outputs[0], b.inputs['Tangent'])
    return mat


def materials():
    m = {}
    m['teal'] = enamel('Enamel', (0.0055, 0.064, 0.086))
    m['brass'] = C.roughness_breakup(C.principled('Brass', (0.86, 0.60, 0.24), 0.20, 1.0), scale=130, amount=0.07)
    m['dial'] = C.roughness_breakup(spun(C.principled('BrassSpun', (0.88, 0.64, 0.29), 0.30, 1.0)), scale=600, amount=0.05)
    m['line'] = C.principled('GoldLine', (0.90, 0.64, 0.26), 0.28, 1.0)
    m['chrome'] = C.roughness_breakup(C.principled('Nickel', (0.80, 0.79, 0.77), 0.09, 1.0), scale=60, amount=0.04)
    m['steel'] = machined('Machined', (0.44, 0.45, 0.46), 0.24)
    m['bright'] = C.principled('Bright', (0.60, 0.61, 0.62), 0.22, 1.0)
    m['plate'] = C.roughness_breakup(C.principled('Cover', (0.68, 0.68, 0.67), 0.32, 1.0, Anisotropic=0.6), scale=60, amount=0.06, stretch=(1, 1, 45))
    m['dark'] = C.principled('Fill', (0.012, 0.012, 0.014), 0.55)
    m['felt'] = C.roughness_breakup(C.principled('Felt', (0.135, 0.011, 0.018), 0.95, Sheen_Weight=0.35, Sheen_Roughness=0.4, Sheen_Tint=(1.0, 0.45, 0.42)), scale=1500, amount=0.04, bump=0.25)
    m['gold'] = C.roughness_breakup(C.principled('Coin', (1.0, 0.79, 0.38), 0.20, 1.0), scale=300, amount=0.02)
    m['edge'] = C.principled('ChartEdge', (0.45, 0.90, 0.78), 0.08, 0.0, Transmission_Weight=0.7, IOR=1.5, Emission_Color=(0.25, 1.0, 0.75), Emission_Strength=0.16)
    m['glass'] = pane('ChartGlass')
    return m


# ---------------------------------------------------------------- the safe

def build(scene):
    random.seed(12)
    m = materials()
    root = empty('safe', None)
    body(root, m)
    hinges(root, m)
    pivot = empty('DoorPivot', root, (*HINGE, 0))
    inside(root, m)
    door(empty('Door', pivot, (-HINGE[0], -HINGE[1], 0)), m)
    return root


def body(root, m):
    W, H, R = BODY_W, BODY_H, 24
    rings = rounded(W, H, R, 8, BACK, BACK - 8)
    rings += rounded(W, H, R, 7, FRONT, FRONT + 7, back=True)
    rings[-1] = (*rings[-1][:4], 0)
    rings += [(222.6, 270.6, 11, FRONT, 1), (222.6, 270.6, 11, -101.5, 1), (214, 262, 10, -101.5, 1), (214, 262, 10, -78, 1), (196, 244, 8, -78, 1), (196, 244, 8, -62, 2),
              (212, 246, 4, -62, 2), (212, 246, 4, 85, 2)]
    loft('Body', rings, [m['teal'], m['steel'], m['felt']], root, MID, edge=1.0, seg=16)

    # The base: a stepped plinth on four turned brass feet.
    loft('Plinth', [(262, 222, 20, FOOT - 3, 0), (278, 238, 26, FOOT - 3, 0), (278, 238, 26, FOOT + 7, 0), (272, 232, 24, FOOT + 12, 0), (262, 222, 20, FOOT + 12, 0)],
         [m['teal']], root, axis='Z', edge=1.6, seg=14)
    for x in (-108, 108):
        for y in (-88, 88):
            turned('Foot', [(0, 0), (10.5, 0), (14, 1.6), (16.4, 5.4), (16.6, 8.6), (14.6, 12.4), (11.4, 14.2), (11.4, 15.4), (14.4, 16.2), (14.4, 19.5), (0, 19.5)],
                   m['brass'], root, (x, y, 0), edge=0.5)

    # A gold line round each side and the top.
    turn = lambda deg, axis: Matrix.Rotation(math.radians(deg), 4, axis)
    for sx in (-1, 1):
        at = Matrix.Translation((sx * W / 2 * MM, 0, MID * MM)) @ turn(90, 'Z') @ turn(90, 'X')
        wire('SideLine', notched(186, 264, 14), 0.75, m['line'], root, at, flat=0.35)
        wire('SideLineIn', notched(177, 255, 14), 0.32, m['line'], root, at, flat=0.35)
    wire('TopLine', notched(216, 184, 14), 0.75, m['line'], root, Matrix.Translation((0, 0, (FOOT + H) * MM)), flat=0.35)


def hinges(root, m):
    """Two big outside hinges: the middle knuckle and its strap move with the door, the rest is on the body."""
    hx, hy = HINGE
    for z in (MID + 86, MID - 86):
        for k, dz in enumerate((-19, 19)):
            turned('Knuckle', [(0, -8.6), (7.4, -8.6), (8, -8), (8, 8), (7.4, 8.6), (0, 8.6)], m['brass'], root, (hx, hy, z + dz), steps=64)
        for s in (-1, 1):
            turned('Finial', [(4.6, 0), (6.6, 0.6), (6.6, 2.0), (4.0, 3.0), (3.6, 4.0), (4.9, 5.8), (4.9, 7.6), (3.3, 9.6), (0, 10.4)], m['brass'], root, (hx, hy, z + s * 27.6),
                   rot=(0, 0 if s > 0 else math.pi, 0), steps=48)
        # Body leaf: bent round the corner of the safe.
        bm = bmesh.new()
        inner, r0 = [], 7.0
        cx, cy = -BODY_W / 2 + r0, FRONT + r0
        line = [(hx + 5, FRONT)] + [(cx + r0 * math.cos(math.radians(a)), cy + r0 * math.sin(math.radians(a))) for a in range(270, 179, -10)] + [(-BODY_W / 2, FRONT + 52)]
        out = [(hx + 5, FRONT - 2.4)] + [(cx + (r0 + 2.4) * math.cos(math.radians(a)), cy + (r0 + 2.4) * math.sin(math.radians(a))) for a in range(270, 179, -10)] + [(-BODY_W / 2 - 2.4, FRONT + 52)]
        loop = [bm.verts.new((x * MM, y * MM, -26 * MM)) for x, y in line + out[::-1]]
        face = bm.faces.new(loop)
        top = bmesh.ops.extrude_face_region(bm, geom=[face])
        bmesh.ops.translate(bm, verts=[v for v in top['geom'] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, 52 * MM))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        leaf = C.mesh_object('BodyLeaf', bm, root)
        leaf.location = (0, 0, z * MM)
        C.assign(C.bevel(leaf, 0.7 * MM, 3, 40), m['brass'])
        for dz, y in ((-15, -76), (15, -76), (0, -90)):
            screw(root, (-BODY_W / 2 - 2.3, y, z + dz), (math.pi / 2, 0, -math.pi / 2), m['brass'], m['dark'], 3.6, 0.5 + dz)


def door(d, m):
    # Outer plate with a sunk field, then the plug in two deep machined steps.
    w, h = 220, 268
    face = [(180, 228, 7, PANEL, 0), (196, 244, 9, PANEL, 0), (199, 247, 10, PANEL - 0.8, 0), (202, 250, 11, PANEL - 2.2, 0), (205, 253, 11, PLATE, 0)]
    face += rounded(w, h, 13, 3.2, PLATE, PLATE + 3.2)
    face += [(w, h, 13, -103, 1), (200, 248, 10, -103, 1), (200, 248, 10, -80, 1), (176, 224, 8, -80, 1), (176, 224, 8, -52, 1), (166, 214, 6, -52, 2), (166, 214, 6, -54, 2)]
    loft('DoorBlock', face, [m['teal'], m['steel'], m['felt']], d, MID, edge=1.1, seg=14)
    up = Matrix.Translation((0, PANEL * MM, MID * MM)) @ Matrix.Rotation(FACE, 4, 'X')
    wire('DoorLine', notched(186, 234, 15), 0.8, m['line'], d, up, flat=0.4)
    wire('DoorLineIn', notched(178, 226, 15), 0.34, m['line'], d, up, flat=0.4)

    # Hinge straps on the door.
    hx, hy = HINGE
    for z in (MID + 86, MID - 86):
        turned('KnuckleDoor', [(0, -9.6), (7.4, -9.6), (8, -9), (8, 9), (7.4, 9.6), (0, 9.6)], m['brass'], d, (hx, hy, z), steps=64)
        box('Strap', (46, 3.2, 17.6), (hx + 25, PLATE - 1.5, z), m['brass'], d, 0.8)
        turned('StrapEnd', [(0, 1.6), (12.2, 1.6), (13, 0.8), (13, -1.6), (0, -1.6)], m['brass'], d, (hx + 48, PLATE - 1.5, z), (FACE, 0, 0), steps=72)
        for x in (24, 48):
            screw(d, (hx + x, PLATE - 3.05, z), (FACE, 0, 0), m['brass'], m['dark'], 3.4, x * 1.3)

    dial(empty('DialAt', d, (0, PANEL, DIAL_Z), (FACE, 0, 0)), m)
    wheel(empty('WheelAt', d, (0, PANEL, WHEEL_Z), (FACE, 0, 0)), m)
    works(d, m)


def dial(at, m):
    turned('DialSeat', [(0, 0), (45.5, 0), (46.5, 0.8), (46.5, 3.4), (45.2, 5.4), (43.2, 6.0), (41.6, 5.4), (41.4, 2.0), (0, 2.0)], m['brass'], at, edge=0.35, steps=192)
    # The mark the numbers are read against.
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x * MM, y * MM, 0)) for x, y in ((-2.6, 47.0), (0, 42.6), (2.6, 47.0))])
    g = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=[v for v in g['geom'] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, 2 * MM))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mark = C.mesh_object('DialMark', bm, at, smooth=False)
    mark.location = (0, 0, 5.2 * MM)
    C.assign(mark, C.principled('Mark', (0.62, 0.03, 0.02), 0.35, Coat_Weight=0.6))

    spin = empty('Dial', at)
    top = 8.0
    turned('DialFace', [(0, 2.4), (39.8, 2.4), (40.6, 3.2), (40.6, 6.4), (39.4, top), (17, top), (0, top)], m['dial'], spin, edge=0.3, steps=192)
    bm = bmesh.new()
    for i in range(100):
        a = math.tau * i / 100
        r0, r1, hw = (31.6, 38.6, 0.42) if i % 10 == 0 else (34.6, 38.6, 0.30) if i % 5 == 0 else (36.0, 38.6, 0.20)
        c, s = math.cos(a), math.sin(a)
        bm.faces.new([bm.verts.new(((s * r + c * k) * MM, (c * r - s * k) * MM, (top + 0.04) * MM)) for r, k in ((r0, -hw), (r1, -hw), (r1, hw), (r0, hw))])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    C.assign(C.mesh_object('DialTicks', bm, spin, smooth=False), m['dark'])
    for i in range(10):
        t = C.text_mesh('DialNumber', str(i * 10), 6.6 * MM, FONT, parent=spin)
        a = math.tau * i / 10
        t.location = (26.4 * MM * math.sin(a), 26.4 * MM * math.cos(a), (top + 0.05) * MM)
        t.rotation_euler = (0, 0, -a)
        t.data.materials.append(m['dark'])
    fluted('DialKnob', [(18.4, top - 0.2, 0), (18.4, top + 1.4, 0), (16.6, top + 2.4, 0), (16.2, top + 3.4, 0.2), (17.0, top + 4.6, 1.0), (16.6, top + 17.5, 1.0), (15.4, top + 19.2, 0.4),
                        (14.2, top + 19.8, 0), (12.6, top + 19.6, 0), (11.4, top + 18.8, 0), (0, top + 18.4, 0)], 30, m['brass'], spin, per=10, sharp=1.6)


def wheel(at, m):
    turned('WheelSeat', [(0, 0), (24, 0), (25, 0.8), (25, 2.6), (22.6, 4.4), (16, 5.2), (14, 7.4), (0, 7.4)], m['brass'], at, edge=0.35, steps=128)
    for k in range(3):
        a = math.tau * k / 3 + math.pi / 2 + math.pi / 3
        screw(at, (20.4 * math.cos(a), 20.4 * math.sin(a), 4.4), (0, 0, 0), m['brass'], m['dark'], 2.2, a)
    w = empty('Wheel', at)
    z = 21
    turned('Hub', [(0, 6), (10, 6), (10, 10), (11, 12), (15.6, 13.6), (17, 16), (17, 25.5), (15.6, 28), (12, 29.8), (10, 30), (0, 30)], m['chrome'], w, edge=0.6, steps=128)
    turned('HubCap', [(9.7, 29.6), (9.7, 30.8), (8.6, 32.2), (5.2, 33.5), (0, 34)], m['brass'], w, steps=96)
    ring = C.link(bpy.data.objects.new('Ring', _torus(37.0, 4.3)), w)
    ring.location = (0, 0, z * MM)
    C.assign(ring, m['chrome'])
    for k in range(3):
        a = math.tau * k / 3 + math.pi / 2
        c, s = math.cos(a), math.sin(a)
        arm = empty('Arm', w, (0, 0, z))
        arm.matrix_local = Matrix.Translation((0, 0, z * MM)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        turned('Spoke', [(0, 10), (7.4, 10), (6.4, 17), (5.4, 25), (5.0, 31), (5.6, 32.6), (6.0, 37), (5.6, 41), (4.4, 42.2), (4.0, 43.4), (4.6, 44.4), (6.4, 46.0), (7.4, 48.6), (7.4, 50.6), (6.3, 53.4),
                         (3.8, 55.3), (0, 56)], m['chrome'], arm, steps=64)


def _torus(R, r, n=192, k=32):
    bm = bmesh.new()
    rows = [[bm.verts.new(((R + r * math.cos(b)) * math.cos(a) * MM, (R + r * math.cos(b)) * math.sin(a) * MM, r * math.sin(b) * MM))
             for b in (math.tau * j / k for j in range(k))] for a in (math.tau * i / n for i in range(n))]
    for i in range(n):
        for j in range(k):
            bm.faces.new((rows[i][j], rows[(i + 1) % n][j], rows[(i + 1) % n][(j + 1) % k], rows[i][(j + 1) % k])).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('Torus')
    bm.to_mesh(me)
    bm.free()
    return me


BOLTS = (-72, 0, 72)
THROW, REST = 15, 4     # how far the bolts reach, and how much of them still shows when they are drawn
BOLT_Y = -66            # the middle of the plug's last step
TEETH, MODULE = 18, 2.2
PITCH_R = TEETH * MODULE / 2


def works(d, m):
    """The back of the door: a brushed cover, and on it the bar that carries the three bolts, driven by a toothed wheel."""
    y = -52                                                                   # the back of the plug
    slide = empty('Bolts', d)
    for z in BOLTS:
        # They come out through the plug's side.
        bolt = turned('Bolt', [(0, 0), (6.9, 0), (7.4, 0.5), (7.4, 34), (6.2, 36.2), (0, 36.2)], m['chrome'], slide, (88 - 36.2 + THROW, BOLT_Y, MID + z), (0, FACE, 0), steps=64, edge=0.3)
        turned('BoltCollar', [(7.7, 0), (10.4, 0), (10.8, 0.4), (10.8, 1.1), (10.0, 1.7), (7.9, 1.7), (7.7, 1.5)], m['brass'], d, (87.9, BOLT_Y, MID + z), (0, FACE, 0), steps=72)
    loft('Cover', rounded(158, 206, 6, 0.8, y + 1.8, y + 1.0) + [(158, 206, 6, y - 1.8, 0)], [m['plate']], d, MID, edge=0)
    for x in (-72, 72):
        for z in (-95, 95):
            screw(d, (x, y + 1.7, MID + z), (-FACE, 0, 0), m['chrome'], m['dark'], 3.4, x + z)
    box('Carrier', (13, 5, 166), (52, y + 5.4, MID), m['brass'], slide, 0.9)
    for z in BOLTS:
        box('Finger', (34, 4.4, 11), (62 - 14, y + 5.4, MID + z), m['brass'], slide, 0.9)
        screw(slide, (52, y + 7.8, MID + z), (-FACE, 0, 0), m['chrome'], m['dark'], 3.4, z * 0.7)
    for z in (-37, 37):
        box('Guide', (24, 8.6, 13), (52, y + 5.4, MID + z), m['bright'], d, 1.0)
        for x in (43, 61):
            screw(d, (x, y + 9.6, MID + z), (-FACE, 0, 0), m['chrome'], m['dark'], 2.2, x)
    # A rack on that bar, and the wheel that drives it: the same teeth on both.
    gear_at = empty('GearAt', d, (0, y + 1.6, WHEEL_Z), (-FACE, 0, 0))
    rail = empty('Rail', slide, (0, y + 1.6, WHEEL_Z), (-FACE, 0, 0))
    pitch, line = math.pi * MODULE, []
    for k in range(-5, 7):
        line += [(k * pitch + s * MODULE, -(PITCH_R + e * MODULE)) for s, e in ((-1.10, 1.2), (-0.30, -0.95), (0.30, -0.95), (1.10, 1.2))]
    top = -(PITCH_R + 10.5)
    prism('Rack', line + [(line[-1][0], top), (line[0][0], top)], 0.7, 5.6, m['bright'], rail, 0.25)
    for x in (-24, 20):
        box('RackKeeper', (9, 8.4, 8), (x, y + 5.0, WHEEL_Z + PITCH_R + 12.6), m['bright'], d, 0.9)
        screw(d, (x, y + 9.2, WHEEL_Z + PITCH_R + 13.6), (-FACE, 0, 0), m['chrome'], m['dark'], 2.2, x)
    gear, line = empty('Gear', gear_at), []
    for k in range(TEETH):
        a = math.tau * (k + 0.5) / TEETH - math.pi / 2          # a gap where the rack's tooth comes down
        for s, e in ((-1.10, -1.25), (-0.68, 0.0), (-0.53, 0.45), (-0.28, 0.95), (0.28, 0.95), (0.53, 0.45), (0.68, 0.0), (1.10, -1.25)):
            rr = PITCH_R + e * MODULE
            line.append((rr * math.cos(a + s * MODULE / rr), rr * math.sin(a + s * MODULE / rr)))
    prism('GearWheel', line, 0.7, 5.6, m['brass'], gear, 0.22)
    turned('GearFace', [(15.4, 5.5), (15.4, 6.3), (14.8, 6.6), (14.0, 6.6), (13.6, 6.2), (13.6, 5.5)], m['brass'], gear, steps=96)
    turned('GearBoss', [(0, 11), (4.6, 11), (5.6, 10), (5.6, 6), (8, 6.4), (8, 5)], m['chrome'], gear, steps=64)
    for k in range(5):
        a = math.tau * k / 5
        turned('GearHole', [(0, 5.66), (1.9, 5.66), (1.9, 5.2)], m['dark'], gear, (10.6 * math.cos(a), 10.6 * math.sin(a), 0), steps=32)
    # The lock's case, behind the dial.
    loft('LockCase', rounded(58, 46, 5, 1.6, y + 13, y + 11.4) + [(58, 46, 5, y + 1, 0)], [m['teal']], d, DIAL_Z).location.x = -14 * MM
    turned('LockCap', [(0, 2.4), (9, 2.2), (10.4, 1.2), (10.4, -0.4)], m['brass'], d, (-14, y + 13, DIAL_Z), (-FACE, 0, 0), steps=72)
    for x in (-36, 8):
        for z in (-16, 16):
            screw(d, (x, y + 13, DIAL_Z + z), (-FACE, 0, 0), m['chrome'], m['dark'], 2.4, x * z)


# ---------------------------------------------------------------- what it keeps

INKS = {'coral': (0.80, 0.10, 0.05), 'mint': (0.03, 0.42, 0.30), 'sun': (0.92, 0.50, 0.03), 'blue': (0.03, 0.16, 0.62)}


def inside(root, m):
    papers = [C.principled(f'Sheet{i}', c, 0.8) for i, c in enumerate(((0.74, 0.71, 0.64), (0.66, 0.63, 0.56), (0.78, 0.76, 0.70)))]
    inks = {k: C.principled('Tab' + k, c, 0.5, Coat_Weight=0.15) for k, c in INKS.items()}
    ink = C.principled('Ink', (0.03, 0.04, 0.07), 0.7)

    # The shelf, on a brass-edged plate.
    box('Shelf', (211, 119, 4), (0, 25, SHELF - 2), m['plate'], root, 0.8)
    box('ShelfLip', (211, 3, 8), (0, -35.6, SHELF - 3.4), m['brass'], root, 0.9)

    # Two bundles of statements, each in a paper band, with coloured tabs at the front.
    z, step = FLOOR + 1.4, 2.5
    for b, (x, y, deg, n, col) in enumerate(((-45, 2, 1.0, 7, 'mint'), (-41, 5, -3.6, 6, 'blue'))):
        at = empty('Bundle', root, (x, y, z), (0, 0, math.radians(deg)))
        box('Folder', (110, 80, 1.4), (0, 0, -0.7), inks[col], at, 0.4)
        for i in range(n):
            last = i == n - 1
            box('Statement', (105, 75, 2.05), (0 if last else random.uniform(-0.9, 0.9), 0 if last else random.uniform(-0.9, 0.9), (i + 0.5) * step), papers[2 if last else i % 2], at, 0.35,
                (0, 0, 0 if last else math.radians(random.uniform(-0.5, 0.5))), 2)
        h = n * step - 0.2
        box('Band', (15, 78.4, h + 1.5), (30, 0, h / 2), inks[col], at, 0.6)
        for k, (tx, tab) in enumerate(((-41, 'coral'), (-22, 'sun'), (-3, 'mint' if b else 'blue'))):
            box('Tab', (15, 13, 0.8), (tx, -41.5, (1 + (k * 2 + b) % (n - 1)) * step - 0.2), inks[tab], at, 0.3)
        page(at, 105, 75, h + 0.06, ink, inks, '1,920.40')
        z += h + 3.4

    # The latest one stands behind them on a board, under a brass clip.
    board = empty('Board', root, (-42, 58, FLOOR + 0.6), (math.radians(77), 0, math.radians(1.5)))
    box('BoardBack', (112, 78, 2.4), (0, 39, -1.4), inks['coral'], board, 0.9)
    for i in range(3):
        box('Statement', (103, 72, 0.5), (0.5 * i - 0.5, 37.4 - 0.4 * i, 0.2 + 0.55 * i), papers[(1, 0, 2)[i]], board, 0.15, segments=2)
    page(board, 103, 72, 1.62, ink, inks, '2,480.75', 36.6)
    box('Clip', (30, 7, 3.4), (0, 74.5, 2.0), m['brass'], board, 1.2)
    rod('ClipRoll', (-15, 78.2, 3.0), (15, 78.2, 3.0), 2.3, 2.3, m['brass'], board, 32)

    # Coins, and one that leans on them.
    for x, y, n in ((31, 0, 9), (64, -13, 6), (38, -34, 3)):
        for i in range(n):
            coin(root, m, (x + random.uniform(-0.9, 0.9), y + random.uniform(-0.9, 0.9), FLOOR + i * 4.15), random.uniform(0, 6))
    lean = empty('CoinLean', root, (71, -40.5, FLOOR + 14.9), (math.radians(68), 0, math.radians(-14)))
    coin(lean, m, (0, 0, -2), 0.0)
    chart(root, m)

    # A lamp on the back wall, a warm glass tube between brass caps; under the shelf only a small one, out of sight.
    warm = (1.0, 0.70, 0.40)
    x, zz, y, w = -36, ROOF - 39, 69, 92
    C.assign(rod('LampTube', (x - w / 2, y, zz), (x + w / 2, y, zz), 3.0, 3.0, m['brass'], root), C.emission('LampGlow', (1.0, 0.66, 0.33), 1.0))
    for sx in (-1, 1):
        rod('LampCap', (x + sx * (w / 2 - 1), y, zz), (x + sx * (w / 2 + 9), y, zz), 4.4, 4.4, m['brass'], root)
        rod('LampArm', (x + sx * (w / 2 + 4), y, zz), (x + sx * (w / 2 + 4), 85, zz), 2.2, 2.2, m['brass'], root, 24)
    bpy.data.objects['LampTube'].visible_shadow = False
    for name, at, size, deg in (('Roof', (x, y - 1, zz - 1), w, 28), ('Under', (0, -26, SHELF - 6), 150, 24)):
        li = C.area_light('Light' + name, (0, 0, 0), (0, 0, -1), size * MM, 1.0, warm, size_y=5 * MM)
        li.parent = root
        li.location, li.rotation_euler = [v * MM for v in at], (math.radians(deg), 0, 0)
        li.visible_camera = False


def page(at, w, h, z, ink, inks, sum_, mid=0.0):
    """A statement's page, lying at height z: a mark and a heading, the balance, a table of entries and a small chart."""
    x0, y1 = -w / 2 + 6, mid + h / 2 - 6

    def mark(x, y, bw, bh, mat):
        box('Print', (bw, bh, 0.05), (x + bw / 2, y - bh / 2, z), mat, at, 0)

    def word(body, x, y, size, mat, align='LEFT'):
        t = C.text_mesh('PrintNumber', body, size * MM, FONT, parent=at, align=align)
        t.location = (x * MM, y * MM, (z + 0.05) * MM)
        t.data.materials.append(mat)
    turned('PrintMark', [(0, 0.04), (4.6, 0.04), (4.6, 0)], inks['coral'], at, (x0 + 4.6, y1 - 4.2, z), steps=48)
    mark(x0 + 13, y1 - 0.8, 26, 2.6, ink), mark(x0 + 13, y1 - 5.6, 17, 1.4, ink)
    word('$' + sum_, w / 2 - 6, y1 - 4.4, 8.6, ink, 'RIGHT')
    mark(x0, y1 - 12.4, w - 12, 0.7, ink)
    rows = ('-42.10', '+960.00', '-18.75', '-7.30', '+120.00', '-64.05', '-31.20', '+15.60')
    for i, amount in enumerate(rows[:int((h - 26) / 6.2)]):
        y = y1 - 17.6 - i * 6.2
        mark(x0, y + 0.8, 7, 1.5, ink), mark(x0 + 11, y + 0.8, (22, 17, 25, 19)[i % 4], 1.5, ink)
        word(amount, x0 + 55, y, 4.4, inks['mint'] if amount[0] == '+' else ink, 'RIGHT')
    for i, v in enumerate((0.4, 0.62, 0.5, 0.8, 1.0)):
        mark(x0 + 63 + i * 5.6, y1 - 42 + 24 * v, 3.8, 24 * v, inks['sun' if i == 4 else 'mint'])
    mark(x0 + 61, y1 - 42.6, 30, 0.6, ink)


COIN = {}


def coin(root, m, loc, turn):
    if 'mesh' not in COIN or COIN['mesh'].name not in bpy.data.meshes:
        ob = fluted('Coin', [(0, 0.7, 0), (11.9, 0.7, 0), (12.5, 0.1, 0), (13.9, 0.0, 0), (14.6, 0.5, 0), (14.9, 0.9, 0.42), (14.9, 3.1, 0.42), (14.6, 3.5, 0), (13.9, 4.0, 0), (12.5, 3.9, 0), (11.9, 3.3, 0), (0, 3.3, 0)],
                    54, m['gold'], root, per=8, sharp=1.4)
        t = C.text_mesh('CoinSign', '$', 18 * MM, FONT, 0.5 * MM, ob)
        t.location = (0, 0, 3.4 * MM)
        t.data.bevel_depth, t.data.bevel_resolution = 0.14 * MM, 2
        t.data.materials.append(m['gold'])
        COIN['mesh'], COIN['sign'] = ob.data, t.data
    else:
        ob = C.link(bpy.data.objects.new('Coin', COIN['mesh']), root)
        C.link(bpy.data.objects.new('CoinSign', COIN['sign']), ob).location = (0, 0, 3.4 * MM)
    ob.location, ob.rotation_euler = [v * MM for v in loc], (0, 0, turn)


BARS = (0.34, 0.52, 0.44, 0.70, 0.62, 0.94)


def chart(root, m):
    """A thick glass plate in a brass foot, and on it bars of light."""
    at = empty('Chart', root, (-26, 0, SHELF), (0, 0, math.radians(20)))
    w, h = 116, 88
    box('ChartFoot', (90, 24, 8), (0, 0, 4), m['brass'], at, 1.6)
    loft('ChartPlate', [(w - 5, h - 5, 5, -3.2, 0)] + rounded(w, h, 6, 0.9, -3.2, -2.3, 1) + [(w, h, 6, 2.3, 1)] + rounded(w, h, 6, 0.9, 3.2, 2.3, 0, back=True)[1:], [m['glass'], m['edge']], at, 5 + h / 2)
    base, tall = 19, 66
    for i, v in enumerate(BARS):
        x = (i - 2.5) * 15.4
        glow = alight(f'Bar{i}', *(((0.01, 0.50, 0.32), (0.32, 1.0, 0.74)) if i < 5 else ((1.0, 0.33, 0.0), (1.0, 0.66, 0.05))))
        halo = box(f'ChartHalo{i}', (9.4 + 15, 0.05, tall * v + 15), (x, -3.36, base + tall * v / 2), hazed(f'Halo{i}', (0.08, 1.0, 0.62) if i < 5 else (1.0, 0.45, 0.04), tall * v), at, 0)
        halo.visible_shadow = halo.visible_glossy = False
        box(f'ChartBar{i}', (9.4, 6.4, tall * v), (x, -6.6, base + tall * v / 2), glow, at, 1.7, segments=5)
    box('ChartAxis', (96, 1.6, 1.3), (0, -4.2, base - 2.6), C.emission('ChartLine', (0.75, 1.0, 0.92), 1.0), at, 0.4)
    # What the bars throw on the wall behind them and on the shelf.
    for name, x, wide, tint in (('SpillMint', -8, 62, (0.10, 1.0, 0.62)), ('SpillSun', 39, 12, (1.0, 0.50, 0.10))):
        li = C.area_light(name, (0, 0, 0), (0, 0, -1), wide * MM, 1.0, tint, size_y=40 * MM)
        li.parent = at
        li.location, li.rotation_euler = (x * MM, 6 * MM, (base + 26) * MM), (math.radians(62), 0, 0)
        li.visible_camera = li.visible_glossy = False


# ---------------------------------------------------------------- light and motion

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
    """Cards for the brass and the nickel to reflect."""
    # A higher sun: the shadow stays by the safe.
    key, f = bpy.data.objects['Key'], Vector((0, 0, 0.7 * r))
    key.location = f + Vector((-3.2 * r, -4.3 * r, 8.0 * r))
    key.rotation_euler = (f - key.location).to_track_quat('-Z', 'Y').to_euler()
    fading(bpy.data.objects['Catcher'])
    for name, loc, size, strength, tint in (
        ('CardLeft', (-3.6, -3.4, 1.9), (1.5, 3.4), 2.6, (1.0, 0.98, 0.95)),
        ('CardRight', (3.4, -4.4, 1.6), (0.7, 3.6), 1.8, (0.92, 0.96, 1.0)),
        ('CardTop', (0.2, -2.2, 4.6), (3.4, 1.2), 1.5, (1, 1, 1)),
        ('CardShade', (3.0, 2.7, -0.1), (4.6, 2.6), 0.22, (0.30, 0.75, 0.95)),   # so that the flank mirrors a cool dusk, not the orange paper
        ('CardFloor', (2.55, 0.0, 0.004), (3.8, 7.0), 0.22, (0.30, 0.75, 0.95)),
    ):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0] * r, size[1] * r, 1))
        ob = C.mesh_object(name, bm, smooth=False)
        ob.location = [v * r for v in loc]
        ob.rotation_euler = (Vector((0, 0, 0.7 * r)) - ob.location).to_track_quat('-Z', 'Y').to_euler()
        C.assign(ob, C.emission('Mat' + name, tint, strength))
        if name == 'CardFloor':         # lies on the paper beside the safe
            ob.rotation_euler = (0, 0, math.radians(CAMERA['yaw']))
        ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False


def slow(t):
    """Thrown, then slowing to a stop."""
    return 1 - (1 - t) ** 2.6


def act(t):
    O, M = bpy.data.objects, bpy.data.materials
    # The combination: one way, back, and a last touch.
    O['Dial'].rotation_euler.z = math.radians(-170 * slow(part(t, 0.0, 0.15)) + 115 * slow(part(t, 0.13, 0.25)) - 45 * slow(part(t, 0.24, 0.34)))
    # The wheel leans back a little, then turns, and the bolts draw in and stay in.
    O['Wheel'].rotation_euler.z = math.radians(9 * math.sin(math.pi * part(t, 0.27, 0.34)) - 100 * ease(part(t, 0.29, 0.47)))
    drawn = (THROW - REST) * ease(part(t, 0.33, 0.46))
    O['Bolts'].location.x = -drawn * MM
    O['Gear'].rotation_euler.z = -drawn / PITCH_R
    # The door is heavy: it starts late, swings, and rocks once on its hinges.
    p = part(t, 0.44, 0.93)
    swing = ease(p) * 0.6 + slow(p) * p * 0.4
    rock = math.sin(math.pi * 2 * part(t, 0.86, 1.0)) * 1.4 * (1 - part(t, 0.86, 1.0))
    O['DoorPivot'].rotation_euler.z = -math.radians(OPEN * swing + rock)
    # The safe moves over to make room for it, square to the camera.
    over, yaw = AWAY * MM * ease(part(t, 0.42, 0.96)), math.radians(-CAMERA['yaw'])
    O['safe'].location = (over * math.cos(yaw), over * math.sin(yaw), 0)
    # Its lamp and its chart wake as it opens.
    lamp = ease(part(t, 0.46, 0.66))
    for name, power in (('LightRoof', 0.75), ('LightUnder', 0.22)):
        O[name].data.energy = power * lamp
    bsdf(M['LampGlow']).inputs['Emission Strength'].default_value = 3.2 * lamp
    bsdf(M['ChartLine']).inputs['Emission Strength'].default_value = 0.9 * lamp
    lit = 0
    for i in range(len(BARS)):
        up = ease(part(t, 0.58 + 0.035 * i, 0.78 + 0.035 * i))
        M[f'Bar{i}'].node_tree.nodes['Power'].inputs[1].default_value = 0.02 + 2.3 * up
        M[f'Halo{i}'].node_tree.nodes['Power'].inputs[1].default_value = 0.42 * up
        lit += up / 5 * (i < 5)
    O['SpillMint'].data.energy, O['SpillSun'].data.energy = 0.30 * lit, 0.13 * up
