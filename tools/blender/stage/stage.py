"""The studio every object is photographed in: one light, one camera height, the stamp's own colour as the paper it stands on.

  B=/Applications/Blender.app/Contents/MacOS/Blender
  $B --background --python tools/blender/stage/stage.py -- <object> proof            a 900 px picture at rest, on its ground
  $B --background --python tools/blender/stage/stage.py -- <object> strip            ten small pictures: five turns, five moments of the action
  $B --background --python tools/blender/stage/stage.py -- <object> film             what the site shows (out/film/<object>/*.png), then tools/film.mjs
  options: --scale 0.4 (film in a smaller size) --size 900 --samples 64 --out /some/folder --only still,turn,act --t 0.5 (proof at a moment of the action) --yaw 20 (proof turned)

An object is stage/objects/<object>.py with
  build(scene) -> root     builds it in metres, Z up, front toward -Y, standing on z = 0, and returns the one parent of everything
  act(t)                   poses it at a moment of its action: t = 0 is at rest, t = 1 is the end. It may be asked for any t in any order.
  CAMERA = dict(yaw=, pitch=, lens=)        optional
  KEY, FILL, RIM, WORLD = 1.0 ...           optional factors on the studio's lights
  lights(scene, r)                          optional: more reflectors or lights, for metal and glass (r is the object's radius)
Its colours of paper are in apps/site/src/content/stamps.json, by object.
"""
import bpy, bmesh, fcntl, importlib, json, math, os, sys
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, 'objects'), HERE, os.path.join(HERE, '..', 'hd')]
sys.dont_write_bytecode = True
import common as C  # noqa: E402

STAMPS = os.path.join(HERE, '..', '..', '..', 'apps', 'site', 'src', 'content', 'stamps.json')
TURN = 40        # degrees each way
TURN_FRAMES = 25
ACT_FRAMES = 31
STILL, FRAME = 1600, 1000


def arg(name, default):
    a = C.ARGS
    return type(default)(a[a.index(name) + 1]) if name in a else default


def linear(hex_):
    c = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def descendants(ob):
    for c in ob.children:
        yield c
        yield from descendants(c)


def points(root):
    """World positions of the object's evaluated vertices (a sample of them, for dense meshes)."""
    deps = bpy.context.evaluated_depsgraph_get()
    out = []
    for ob in [root, *descendants(root)]:
        if ob.hide_render or ob.type not in {'MESH', 'CURVE', 'FONT', 'SURFACE'}:
            continue
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        if me:
            step = max(1, len(me.vertices) // 1500)
            out += [ev.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)]
        ev.to_mesh_clear()
    return out


