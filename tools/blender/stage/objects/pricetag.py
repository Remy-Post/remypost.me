"""The grocery app: a letterpress price tag in a brass block, and one perfect apple.

Rest: 1.99. Action: the tag rises out of its slot, spins once about its own upright line, and comes down again at 1.49,
the old price struck through; its twine flies out and swings to rest.
"""
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector, Matrix, noise
import common as C
from kit import hd, clamp, ease, part, swing

MM = 0.001
CAMERA = dict(yaw=18, pitch=13, lens=95)
FONTS = os.path.join(C.HERE, '..', 'fonts')
WIDE, REG = os.path.join(FONTS, 'Archivo-Wide-600.ttf'), os.path.join(FONTS, 'Archivo-Regular-500.ttf')
W, H = 58.0, 98.0                # the tag, millimetres; its origin is the middle of its bottom edge
HOLE = 85.0
PLIES = [('Kraft', 0.72), ('Cream', 0.30), ('Seam', 0.62), ('Cream', 0.30), ('Kraft', 0.72)]      # front to back
T = sum(p[1] for p in PLIES)
PRESS = 0.36                     # how deep the type is pressed
LEAN = 10.0
SLOT_Z = 9.5
BLOCK = (67.0, 26.0, 17.0)
APPLE = Vector((58.5, 30.0, 0))
S = {}


# --- helpers -----------------------------------------------------------------------------------------------------

def bsdf_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def chain(nt, *names):
    return [nt.nodes.new('ShaderNode' + n) for n in names]


