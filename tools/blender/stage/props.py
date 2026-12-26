"""What several objects are made with: cloth, printed sheets, lamps and shadows of their own, and a short way to write a material."""
import math, os
import bpy, bmesh
import numpy as np
from mathutils import Vector
import common as C

MM = 0.001
FONTS = os.path.join(C.HERE, '..', 'fonts')
WIDE = os.path.join(FONTS, 'Archivo-Wide-600.ttf')
REG = os.path.join(FONTS, 'Archivo-Regular-500.ttf')


def srgb(hex_):
    c = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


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


def empty(name, parent=None, loc=(0, 0, 0)):
    ob = C.link(bpy.data.objects.new(name, None), parent)
    ob.location = loc
    return ob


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