def panel(name, loc, target, size, strength, color=(1, 1, 1)):
    """A white card that lights metal and glass by being reflected in them, and nothing else."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0], size[1], 1))
    ob = C.mesh_object(name, bm, smooth=False)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    C.assign(ob, C.emission('Mat' + name, color, strength))
    ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False
    return ob


def studio(scene, mod, ground, centre, r):
    k = lambda n: getattr(mod, n, 1.0)
    # The air is the colour of the paper wherever glass looks through it, and a soft white where it lights.
    world = bpy.data.worlds.new('Studio')
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    path = nt.nodes.new('ShaderNodeLightPath')
    soft, paper, mix = nt.nodes.new('ShaderNodeBackground'), nt.nodes.new('ShaderNodeBackground'), nt.nodes.new('ShaderNodeMixShader')
    soft.inputs[0].default_value = (0.93, 0.96, 1.0, 1)
    soft.inputs[1].default_value = 0.42 * k('WORLD')
    paper.inputs[0].default_value = (*ground, 1)
    paper.inputs[1].default_value = 1.0
    # Metal sees a room, not a white void: dark at eye level, brighter overhead.
    room, seen, coord, sep, ramp = (nt.nodes.new('ShaderNode' + n) for n in ('Background', 'MixShader', 'TexCoord', 'SeparateXYZ', 'ValToRGB'))
    ramp.color_ramp.interpolation = 'EASE'
    stops = [(0.0, 0.30), (0.49, 0.22), (0.53, 0.035), (0.66, 0.16), (0.80, 0.75), (1.0, 1.0)]
    while len(ramp.color_ramp.elements) < len(stops):
        ramp.color_ramp.elements.new(0.5)
    for el, (at, v) in zip(ramp.color_ramp.elements, stops):
        el.position, el.color = at, (v * 0.96, v * 0.98, v, 1)
    half = nt.nodes.new('ShaderNodeMapRange')
    half.inputs['From Min'].default_value = -1
    nt.links.new(coord.outputs['Generated'], sep.inputs[0])
    nt.links.new(sep.outputs['Z'], half.inputs['Value'])
    nt.links.new(half.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], room.inputs[0])
    room.inputs[1].default_value = k('WORLD')
    nt.links.new(path.outputs['Is Glossy Ray'], seen.inputs[0])
    nt.links.new(soft.outputs[0], seen.inputs[1])
    nt.links.new(room.outputs[0], seen.inputs[2])
    nt.links.new(path.outputs['Is Transmission Ray'], mix.inputs[0])
    nt.links.new(seen.outputs[0], mix.inputs[1])
    nt.links.new(paper.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    scene.world = world

    def floor(name, size, z):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size)
        ob = C.mesh_object(name, bm, smooth=False)
        ob.location = (centre.x, centre.y, z)
        return ob

    catcher = floor('Catcher', 40 * r, 0)  # what the camera sees of the paper: only the shadow on it
    C.assign(catcher, C.principled('MatCatcher', (1, 1, 1), 1.0))
    catcher.is_shadow_catcher = True
    for ray in ('diffuse', 'glossy', 'transmission'):
        setattr(catcher, 'visible_' + ray, False)
    paper_ob = floor('Paper', 40 * r, -0.0004)  # what the object sees of it: the colour that comes up from below
    C.assign(paper_ob, C.principled('MatPaper', ground, 0.9))
    paper_ob.visible_camera = paper_ob.visible_shadow = False

    f = Vector((centre.x, centre.y, centre.z))
    C.area_light('Key', f + Vector((-4.2 * r, -4.6 * r, 7.2 * r)), f, 4.6 * r, 1500 * r * r * k('KEY'), (1.0, 0.975, 0.94))
    C.area_light('Fill', f + Vector((6.5 * r, -5.5 * r, 3 * r)), f, 8 * r, 420 * r * r * k('FILL'), (0.9, 0.95, 1.0))
    C.area_light('Rim', f + Vector((4.2 * r, 6.5 * r, 5.5 * r)), f, 3 * r, 900 * r * r * k('RIM'), (1.0, 1.0, 1.0), size_y=8 * r)
    for li in ('Key', 'Fill', 'Rim'):
        bpy.data.objects[li].visible_camera = False
    # The rim light is for the object's edges. On the paper it would throw a second shadow, forward and out of the picture.
    spared = bpy.data.collections.new('NotByRim')
    spared.objects.link(catcher)
    bpy.data.objects['Rim'].light_linking.receiver_collection = spared
    spared.collection_objects[0].light_linking.link_state = 'EXCLUDE'
    if hasattr(mod, 'lights'):
        mod.lights(scene, r)


def camera(scene, cam_look, clouds):
    """One long lens from the front, a little above; as near as lets every turn and the whole action stay in the picture."""
    yaw, pitch, lens = 0, math.radians(cam_look['pitch']), cam_look['lens']
    cam = bpy.data.cameras.new('Camera')
    cam.lens, cam.sensor_width = lens, 36
    ob = C.link(bpy.data.objects.new('Camera', cam))
    scene.camera = ob
    out = Vector((0, -math.cos(pitch), math.sin(pitch)))
    ob.rotation_euler = (-out).to_track_quat('-Z', 'Y').to_euler()
    rot = ob.rotation_euler.to_matrix()
    right, up = rot.col[0], rot.col[1]
    pts = [p for cloud in clouds.values() for p in cloud]
    half = 18 / lens  # tangent of half the field of view, at the picture's edge
    aim = sum(pts, Vector()) / len(pts)
    dist = 1.0
    for _ in range(40):
        box = [math.inf, -math.inf, math.inf, -math.inf]
        for p in pts:
            v = p - (aim + out * dist)
            depth = -v.dot(out)
            x, y = v.dot(right) / depth / half, v.dot(up) / depth / half
            box = [min(box[0], x), max(box[1], x), min(box[2], y), max(box[3], y)]
        dist *= max(box[1] - box[0], box[3] - box[2]) / 2 / 0.86  # the rest is for the shadow
        aim += right * (box[0] + box[1]) / 2 * half * dist + up * (box[2] + box[3]) / 2 * half * dist
    ob.location = aim + out * dist
    cam.clip_start, cam.clip_end = dist * 0.05, dist * 60

    def frame(cloud):
        """Where these points stand in the picture: left, top, right, bottom, as fractions of it."""
        xs, ys = [], []
        for p in cloud:
            v = p - ob.location
            depth = -v.dot(out)
            xs.append(v.dot(right) / depth / half / 2 + 0.5)
            ys.append(0.5 - v.dot(up) / depth / half / 2)
        return [round(n, 4) for n in (min(xs), min(ys), max(xs), max(ys))]
    return frame


def setup(scene, samples):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type == 'METAL'
    cy = scene.cycles
    cy.device, cy.samples, cy.use_denoising, cy.use_adaptive_sampling = 'GPU', samples, True, True
    cy.denoiser, cy.denoising_input_passes, cy.denoising_prefilter = 'OPENIMAGEDENOISE', 'RGB_ALBEDO_NORMAL', 'ACCURATE'
    cy.denoising_use_gpu = True
    cy.adaptive_threshold = 0.01 if samples > 100 else 0.03
    cy.max_bounces, cy.transmission_bounces, cy.transparent_max_bounces, cy.glossy_bounces, cy.diffuse_bounces = 16, 16, 24, 8, 6
    cy.sample_clamp_indirect = 8
    cy.film_transparent_glass = False
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = 'Khronos PBR Neutral'
    scene.view_settings.look = 'None'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.compression = 20


def shoot(scene, path, size):
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.filepath = path
    with open('/tmp/remypost-gpu.lock', 'w') as lock:  # one picture at a time on the one graphics chip
        fcntl.flock(lock, fcntl.LOCK_EX)
        bpy.ops.render.render(write_still=True)


def fade(path, rim=0.03):
    """Take the shadow down to nothing toward the picture's edges, so that it never ends in a straight cut."""
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    x, y = (np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / (rim * n), 0, 1) for n in (w, h))
    soft = np.minimum(x[None], y[:, None])
    a[..., 3] *= soft * soft * (3 - 2 * soft)
    im.pixels.foreach_set(a.ravel())
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def flatten(files, path, ground, columns):
    """Lay pictures on their paper, side by side, to look at."""
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f, check_existing=False)
        w, h = im.size
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)
        g = np.array(ground, dtype=np.float32)
        tiles.append(np.concatenate([a[..., :3] * a[..., 3:] + g * (1 - a[..., 3:]), np.ones((h, w, 1), np.float32)], axis=2))
        bpy.data.images.remove(im)
    rows = [np.concatenate(tiles[i:i + columns], axis=1) for i in range(0, len(tiles), columns)]
    sheet = np.concatenate(rows[::-1], axis=0)
    im = bpy.data.images.new('sheet', sheet.shape[1], sheet.shape[0], alpha=False)
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw, im.file_format = path, 'PNG'
    im.save()


