"""AgentUI: a glass and aluminium slab on a bent-plate stand, with a conversation glowing under the glass.
Pressed, the drafted message is sent and rises; the agent runs its tool, ticks it off, and its answer streams in."""
import math, os
import bpy, bmesh
from mathutils import Matrix, Vector
import common as C
from kit import ease, hd, part, spring

CAMERA = dict(yaw=22, pitch=11, lens=95)
KEY, FILL, RIM, WORLD = 0.85, 0.8, 1.1, 0.9

MM = 0.001
FONT = os.path.join(C.HERE, '..', 'fonts', 'Archivo-Wide-600.ttf')
W, H = 0.268, 0.206            # the slab
R = 0.0150                     # its corners
TILT = math.radians(10)            # enough for the glass to look over the paper, not at it
LIFT = 0.043                   # paper to the slab's lower edge
FRONT, BACK = -3.6 * MM, 8.0 * MM
RIM = 2.3 * MM                 # polished metal round the glass
BORDER = 6.6 * MM              # rim and black print round the picture, on the back of the glass

# The picture: x right, z up, from the slab's middle.
SW, SH = W - 2 * BORDER, H - 2 * BORDER
LEFT, RIGHT, TOP, FOOT = -SW / 2, SW / 2, SH / 2, -SH / 2
BAR = 0.0225                   # title bar
LIST = 0.0600                  # the list's width
X0, X1 = LEFT + LIST + 0.0090, RIGHT - 0.0090
CLIP = TOP - BAR               # the thread disappears under the title bar
GAP = 0.0075
THICK, LETTER, PITCH = 0.0068, 0.0132, 0.0164   # a stroke of writing, a name in it, and from line to line
D_BG, D_PANE, D_CARD, D_INK, D_TOP, D_TOPINK = (y * MM for y in (2.0, 1.6, 1.15, 0.85, 0.5, 0.25))

INK = (0.93, 0.95, 1.0)
CORAL, CORAL_DEEP = (1.0, 0.270, 0.120), (0.90, 0.130, 0.060)
MINT = (0.10, 0.83, 0.42)
SLATE, SLATE_DEEP = (0.205, 0.245, 0.440), (0.150, 0.182, 0.345)

P = {}                         # everything act() moves


def ui(name, top, bottom=None, gain=1.0, clip=False):
    """Light from the picture: a colour (or two, top to bottom), with the object's own opacity; no reflection of the studio."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, mix, em, clear, info = N('ShaderNodeOutputMaterial'), N('ShaderNodeMixShader'), N('ShaderNodeEmission'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeObjectInfo')
    em.inputs['Strength'].default_value = gain
    if bottom:
        coord, sep, ramp = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeMix')
        ramp.data_type = 'RGBA'
        ramp.inputs['A'].default_value, ramp.inputs['B'].default_value = (*bottom, 1), (*top, 1)
        L(coord.outputs['Generated'], sep.inputs[0]); L(sep.outputs['Z'], ramp.inputs['Factor']); L(ramp.outputs['Result'], em.inputs['Color'])
    else:
        em.inputs['Color'].default_value = (*top, 1)
    fac = info.outputs['Alpha']
    if clip:
        here, sep, edge, mul = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeMapRange'), N('ShaderNodeMath')
        here.object = bpy.data.objects['Slab']
        edge.inputs['From Min'].default_value, edge.inputs['From Max'].default_value = CLIP, CLIP - 0.007
        P.setdefault('edges', []).append(edge)
        edge.interpolation_type = 'SMOOTHSTEP'
        mul.operation = 'MULTIPLY'
        L(here.outputs['Object'], sep.inputs[0]); L(sep.outputs['Z'], edge.inputs['Value'])
        L(fac, mul.inputs[0]); L(edge.outputs['Result'], mul.inputs[1])
        fac = mul.outputs['Value']
    L(fac, mix.inputs['Fac']); L(clear.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    mat.cycles.emission_sampling = 'NONE'
    return mat


def halo(name, w, h, r, blur, color, strength, parent, at, depth, clip=True):
    """A soft shadow or glow round a rounded rectangle, as a picture on a plane."""
    mat = ui(name, color, clip=clip)
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    mix = next(n for n in nt.nodes if n.type == 'MIX_SHADER')
    coord = N('ShaderNodeTexCoord')
    ab, sub, mx = N('ShaderNodeVectorMath'), N('ShaderNodeVectorMath'), N('ShaderNodeVectorMath')
    ab.operation, sub.operation, mx.operation = 'ABSOLUTE', 'SUBTRACT', 'MAXIMUM'
    sub.inputs[1].default_value = (w / 2 - r, 1.0, h / 2 - r)
    mx.inputs[1].default_value = (0, 0, 0)
    ln = N('ShaderNodeVectorMath'); ln.operation = 'LENGTH'
    fall = N('ShaderNodeMapRange'); fall.interpolation_type = 'SMOOTHERSTEP'
    fall.inputs['From Min'].default_value, fall.inputs['From Max'].default_value = r + blur, r - blur * 0.6
    fall.inputs['To Max'].default_value = strength
    L(coord.outputs['Object'], ab.inputs[0]); L(ab.outputs[0], sub.inputs[0]); L(sub.outputs[0], mx.inputs[0]); L(mx.outputs[0], ln.inputs[0])
    L(ln.outputs['Value'], fall.inputs['Value'])
    mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    L(mix.inputs['Fac'].links[0].from_socket, mul.inputs[0]); L(fall.outputs['Result'], mul.inputs[1]); L(mul.outputs[0], mix.inputs['Fac'])
    return shape(name, [(x * (w / 2 + blur), z * (h / 2 + blur)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], mat, parent, at, depth)


def shape(name, outline, mat, parent, at=(0, 0), depth=0.0):
    """A flat outline (x, z), facing the visitor."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in outline])
    f.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    ob = C.assign(C.mesh_object(name, bm, parent, smooth=False), mat)
    ob.location = (at[0], depth, at[1])
    return ob