def calc(nt, op, a, b=None, c=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, v in enumerate((a, b, c)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        elif v is not None:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def ramp(nt, value, stops):
    n = nt.nodes.new('ShaderNodeValToRGB')
    while len(n.color_ramp.elements) < len(stops):
        n.color_ramp.elements.new(0.5)
    for el, (at, col) in zip(n.color_ramp.elements, stops):
        el.position, el.color = at, (*col, 1) if isinstance(col, tuple) else (col, col, col, 1)
    nt.links.new(value, n.inputs[0])
    return n.outputs[0]


def noise_tex(nt, vector, scale, detail=4, rough=0.55):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, rough
    nt.links.new(vector, n.inputs['Vector'])
    return n.outputs[0]


def bump(nt, height, distance, strength=1.0, normal=None):
    n = nt.nodes.new('ShaderNodeBump')
    n.inputs['Strength'].default_value, n.inputs['Distance'].default_value = strength, distance
    nt.links.new(height, n.inputs['Height'])
    if normal:
        nt.links.new(normal, n.inputs['Normal'])
    return n.outputs[0]


def mix_col(nt, fac, a, b):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    ins = [s for s in n.inputs if s.enabled]
    for sock, v in zip(ins, (fac, a, b)):
        if isinstance(v, tuple):
            sock.default_value = (*v, 1)
        elif isinstance(v, (int, float)):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return next(s for s in n.outputs if s.enabled)


def to_mesh(ob):
    """The object's evaluated shape as a plain mesh, and the object gone."""
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    data = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(data)
    return me


# --- materials ---------------------------------------------------------------------------------------------------

def kraft_mat():
    """Kraft board: short fibres lying every way, pale and dark, a few flecks of bark, and hardly any cloud."""
    mat = C.principled('Kraft', (0.47, 0.31, 0.17), 0.84)
    nt, b = mat.node_tree, bsdf_of(mat)
    coord, bend, warp = chain(nt, 'TexCoord', 'TexNoise', 'VectorMath')
    bend.inputs['Scale'].default_value, bend.inputs['Detail'].default_value = 420, 1
    nt.links.new(coord.outputs['Object'], bend.inputs['Vector'])
    warp.operation = 'MULTIPLY_ADD'                   # no fibre is quite straight
    warp.inputs[1].default_value = (0.0011,) * 3
    nt.links.new(bend.outputs['Color'], warp.inputs[0])
    nt.links.new(coord.outputs['Object'], warp.inputs[2])
    pale, dark = 0.0, 0.0
    for i, angle in enumerate((8, 47, 83, 119, 156, 28, 101)):
        turn = nt.nodes.new('ShaderNodeMapping')
        turn.vector_type = 'TEXTURE'                  # turned first, then drawn out along its own length
        turn.inputs['Rotation'].default_value = (0, 0, math.radians(angle))
        turn.inputs['Location'].default_value = (0.013 * i, 0.007 * i, 0)
        turn.inputs['Scale'].default_value = (1 / 480, 1 / 5200, 1 / 480)
        nt.links.new(warp.outputs[0], turn.inputs[0])
        line = noise_tex(nt, turn.outputs[0], 1.0, 1, 0.4)
        hair = ramp(nt, line, [(0.655, 0.0), (0.715, 1.0)])
        if i % 3 == 1:
            dark = calc(nt, 'MAXIMUM', dark, hair)
        else:
            pale = calc(nt, 'MAXIMUM', pale, hair)
    fine = noise_tex(nt, coord.outputs['Object'], 5200, 5, 0.65)
    mottle = noise_tex(nt, coord.outputs['Object'], 45, 2)
    col = ramp(nt, calc(nt, 'MULTIPLY_ADD', fine, 0.85, calc(nt, 'MULTIPLY', mottle, 0.15)), [(0.32, (0.40, 0.255, 0.135)), (0.68, (0.54, 0.365, 0.205))])
    col = mix_col(nt, calc(nt, 'MULTIPLY', pale, 0.42), col, (0.70, 0.52, 0.33))
    col = mix_col(nt, calc(nt, 'MULTIPLY', dark, 0.40), col, (0.25, 0.145, 0.07))
    flecks = nt.nodes.new('ShaderNodeTexVoronoi')
    flecks.inputs['Scale'].default_value = 330
    nt.links.new(warp.outputs[0], flecks.inputs['Vector'])
    pick = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(flecks.outputs['Color'], pick.inputs[0])
    size = calc(nt, 'MULTIPLY', calc(nt, 'MULTIPLY_ADD', pick.outputs[0], 0.055, 0.018), calc(nt, 'GREATER_THAN', pick.outputs[1], 0.72))
    fleck = calc(nt, 'LESS_THAN', flecks.outputs['Distance'], size)
    col = mix_col(nt, calc(nt, 'MULTIPLY', fleck, 0.6), col, mix_col(nt, calc(nt, 'GREATER_THAN', pick.outputs[2], 0.65), (0.17, 0.09, 0.04), (0.76, 0.60, 0.40)))
    nt.links.new(col, b.inputs['Base Color'])
    soft = nt.nodes.new('ShaderNodeBevel')            # its cut and pressed edges are soft
    soft.samples = 4
    soft.inputs['Radius'].default_value = 0.13 * MM
    n1 = bump(nt, fine, 0.0002, 0.22, soft.outputs[0])
    nt.links.new(bump(nt, calc(nt, 'MAXIMUM', pale, dark), 0.00004, 0.5, n1), b.inputs['Normal'])
    nt.links.new(calc(nt, 'MULTIPLY_ADD', fine, 0.22, 0.72), b.inputs['Roughness'])
    return mat


def ink_mat(name, colour):
    """Letterpress ink: solid, with the paper showing through in pinholes."""
    mat = C.principled(name, colour, 0.46)
    nt, b = mat.node_tree, bsdf_of(mat)
    coord, = chain(nt, 'TexCoord')
    salt = noise_tex(nt, coord.outputs['Object'], 3800, 5, 0.65)
    wear = ramp(nt, salt, [(0.64, 0.0), (0.72, 0.75)])
    nt.links.new(mix_col(nt, wear, colour, (0.42, 0.27, 0.15)), b.inputs['Base Color'])
    nt.links.new(bump(nt, salt, 0.00005, 0.5), b.inputs['Normal'])
    return mat


def twine_mat():
    """Jute: pale fibres lying along each ply, darker in the lay between them."""
    mat = C.principled('Twine', (0.70, 0.55, 0.34), 0.85, 0.0, Sheen_Weight=0.35, Sheen_Roughness=0.5)
    nt, b = mat.node_tree, bsdf_of(mat)
    uv, mapping, ao = chain(nt, 'UVMap', 'Mapping', 'AmbientOcclusion')
    mapping.inputs['Scale'].default_value = (0.35, 7.0, 1)
    nt.links.new(uv.outputs[0], mapping.inputs[0])
    fibre = noise_tex(nt, mapping.outputs[0], 3.0, 6, 0.7)
    ao.samples, ao.only_local = 4, True
    ao.inputs['Distance'].default_value = 0.8 * MM
    tone = calc(nt, 'MULTIPLY_ADD', fibre, 0.75, calc(nt, 'MULTIPLY_ADD', ao.outputs['AO'], 0.55, -0.20))
    nt.links.new(ramp(nt, tone, [(0.22, (0.20, 0.11, 0.045)), (0.50, (0.58, 0.40, 0.21)), (0.78, (0.86, 0.71, 0.47))]), b.inputs['Base Color'])
    nt.links.new(bump(nt, fibre, 0.00012, 0.9), b.inputs['Normal'])
    return mat


def brushed_mat():
    """Brass drawn over a belt: fine scratches that run the whole length, so light spreads across them; polished arrises."""
    mat = C.principled('BrassBrushed', (0.87, 0.62, 0.26), 0.30, 1.0, Anisotropic=0.75, Anisotropic_Rotation=0.25)
    nt, b = mat.node_tree, bsdf_of(mat)
    coord, along = chain(nt, 'TexCoord', 'VectorTransform')
    along.vector_type, along.convert_from, along.convert_to = 'VECTOR', 'OBJECT', 'WORLD'
    along.inputs[0].default_value = (1, 0, 0)
    nt.links.new(along.outputs[0], b.inputs['Tangent'])
    grain = []
    for sc in (6500, 12000, 24000):
        m = nt.nodes.new('ShaderNodeMapping')
        m.inputs['Scale'].default_value = (sc / 2400, sc, sc)
        nt.links.new(coord.outputs['Object'], m.inputs[0])
        grain.append(noise_tex(nt, m.outputs[0], 1.0, 2, 0.6))
    lines = calc(nt, 'MULTIPLY_ADD', grain[0], 0.30, calc(nt, 'MULTIPLY_ADD', grain[1], 0.40, calc(nt, 'MULTIPLY', grain[2], 0.30)))
    cloud = noise_tex(nt, coord.outputs['Object'], 60, 4)
    soft = nt.nodes.new('ShaderNodeBevel')
    soft.samples = 4
    soft.inputs['Radius'].default_value = 0.25 * MM
    nt.links.new(bump(nt, lines, 0.00002, 0.40, soft.outputs[0]), b.inputs['Normal'])
    nt.links.new(calc(nt, 'MULTIPLY_ADD', lines, 0.30, calc(nt, 'MULTIPLY_ADD', cloud, 0.08, 0.10)), b.inputs['Roughness'])
    nt.links.new(ramp(nt, lines, [(0.34, (0.80, 0.54, 0.21)), (0.66, (0.91, 0.67, 0.31))]), b.inputs['Base Color'])
    return mat


def apple_mat():
    """Honeycrisp: gold under a red that was painted on in streaks from the stem down, with pale pores; waxed."""
    mat = C.principled('AppleSkin', (0.5, 0.03, 0.02), 0.30, 0.0, Coat_Weight=0.75, Coat_Roughness=0.11, Coat_IOR=1.45,
                       Subsurface_Weight=0.12, Subsurface_Scale=2.5 * MM, Subsurface_Radius=(1.0, 0.35, 0.12))
    nt, b = mat.node_tree, bsdf_of(mat)
    uv, sep, comb, coord = chain(nt, 'UVMap', 'SeparateXYZ', 'CombineXYZ', 'TexCoord')      # u round, v from stem (0) to flower end (1)
    nt.links.new(uv.outputs[0], sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    ang = calc(nt, 'MULTIPLY', u, math.tau)
    nt.links.new(calc(nt, 'COSINE', ang), comb.inputs[0])
    nt.links.new(calc(nt, 'SINE', ang), comb.inputs[1])
    nt.links.new(calc(nt, 'MULTIPLY', v, 0.42), comb.inputs[2])
    streak = noise_tex(nt, comb.outputs[0], 15.0, 6, 0.68)
    broad = noise_tex(nt, comb.outputs[0], 2.1, 3, 0.5)
    ends = ramp(nt, v, [(0.05, 0.0), (0.24, 0.72), (0.52, 1.0), (0.80, 0.74), (0.97, 0.18)])  # gold in the hollow and at the flower
    sun = calc(nt, 'MULTIPLY_ADD', calc(nt, 'COSINE', calc(nt, 'ADD', ang, 1.05)), 0.13, 0.0)       # one cheek saw less sun
    red = calc(nt, 'ADD', calc(nt, 'MULTIPLY_ADD', streak, 0.85, calc(nt, 'MULTIPLY_ADD', broad, 0.55, -0.62)), calc(nt, 'ADD', calc(nt, 'MULTIPLY', ends, 0.62), sun))
    skin = ramp(nt, red, [(0.26, (0.80, 0.53, 0.10)), (0.42, (0.85, 0.36, 0.055)), (0.56, (0.66, 0.075, 0.022)), (0.72, (0.46, 0.014, 0.014)), (0.95, (0.27, 0.004, 0.010))])
    # Pores: many, fine, none quite round, thicker toward the flower end; and here and there a larger one.
    wob, bent = chain(nt, 'TexNoise', 'VectorMath')
    wob.inputs['Scale'].default_value = 900
    nt.links.new(coord.outputs['Object'], wob.inputs['Vector'])
    bent.operation = 'MULTIPLY_ADD'
    bent.inputs[1].default_value = (0.0006,) * 3
    nt.links.new(wob.outputs['Color'], bent.inputs[0])
    nt.links.new(coord.outputs['Object'], bent.inputs[2])
    crowd = noise_tex(nt, coord.outputs['Object'], 75, 2)
    for scale, least, most, few, fade in ((820, 0.08, 0.23, 0.40, 0.66), (400, 0.05, 0.11, 0.66, 0.74)):
        pores = nt.nodes.new('ShaderNodeTexVoronoi')
        pores.inputs['Scale'].default_value, pores.inputs['Randomness'].default_value = scale, 1.0
        nt.links.new(bent.outputs[0], pores.inputs['Vector'])
        pick = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(pores.outputs['Color'], pick.inputs[0])
        rare = calc(nt, 'MULTIPLY_ADD', crowd, 0.7, calc(nt, 'MULTIPLY_ADD', v, 0.35, -0.50))
        there = calc(nt, 'GREATER_THAN', calc(nt, 'ADD', pick.outputs[1], rare), few)
        size = calc(nt, 'MULTIPLY', calc(nt, 'MULTIPLY_ADD', calc(nt, 'POWER', pick.outputs[0], 1.6), most - least, least), there)
        spot = calc(nt, 'SUBTRACT', 1.0, calc(nt, 'DIVIDE', pores.outputs['Distance'], calc(nt, 'MAXIMUM', size, 0.001)))
        spot = calc(nt, 'MULTIPLY', calc(nt, 'MINIMUM', calc(nt, 'MULTIPLY', calc(nt, 'MAXIMUM', spot, 0.0), 2.0), 1.0), calc(nt, 'MULTIPLY_ADD', pick.outputs[2], 0.45, fade - 0.25))
        skin = mix_col(nt, spot, skin, (0.86, 0.55, 0.25))
    # The hollow round the stem: green under the gold, and russet that creeps out of it in rays.
    green = calc(nt, 'MULTIPLY', ramp(nt, v, [(0.03, 1.0), (0.17, 0.0)]), calc(nt, 'MULTIPLY_ADD', broad, 0.9, 0.2))
    skin = mix_col(nt, calc(nt, 'MINIMUM', calc(nt, 'MULTIPLY', green, 0.85), 0.75), skin, (0.36, 0.42, 0.07))
    rough = noise_tex(nt, coord.outputs['Object'], 1100, 7, 0.75)
    rays = noise_tex(nt, comb.outputs[0], 6.0, 5, 0.7)
    reach = calc(nt, 'SUBTRACT', calc(nt, 'MULTIPLY_ADD', rays, 0.22, 0.035), v)
    russet = calc(nt, 'MULTIPLY', ramp(nt, calc(nt, 'MULTIPLY', reach, 8.0), [(0.0, 0.0), (0.55, 1.0)]), ramp(nt, rough, [(0.36, 0.10), (0.60, 0.95)]))
    skin = mix_col(nt, russet, skin, mix_col(nt, rough, (0.22, 0.115, 0.035), (0.56, 0.36, 0.15)))
    nt.links.new(skin, b.inputs['Base Color'])
    peel = noise_tex(nt, coord.outputs['Object'], 520, 3, 0.5)
    nt.links.new(bump(nt, calc(nt, 'MULTIPLY', russet, rough), 0.0004, 0.6, bump(nt, peel, 0.00006, 0.35)), b.inputs['Normal'])
    nt.links.new(calc(nt, 'MULTIPLY_ADD', russet, 0.35, calc(nt, 'MULTIPLY_ADD', noise_tex(nt, coord.outputs['Object'], 60, 5), 0.22, 0.24)), b.inputs['Roughness'])
    nt.links.new(calc(nt, 'MULTIPLY_ADD', russet, -0.65, 0.75), b.inputs['Coat Weight'])      # russet takes no wax
    return mat


def leaf_mat():
    mat = C.principled('Leaf', (0.10, 0.26, 0.04), 0.36, 0.0, Coat_Weight=0.3, Coat_Roughness=0.2)
    nt, b = mat.node_tree, bsdf_of(mat)
    uv, sep, geo, thin, mix = chain(nt, 'UVMap', 'SeparateXYZ', 'NewGeometry', 'BsdfTranslucent', 'MixShader')    # u along, v across -1..1 (0.5 in the middle)
    nt.links.new(uv.outputs[0], sep.inputs[0])
    x = calc(nt, 'ABSOLUTE', calc(nt, 'MULTIPLY_ADD', sep.outputs[1], 2.0, -1.0))
    rib = calc(nt, 'EXPONENT', calc(nt, 'MULTIPLY', calc(nt, 'MULTIPLY', x, x), -900.0))
    phase = calc(nt, 'MULTIPLY', calc(nt, 'SUBTRACT', sep.outputs[0], calc(nt, 'MULTIPLY', x, 0.17)), 8.5)
    saw = calc(nt, 'ABSOLUTE', calc(nt, 'SUBTRACT', calc(nt, 'FRACT', phase), 0.5))
    side = calc(nt, 'MULTIPLY', calc(nt, 'EXPONENT', calc(nt, 'MULTIPLY', calc(nt, 'MULTIPLY', saw, saw), -700.0)), 0.75)
    vein = calc(nt, 'MAXIMUM', rib, side)
    cells = noise_tex(nt, uv.outputs[0], 38, 6, 0.7)
    col = ramp(nt, cells, [(0.3, (0.045, 0.16, 0.022)), (0.7, (0.13, 0.31, 0.045))])
    col = mix_col(nt, calc(nt, 'MULTIPLY', vein, 0.6), col, (0.40, 0.52, 0.17))
    nt.links.new(col, b.inputs['Base Color'])
    nt.links.new(bump(nt, calc(nt, 'MULTIPLY_ADD', vein, -1.0, calc(nt, 'MULTIPLY', cells, 0.5)), 0.00035, 0.8), b.inputs['Normal'])
    thin.inputs[0].default_value = (0.30, 0.52, 0.06, 1)
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    mix.inputs[0].default_value = 0.25
    nt.links.new(b.outputs[0], mix.inputs[1])
    nt.links.new(thin.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return mat


# --- the tag -----------------------------------------------------------------------------------------------------

def plate(name, outline, thick, inset=0.0, soft=0.07):
    """One ply of the card, middle of its thickness at 0, with the eyelet's hole in it."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.fill_mode = '2D', 'BOTH'
    cx, cy = 0.0, H / 2 * MM
    sx, sy = (W / 2 - inset) / (W / 2), (H / 2 - inset) / (H / 2)
    sp = cu.splines.new('POLY')
    sp.points.add(len(outline) - 1)
    for p, (x, y) in zip(sp.points, outline):
        p.co = (cx + (x - cx) * sx, cy + (y - cy) * sy, 0, 1)
    sp.use_cyclic_u = True
    hole = cu.splines.new('POLY')
    hole.points.add(63)
    for i, p in enumerate(hole.points):
        a = -math.tau * i / 64
        p.co = (2.7 * MM * math.cos(a), (HOLE + 2.7 * math.sin(a)) * MM, 0, 1)
    hole.use_cyclic_u = True
    cu.offset = -soft * MM
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = (thick / 2 - soft) * MM, soft * MM, 1
    return to_mesh(C.link(bpy.data.objects.new(name, cu)))


def type_mesh(items, extrude):
    """Lines of type (text, size, x, y, font, align[, tracking]) as one mesh about z = 0."""
    bm = bmesh.new()
    for text, size, x, y, font, align, *track in items:
        cu = bpy.data.curves.new('Type', 'FONT')
        cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = text, size * MM, align, 'CENTER', extrude * MM
        cu.font = bpy.data.fonts.load(font, check_existing=True)
        cu.space_character = track[0] if track else 1.0
        cu.resolution_u = 6
        me = to_mesh(C.link(bpy.data.objects.new('Type', cu)))
        me.transform(Matrix.Translation((x * MM, y * MM, 0)))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    return bm


def dollar_meshes(size, x, y, font, extrude):
    """A dollar sign drawn left from x, one mesh for each of its overlapping strokes: pressed one by one they leave no seam."""
    cu = bpy.data.curves.new('Dollar', 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = '$', size * MM, 'LEFT', 'CENTER', 8
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    ob = C.link(bpy.data.objects.new('Dollar', cu))
    bpy.context.view_layer.update()
    strokes = ob.to_curve(bpy.context.evaluated_depsgraph_get()).copy()
    bpy.data.objects.remove(ob)
    out = []
    for i in range(len(strokes.splines)):
        one = strokes.copy()
        for j in reversed(range(len(one.splines))):
            if j != i:
                one.splines.remove(one.splines[j])
        one.dimensions, one.fill_mode, one.extrude = '2D', 'BOTH', extrude * MM
        me = to_mesh(C.link(bpy.data.objects.new('Stroke', one)))
        me.transform(Matrix.Translation((x * MM, y * MM, 0)))
        bm = bmesh.new()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        out.append(bm)
    bpy.data.curves.remove(strokes)
    return out


def bars_mesh(bars, extrude):
    bm = bmesh.new()
    for x0, y0, x1, y1 in bars:
        if extrude:
            r = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, verts=r['verts'], vec=((x1 - x0) * MM, (y1 - y0) * MM, 2 * extrude * MM))
            bmesh.ops.translate(bm, verts=r['verts'], vec=((x0 + x1) / 2 * MM, (y0 + y1) / 2 * MM, 0))
        else:
            bm.faces.new([bm.verts.new((x * MM, y * MM, 0)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    return bm


def printed(name, base, layers, parent, paper, side=1):
    """A face ply with type pressed into it. layers: (material, lines of type, bars, polygons)."""
    ob = C.link(bpy.data.objects.new(name, base.copy()), parent)
    C.assign(ob, paper)
    half = PLIES[0][1] / 2
    z = (T / 2 - half) * MM
    out = [ob]
    ob.matrix_basis = Matrix.Translation((0, 0, z * side)) @ (Matrix.Rotation(math.pi, 4, 'Y') if side < 0 else Matrix())
    for i, (mat, lines, bars) in enumerate(layers):
        jobs = []                                     # (what cuts, what is seen at the bottom of the cut)
        for item in lines:
            if item[0] == '$':
                jobs += zip(dollar_meshes(*item[1:5], PRESS), dollar_meshes(*item[1:5], 0))
        plain = [item for item in lines if item[0] != '$']
        jobs.append((type_mesh(plain, PRESS), type_mesh(plain, 0)))
        if bars:
            jobs.append((bars_mesh(bars, PRESS), bars_mesh(bars, 0)))
        for j, (cut_bm, ink_bm) in enumerate(jobs):
            cut = C.mesh_object(f'{name}Cut{i}{j}', cut_bm, ob, smooth=False)
            cut.location = (0, 0, half * MM)          # reaches PRESS below the face
            mod = ob.modifiers.new('Press', 'BOOLEAN')
            mod.object, mod.operation, mod.solver = cut, 'DIFFERENCE', 'EXACT'
            out.append(('cut', cut))
            ink = C.assign(C.mesh_object(f'{name}Ink{i}{j}', ink_bm, ob, smooth=False), mat)
            ink.location = (0, 0, (half - PRESS + 0.012 + 0.004 * j) * MM)
            out.append(ink)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = me
    me.shade_flat()
    for o in out:
        if isinstance(o, tuple):
            bpy.data.objects.remove(o[1])
    return [o for o in out if not isinstance(o, tuple)]


def barcode(x0, x1, y0, y1):
    rnd = random.Random(7)
    bars, x = [], x0
    while x < x1:
        w = rnd.choice((0.34, 0.34, 0.62, 0.92))
        bars.append((x, y0, min(x + w, x1), y1))
        x += w + rnd.choice((0.34, 0.34, 0.62))
    return bars


def apple_icon():
    """An apple's outline for the back of the tag, as a polygon."""
    pts = []
    for i in range(96):
        a = math.tau * i / 96
        r = 1.0 - 0.17 * math.exp(-((math.atan2(math.sin(a - math.pi / 2), math.cos(a - math.pi / 2))) / 0.30) ** 2) \
            - 0.09 * math.exp(-((math.atan2(math.sin(a + math.pi / 2), math.cos(a + math.pi / 2))) / 0.24) ** 2) + 0.04 * math.sin(a)
        pts.append((13.5 * r * math.cos(a), 44 + 13.0 * r * math.sin(a)))
    leaf = []
    for i in range(40):
        u = i / 39
        leaf.append((1.0 + 9.5 * u, 58.2 + 7.5 * u + 3.0 * math.sin(math.pi * u)))
    for i in range(38, 0, -1):
        u = i / 39
        leaf.append((1.0 + 9.5 * u, 58.2 + 7.5 * u - 2.4 * math.sin(math.pi * u)))
    return pts, leaf


# --- twine -------------------------------------------------------------------------------------------------------

class Rope:
    """Three plies laid together, with stray fibres and a frayed end. Its shape is kept along an axis, so act() can bend it."""
    R, PLY, PITCH = 0.55, 0.56, 6.2

    def __init__(self, name, length, parent, mat, closed=False, frayed=True, seed=1, hairs=60):
        rnd = random.Random(seed)
        self.length = length
        co, faces, uvs = [], [], []
        n, seg = max(24, int(length / 0.30)), 12
        for k in range(3):
            at = len(co)
            for i in range(n + 1):
                s = length * i / n
                loose = ease(part(s, length - 7.5, length)) if frayed else 0.0
                a = math.tau * (s / (self.PITCH if not closed else length / max(1, round(length / self.PITCH))) + k / 3)
                off = self.R * (1 + 2.0 * loose)
                rp = self.PLY * (1 - 0.72 * loose) * (1 + 0.05 * math.sin(s * 2.1 + k))
                for j in range(seg):
                    b = math.tau * j / seg
                    co.append((s, off * math.cos(a) + rp * math.cos(b), off * math.sin(a) + rp * math.sin(b)))
                    uvs.append((s, (b + a) / math.tau))
            for i in range(n):
                for j in range(seg):
                    q = at + i * seg
                    faces.append((q + j, q + (j + 1) % seg, q + seg + (j + 1) % seg, q + seg + j))
            if not closed:
                faces.append(tuple(at + j for j in range(seg))[::-1])
                faces.append(tuple(at + n * seg + j for j in range(seg)))
        plain = len(faces)

        def fibre(s0, a, r, grow, run, bend, thick):
            at, m = len(co), 7
            for i in range(m + 1):
                u = i / m
                aa = a + bend * u
                rr = r + grow * u ** 1.3
                c = (s0 + run * u, rr * math.cos(aa), rr * math.sin(aa))
                w = thick * (1 - 0.65 * u)
                for j in range(3):
                    b = math.tau * j / 3
                    co.append((c[0] + (0 if abs(run) > grow else w * math.cos(b)), c[1] + w * math.cos(b), c[2] + w * math.sin(b)))
                    uvs.append((c[0], 0.3 + 0.1 * j))
            for i in range(m):
                for j in range(3):
                    q = at + i * 3
                    faces.append((q + j, q + (j + 1) % 3, q + 3 + (j + 1) % 3, q + 3 + j))
        for _ in range(hairs):
            fibre(rnd.uniform(0, length * 0.95), rnd.uniform(0, math.tau), 0.95, rnd.uniform(0.25, 1.1), rnd.uniform(1.0, 3.2), rnd.uniform(-1.4, 1.4), 0.042)
        if frayed:
            for _ in range(90):
                fibre(length - rnd.uniform(0.5, 6.5), rnd.uniform(0, math.tau), rnd.uniform(0.15, 1.1), rnd.uniform(0.2, 2.6), rnd.uniform(4.0, 8.5), rnd.uniform(-0.9, 0.9), 0.075)
        self.co = np.array(co, dtype=np.float64)
        me = bpy.data.meshes.new(name)
        me.from_pydata([(0, 0, 0)] * len(co), [], faces)
        layer = me.uv_layers.new(name='UVMap')
        uv = np.array(uvs, dtype=np.float32)
        idx = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get('vertex_index', idx)
        layer.data.foreach_set('uv', uv[idx].ravel())
        me.shade_smooth()
        self.ob = C.assign(C.link(bpy.data.objects.new(name, me), parent), mat)
        me.materials.append(C.principled('TwineFibre', (0.80, 0.64, 0.40), 0.7, 0.0, Sheen_Weight=0.3))
        me.polygons.foreach_set('material_index', np.array([0] * plain + [1] * (len(faces) - plain), dtype=np.int32))

    def lie(self, pts):
        """Lay the rope along a line of points (evenly enough spaced), in millimetres."""
        p = np.asarray(pts, dtype=np.float64)
        d = np.linalg.norm(np.diff(p, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(d)])
        s *= self.length / s[-1]
        tan = np.gradient(p, axis=0)
        tan /= np.linalg.norm(tan, axis=1)[:, None]
        nor = np.empty_like(p)
        ref = np.array([0.0, 0.0, 1.0]) if abs(tan[0][2]) < 0.9 else np.array([1.0, 0, 0])
        v = ref - tan[0] * ref.dot(tan[0])
        for i in range(len(p)):                       # carried along without twisting
            v = v - tan[i] * v.dot(tan[i])
            v /= np.linalg.norm(v)
            nor[i] = v
        bi = np.cross(tan, nor)
        q = self.co[:, 0]
        at = lambda a: np.stack([np.interp(q, s, a[:, k]) for k in range(3)], axis=1)
        over = np.maximum(q - self.length, 0)[:, None]
        out = (at(p) + over * tan[-1] + self.co[:, 1:2] * at(nor) + self.co[:, 2:3] * at(bi)) * MM
        self.ob.data.vertices.foreach_set('co', out.astype(np.float32).ravel())
        self.ob.data.update()


def smooth(pts, n=160, closed=False):
    """A Catmull-Rom line through the points, evenly spaced."""
    P = [np.array(p, dtype=np.float64) for p in pts]
    P = [P[-1], *P, P[0], P[1]] if closed else [2 * P[0] - P[1], *P, 2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for u in np.linspace(0, 1, 24, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    out.append(P[-2])
    out = np.array(out)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, out[:, k]) for k in range(3)], axis=1), s[-1]


class Tail:
    """One end of the twine: it leaves the knot and falls down the face of the tag."""

    def __init__(self, name, pts, hang, side, parent, mat, seed):
        self.line, length = smooth(pts)
        self.side = side
        self.step = np.diff(self.line, axis=0)
        s = np.linspace(0, length, len(self.line))[1:]
        self.free = np.array([ease(part(x, hang, hang + 14)) for x in s])
        self.rope = Rope(name, length, parent, mat, seed=seed, hairs=46)
        self.pose(0, 0)

    def pose(self, out, lag):
        """Swung out to its side, and lifted off the card (degrees)."""
        a, b = np.radians(out) * self.free * self.side, -np.radians(max(0.0, lag)) * self.free
        x, y, z = self.step.T
        x, y = x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)
        y, z = y * np.cos(b) - z * np.sin(b), y * np.sin(b) + z * np.cos(b)
        self.rope.lie(np.concatenate([self.line[:1], self.line[0] + np.cumsum(np.stack([x, y, z], axis=1), axis=0)]))


# --- the apple ---------------------------------------------------------------------------------------------------

def apple(root):
    rad = 29.0
    prof = [(0, 0.50), (0.05, 0.505), (0.11, 0.56), (0.20, 0.71), (0.32, 0.82), (0.48, 0.855), (0.66, 0.78), (0.84, 0.58), (0.96, 0.30), (1.0, 0.03),
            (0.975, -0.24), (0.90, -0.47), (0.785, -0.665), (0.645, -0.80), (0.50, -0.875), (0.36, -0.885), (0.24, -0.835), (0.14, -0.77), (0.06, -0.735), (0, -0.73)]
    line, length = smooth([(r, z, 0) for r, z in prof], 130)
    steps = 200
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    rows = []
    for i, (r, z, _) in enumerate(line):
        row = []
        low, high = ease(part(-z, 0.0, 0.9)), ease(part(z, 0.1, 0.8))
        for k in range(steps):
            ph = math.tau * k / steps
            five = math.cos(5 * ph + 0.4)
            n = noise.noise(Vector((math.cos(ph) * 0.9, math.sin(ph) * 0.9, z * 0.8 + 3.1)))
            rr = r * (1 + 0.018 * five * low + 0.016 * five * high + 0.045 * n * math.sin(math.pi * i / (len(line) - 1)))
            zz = z - 0.022 * five * low * math.exp(-((r - 0.42) / 0.2) ** 2) + 0.05 * r * math.cos(ph - 0.6) * high
            row.append(bm.verts.new((rr * rad * MM * math.cos(ph), rr * rad * MM * math.sin(ph), zz * rad * MM)))
        rows.append(row)
    for i in range(len(rows) - 1):
        for k in range(steps):
            f = bm.faces.new((rows[i][k], rows[i][(k + 1) % steps], rows[i + 1][(k + 1) % steps], rows[i + 1][k]))
            for lp, (u, v) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                lp[uvl].uv = (u / steps, v / (len(rows) - 1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    floor = min(v.co.z for v in bm.verts)
    pivot = C.link(bpy.data.objects.new('ApplePivot', None), root)      # it rocks on its foot
    pivot.location = APPLE * MM
    body = C.assign(C.mesh_object('Apple', bm, pivot), apple_mat())
    body.location = (0, 0, -floor)
    body.rotation_euler = (0, 0, math.radians(20))

    # Stem: woody, bent, thicker where it was picked.
    wood = C.principled('Stem', (0.17, 0.085, 0.032), 0.72)
    nt, b = wood.node_tree, bsdf_of(wood)
    coord, mapping = chain(nt, 'TexCoord', 'Mapping')
    mapping.inputs['Scale'].default_value = (1, 1, 0.25)
    nt.links.new(coord.outputs['Object'], mapping.inputs[0])
    grain = noise_tex(nt, mapping.outputs[0], 1600, 6, 0.7)
    nt.links.new(ramp(nt, grain, [(0.3, (0.065, 0.028, 0.010)), (0.7, (0.30, 0.18, 0.075))]), b.inputs['Base Color'])
    nt.links.new(bump(nt, grain, 0.0003, 0.9), b.inputs['Normal'])
    stem, _ = smooth([(0, 0, 13.0), (0.2, 0.1, 17.5), (1.2, 0.3, 22.5), (3.3, 0.4, 28.0), (6.0, 0.2, 32.5)], 40)
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(stem):
        u = i / (len(stem) - 1)
        w = 1.05 + 0.5 * math.exp(-(u / 0.12) ** 2) + 0.75 * ease(part(u, 0.78, 1.0))
        tan = Vector(stem[min(len(stem) - 1, i + 1)] - stem[max(0, i - 1)]).normalized()
        e1 = tan.cross(Vector((0, 1, 0))).normalized()
        e2 = tan.cross(e1)
        rows.append([bm.verts.new((Vector(p) + (e1 * math.cos(a) + e2 * math.sin(a)) * w * (1 + 0.10 * noise.noise(Vector((i * 0.2, math.cos(a) * 2, math.sin(a) * 2))))) * MM)
                     for a in (math.tau * j / 20 for j in range(20))])
    for a, c in zip(rows, rows[1:]):
        for j in range(20):
            bm.faces.new((a[j], a[(j + 1) % 20], c[(j + 1) % 20], c[j]))
    inner = [bm.verts.new(v.co * 0.8 + sum((w.co for w in rows[-1]), Vector()) / 20 * 0.2 - Vector((0, 0, 0.12 * MM))) for v in rows[-1]]
    for j in range(20):
        bm.faces.new((rows[-1][j], rows[-1][(j + 1) % 20], inner[(j + 1) % 20], inner[j]))
    bm.faces.new(inner)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    C.assign(C.mesh_object('AppleStem', bm, body), wood)

    # Leaf: folded along its rib, toothed, waved, its tip turning down.
    nu, nv, long, wide = 150, 28, 31.0, 8.2
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    grid = []
    for i in range(nu + 1):
        u = i / nu
        w = wide * (math.sin(math.pi * u ** 0.82) ** 0.80) * (1 - 0.25 * u) if 0 < u < 1 else 0.0
        teeth = 1 + 0.055 * ((u * 26) % 1.0 - 0.5) * (0.1 < u < 0.97)
        a = 0.62 - 1.55 * u                           # the rib climbs, then falls
        rib = (long * (math.sin(0.62) - math.sin(a)) / 1.55, long * (math.cos(a) - math.cos(0.62)) / 1.55)
        row = []
        for j in range(-nv, nv + 1):
            v = j / nv
            y = v * w * teeth if abs(v) == 1 else v * w
            lift = 0.34 * abs(y) + 0.55 * math.sin(u * 17 + (1 if v > 0 else 2.4)) * abs(v) ** 2
            row.append(bm.verts.new((rib[0] * MM, y * MM * 0.95, (rib[1] + lift) * MM)))
        grid.append(row)
    for i in range(nu):
        for j in range(2 * nv):
            quad = (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
            f = bm.faces.new(quad)
            for lp, (p, q) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (p / nu, q / (2 * nv))
    leaf = C.mesh_object('Leaf', bm, body)
    sol = leaf.modifiers.new('Thick', 'SOLIDIFY')
    sol.thickness = 0.22 * MM
    C.assign(leaf, leaf_mat())
    leaf.location = Vector((1.6, 0.3, 24.0)) * MM
    leaf.rotation_euler = (math.radians(-22), math.radians(-6), math.radians(-52))
    # Its stalk, from the stem into the rib.
    return pivot


# --- everything --------------------------------------------------------------------------------------------------

def build(scene):
    S.clear()
    m = hd('pricetag')
    root = C.link(bpy.data.objects.new('pricetag', None))
    tag = C.link(bpy.data.objects.new('Tag', None), root)
    paper = kraft_mat()
    cream = C.roughness_breakup(C.principled('Cream', (0.80, 0.70, 0.53), 0.85), 2500, 0.1, 0.4)
    seam = C.roughness_breakup(C.principled('Seam', (0.56, 0.035, 0.03), 0.7), 2500, 0.1, 0.4)
    ink, red = ink_mat('Ink', (0.020, 0.016, 0.014)), ink_mat('RedInk', (0.43, 0.012, 0.014))

    # The card: five plies glued together, their edges not quite flush, the outer two pressed with type.
    outline = m.tag_outline()
    at = T / 2 - PLIES[0][1]
    for i, (name, thick) in enumerate(PLIES[1:4]):
        ob = C.link(bpy.data.objects.new(f'Ply{i}', plate(f'Ply{i}', outline, thick, inset=(0.10, 0.03, 0.08)[i], soft=0.03)), tag)
        ob.location = (0, 0, (at - thick / 2) * MM)
        at -= thick
        C.assign(ob, {'Cream': cream, 'Seam': seam}[name])
    face = plate('Face', outline, PLIES[0][1], soft=0.10)
    rules = [(-22, 27.9, 22, 28.25)]
    foot = barcode(-22, 22, 15.7, 25.0)
    digits = ('2 40170 01490 1', 2.6, 0, 12.9, REG, 'CENTER', 1.45)
    name = ('HONEYCRISP', 4.9, 0, 64.2, WIDE, 'CENTER', 1.16)
    before = [(ink, [name, ('$', 9.5, -23.2, 53.0, WIDE), ('1.99', 21.5, 22.9, 48.4, WIDE, 'RIGHT', 0.93), ('/ lb', 6.0, 22.0, 34.0, REG, 'RIGHT')] + [digits], rules + foot)]
    after = [(ink, [name, ('$', 8.4, -22.4, 56.2, REG), ('1.99', 8.4, -18.0, 56.2, REG, 'LEFT'), ('/ lb', 5.4, 22.0, 32.0, REG, 'RIGHT'), digits], rules + foot),
             (red, [('$', 9.5, -23.2, 47.4, WIDE), ('1.49', 21.5, 22.9, 42.8, WIDE, 'RIGHT', 0.93), ('\u221225%', 6.2, 22.0, 56.2, WIDE, 'RIGHT')], [])]
    S['before'] = printed('Before', face, before, tag, paper)
    S['after'] = printed('After', face, after, tag, paper)
    # The old price is struck through by hand, over the print.
    bm = bmesh.new()
    top = []
    for i in range(41):
        u = i / 40
        x, y = -23.8 + 20.6 * u, 54.4 + 3.8 * u + 0.35 * math.sin(u * 5)
        w = 0.62 * (0.55 + 0.45 * math.sin(math.pi * min(1, u * 1.15 + 0.12))) * (1 + 0.16 * noise.noise(Vector((u * 14, 0, 0))))
        top.append((bm.verts.new((x * MM, (y - w) * MM, 0)), bm.verts.new((x * MM, (y + w) * MM, 0))))
    for a, b in zip(top, top[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
    strike = C.assign(C.mesh_object('Strike', bm, tag), red)
    strike.location = (0, 0, (T / 2 + 0.02) * MM)
    S['after'].append(strike)
    back = printed('Back', face, [], tag, paper, side=-1)[0]
    for i, poly in enumerate(apple_icon()):
        bm = bmesh.new()
        bm.faces.new([bm.verts.new((x * MM, y * MM, 0)) for x, y in poly])
        ob = C.assign(C.mesh_object(f'Icon{i}', bm, back, smooth=False), red if i == 0 else ink)
        ob.location = (0, 0, (PLIES[0][1] / 2 + 0.015) * MM)

    polished = C.principled('BrassEyelet', (0.86, 0.62, 0.28), 0.18, 1.0)
    C.roughness_breakup(polished, scale=900, amount=0.08)
    f = T / 2
    eyelet = C.lathe('Eyelet', [(r * MM, z * MM) for r, z in [
        (2.15, -f), (2.15, f), (2.24, f + 0.34), (2.55, f + 0.56), (2.95, f + 0.62), (3.7, f + 0.52), (4.35, f + 0.30), (4.62, f + 0.10), (4.62, f + 0.02), (2.65, f + 0.01),
        (2.65, -f - 0.01), (4.62, -f - 0.02), (4.62, -f - 0.10), (4.35, -f - 0.30), (3.7, -f - 0.52), (2.95, -f - 0.62), (2.55, -f - 0.56), (2.24, -f - 0.34), (2.15, -f)]], 96, tag)
    eyelet.location = (0, HOLE * MM, 0)
    C.assign(eyelet, polished)

    # Twine: round the top of the card through the eyelet, tied in front, an end over each shoulder.
    jute = twine_mat()
    f = T / 2
    ring, length = smooth([(0.3, HOLE + 0.9, 0), (0.3, HOLE + 1.5, f + 1.35), (-0.4, 92.5, f + 1.7), (-0.9, 98.2, f + 1.35), (-1.0, 99.4, 0), (-0.8, 98.2, -f - 1.35), (0, 92.5, -f - 1.7), (0.3, HOLE + 1.5, -f - 1.35)], closed=True)
    Rope('TwineLoop', length, tag, jute, closed=True, frayed=False, seed=3, hairs=16).lie(ring)
    k = 1.12
    knot, length = smooth([(k * (math.sin(a) + 2 * math.sin(2 * a)) - 0.4, 92.8 + k * (math.cos(a) - 2 * math.cos(2 * a)), f + 3.7 - 1.05 * math.sin(3 * a)) for a in (math.tau * i / 36 for i in range(36))], closed=True)
    Rope('TwineKnot', length, tag, jute, closed=True, frayed=False, seed=4, hairs=26).lie(knot)
    z = f + 1.3                                       # lying on the card
    S['tails'] = [
        Tail('TwineLeft', [(-2.0, 93.0, f + 3.8), (-6.0, 94.0, f + 3.6), (-10.6, 92.4, z + 0.9), (-13.8, 87.6, z), (-15.0, 81.0, z), (-17.4, 76.0, z), (-21.4, 72.4, z), (-23.8, 67.6, z)], 12, -1, tag, jute, 11),
        Tail('TwineRight', [(1.4, 92.4, f + 3.9), (5.0, 92.3, f + 3.5), (8.6, 89.8, z + 0.8), (10.4, 85.8, z), (12.4, 82.0, z), (16.6, 79.8, z), (20.6, 80.6, z)], 9, 1, tag, jute, 12)]

    # The block.
    bw, bd, bh = (n * MM for n in BLOCK)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(bw, bd, bh))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, bh / 2 + 0.7 * MM))
    bar = C.mesh_object('Holder', bm, root)
    cut = bmesh.new()
    bmesh.ops.create_cube(cut, size=1.0)
    bmesh.ops.scale(cut, verts=cut.verts, vec=(bw + 4 * MM, (T + 0.4) * MM, 30 * MM))
    for v in cut.verts:
        if v.co.z > 0:
            v.co.y *= (T / 2 + 0.2 + 30 * math.tan(math.radians(5))) / (T / 2 + 0.2)
    cutter = C.mesh_object('SlotCutter', cut, root, smooth=False)
    cutter.matrix_world = Matrix.Translation((0, 0, (SLOT_Z - 0.05) * MM)) @ Matrix.Rotation(-math.radians(LEAN), 4, 'X') @ Matrix.Translation((0, 0, 15 * MM))
    cutter.hide_render = True
    mod = bar.modifiers.new('Slot', 'BOOLEAN')
    mod.object, mod.operation, mod.solver = cutter, 'DIFFERENCE', 'EXACT'
    C.bevel(bar, 0.65 * MM, 4, 30)
    C.assign(bar, brushed_mat())
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(bw - 3 * MM, bd - 3 * MM, 0.9 * MM))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.45 * MM))
    C.assign(C.mesh_object('Pad', bm, root), C.principled('Felt', (0.012, 0.012, 0.013), 0.95))

    S['tag'], S['apple'] = tag, apple(root)
    act(0)
    return root


def act(t):
    # Out of the slot, hold, back in with a small knock.
    up = ease(part(t, 0.02, 0.22)) - ease(part(t, 0.72, 0.87)) ** 1.0
    lift = 15.5 * max(0.0, up) + 1.2 * math.sin(math.pi * part(t, 0.15, 0.72)) + 0.7 * math.sin(math.pi * part(t, 0.87, 0.95))
    lean = LEAN - 4.0 * ease(part(t, 0.16, 0.34)) * (1 - ease(part(t, 0.56, 0.73))) + 1.1 * swing(part(t, 0.86, 1.0), 1.5, 2.5)
    # A little back, once round, a little past, and true again before it goes down.
    turn = 360 * ease(part(t, 0.22, 0.66)) - 13 * math.sin(math.pi * part(t, 0.17, 0.36)) ** 2 + 7 * math.sin(math.pi * part(t, 0.56, 0.75)) ** 2
    S['tag'].matrix_basis = (Matrix.Translation((0, 0, SLOT_Z * MM)) @ Matrix.Rotation(-math.radians(lean), 4, 'X') @ Matrix.Translation((0, 0, lift * MM))
                             @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X'))
    done = turn >= 180                                # its back is to us: nobody sees the price change
    for o in S['before']:
        o.hide_render = done
    for o in S['after']:
        o.hide_render = not done
    # The twine: thrown out by the turn, late at the start, ahead at the stop, then it hangs again.
    speed = math.sin(math.pi * part(t, 0.22, 0.70)) ** 2
    after = swing(part(t, 0.62, 1.0), 2.0, 2.2)
    for tail, k in zip(S['tails'], (1.0, 1.25)):
        out = 34 * k * speed + 11 * k * after * (1.0 if after > 0 else 0.25)
        lift_ = 26 * math.sin(math.pi * part(t, 0.18, 0.76)) ** 2 + 9 * k * abs(swing(part(t, 0.70, 1.0), 1.5, 2.0))
        tail.pose(out, lift_)
    # The apple feels the knock.
    S['apple'].rotation_euler = (math.radians(0.9) * swing(part(t, 0.86, 1.0), 1.5, 2.0), 0, 0)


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
        nt.links.new(calc(nt, 'ABSOLUTE', sep.outputs[axis]), f.inputs[0])
        k.append(f.outputs[0])
    grade = calc(nt, 'MULTIPLY_ADD', sep.outputs[1], fall, 1.0 - abs(fall) / 2)      # brighter toward its top
    level.outputs[0].default_value = strength
    path, = chain(nt, 'LightPath')                    # a card can be brighter in the glass, which mirrors little, than in the brass
    grade = calc(nt, 'MULTIPLY', grade, calc(nt, 'MULTIPLY_ADD', path.outputs['Is Singular Ray'], glass - 1.0, 1.0))
    emit.inputs[0].default_value = (*color, 1)
    nt.links.new(calc(nt, 'MULTIPLY', calc(nt, 'MULTIPLY', calc(nt, 'MULTIPLY', k[0], k[1]), grade), level.outputs[0]), emit.inputs[1])
    # Light added to what is behind the card, so its faded edges are clear and not black.
    nt.links.new(emit.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    C.assign(ob, mat)
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False
    ob.visible_glossy, ob.visible_transmission = glossy, through
    return level.outputs[0]


def fade_shadow(mid, near, far):
    """The shadow is gone before the picture's left and right edges."""
    nt = bpy.data.materials['MatCatcher'].node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    clear, mix, geo, sep, f = chain(nt, 'BsdfTransparent', 'MixShader', 'NewGeometry', 'SeparateXYZ', 'MapRange')
    f.interpolation_type = 'SMOOTHERSTEP'
    f.inputs['From Min'].default_value, f.inputs['From Max'].default_value = near, far
    nt.links.new(geo.outputs['Position'], sep.inputs[0])
    nt.links.new(calc(nt, 'ABSOLUTE', calc(nt, 'SUBTRACT', sep.outputs[0], mid)), f.inputs[0])
    nt.links.new(f.outputs[0], mix.inputs[0])
    nt.links.new(bsdf_of(bpy.data.materials['MatCatcher']).outputs[0], mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])


def bounce(r):
    """A warm card on the table in front, seen only in the brass, bright on one side and dark on the other: without it the
    block mirrors nothing but pink paper."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    ob = C.mesh_object('Bounce', bm, smooth=False)
    ob.scale, ob.location = (3.4 * r, 3.6 * r, 1), (-0.75 * r, -1.2 * r, 0.5 * MM)
    mat = bpy.data.materials.new('MatBounce')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, emit, clear, mix, coord, sep = chain(nt, 'OutputMaterial', 'Emission', 'BsdfTransparent', 'MixShader', 'TexCoord', 'SeparateXYZ')
    nt.links.new(coord.outputs['Object'], sep.inputs[0])
    x, y = calc(nt, 'ADD', sep.outputs[0], 0.5), calc(nt, 'ADD', sep.outputs[1], 0.5)
    here = calc(nt, 'MULTIPLY', ramp(nt, x, [(0.0, 0.0), (0.18, 1.0), (0.94, 1.0), (1.0, 0.0)]), ramp(nt, y, [(0.0, 0.0), (0.25, 1.0), (0.90, 1.0), (1.0, 0.0)]))
    emit.inputs[0].default_value = (1.0, 0.86, 0.66, 1)
    nt.links.new(ramp(nt, x, [(0.04, 0.3), (0.19, 1.8), (0.33, 0.45), (0.48, 2.9), (0.63, 0.95), (0.80, 0.22)]), emit.inputs[1])
    nt.links.new(here, mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    C.assign(ob, mat)
    for ray in ('camera', 'shadow', 'diffuse', 'transmission'):
        setattr(ob, 'visible_' + ray, False)


def lights(scene, r):
    c, get = bpy.data.objects['Pivot'].location.copy(), bpy.data.objects
    c.z = 48 * MM
    fade_shadow(c.x, 32 * MM, 80 * MM)
    get['Key'].location = c + Vector((-3.2, -3.8, 8.0)) * r      # higher than usual: a shorter shadow
    get['Key'].rotation_euler = (c - get['Key'].location).to_track_quat('-Z', 'Y').to_euler()
    # The lamps' own mirror images are hard squares: soft windows stand in for them, on the wax and the brass.
    get['Key'].visible_glossy = get['Fill'].visible_glossy = False
    card('Window', c + Vector((-4.4, -4.8, 6.0)) * r, c, (3.6 * r, 5.4 * r), 16.0, (1.0, 0.98, 0.95), through=False, soft=(0.22, 0.28), fall=0.6)
    card('FillCard', c + Vector((6.5, -4.6, 3.0)) * r, c, (4.0 * r, 8.5 * r), 2.4, (0.93, 0.96, 1.0), through=False, soft=(0.5, 0.45))
    bounce(r)