def main():
    name, what = C.ARGS[0], C.ARGS[1]
    look = json.load(open(STAMPS))[name]
    mod = importlib.import_module(name)
    scene = C.reset()
    root = mod.build(scene)
    act = getattr(mod, 'act', lambda t: None)
    cam_look = {'yaw': 22, 'pitch': 14, 'lens': 90, **getattr(mod, 'CAMERA', {})}

    act(0)
    bpy.context.view_layer.update()
    rest = points(root)
    centre = Vector([(min(p[i] for p in rest) + max(p[i] for p in rest)) / 2 for i in range(3)])
    r = max((p - centre).length for p in rest)
    # Everything turns about the upright line through its middle.
    pivot = C.link(bpy.data.objects.new('Pivot', None))
    pivot.location = (centre.x, centre.y, 0)
    bpy.context.view_layer.update()
    keep = root.matrix_world.copy()
    root.parent = pivot
    root.matrix_parent_inverse = pivot.matrix_world.inverted()
    root.matrix_world = keep

    def pose(yaw=0.0, t=0.0):
        act(t)
        pivot.rotation_euler = (0, 0, math.radians(cam_look['yaw'] + yaw))
        bpy.context.view_layer.update()

    clouds = {}
    for y in (-TURN, -TURN / 2, 0, TURN / 2, TURN):
        pose(y)
        clouds[f'turn{y}'] = points(root)
    for t in (0.25, 0.5, 0.75, 1.0):
        pose(0, t)
        clouds[f'act{t}'] = points(root)
    ground = linear(look['ground'])
    srgb = [int(look['ground'][i:i + 2], 16) / 255 for i in (1, 3, 5)]
    pose()
    studio(scene, mod, ground, centre, r)
    frame = camera(scene, cam_look, clouds)

    if what == 'proof':
        out = arg('--out', os.path.join(HERE, '..', 'out', 'proof'))
        os.makedirs(out, exist_ok=True)
        setup(scene, arg('--samples', 64))
        t = arg('--t', 0.0)
        pose(arg('--yaw', 0.0), t)
        path = os.path.join(out, f'{name}.png')
        shoot(scene, path, arg('--size', 900))
        flatten([path], path, srgb, 1)
        print('[stage] proof', path)
    elif what == 'strip':
        out = arg('--out', os.path.join(HERE, '..', 'out', 'proof'))
        os.makedirs(out, exist_ok=True)
        setup(scene, arg('--samples', 24))
        files = []
        for i, (y, t) in enumerate([(-40, 0), (-20, 0), (0, 0), (20, 0), (40, 0), (0, 0.2), (0, 0.4), (0, 0.6), (0, 0.8), (0, 1)]):
            pose(y, t)
            files.append(os.path.join(out, f'.{name}-{i}.png'))
            shoot(scene, files[-1], arg('--size', 380))
        path = os.path.join(out, f'{name}-strip.png')
        flatten(files, path, srgb, 5)
        for f in files:
            os.remove(f)
        print('[stage] strip', path)
    elif what == 'film':
        out = os.path.join(arg('--out', os.path.join(HERE, '..', 'out', 'film')), name)
        os.makedirs(out, exist_ok=True)
        only = arg('--only', 'still,turn,act').split(',')
        jobs = []
        if 'still' in only:
            jobs += [('rest.png', 0, 0, STILL, 200), ('done.png', 0, 1, STILL, 200)]
        if 'turn' in only:
            jobs += [(f'turn-{i:02d}.png', TURN * (2 * i / (TURN_FRAMES - 1) - 1), 0, FRAME, 64) for i in range(TURN_FRAMES)]
        if 'act' in only:
            jobs += [(f'act-{i:02d}.png', 0, i / (ACT_FRAMES - 1), FRAME, 64) for i in range(ACT_FRAMES)]
        for file, y, t, size, samples in jobs:
            size, samples = round(size * arg('--scale', 1.0)), arg('--samples', samples)
            path = os.path.join(out, file)
            if os.path.exists(path) and '--again' not in C.ARGS:
                continue
            setup(scene, samples)
            pose(y, t)
            shoot(scene, path, size)
            fade(path)
        json.dump({'rest': frame(clouds['turn0']), 'done': frame(clouds['act1.0'])}, open(os.path.join(out, 'frame.json'), 'w'))
        print('[stage] film', out)


main()