def pill(name, w, h, r, mat, parent, at, depth, left=False, seg=12):
    """A rounded rectangle about its middle, or growing from its left end."""
    pts = M.rrect_pts(w, h, min(r, h / 2 - 1e-6, w / 2 - 1e-6), seg)
    return shape(name, [(x + (w / 2 if left else 0), z) for x, z in pts], mat, parent, at, depth)


def disc(name, r, mat, parent, at, depth):
    return shape(name, [(r * math.cos(i * math.tau / 64), r * math.sin(i * math.tau / 64)) for i in range(64)], mat, parent, at, depth)


def stroke(name, pts, width, mat, parent, at, depth):
    """A line of even width with round ends and joins."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for p, (x, z) in zip(sp.points, pts):
        p.co = (x, 0, z, 1)
    cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = width / 2, 6, True
    ob = C.link(bpy.data.objects.new(name, cu), parent)
    ob.data.materials.append(mat)
    ob.location = (at[0], depth, at[1])
    ob.scale.y = 0.05
    return ob


def word(body, size, mat, parent, at, depth, align='LEFT'):
    t = C.text_mesh('Word', body, size, FONT, parent=parent, align=align)
    t.rotation_euler = (math.pi / 2, 0, 0)
    t.location = (at[0], depth, at[1])
    t.data.materials.append(mat)
    return t


def width_of(t):
    bpy.context.view_layer.update()
    return t.dimensions.x


def group(name, parent, at=(0, 0)):
    e = C.link(bpy.data.objects.new(name, None), parent)
    e.location = (at[0], 0, at[1])
    return e


def line(parent, x, z, items, mats, depth, h=THICK, space=0.0050):
    """One line of writing: words as solid strokes, names and numbers as themselves. Returns its pieces, left to right."""
    out = []
    for it in items:
        if isinstance(it, tuple):
            t = word(it[0], LETTER, mats[it[1]], parent, (x, z), depth)
            w = width_of(t)
        else:
            w = it * MM
            t = pill('Stroke', w, h, h / 2, mats['ink'], parent, (x, z), depth, left=True)
        out.append((t, x))
        x += w + space
    return out


def fade(ob, a):
    """Opacity of an object and all under it."""
    for o in [ob, *ob.children_recursive]:
        if o.type != 'EMPTY':
            o.color = (1, 1, 1, a * o.get('full', 1.0))
            o.hide_render = a <= 0.002


def picture(body):
    ink, soft = ui('Ink', INK), ui('Soft', (0.36, 0.41, 0.60))
    cink = ui('ThreadInk', (0.80, 0.84, 0.95), clip=True)
    mats = dict(ink=cink, code=ui('Code', (0.42, 0.86, 1.0), clip=True), good=ui('Good', MINT, clip=True), bad=ui('Bad', (1.0, 0.44, 0.42), clip=True))
    white = dict(ink=ui('BubbleInk', (1.0, 0.95, 0.92), clip=True)); white['name'] = white['ink']
    coral = ui('Coral', CORAL, CORAL_DEEP, 1.0, clip=True)
    slate = ui('Slate', SLATE, SLATE_DEEP, clip=True)
    slate_edge = ui('SlateEdge', (0.23, 0.27, 0.42), (0.10, 0.12, 0.21), clip=True)
    coral_edge = ui('CoralEdge', (1.0, 0.56, 0.40), CORAL_DEEP, clip=True)

    M.plate('Screen', SW + 0.004, SH + 0.004, R - BORDER, 0, 0, D_BG, ui('Night', (0.0165, 0.0200, 0.0500), (0.0080, 0.0095, 0.0260)), body, seg=14)
    pill('List', LIST + 0.002, SH + 0.004, 0.0001, ui('Pane', (0.036, 0.043, 0.092), (0.020, 0.024, 0.056)), body, (LEFT + LIST / 2 - 0.001, 0), D_PANE)
    for i, c in enumerate(((1.0, 0.16, 0.12), (1.0, 0.56, 0.06), (0.10, 0.70, 0.18))):
        disc('Light', 0.0036, ui('Light', c), body, (LEFT + 0.0120 + i * 0.0116, TOP - BAR / 2 - 0.0005), D_CARD)
    word('AgentUI', 0.0142, ink, body, ((X0 + X1) / 2, TOP - BAR / 2 - 0.0005), D_CARD, 'CENTER')

    # The list of conversations: the one being spoken in is second, and comes first when the message goes.
    P['rows'] = []
    tones = [(0.30, 0.52, 1.0), (1.0, 0.270, 0.120), (0.62, 0.36, 1.0), (0.08, 0.72, 0.62)]
    for i, (tone, w) in enumerate(zip(tones, (20, 21, 16, 21))):
        on = i == 1
        row = group('Row', body)
        lift = -0.5 * MM if on else 0
        if on:
            pill('Chosen', LIST - 0.0070, 0.0300, 0.0070, ui('Chosen', (0.125, 0.150, 0.310), (0.095, 0.115, 0.245)), row, (LEFT + LIST / 2, 0), D_CARD + lift)
        disc('Face', 0.0088, ui('Face', tone, tuple(c * 0.62 for c in tone)), row, (LEFT + 0.0165, 0), D_INK + lift)
        pill('Name', w * MM, THICK, THICK / 2, ink if on else soft, row, (LEFT + 0.0300, 0), D_INK + lift, left=True)
        P['rows'].append(row)

    def card(name, parent, w, h, x, top, face, edge, depth, r=0.0070, glow=None):
        """A bubble or card hanging from its top edge, with a thin lit edge and a soft shadow behind it."""
        g = group(name, parent, (x + w / 2, top - h / 2))
        s = halo(name + 'Shade', w, h, r, 0.0070, glow or (0.0, 0.0, 0.004), 0.32 if glow else 0.55, g, (0, -0.0012 if not glow else 0), depth + 0.28 * MM)
        e = pill(name + 'Edge', w, h, r, edge, g, (0, 0), depth + 0.04 * MM)
        f = pill(name + 'Face', w - 0.0008, h - 0.0008, r - 0.0004, face, g, (0, 0), depth)
        return g, (s, e, f)

    # What has been said.
    thread = P['thread'] = group('Thread', body)
    z = CLIP - 0.0085
    top = z
    P['old'] = []
    aw, ah = 0.1200, 0.0410
    g, _ = card('Asked', thread, aw, ah, X1 - aw, z, coral, coral_edge, D_CARD, r=0.0095, glow=(0.85, 0.12, 0.05))
    line(g, -aw / 2 + 0.0110, PITCH / 2, [('upload.py', 'name'), 16], white, D_INK)
    line(g, -aw / 2 + 0.0110, -PITCH / 2, [54, 30], white, D_INK)
    z -= ah + GAP
    P['old'].append((g, z + GAP))
    aw, ah = 0.1420, 0.0580
    g, _ = card('Answered', thread, aw, ah, X0, z, slate, slate_edge, D_CARD, r=0.0095)
    line(g, -aw / 2 + 0.0110, PITCH, [48, 62], mats, D_INK)
    line(g, -aw / 2 + 0.0110, 0, [('retry()', 'code'), 50], mats, D_INK)
    line(g, -aw / 2 + 0.0110, -PITCH, [58, 24], mats, D_INK)
    z -= ah + GAP
    P['old'].append((g, z + GAP))
    P['next'] = z                                             # where the new message will stand, before the thread moves up
    P['scroll'] = top - z                                     # and the way up from there to the head of the thread

    # What is about to be said: one group, which leaves from the composer.
    ch = 0.0275
    comp = FOOT + 0.0080 + ch / 2
    g, _ = card('Composer', body, X1 - X0, ch, X0, comp + ch / 2, ui('Box', (0.052, 0.062, 0.130), (0.044, 0.052, 0.112)), ui('BoxEdge', (0.17, 0.21, 0.37), (0.10, 0.125, 0.23)), D_CARD, r=0.0115)
    P['draft'] = group('Draft', body, (X0, comp))
    x = 0.0120
    for w in (32, 46):
        pill('Draft', w * MM, THICK, THICK / 2, ink, P['draft'], (x, 0), D_INK, left=True); x += w * MM + 0.0050
    P['caret'] = pill('Caret', 0.0020, 0.0150, 0.0010, ui('Caret', CORAL), body, (X0 + x, comp), D_INK)
    P['caret0'], P['caret1'] = X0 + x, X0 + 0.0135
    send = P['send'] = group('Send', body, (X1 - ch / 2, comp))
    P['sendglow'] = halo('SendGlow', 0.0200, 0.0200, 0.0099, 0.0060, (1.0, 0.20, 0.08), 0.45, send, (0, 0), D_CARD - 0.05 * MM, clip=False)
    disc('SendDisc', 0.0101, ui('SendFace', CORAL, CORAL_DEEP), send, (0, 0), D_INK)
    arrow = ui('Arrow', (1, 0.97, 0.95))
    stroke('Arrow', [(0, -0.0048), (0, 0.0045)], 0.0025, arrow, send, (0, 0), D_TOP)
    stroke('Arrow', [(-0.0041, 0.0007), (0, 0.0048), (0.0041, 0.0007)], 0.0025, arrow, send, (0, 0), D_TOP)

    bw, bh = 0.1000, 0.0270
    g, _ = card('Sent', body, bw, bh, X1 - bw, comp + bh / 2, coral, coral_edge, D_TOP, r=0.0095, glow=(0.85, 0.12, 0.05))
    line(g, -bw / 2 + 0.0110, 0, [30, 43], white, D_TOPINK)
    P['sent'], P['sent0'], P['bubble'] = g, Vector((X0 + bw / 2, 0, comp)), (bw, bh)

    # The agent's turn: its tool, then its answer.
    z -= bh + GAP
    tw, th = 0.1300, 0.0300
    tool = P['tool'] = card('Tool', thread, tw, th, X0, z, ui('ToolFace', (0.100, 0.122, 0.250), (0.080, 0.098, 0.205), clip=True), slate_edge, D_CARD, r=0.0095)[0]
    P['tool_z'] = tool.location.z
    icon = P['icon'] = group('Icon', tool, (-tw / 2 + 0.0165, 0))
    spin = ui('Spin', (0.36, 0.66, 1.0), clip=True)
    P['track'] = stroke('Track', [(0.0078 * math.cos(a * math.tau / 60), 0.0078 * math.sin(a * math.tau / 60)) for a in range(61)], 0.0025, ui('Track', (0.19, 0.23, 0.42), clip=True), icon, (0, 0), D_INK + 0.05 * MM)
    P['spin'] = stroke('Spin', [(0.0078 * math.cos(a), 0.0078 * math.sin(a)) for a in [math.radians(d) for d in range(0, 111, 5)]], 0.0031, spin, icon, (0, 0), D_INK)
    P['done'] = group('Done', icon)
    disc('DoneDisc', 0.0108, ui('Done', (0.12, 0.90, 0.46), (0.05, 0.66, 0.34), clip=True), P['done'], (0, 0), D_INK - 0.1 * MM)
    stroke('Tick', [(-0.0049, -0.0003), (-0.0014, -0.0038), (0.0052, 0.0035)], 0.0029, ui('Tick', (0.004, 0.030, 0.020), clip=True), P['done'], (0, 0), D_TOP)
    word('pytest', 0.0150, mats['ink'], tool, (-tw / 2 + 0.0330, 0), D_INK)
    P['count'] = word('215', 0.0150, mats['good'], tool, (tw / 2 - 0.0110, 0), D_INK, 'RIGHT')
    z -= th + GAP

    aw, ah = 0.1500, 0.0445
    g, parts = card('Reply', thread, aw, ah, X0, z, slate, slate_edge, D_CARD, r=0.0095)
    P['reply'], P['reply_z'] = g, g.location.z
    P['short'] = ah - 0.0270
    for ob in parts:                                          # it starts one line tall and opens downward
        ob.shape_key_add(name='Basis')
        key = ob.shape_key_add(name='Short')
        for i, v in enumerate(ob.data.vertices):
            if v.co.z < 0:
                key.data[i].co.z = v.co.z + P['short']
    P['parts'] = parts
    P['stream'] = [p for zl, items in ((PITCH / 2, [58, ('retry()', 'code')]), (-PITCH / 2, [46, ('+18', 'good'), ('−4', 'bad')]))
                   for p in line(g, -aw / 2 + 0.0110, zl, items, mats, D_INK)]


def sheet(name, path, parent, c=0.0011):
    """A bent plate with cut chamfers (material 1): [(centre y, z, angle of the path, width, thickness, how the outline turns there)]."""
    bm = bmesh.new()
    rings = []
    for y, z, a, w, t, turn in path:
        n, along = Vector((0, -math.sin(a), math.cos(a))), Vector((0, math.cos(a), math.sin(a)))
        dw, dy, h, v = c * math.sin(turn), c * math.cos(turn), w / 2, t / 2
        section = ((dw - h, -v, dy), (h - dw, -v, dy), (h, c - v, 0), (h, v - c, 0), (h - dw, v, dy), (dw - h, v, dy), (-h, v - c, 0), (-h, c - v, 0))
        rings.append([bm.verts.new(Vector((x, y, z)) + n * up + along * on) for x, up, on in section])
    for a, b in zip(rings, rings[1:]):
        for i in range(8):
            bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i])).material_index = i % 2
    f = rings[0]
    bm.faces.new((f[2], f[3], f[6], f[7]))
    for four in ((f[3], f[4], f[5], f[6]), (f[7], f[0], f[1], f[2])):
        bm.faces.new(four).material_index = 1
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    ob.data.set_sharp_from_angle(angle=math.radians(25))
    return ob


def ring(name, outer, inner, y, mat, parent):
    bm = bmesh.new()
    a, b = ([bm.verts.new((x, y, z)) for x, z in M.rrect_pts(*o, 16)] for o in (outer, inner))
    for i in range(len(a)):
        j = (i + 1) % len(a)
        f = bm.faces.new((a[i], b[i], b[j], a[j]))
        f.normal_update()
        if f.normal.y > 0:                                    # it faces the visitor; its thickness goes back from there
            f.normal_flip()
    return C.assign(C.mesh_object(name, bm, parent, smooth=False), mat)


def cover_glass():
    """Clear glass that mirrors the room above eye level and nothing below it: no line of a horizon crosses the picture as it turns."""
    mat = bpy.data.materials.new('CoverGlass')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, mix, clear, shine = N('ShaderNodeOutputMaterial'), N('ShaderNodeMixShader'), N('ShaderNodeBsdfRefraction'), N('ShaderNodeBsdfAnisotropic')
    clear.inputs['Color'].default_value, clear.inputs['Roughness'].default_value, clear.inputs['IOR'].default_value = (0.97, 1.0, 0.995, 1), 0.0, 1.38
    shine.inputs['Color'].default_value, shine.inputs['Roughness'].default_value = (1, 1, 1, 1), 0.0
    fres, coord, sep, up, geo = N('ShaderNodeFresnel'), N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeMapRange'), N('ShaderNodeNewGeometry')
    fres.inputs['IOR'].default_value = 1.38
    up.interpolation_type = 'SMOOTHSTEP'
    up.inputs['From Min'].default_value, up.inputs['From Max'].default_value = 0.015, 0.20
    keep, mul = N('ShaderNodeMath'), N('ShaderNodeMath')
    keep.operation, mul.operation = 'MAXIMUM', 'MULTIPLY'
    L(coord.outputs['Reflection'], sep.inputs[0]); L(sep.outputs['Z'], up.inputs['Value'])
    front, whole = N('ShaderNodeMath'), N('ShaderNodeMath')     # inside the sheet, only what cannot get out is mirrored
    front.operation, whole.operation = 'MULTIPLY_ADD', 'GREATER_THAN'
    neg = N('ShaderNodeMath'); neg.operation = 'MULTIPLY'; neg.inputs[1].default_value = -1.0
    L(up.outputs['Result'], neg.inputs[0]); L(geo.outputs['Backfacing'], front.inputs[0]); L(neg.outputs[0], front.inputs[1]); L(up.outputs['Result'], front.inputs[2])
    whole.inputs[1].default_value = 0.6
    L(fres.outputs[0], whole.inputs[0]); L(front.outputs[0], keep.inputs[0]); L(whole.outputs[0], keep.inputs[1])
    L(fres.outputs[0], mul.inputs[0]); L(keep.outputs[0], mul.inputs[1])
    L(mul.outputs[0], mix.inputs['Fac']); L(clear.outputs[0], mix.inputs[1]); L(shine.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    return mat


def build(scene):
    global M
    M = hd('window')
    P.clear()
    root = C.link(bpy.data.objects.new('window', None))
    hy, hz = 0.0175, LIFT + H * 0.40                          # the hinge, behind the slab
    nod = P['nod'] = C.link(bpy.data.objects.new('Nod', None), root)
    nod.location = (0, hy, hz)
    nod.rotation_euler.x = -TILT
    body = C.link(bpy.data.objects.new('Slab', None), nod)
    body.location = (0, -hy, H * 0.10)

    alu = C.principled('Aluminium', (0.84, 0.85, 0.87), 0.29, 1.0)
    C.roughness_breakup(alu, scale=1500, amount=0.06, bump=0.010)
    blasted = C.principled('Blasted', (0.86, 0.87, 0.89), 0.46, 1.0)
    C.roughness_breakup(blasted, scale=2200, amount=0.05, bump=0.008)
    bright = C.principled('Polished', (0.90, 0.91, 0.92), 0.09, 1.0)
    dark = C.principled('DarkAluminium', (0.16, 0.165, 0.18), 0.35, 1.0)
    black = C.principled('Black', (0.004, 0.004, 0.006), 0.6, Specular_IOR_Level=0.0)
    glass = cover_glass()

    # An aluminium tub with a polished chamfer, a dark seam, and a sheet of glass standing on it.
    C.assign(M.slab('Tub', W, H, R, 2.6 * MM, BACK, body, bev=0.5 * MM, seg=20), blasted)
    grown = lambda d: (W + 2 * d, H + 2 * d, R + d)
    satin = C.principled('Satin', (0.90, 0.91, 0.93), 0.32, 1.0)
    section = [(0.0, 2.7 * MM), (0.0, FRONT + 2.2 * MM)]        # a crowned rim: some part of it always finds a light
    section += [(RIM / 2 * (1 - math.cos(a)), FRONT + 0.1 * MM + 1.1 * MM * (1 - math.sin(a) ** 0.8)) for a in (math.pi * i / 16 for i in range(17))]
    section += [(RIM, FRONT + 2.2 * MM), (RIM, 2.7 * MM)]
    bm = bmesh.new()
    loops = [[bm.verts.new((x, y, z)) for x, z in M.rrect_pts(*grown(-d), 24)] for d, y in section]
    for p, q in zip(loops, loops[1:]):
        for i in range(len(p)):
            j = (i + 1) % len(p)
            bm.faces.new((p[i], q[i], q[j], p[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    C.assign(C.mesh_object('Bezel', bm, body), satin)
    ring('Seam', grown(-RIM + 0.1 * MM), grown(-RIM - 1.2 * MM), -0.42 * MM, black, body)
    ring('Border', grown(-RIM - 0.4 * MM), (SW, SH, R - BORDER), -0.40 * MM, black, body)
    cover = C.assign(M.slab('Cover', *grown(-RIM - 0.15 * MM), FRONT, -0.50 * MM, body, bev=0.45 * MM, seg=20), glass)
    cover.visible_shadow = False
    for s in (-1, 1):                                         # keys on the edge, and the lines of the aerials
        k = C.assign(M.slab('Button', 0.026, 0.0030, 0.00145, 0, 0.0011, body, bev=0.3 * MM), bright)
        k.location = (s * (W / 2 + 0.00055), 4.6 * MM, H * 0.20)
        k.rotation_euler = (0, math.pi / 2, s * math.pi / 2)
    picture(body)

    # The stand: one plate, bent up from a wide foot into a narrow neck.
    t, r = 0.0052, 0.024
    y0, y1 = -0.050, 0.060
    path = []
    fw, rc = 0.150, 0.022
    for i in range(17):                                       # round front corners
        a = math.pi / 2 * i / 16
        path.append((y0 + rc * (1 - math.cos(a)), t / 2, 0, fw - 2 * rc + 2 * rc * math.sin(a), t, a))
    for i in range(1, 25):
        u = i / 24
        path.append((y0 + rc + (y1 - y0 - rc) * u, t / 2, 0, fw - (fw - 0.066) * ease(max(0, u - 0.30) / 0.70), t, math.pi / 2))
    lean = math.radians(112)                                  # past upright, toward the hinge
    for i in range(1, 25):
        a = lean * i / 24
        path.append((y1 + r * math.sin(a), t / 2 + r * (1 - math.cos(a)), a, 0.066 - 0.006 * i / 24, t, math.pi / 2))
    ye, ze = path[-1][0], path[-1][1]
    run = (hz + 0.010 - ze) / math.sin(lean)
    for i in range(1, 9):
        u = i / 8
        path.append((ye + math.cos(lean) * run * u, ze + math.sin(lean) * run * u, lean, 0.060 - 0.010 * u, t, math.pi / 2))
    plate = C.assign(sheet('Stand', path, root), C.principled('Anodised', (0.66, 0.67, 0.69), 0.33, 0.86))
    plate.data.materials.append(C.principled('Chamfer', (0.93, 0.94, 0.95), 0.14, 1.0))
    C.roughness_breakup(plate.data.materials[0], scale=1500, amount=0.05, bump=0.010)
    plate.location.z = 0.0012                                 # it stands on its pad: a dark line runs round under it
    end = path[-1]
    for name, rad, half, mat in (('Barrel', 0.0068, 0.024, bright), ('CapL', 0.0074, 0.003, dark), ('CapR', 0.0074, 0.003, dark)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=rad, radius2=rad, depth=half * 2, segments=64)
        b = C.assign(C.mesh_object(name, bm, root), mat)
        b.rotation_euler = (0, math.pi / 2, 0)
        b.location = ({'B': 0, 'L': -0.027, 'R': 0.027}[name[-1] if name[-1] in 'LR' else 'B'], hy, hz)
        C.bevel(b, 0.6 * MM, 3)
    for wide, deep, y in ((0.138, 0.036, -0.0245), (0.050, 0.040, 0.0200)):
        pad = C.assign(M.slab('Pad', wide, deep, 0.012, 0, 0.0014, root), black)
        pad.rotation_euler, pad.location = (math.pi / 2, 0, 0), (0, y, 0.0014)

    # The light it gives, from just under the bezel: cool from the night of the picture, warm where the coral is.
    metal = bpy.data.collections.new('Foot')
    metal.objects.link(plate)
    for name, x, wide, watts, tone in (('SpillCool', -0.040, 0.120, 0.0100, (0.40, 0.50, 1.0)), ('SpillWarm', 0.052, 0.070, 0.0100, (1.0, 0.30, 0.10))):
        li = bpy.data.lights.new(name, 'AREA')
        li.shape, li.size, li.size_y, li.energy, li.color = 'RECTANGLE', wide, 0.010, watts, tone
        lo = C.link(bpy.data.objects.new(name, li), root)
        lo.location, lo.rotation_euler = (x, -0.024, LIFT - 0.004), (math.radians(-18), 0, 0)
        lo.visible_camera = lo.visible_transmission = False
        lo.light_linking.receiver_collection = metal
    pool = ui('Pool', (1, 1, 1))
    nt = pool.node_tree
    N, L = nt.nodes.new, nt.links.new
    coord, off, sep = N('ShaderNodeTexCoord'), N('ShaderNodeVectorMath'), N('ShaderNodeSeparateXYZ')
    ab, sub, mx, ln = (N('ShaderNodeVectorMath') for _ in range(4))
    off.inputs[1].default_value = (0, 0.026, 0)
    ab.operation, sub.operation, mx.operation, ln.operation = 'ABSOLUTE', 'SUBTRACT', 'MAXIMUM', 'LENGTH'
    sub.inputs[1].default_value, mx.inputs[1].default_value = (0.070, 0, 0), (0, 0, 0)
    fall, side, tone = N('ShaderNodeMapRange'), N('ShaderNodeMapRange'), N('ShaderNodeMix')
    fall.interpolation_type = side.interpolation_type = 'SMOOTHSTEP'
    for k, v in (('From Min', 0.100), ('From Max', 0.0), ('To Max', 1.0)):
        fall.inputs[k].default_value = v
    side.inputs['From Min'].default_value, side.inputs['From Max'].default_value = -0.010, 0.080
    tone.data_type = 'RGBA'
    tone.inputs['A'].default_value, tone.inputs['B'].default_value = (0.075, 0.115, 0.98, 1), (0.25, 0.075, 0.70, 1)
    pw = N('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 1.6
    mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.38
    L(coord.outputs['Object'], off.inputs[0]); L(off.outputs[0], ab.inputs[0]); L(ab.outputs[0], sub.inputs[0]); L(sub.outputs[0], mx.inputs[0]); L(mx.outputs[0], ln.inputs[0])
    L(ln.outputs['Value'], fall.inputs['Value']); L(fall.outputs['Result'], pw.inputs[0]); L(pw.outputs[0], mul.inputs[0])
    L(coord.outputs['Object'], sep.inputs[0]); L(sep.outputs['X'], side.inputs['Value']); L(side.outputs['Result'], tone.inputs['Factor'])
    L(tone.outputs['Result'], next(n for n in nt.nodes if n.type == 'EMISSION').inputs['Color'])
    L(mul.outputs[0], next(n for n in nt.nodes if n.type == 'MIX_SHADER').inputs['Fac'])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.22)
    glow = C.assign(C.mesh_object('Pool', bm, smooth=False), pool)
    glow.visible_shadow = glow.visible_diffuse = glow.visible_glossy = glow.visible_transmission = False
    hold = glow.constraints.new('CHILD_OF')                   # it turns with the stand, but is no part of its size
    hold.target = root
    hold.inverse_matrix = Matrix()
    glow.location.z = 0.0002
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
    for axis, at, gone in (('X', 0.76, 0.975), ('X', 0.16, 0.02), ('Y', 0.10, 0.015)):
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
    """Soft cards for the metal; for the glass, one faint glow without an edge anywhere."""
    paper_edge()
    bpy.data.objects['Fill'].visible_glossy = False           # it stands where the glass looks
    linked(bpy.data.objects['Fill'], ['Cover'], 'EXCLUDE')
    key, mid = bpy.data.objects['Key'], Vector((0, 0, 0.12))
    key.location = mid + Vector((-2.9 * r, -4.4 * r, 8.2 * r))  # higher than for the others: a short shadow
    key.rotation_euler = (mid - key.location).to_track_quat('-Z', 'Y').to_euler()

    def card(name, loc, size, strength, sides=(1.0, 1.0), feather=1.0):
        """A glowing card, fading to nothing at its edges; `sides` is how bright its left and right are."""
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0], size[1], 1))
        ob = C.mesh_object(name, bm, smooth=False)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 0.10)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        mat = bpy.data.materials.new(name)                    # light only: what it does not light looks straight through it
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new
        out, both, em = N('ShaderNodeOutputMaterial'), N('ShaderNodeAddShader'), N('ShaderNodeEmission')
        L(em.outputs[0], both.inputs[0]); L(N('ShaderNodeBsdfTransparent').outputs[0], both.inputs[1]); L(both.outputs[0], out.inputs['Surface'])
        coord, sep, here, wsep, tilt = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeNewGeometry'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeMapRange')
        L(coord.outputs['Object'], sep.inputs[0]); L(here.outputs['Position'], wsep.inputs[0]); L(wsep.outputs['X'], tilt.inputs['Value'])
        for k, v in (('From Min', loc[0] - size[0] / 2), ('From Max', loc[0] + size[0] / 2), ('To Min', strength * sides[0]), ('To Max', strength * sides[1])):
            tilt.inputs[k].default_value = v
        value = tilt.outputs['Result']
        for axis, half in (('X', size[0] / 2), ('Y', size[1] / 2)):
            ab, fall, mul = N('ShaderNodeMath'), N('ShaderNodeMapRange'), N('ShaderNodeMath')
            ab.operation, mul.operation, fall.interpolation_type = 'ABSOLUTE', 'MULTIPLY', 'SMOOTHERSTEP'
            fall.inputs['From Min'].default_value, fall.inputs['From Max'].default_value = half, half * (1 - feather)
            L(sep.outputs[axis], ab.inputs[0]); L(ab.outputs[0], fall.inputs['Value']); L(value, mul.inputs[0]); L(fall.outputs['Result'], mul.inputs[1])
            value = mul.outputs[0]
        L(value, em.inputs['Strength'])
        C.assign(ob, mat)
        ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False
        return ob
    linked(card('Window', (-5.2 * r, -3.0 * r, 2.4 * r), (1.6 * r, 5.0 * r), 3.0, feather=0.5), ['Cover'], 'EXCLUDE')
    linked(card('Strip', (5.0 * r, 1.6 * r, 1.5 * r), (1.0 * r, 5.4 * r), 3.4, feather=0.5), ['Cover', 'Stand'], 'EXCLUDE')
    linked(card('Over', (0.0, 2.6 * r, 6.4 * r), (10.0 * r, 7.0 * r), 2.4, (1.3, 0.8), 0.5), ['Cover'], 'EXCLUDE')
    linked(card('Behind', (-4.6 * r, 4.2 * r, 2.2 * r), (5.0 * r, 5.0 * r), 3.2, feather=0.5), ['Cover', 'Stand'], 'EXCLUDE')
    # What the foot looks at: a long low glow behind, from bright to less bright along its whole width, and one in front for its edge.
    linked(card('Horizon', (-0.8 * r, 6.5 * r, 1.9 * r), (15.0 * r, 4.2 * r), 1.05, (1.5, 0.75), 1.0), ['Stand'])
    linked(card('Front', (-1.0 * r, -6.0 * r, 2.4 * r), (11.0 * r, 3.6 * r), 2.6, (1.2, 0.8), 0.6), ['Stand'])
    # What the glass looks at.
    linked(card('Veil', (3.7 * r, -6.1 * r, 3.0 * r), (4.8 * r, 4.8 * r), 0.95), ['Cover'])
    # The metal round the glass faces the same dark corner of the room as the glass does: it gets a card of its own.
    li = C.area_light('MetalCard', (6.0 * r, -5.6 * r, 1.6 * r), (0, 0, 0.14), 4.5 * r, 95 * r * r)
    li.visible_camera = li.visible_transmission = False
    linked(li, ['Bezel', 'Tub', 'Button', 'Button.001'])


def act(t):
    # The press goes through the whole slab: it gives on its hinge and comes back.
    dip = math.sin(math.pi * part(t, 0.0, 0.22)) * 1.0 - 0.35 * math.sin(math.pi * part(t, 0.22, 0.46))
    P['nod'].rotation_euler.x = -TILT - math.radians(1.3) * dip

    press = math.sin(math.pi * part(t, 0.0, 0.16))
    P['send'].scale = [1 - 0.20 * press] * 3
    gone = 1 - part(t, 0.06, 0.12)
    fade(P['draft'], gone)
    P['caret'].location.x = P['caret0'] if t < 0.20 else P['caret1']
    fade(P['caret'], gone if t < 0.20 else ease(part(t, 0.34, 0.40)))

    # The message leaves the composer, rises past its place, and settles; the thread makes room.
    late = part(t, 0.30, 0.60)
    up = ease(part(t, 0.06, 0.40)) + 0.045 * math.sin(math.pi * late) ** 2 * (1 - late)
    bw, bh = P['bubble']
    end = Vector((X1 - bw / 2, 0, P['next'] - bh / 2 + P['scroll']))
    at = P['sent0'].lerp(end, up)
    at.x = P['sent0'].x + (end.x - P['sent0'].x) * ease(part(t, 0.06, 0.34))
    P['sent'].location = at
    grow = ease(part(t, 0.06, 0.20))
    P['sent'].scale = (0.92 + 0.08 * grow, 1, 0.92 + 0.08 * grow)
    fade(P['sent'], ease(part(t, 0.06, 0.13)))
    lift = P['thread'].location.z = P['scroll'] * ease(part(t, 0.02, 0.32))
    soft = 0.007 + 0.017 * ease(part(t, 0.0, 0.08)) * (1 - ease(part(t, 0.28, 0.42)))
    for edge in P['edges']:                                   # a long fade under the title while things pass there
        edge.inputs['From Max'].default_value = CLIP - soft
    for g, foot in P['old']:                                  # what goes up under the title is gone before it is out
        fade(g, ease(part(CLIP - (foot + lift), 0.004, 0.024)))

    # The conversation goes to the head of the list.
    slot = lambda n: TOP - BAR - 0.0205 - n * 0.0365
    go = spring(part(t, 0.14, 0.58), turns=1.0)
    for i, row in enumerate(P['rows']):
        row.location.z = slot(i if i > 1 else (go if i == 0 else 1 - go))

    # The tool: a spinner, then a tick.
    come = part(t, 0.34, 0.42)
    fade(P['tool'], ease(come))
    P['tool'].location.z = P['tool_z'] - 0.007 * (1 - ease(come))
    tick = part(t, 0.55, 0.72)
    P['spin'].rotation_euler.y = math.tau * 1.7 * part(t, 0.34, 0.62)
    for ob in (P['spin'], P['track']):
        ob.hide_render = come <= 0 or tick > 0.35
    fade(P['done'], 1.0 if tick > 0 else 0.0)
    P['done'].scale = [max(0.001, spring(tick, turns=1.0))] * 3
    fade(P['count'], ease(part(t, 0.57, 0.65)))

    # The answer, word by word; its card opens as the second line needs it.
    come = part(t, 0.57, 0.65)
    fade(P['reply'], ease(come))
    P['reply'].location.z = P['reply_z'] - 0.006 * (1 - ease(part(t, 0.57, 0.70)))
    for ob in P['parts']:
        ob.data.shape_keys.key_blocks['Short'].value = 1 - ease(part(t, 0.68, 0.84))
    n = len(P['stream'])
    for i, (ob, x) in enumerate(P['stream']):
        k = ease(part(t, 0.62 + 0.33 * i / n, 0.62 + 0.33 * (i + 1) / n + 0.02))
        ob.scale.x = 1.0 if ob.type == 'FONT' else max(0.001, k)   # strokes are drawn, names appear
        ob.hide_render = k <= 0.002
        ob.color = (1, 1, 1, k)
