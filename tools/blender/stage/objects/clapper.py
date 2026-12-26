"""Crosspost: a film clapperboard, chalked up for the take. Pressed, the sticks clap shut in a puff of chalk, open wide, and three phones come up one after another on the brass rail behind it, all playing the one picture."""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Matrix, Vector
import common as C
from kit import clamp, ease, part

CAMERA = dict(yaw=16, pitch=11, lens=90)
KEY, FILL, RIM, WORLD = 0.95, 0.7, 0.9, 0.8

MM = 0.001
W, H, T = 270 * MM, 186 * MM, 13 * MM       # the slate
SW, SH, ST = 270 * MM, 33 * MM, 17 * MM     # a stick
LEAN = math.radians(-11)
REST, WIDE = math.radians(25), math.radians(76)
PIVOT = Vector((-W / 2 - 1.0 * MM, 0, H + SH + 0.35 * MM))
PW, PH, PT = 78 * MM, 160 * MM, 7.6 * MM    # a phone
BASE = 4.9 * MM                             # the slate stands this high, in its brass feet

S = {}


# ---------- pictures made here ----------

def image(name, a, colour=False):
    h, w = a.shape[:2]
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, axis=2)
    im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1))], axis=2).astype(np.float32).ravel())
    im.pack()
    return im


def blur(a, sx, sy=None):
    sy = sx if sy is None else sy
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None, :]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * math.pi ** 2 * (sx * sx * fx * fx + sy * sy * fy * fy)), a.shape)


def noise(shape, rng, sx, sy=None):
    a = blur(rng.standard_normal(shape), sx, sy)
    return (a - a.mean()) / a.std()


def smooth(x, a, b):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


# Capitals and numerals as a hand draws them with the side of a chalk: strokes in a box one high.
GLYPHS = {
    'C': (0.74, [[(0.73, 0.83), (0.58, 0.97), (0.36, 0.99), (0.12, 0.80), (0.02, 0.50), (0.10, 0.19), (0.33, 0.00), (0.58, 0.02), (0.75, 0.17)]]),
    'R': (0.70, [[(0.07, 0.99), (0.06, 0.50), (0.08, -0.01)], [(-0.02, 0.96), (0.30, 1.00), (0.57, 0.90), (0.60, 0.68), (0.40, 0.52), (0.09, 0.47)], [(0.27, 0.50), (0.46, 0.27), (0.70, -0.02)]]),
    'O': (0.80, [[(0.46, 1.00), (0.20, 0.93), (0.02, 0.60), (0.06, 0.24), (0.30, 0.00), (0.58, 0.05), (0.77, 0.36), (0.74, 0.74), (0.53, 0.97), (0.36, 1.00)]]),
    'S': (0.64, [[(0.61, 0.86), (0.42, 1.00), (0.17, 0.95), (0.06, 0.76), (0.20, 0.58), (0.45, 0.47), (0.62, 0.28), (0.52, 0.06), (0.27, -0.01), (0.00, 0.13)]]),
    'P': (0.64, [[(0.08, 0.99), (0.07, 0.50), (0.06, -0.02)], [(-0.02, 0.95), (0.30, 1.00), (0.59, 0.88), (0.61, 0.62), (0.38, 0.46), (0.08, 0.44)]]),
    'T': (0.72, [[(-0.01, 0.96), (0.36, 0.98), (0.74, 1.00)], [(0.37, 0.98), (0.36, 0.50), (0.38, -0.01)]]),
    '1': (0.44, [[(0.02, 0.74), (0.19, 0.85), (0.35, 1.02)], [(0.36, 1.03), (0.33, 0.52), (0.35, -0.02)]]),
    'I': (0.50, [[(0.13, 0.80), (0.25, 0.90), (0.31, 0.99)], [(0.32, 1.00), (0.27, 0.62), (0.24, 0.30), (0.21, 0.02)], [(-0.01, 0.03), (0.22, 0.00), (0.49, 0.045)]]),    # another 1, on a foot
    '2': (0.66, [[(0.03, 0.76), (0.12, 0.94), (0.34, 1.01), (0.57, 0.90), (0.58, 0.66), (0.38, 0.38), (0.01, 0.01)], [(0.01, 0.01), (0.30, 0.03), (0.68, 0.01)]]),
    '4': (0.74, [[(0.47, 1.00), (0.26, 0.65), (0.00, 0.31)], [(0.00, 0.31), (0.36, 0.32), (0.76, 0.34)], [(0.55, 0.66), (0.54, 0.35), (0.55, -0.03)]]),
}


def curve(points, n=70):
    """Through the points, softly."""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, n, endpoint=i == len(p) - 3)[:, None]
        a, b, c, d = p[i - 1:i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(out)


PX = 9.0                                     # pixels to the millimetre on the slate


def slate_maps():
    """The painted face: r chalk, g the engraved white rules, b where the lacquer has worn through."""
    rng = np.random.default_rng(12)
    w, h = int(W / MM * PX), int(H / MM * PX)
    yy, xx = np.mgrid[0:h, 0:w]
    X, Y = xx / PX, yy / PX                  # millimetres, up from the bottom left
    grain = 0.62 * noise((h, w), rng, 1.1) + 0.55 * noise((h, w), rng, 2.4) + 0.35 * noise((h, w), rng, 9, 1.2)
    chalk = np.zeros((h, w))
    press = noise((h, w), rng, 60)

    def stroke(pts, thick):
        """One pull of the chalk: it lands hard, thins where the hand hurries, bears down again, and skips along its own direction."""
        pts = np.asarray(pts)
        pts = pts + np.stack([np.interp(np.arange(len(pts)), np.linspace(0, len(pts), 14), rng.normal(0, 0.26, 14)) for _ in (0, 1)], 1)
        q = pts * PX
        x0, y0 = np.maximum(q.min(0) - 6 * PX, 0).astype(int)
        x1, y1 = (q.max(0) + 6 * PX).astype(int)
        x1, y1 = min(x1, w), min(y1, h)
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))]) / PX          # millimetres along
        at = np.linspace(0, run[-1], max(24, int(run[-1] / 0.45)))
        c = np.stack([np.interp(at, run, q[:, 0]), np.interp(at, run, q[:, 1])], 1)
        dirs = np.gradient(c, axis=0); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        best, k = np.full(gx.shape, 1e12), np.zeros(gx.shape, int)
        for i in range(len(c)):
            d = (gx - c[i, 0]) ** 2 + (gy - c[i, 1]) ** 2
            m = d < best
            best[m], k[m] = d[m], i
        rx, ry = gx - c[k, 0], gy - c[k, 1]
        tx, ty_ = dirs[k, 0], dirs[k, 1]
        side, ahead = (rx * -ty_ + ry * tx) / PX, (rx * tx + ry * ty_) / PX
        s = at[k] + ahead
        # The chalk is a flat-worn stick held aslant: broad down the board, thin across it.
        lean = np.abs(tx * math.sin(0.35) - ty_ * math.cos(0.35))
        n = max(4, int(run[-1] / 9) + 2)
        push = np.interp(s, np.linspace(0, run[-1], n), rng.uniform(0.62, 1.12, n))
        push = push + 0.28 * np.exp(-np.maximum(s, 0) / 3.0) - 0.30 * smooth(s / run[-1], 0.72, 1.0)
        half = thick / 2 * (0.62 + 0.46 * lean) * (0.70 + 0.34 * push)
        ragged = 0.42 * np.interp(s, np.linspace(-6, run[-1] + 6, int((run[-1] + 12) / 0.7)), rng.normal(0, 1, int((run[-1] + 12) / 0.7))) * np.sign(side) * 0.7
        body = smooth(half - np.abs(side) + 0.30 * ragged, -0.22, 0.42)
        tilt0, tilt1 = rng.uniform(-0.5, 0.5, 2)                      # ends broken off square, not round
        body = body * smooth(s + tilt0 * side, -0.9, -0.2) * smooth(run[-1] - s + tilt1 * side, -0.9, 0.1)
        # Threads of bare lacquer, long in the direction of the pull, where the pressure drops.
        thread = noise((160, 1200), rng, 5.0, 1.15)
        i0 = np.clip((side / 9 + 0.5) * 159, 0, 159).astype(int)
        j0 = np.clip((s + 6) * 5, 0, 1199).astype(int)
        th = thread[i0, j0]
        g = grain[y0:y1, x0:x1]
        lay = 2.35 * push * body - 0.30 + 0.42 * g + 0.62 * th
        mark = body * smooth(lay, 0.35, 1.35) * (0.80 + 0.20 * smooth(g, -1, 1))
        d = np.sqrt(best) / PX
        dust = 0.15 * np.exp(-(np.maximum(d - half, 0) / 1.4) ** 2) * smooth(g, -0.4, 1.6)
        chalk[y0:y1, x0:x1] = np.maximum(chalk[y0:y1, x0:x1], np.maximum(mark, dust))

    def write(text, x, y, tall, thick, gap=0.17, slant=0.04):
        for ch in text:
            wide, strokes = GLYPHS[ch]
            dy, turn, k = rng.normal(0, 0.012), rng.normal(0, 0.014), 1 + rng.normal(0, 0.018)
            for st in strokes:
                p = curve(st) * tall * k
                p = np.stack([x + p[:, 0] + (slant + turn) * p[:, 1], y + p[:, 1] + dy * tall + 0.01 * p[:, 0]], 1)
                stroke(p, thick)
            x += (wide * k + gap) * tall
        return x

    def width(text, tall, gap=0.17):
        return (sum(GLYPHS[c][0] for c in text) + gap * (len(text) - 1)) * tall

    MW, MH = W / MM, H / MM
    m = 11.0                                 # margin to the frame rule
    split = 98.0                             # the rule between the name and the numbers
    tall = 220 / (width('CROSSPOST', 1.0, 0.10) + 0.10)
    write('CROSSPOST', MW / 2 - width('CROSSPOST', tall, 0.10) / 2 - 1, split + (MH - m - split - tall) / 2, tall, 6.0, 0.10)
    third = (MW - 2 * m) / 3
    for i, (text, high) in enumerate((('1', 50), ('I', 48), ('24', 37))):
        cx = m + third * (i + 0.5)
        write(text, cx - width(text, high) / 2 - (0.5 if text == '24' else -1.0), m + (split - m - high) / 2 - 3.5, high, 7.6)

    # Rubbed out and written again: the ghosts of old takes, in the arcs of a sleeve.
    haze = np.zeros((h, w))
    for cx, cy, rad, wid, a0, a1, amt in ((60, -40, 120, 26, 0.7, 1.9, 0.30), (170, -70, 200, 34, 0.9, 2.0, 0.24), (230, 260, 150, 30, 3.7, 5.2, 0.24), (90, 250, 120, 24, 3.6, 5.6, 0.18)):
        rr, aa = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx) % math.tau
        streak = np.interp(rr, np.linspace(0, 400, 1600), blur(rng.standard_normal((1, 1600)), 1.2)[0] * 2.2)
        haze += amt * np.exp(-((rr - rad) / wid) ** 2) * smooth(aa, a0 - 0.25, a0 + 0.35) * (1 - smooth(aa, a1 - 0.45, a1 + 0.2)) * (0.75 + 0.30 * streak)
    cloud = smooth(noise((h, w), rng, 130), -1.2, 2.2)
    fine = smooth(grain, -0.8, 2.2)
    haze = np.clip(haze + 0.16 * cloud, 0, 0.6) * (0.35 + 0.65 * fine)
    haze += 0.22 * np.exp(-(Y - 1.5) / 7.0) * smooth(noise((h, w), rng, 14, 3), -1.4, 1.6) * fine
    specks = blur((rng.random((h, w)) > 0.99985).astype(float), 1.6) * 24 * smooth(noise((h, w), rng, 60), -0.5, 2)
    chalk_all = np.clip(np.maximum(chalk, 0) + haze * (1 - chalk) * 0.46 + np.clip(specks, 0, 0.6), 0, 1)

    # The rules are cut into the wood and filled with white.
    def line(d, half=0.62):
        return smooth(half - np.abs(d), -0.07, 0.07)
    inner = (X > m - 0.6) & (X < MW - m + 0.6) & (Y > m - 0.6) & (Y < MH - m + 0.6)
    rule = np.maximum.reduce([line(X - m, 0.85), line(X - MW + m, 0.85), line(Y - m, 0.85), line(Y - MH + m, 0.85), line(Y - split)])
    for i in (1, 2):
        rule = np.maximum(rule, line(X - m - third * i) * (Y < split))
    # Small signs in place of words: scene, take, frames.
    def box(cx, cy, a, b, half=0.42):
        qx, qy = np.abs(X - cx) - a, np.abs(Y - cy) - b
        return line(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0), half)
    ty = split - 9.0
    x0 = m + 9.0
    signs = np.maximum(box(x0, ty - 0.8, 4.0, 2.7), line(Y - (ty + 3.1) - 0.32 * (X - x0 + 4.0), 0.42) * (np.abs(X - x0) < 4.2))
    x0 = m + third + 8.5
    signs = np.maximum(signs, np.maximum(line(np.hypot(X - x0, Y - ty) - 3.5, 0.42), smooth(1.5 - np.hypot(X - x0, Y - ty), -0.07, 0.07)))
    x0 = m + 2 * third + 9.5
    signs = np.maximum(signs, box(x0, ty, 4.6, 3.3))
    for k in (-3, -1, 1, 3):
        for sy in (-1, 1):
            signs = np.maximum(signs, ((np.abs(X - x0 - k * 1.12) < 0.5) & (np.abs(Y - ty - sy * 2.3) < 0.45)).astype(float))
    rule = np.maximum(rule * (inner | (rule < 0)), signs)
    rule *= 0.80 + 0.20 * smooth(noise((h, w), rng, 5), -1.2, 0.4)

    # Handled at the corners and edges until the wood shows.
    edge = np.minimum.reduce([X, MW - X, Y, MH - Y])
    corner = np.minimum.reduce([np.hypot(X - a, Y - b) for a in (0, MW) for b in (0, MH)])
    rub = noise((h, w), rng, 22) * 0.55 + noise((h, w), rng, 5) * 0.35 + noise((h, w), rng, 14, 1.2) * 0.3
    wear = smooth(rub + 1.5 * np.exp(-edge / 0.8) + 2.0 * np.exp(-corner / 5.0), 1.9, 2.3) * (edge < 8)
    nick = smooth(noise((h, w), rng, 2.2, 1.3) + 0.4 * noise((h, w), rng, 40), 4.1, 4.4)
    return np.clip(np.stack([chalk_all, rule, np.maximum(wear, nick * 0.7)], 2), 0, 1)


def sunset(w=720, h=1500, seed=3):
    """The picture that goes everywhere: a sun going down behind mountains, tall."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    v, u = yy / h, xx / w
    stops = [(0.30, (1.00, 0.80, 0.38)), (0.44, (1.00, 0.56, 0.28)), (0.60, (0.95, 0.31, 0.36)), (0.80, (0.52, 0.18, 0.48)), (1.0, (0.20, 0.12, 0.40))]
    img = np.stack([np.interp(v, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], 2)
    d = np.hypot((u - 0.60) * w / h, v - 0.665)
    img = img + (np.array((1.0, 0.72, 0.36)) - img) * (0.75 * np.exp(-d / 0.10))[..., None]
    img = img + (np.array((1.0, 0.95, 0.74)) - img) * smooth(0.078 - d, -0.0012, 0.0012)[..., None]
    for y0, a, b in ((0.735, 0.011, 0.9), (0.80, 0.015, 1.7), (0.60, 0.008, 3.1), (0.86, 0.012, 4.4)):
        body = blur(np.where(np.abs(v - y0 - 0.012 * np.sin(u * 5 + b)) < a * np.clip(np.sin(u * 4.2 + b * 2) + 0.35, 0, 1), 1.0, 0.0), 9, 4)
        img = img + (np.array((1.0, 0.66, 0.50)) - img) * (0.55 * np.clip(body, 0, 1))[..., None]

    def crest(base, amp, f, rough, k):
        x = np.linspace(0, 1, w)
        y = np.zeros(w)
        for o in range(7):
            n = int(f * 2 ** o) + 2
            y += np.interp(x * f * 2 ** o, np.arange(n + 1), rng.uniform(-1, 1, n + 1)) * rough ** o
        return base + amp * y
    for base, amp, f, rough, col, glow in ((0.430, 0.052, 2.6, 0.50, (0.66, 0.26, 0.42), 0.30), (0.335, 0.050, 2.2, 0.50, (0.40, 0.15, 0.38), 0.22), (0.225, 0.040, 1.8, 0.52, (0.21, 0.09, 0.29), 0.12), (0.115, 0.030, 1.4, 0.52, (0.085, 0.045, 0.16), 0.0)):
        top = crest(base, amp, f, rough, 0)
        if base < 0.2:
            for _ in range(64):
                cx, tall = rng.integers(0, w), rng.uniform(0.022, 0.060)
                xs = np.arange(max(0, cx - int(tall * h * 0.2)), min(w, cx + int(tall * h * 0.2)))
                top[xs] = np.maximum(top[xs], top[cx] + tall * (1 - np.abs(xs - cx) / (tall * h * 0.2)))
        m = np.clip((top[None] - v) * h * 0.8, 0, 1)[..., None]
        low = np.clip((v - (base - 0.16)) / 0.18, 0, 1)[..., None]
        img = img * (1 - m) + (np.array(col) + np.array((1.0, 0.55, 0.40)) * glow * (1 - low)) * m
    # What a player lays over it: the sign to play, and how far along it is.
    X, Y = xx, yy
    cx, cy, big = w / 2, h * 0.455, 118.0
    disc = np.hypot(X - cx, Y - cy)
    img = img * (1 - 0.42 * smooth(big - disc, -1, 1))[..., None]
    img = img + (1 - img) * smooth(5.0 - np.abs(disc - big + 5), -1, 1)[..., None]
    tx, ty = X - cx - 8, np.abs(Y - cy)
    tri = np.maximum(-tx - 34, 0.5 * tx + 0.866 * ty - 30)
    img = img + (1 - img) * smooth(12 - np.maximum(tri, 0), -1, 1)[..., None]
    for x1, col, a in ((w - 60, (1, 1, 1), 0.38), (60 + (w - 120) * 0.38, (1, 1, 1), 1.0)):
        q = np.hypot(np.maximum(np.maximum(60 - X, X - x1), 0), Y - 150)
        img = img + (np.array(col) - img) * (a * smooth(9.0 - q, -1, 1))[..., None]
    q = np.hypot(X - (60 + (w - 120) * 0.38), Y - 150)
    img = img + (1 - img) * smooth(21 - q, -1, 1)[..., None]
    return np.clip(img, 0, 1)


# ---------- materials ----------

def nodes(mat):
    nt = mat.node_tree
    return nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')


def node(nt, kind, **inputs):
    n = nt.nodes.new('ShaderNode' + kind)
    for k, x in inputs.items():
        sock = n.inputs[int(k[1:])] if k[0] == '_' else n.inputs[k.replace('_', ' ')]
        if isinstance(x, bpy.types.NodeSocket):
            nt.links.new(x, sock)
        else:
            sock.default_value = x
    return n


def mathn(nt, op, a, b=0.0, c=0.0):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, x in enumerate((a, b, c)):
        if isinstance(x, bpy.types.NodeSocket):
            nt.links.new(x, n.inputs[i])
        else:
            n.inputs[i].default_value = x
    return n.outputs[0]


def mix(nt, f, a, b):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    for s, x in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(x, bpy.types.NodeSocket):
            nt.links.new(x, s)
        else:
            s.default_value = (*x, 1) if isinstance(x, tuple) else x
    return n.outputs[2]


def ramp(nt, x, a, b, c=0.0, d=1.0):
    n = node(nt, 'MapRange', _0=x, _1=a, _2=b, _3=c, _4=d)
    return n.outputs[0]


def wood(nt, along='X'):
    """Grain: long along the board. Gives a height 0..1 and a colour."""
    co = node(nt, 'TexCoord').outputs['Object']
    m = node(nt, 'Mapping', Vector=co, Scale=(1, 14, 14) if along == 'X' else (14, 14, 1))
    a = node(nt, 'TexNoise', Vector=m.outputs[0], Scale=30.0, Detail=9.0, Roughness=0.62, Distortion=0.4).outputs[0]
    m2 = node(nt, 'Mapping', Vector=co, Scale=(1, 60, 60) if along == 'X' else (60, 60, 1))
    b = node(nt, 'TexNoise', Vector=m2.outputs[0], Scale=26.0, Detail=4.0).outputs[0]
    pores = ramp(nt, b, 0.56, 0.70)
    return a, pores, mix(nt, ramp(nt, a, 0.32, 0.68), (0.30, 0.135, 0.055), (0.56, 0.31, 0.145)), co


def lacquer(name, along='X', face=None, stripes=False):
    """Black lacquer over beech. face: the slate's maps. stripes: the painted blocks of the sticks."""
    mat = C.principled(name, (0.012, 0.012, 0.013), 0.30, Coat_Weight=0.22, Coat_Roughness=0.14, IOR=1.5, Specular_IOR_Level=0.32)
    nt, bsdf = nodes(mat)
    grain, pores, bare, co = wood(nt, along)
    spots = node(nt, 'TexNoise', Vector=co, Scale=85.0, Detail=7.0).outputs[0]
    black = mix(nt, spots, (0.0075, 0.0078, 0.0085), (0.017, 0.0165, 0.0165))
    rough = ramp(nt, spots, 0.3, 0.7, 0.24, 0.42)
    height = mathn(nt, 'MULTIPLY', pores, -0.5)
    colour = black
    if stripes:
        sep = node(nt, 'SeparateXYZ', Vector=co)
        slant = mathn(nt, 'ADD', sep.outputs[0], mathn(nt, 'MULTIPLY', sep.outputs[2], stripes))
        wob = mathn(nt, 'MULTIPLY', mathn(nt, 'SUBTRACT', node(nt, 'TexNoise', Vector=co, Scale=260.0, Detail=3.0).outputs[0], 0.5), 0.0007)
        saw = mathn(nt, 'PINGPONG', mathn(nt, 'ADD', mathn(nt, 'ADD', slant, wob), 5.0), STRIPE)
        band = ramp(nt, saw, STRIPE / 2 - 0.00016, STRIPE / 2 + 0.00016)
        ivory = mix(nt, spots, (0.80, 0.775, 0.70), (0.90, 0.88, 0.82))
        ivory = mix(nt, ramp(nt, node(nt, 'TexNoise', Vector=co, Scale=34.0, Detail=8.0, Roughness=0.7).outputs[0], 0.52, 0.80, 0.0, 0.45), ivory, (0.50, 0.46, 0.39))
        colour = mix(nt, band, black, ivory)
        rough = mathn(nt, 'ADD', rough, mathn(nt, 'MULTIPLY', band, 0.10))
        height = mathn(nt, 'ADD', height, mathn(nt, 'MULTIPLY', band, 0.8))
    # Worn on the edges: where a rounded normal leaves the flat one, the wood comes through.
    geo, bev = node(nt, 'NewGeometry'), node(nt, 'Bevel', Radius=0.0021)
    bev.samples = 6
    dot = node(nt, 'VectorMath', _0=geo.outputs['Normal'], _1=bev.outputs[0]); dot.operation = 'DOT_PRODUCT'
    rub = node(nt, 'TexNoise', Vector=co, Scale=70.0, Detail=8.0, Roughness=0.7).outputs[0]
    curved = mathn(nt, 'SUBTRACT', 1.0, dot.outputs['Value'])
    worn = ramp(nt, mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', curved, 2.0), rub), 0.61, 0.68)
    worn = mathn(nt, 'MULTIPLY', worn, ramp(nt, curved, 0.012, 0.03))
    if face:
        uv = node(nt, 'UVMap')
        tex = node(nt, 'TexImage', Vector=uv.outputs[0]); tex.image, tex.interpolation, tex.extension = face, 'Cubic', 'CLIP'
        rgb = node(nt, 'SeparateColor', Color=tex.outputs[0])
        chalk, rule, through = rgb.outputs[0], rgb.outputs[1], rgb.outputs[2]
        colour = mix(nt, rule, colour, (0.78, 0.76, 0.70))
        worn = mathn(nt, 'MAXIMUM', worn, through)
        colour = mix(nt, worn, colour, bare)
        colour = mix(nt, chalk, colour, (0.90, 0.90, 0.885))
        rough = mathn(nt, 'ADD', rough, mathn(nt, 'MULTIPLY', chalk, 1.4))
        height = mathn(nt, 'ADD', height, mathn(nt, 'MULTIPLY', chalk, 1.0))
        height = mathn(nt, 'SUBTRACT', height, mathn(nt, 'MULTIPLY', rule, 3.6))
        nt.links.new(mathn(nt, 'MULTIPLY', mathn(nt, 'SUBTRACT', 1.0, mathn(nt, 'MINIMUM', mathn(nt, 'MULTIPLY', chalk, 4.0), 1.0)), 0.22), bsdf.inputs['Coat Weight'])
    else:
        colour = mix(nt, worn, colour, bare)
    height = mathn(nt, 'SUBTRACT', height, mathn(nt, 'MULTIPLY', worn, 1.2))
    rough = mathn(nt, 'ADD', rough, mathn(nt, 'MULTIPLY', worn, 0.25))
    nt.links.new(colour, bsdf.inputs['Base Color'])
    nt.links.new(rough, bsdf.inputs['Roughness'])
    bump = node(nt, 'Bump', Strength=0.6, Distance=0.00012, Height=height)
    nt.links.new(bump.outputs[0], bsdf.inputs['Normal'])
    return mat


def metal(name, color, rough, streak=(1, 1, 30), tarnish=None):
    mat = C.principled(name, color, rough, 1.0)
    C.roughness_breakup(mat, 260, 0.07, 0.02, streak)
    if tarnish:
        nt, bsdf = nodes(mat)
        n = node(nt, 'TexNoise', Vector=node(nt, 'TexCoord').outputs['Object'], Scale=40.0, Detail=10.0, Roughness=0.75).outputs[0]
        nt.links.new(mix(nt, ramp(nt, n, 0.45, 0.85), color, tarnish), bsdf.inputs['Base Color'])
    return mat


HOLES = (19 * MM, 38 * MM)                   # where the screws of a hinge leaf are, along it


def plate_brass():
    """The hinge leaves: sheet brass brushed along its length, never quite flat, so that light runs across it; dull about the screws and the pin."""
    mat = C.principled('PlateBrass', (0.90, 0.68, 0.34), 0.26, 1.0, Anisotropic=0.55)
    nt, bsdf = nodes(mat)
    co = node(nt, 'TexCoord').outputs['Object']
    fine = node(nt, 'TexNoise', Vector=node(nt, 'Mapping', Vector=co, Scale=(18, 900, 900)).outputs[0], Scale=2.2, Detail=5.0, Roughness=0.7).outputs[0]
    cloud = node(nt, 'TexNoise', Vector=co, Scale=60.0, Detail=9.0, Roughness=0.72).outputs[0]
    sep = node(nt, 'SeparateXYZ', Vector=co)
    flat = node(nt, 'CombineXYZ', X=sep.outputs[0], Y=mathn(nt, 'ABSOLUTE', sep.outputs[2]))
    halo = None
    for x, z, r in ((HOLES[0], SH / 2 + 0.6 * MM, 3.4), (HOLES[1], SH / 2 + 0.6 * MM, 3.4), (0, 0, 5.4)):
        far = node(nt, 'VectorMath', _0=flat.outputs[0], _1=(x, z, 0)); far.operation = 'DISTANCE'
        ring = ramp(nt, mathn(nt, 'ADD', far.outputs['Value'], mathn(nt, 'MULTIPLY', mathn(nt, 'SUBTRACT', cloud, 0.5), 6 * MM)), r * MM, (r + 3.6) * MM, 1.0, 0.0)
        halo = ring if halo is None else mathn(nt, 'MAXIMUM', halo, ring)
    dull = mathn(nt, 'MAXIMUM', mathn(nt, 'MULTIPLY', halo, 0.72), ramp(nt, cloud, 0.56, 0.82, 0.0, 0.55))
    col = mix(nt, fine, (0.80, 0.57, 0.26), (0.98, 0.78, 0.44))
    nt.links.new(mix(nt, dull, col, (0.36, 0.205, 0.085)), bsdf.inputs['Base Color'])
    nt.links.new(mathn(nt, 'ADD', ramp(nt, fine, 0.3, 0.7, 0.17, 0.31), mathn(nt, 'MULTIPLY', dull, 0.22)), bsdf.inputs['Roughness'])
    # A slow wave in the sheet, and the scratches of the brush.
    wave = mathn(nt, 'SINE', mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', sep.outputs[0], 105.0), mathn(nt, 'MULTIPLY', sep.outputs[2], 60.0)))
    height = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', wave, 1.0), mathn(nt, 'MULTIPLY', fine, 0.027))
    nt.links.new(node(nt, 'Bump', Strength=1.0, Distance=0.0010, Height=height).outputs[0], bsdf.inputs['Normal'])
    tang = node(nt, 'Tangent'); tang.direction_type, tang.axis = 'RADIAL', 'Y'
    nt.links.new(tang.outputs[0], bsdf.inputs['Tangent'])
    return mat


# ---------- shapes ----------

def rrect(w, h, r, seg=10):
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * i / seg)), cz + r * math.sin(math.radians(a0 + 90 * i / seg))) for i in range(seg + 1)]
    return pts


def prism(name, pts, y0, y1, parent, mat, bev=0.0, seg=4, uv=None):
    """An outline in x and z made solid from y0 (toward the visitor) to y1. uv: width and height that make one picture."""
    bm = bmesh.new()
    front, back = [bm.verts.new((x, y0, z)) for x, z in pts], [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(front[::-1]); bm.faces.new(back)
    n = len(pts)
    for i in range(n):
        bm.faces.new((front[i], front[(i + 1) % n], back[(i + 1) % n], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if uv:
        layer = bm.loops.layers.uv.new('UVMap')
        for f in bm.faces:
            for l in f.loops:
                l[layer].uv = (l.vert.co.x / uv[0] + 0.5, l.vert.co.z / uv[1] + 0.5) if f.normal.y < -0.5 else (-1, -1)
    ob = C.mesh_object(name, bm, parent)
    for f in ob.data.polygons:                                        # flat glass must mirror flat
        f.use_smooth = abs(f.normal.y) < 0.9
    if bev:
        C.bevel(ob, bev, seg, 40)
    return C.assign(ob, mat)


def turned(name, profile, at, parent, mat, steps=48, axis='-Y'):
    """A lathed part (radius, height), its height pointing along axis."""
    ob = C.lathe(name, profile, steps, parent)
    ob.location = at
    ob.rotation_euler = {'-Y': (math.pi / 2, 0, 0), 'Y': (-math.pi / 2, 0, 0), 'Z': (0, 0, 0), '-Z': (math.pi, 0, 0)}[axis]
    return C.assign(ob, mat)


def screw(at, r, parent, mat, turn=0.6, axis='-Y', sunk=False):
    """A slotted screw head: slightly domed, or countersunk flush with its plate (at is then on the plate's face)."""
    g = C.link(bpy.data.objects.new('Screw', None), parent)
    g.location = at
    g.rotation_euler = {'-Y': (math.pi / 2, 0, 0), 'Y': (-math.pi / 2, 0, 0)}[axis]
    top = -0.10 * r if sunk else 0.40 * r
    profile = [(0, top + 0.10 * r), (0.5 * r, top + 0.08 * r), (0.90 * r, top + 0.02 * r), (0.97 * r, top - 0.03 * r), (0.55 * r, top - 0.5 * r)] if sunk else \
        [(0, 0.42 * r), (0.3 * r, 0.40 * r), (0.62 * r, 0.31 * r), (0.88 * r, 0.16 * r), (r, 0.03 * r), (r, -0.2 * r)]
    ob = C.lathe('Head', profile, 48, g)
    C.assign(ob, mat)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(2.4 * r, 0.27 * r, 0.50 * r))
    cut = C.mesh_object('Slot', bm, g, smooth=False)
    cut.location.z = top
    cut.rotation_euler.z = turn
    cut.hide_render = cut.hide_viewport = True
    b = ob.modifiers.new('Slot', 'BOOLEAN')
    b.object, b.operation, b.solver = cut, 'DIFFERENCE', 'EXACT'
    return bake(ob) and g


def bake(ob):
    """Its modifiers made into its mesh, once and for all: a cut that is worked out anew in every pose does not always come out the same."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    ob.modifiers.clear()
    ob.data = me
    return ob


def sink(plate, at, r, axis='-Y'):
    """A countersunk hole in a plate."""
    cone = C.lathe('Sink', [(0, 0.3 * r), (1.42 * r, 0.3 * r), (1.12 * r, 0.0), (1.05 * r, -0.10 * r), (0.5 * r, -0.58 * r), (0.5 * r, -4 * r), (0, -4 * r)], 48, plate.parent)
    cone.location, cone.rotation_euler = at, {'-Y': (math.pi / 2, 0, 0), 'Y': (-math.pi / 2, 0, 0)}[axis]
    cone.hide_render = cone.hide_viewport = True
    b = plate.modifiers.new('Sink', 'BOOLEAN')
    b.object, b.operation, b.solver = cone, 'DIFFERENCE', 'EXACT'


def strap(name, sign, y0, y1, parent, mat):
    """A hinge leaf: a plate along the stick that runs into a round eye about the pivot (its origin)."""
    eye, x1, half = 9.2 * MM, 47 * MM, 9.5 * MM
    zc = sign * (SH / 2 + 0.6 * MM)
    pts = [(x1 - 4 * MM + 4 * MM * math.cos(a), zc + (half - 4 * MM) * (1 if a > 0 else -1) + 4 * MM * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 16)]
    top = zc + half
    # Up and round into the eye.
    arc0 = math.radians(100 if sign > 0 else 175)
    arc1 = math.radians(185 + 0 if sign > 0 else 260)
    if sign > 0:
        ring = [(eye * math.cos(a), eye * math.sin(a)) for a in np.linspace(math.radians(118), math.radians(338), 34)]
        neck0 = [(6 * MM, top), (1 * MM, top - 5 * MM)]
        neck1 = [(12 * MM, zc - half)]
        pts = pts + neck0 + ring + neck1
    else:
        ring = [(eye * math.cos(a), eye * math.sin(a)) for a in np.linspace(math.radians(22), math.radians(242), 34)]
        neck0 = [(12 * MM, top)]
        neck1 = [(1 * MM, zc - half + 5 * MM), (6 * MM, zc - half)]
        pts = pts + neck0 + ring + neck1
    return prism(name, pts, y0, y1, parent, mat, 0.55 * MM, 4)


STRIPE = 27 * MM


def stick(name, mat, parent, z0):
    """One stick, its bottom at z0 of its parent, its left end at the pivot."""
    r = 2.0 * MM
    ob = prism(name, [(x, z) for x, z in rrect(SW - 7 * MM, SH, r, 5)], -ST / 2, ST / 2, parent, mat, 1.6 * MM, 4)
    ob.location = (SW / 2 + 3.5 * MM, 0, z0 + SH / 2)
    return ob


def phone(k, parent, mats, screen):
    """A slab of glass and aluminium with the picture lit under it. Its origin is the middle of its foot."""
    g = C.link(bpy.data.objects.new(f'Phone{k}', None), parent)
    rc = 10 * MM
    body = prism('PhoneBody', rrect(PW, PH, rc, 16), -PT / 2, PT / 2, g, mats['alu'], 1.5 * MM, 5)
    glass = prism('PhoneFront', rrect(PW - 2.2 * MM, PH - 2.2 * MM, rc - 1.1 * MM, 16), -PT / 2 - 0.75 * MM, -PT / 2 + 0.4 * MM, g, mats['front'], 0.6 * MM, 4)
    lit = prism('PhoneScreen', rrect(PW - 7.4 * MM, PH - 7.4 * MM, rc - 3.7 * MM, 16), -PT / 2 - 0.79 * MM, -PT / 2 - 0.5 * MM, g, screen, 0, uv=(PW - 7.4 * MM, PH - 7.4 * MM))
    pill = prism('PhonePill', rrect(15 * MM, 4.2 * MM, 2.09 * MM, 8), -PT / 2 - 0.82 * MM, -PT / 2 - 0.6 * MM, g, mats['front'], 0)
    pill.location.z = PH / 2 - 9.0 * MM
    for z, tall in ((24, 17), (2, 11), (-12, 11)):
        side = 1 if tall == 17 else -1
        key = prism('PhoneKey', rrect(1.6 * MM, tall * MM, 0.75 * MM, 5), -1.4 * MM, 1.4 * MM, g, mats['alu'], 0.35 * MM, 2)
        key.location = (side * (PW / 2 + 0.1 * MM), 0, (z + 18) * MM)
    # It stands in a brass shoe with a lip before the glass, on a rod that slides in the rail.
    lip, tall = PT / 2 + 0.95 * MM, 6.0 * MM
    side = [(-lip, 0), (-lip, tall), (-lip - 1.0 * MM, tall + 0.7 * MM), (-lip - 2.0 * MM, tall), (-lip - 2.0 * MM, -2.4 * MM), (lip + 2.0 * MM, -2.4 * MM), (lip + 2.0 * MM, 26 * MM), (lip + 0.9 * MM, 27 * MM), (lip, 26 * MM), (lip, 0)]
    shoe = across('Shoe', side, -17 * MM, 17 * MM, g, mats['brass'], 0.35 * MM)
    rod = turned('Rod', [(0, 0), (2.6 * MM, 0), (2.6 * MM, 45 * MM), (0, 45 * MM)], (0, lip + 3.4 * MM, 8 * MM), g, mats['brass'], 40, '-Z')
    for ob in list(g.children):
        if ob not in (shoe, rod):
            ob.location.z += PH / 2 + 0.05 * MM
    return g


def across(name, pts, x0, x1, parent, mat, bev=0.0, seg=3):
    """An outline in y and z made solid from x0 to x1."""
    bm = bmesh.new()
    a, b = [bm.verts.new((x0, y, z)) for y, z in pts], [bm.verts.new((x1, y, z)) for y, z in pts]
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(len(pts)):
        k = (i + 1) % len(pts)
        bm.faces.new((a[i], b[i], b[k], a[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = C.mesh_object(name, bm, parent)
    if bev:
        C.bevel(ob, bev, seg, 30)
    return C.assign(ob, mat)


def easel_foot(x, parent, mat):
    """Cut from thick brass plate: a lip before the slate, a bed under it, a back it leans on, and a tail out along the ground."""
    c, s = math.cos(LEAN), math.sin(-LEAN)

    def on(y, z):                            # a point given on the leaning slate
        return (y * c + z * s, -y * s + z * c + BASE)
    f, k = T / 2 + 0.12 * MM, T / 2 + 0.05 * MM
    lip = [on(-f - 3.6 * MM + 1.8 * MM * (1 - math.cos(a)), 8.2 * MM + 1.8 * MM * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
    head = [on(k + 2.0 * MM * (1 - math.cos(a)), 50 * MM + 2.0 * MM * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
    y1, z1 = on(k + 4.0 * MM, 34 * MM)
    y0, z0 = 74 * MM, 4.2 * MM
    sweep = [((1 - t) ** 3 * y1 + 3 * (1 - t) ** 2 * t * (y1 - 4 * MM) + 3 * (1 - t) * t * t * (y1 + 16 * MM) + t ** 3 * y0,
              (1 - t) ** 3 * z1 + 3 * (1 - t) ** 2 * t * (z1 - 22 * MM) + 3 * (1 - t) * t * t * (z0 + 0.5 * MM) + t ** 3 * z0) for t in np.linspace(0, 1, 26)]
    toe = [(y0 + 3.4 * MM * math.sin(a), 2.1 * MM + 2.1 * MM * math.cos(a)) for a in np.linspace(0.25, math.pi, 9)]
    front = [(on(-f - 3.6 * MM, 0)[0] - 1.2 * MM, 0.0), (on(-f - 3.6 * MM, 0)[0] - 1.2 * MM, 1.6 * MM)]
    pts = front + lip + [on(-f, 0), on(k, 0)] + head + sweep + toe
    return across('EaselFoot', pts, x - 4.5 * MM, x + 4.5 * MM, parent, mat, 0.7 * MM, 4)


def puff_material():
    """A billow of dust that faces the camera: dense in its core, breaking up to nothing at its edge. The object's colour is how much of it there is."""
    mat = C.principled('Puff', (0.93, 0.93, 0.91), 1.0, Specular_IOR_Level=0.0)
    nt, bsdf = nodes(mat)
    co = node(nt, 'TexCoord').outputs['Object']
    which = mathn(nt, 'MULTIPLY', node(nt, 'ObjectInfo').outputs['Random'], 50.0)

    def cloud(size, detail, rough):
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.noise_dimensions = '4D'
        nt.links.new(co, n.inputs['Vector']); nt.links.new(which, n.inputs['W'])
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = size, detail, rough
        return n.outputs[0]
    far = node(nt, 'VectorMath', _0=co); far.operation = 'LENGTH'
    ball = mathn(nt, 'SUBTRACT', 1.0, far.outputs['Value'])
    lump = mathn(nt, 'SUBTRACT', cloud(1.9, 10.0, 0.70), 0.5)
    body = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', ball, 1.25), mathn(nt, 'MULTIPLY', lump, 2.3))
    soft = mathn(nt, 'MULTIPLY', ramp(nt, body, 0.12, 1.55), ramp(nt, ball, 0.0, 0.45))
    amount = node(nt, 'SeparateColor', Color=node(nt, 'ObjectInfo').outputs['Color']).outputs[0]
    nt.links.new(mathn(nt, 'MINIMUM', mathn(nt, 'MULTIPLY', soft, amount), 0.97), bsdf.inputs['Alpha'])
    # Lit from above: its underside is greyer.
    up = node(nt, 'SeparateXYZ', Vector=co).outputs[1]
    glow = ramp(nt, mathn(nt, 'ADD', up, mathn(nt, 'MULTIPLY', lump, 1.6)), -0.8, 0.7, 0.10, 0.42)
    bsdf.inputs['Emission Color'].default_value = (0.96, 0.97, 0.97, 1)
    nt.links.new(glow, bsdf.inputs['Emission Strength'])
    return mat


def fading():
    """The shadow thins out before the edge of the picture, wherever the object throws it."""
    nt, bsdf = nodes(bpy.data.materials['MatCatcher'])
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    sep = node(nt, 'SeparateXYZ', Vector=node(nt, 'TexCoord').outputs['Window'])
    kept = 1.0
    for axis, gone, whole in ((0, 0.03, 0.22), (0, 0.96, 0.74), (1, 0.02, 0.10)):
        n = node(nt, 'MapRange', _0=sep.outputs[axis], _1=gone, _2=whole)
        n.interpolation_type = 'SMOOTHERSTEP'
        kept = mathn(nt, 'MULTIPLY', n.outputs[0], kept)
    both = node(nt, 'MixShader', _0=kept, _1=node(nt, 'BsdfTransparent').outputs[0], _2=bsdf.outputs[0])
    nt.links.new(both.outputs[0], out.inputs[0])


def lights(scene, r):
    fading()
    # The faded ground lets the lamps through to the paper under it: keep that from tinting the chalk.
    under = nodes(bpy.data.materials['MatPaper'])[1].inputs['Base Color']
    under.default_value = (*(0.22 * c for c in under.default_value[:3]), 1)
    # Brass and lacquer mirror graded cards, not the bare lamp.
    bpy.data.objects['Fill'].visible_glossy = False
    f = Vector((0, 0, H * 0.8))
    # The ground has a lamp of its own, higher and wider: a short, soft shadow that is gone before the picture ends.
    spared = bpy.data.objects['Rim'].light_linking.receiver_collection
    bpy.data.objects['Key'].light_linking.receiver_collection = spared
    ground = C.area_light('GroundKey', f + Vector((-2.4, -2.9, 8.0)) * r, f, 4.4 * r, 1450 * r * r, (1.0, 0.985, 0.96))
    ground.data.shape, ground.data.size = 'DISK', 5.6 * r
    ground.visible_camera = ground.visible_glossy = False
    only = bpy.data.collections.new('OnlyGround')
    only.objects.link(bpy.data.objects['Catcher'])
    ground.light_linking.receiver_collection = only
    for name, loc, size, power in (('Sky', (-3.4, -4.4, 4.6), (2.2, 3.4), 2.0), ('Side', (4.4, -4.6, 1.6), (4.4, 4.4), 4.2), ('Back', (-3.6, 3.6, 3.2), (1.4, 3.6), 3.0)):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(size[0] * r, size[1] * r, 1))
        ob = C.mesh_object('Card' + name, bm, smooth=False)
        ob.location = f + Vector(loc) * r
        ob.rotation_euler = (f - ob.location).to_track_quat('-Z', 'Y').to_euler()
        mat = C.assign(ob, C.emission('MatCard' + name, (1, 0.99, 0.97), power)).data.materials[0]
        nt, bsdf = nodes(mat)
        sep = node(nt, 'SeparateXYZ', Vector=node(nt, 'TexCoord').outputs['Generated'])
        fall = mathn(nt, 'MULTIPLY', mathn(nt, 'POWER', sep.outputs[0], 2.0), mathn(nt, 'POWER', sep.outputs[1], 0.8))
        nt.links.new(mathn(nt, 'MULTIPLY', fall, power * 1.7), bsdf.inputs['Emission Strength'])
        ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False


# ---------- all of it ----------

def build(scene):
    S.clear()
    root = C.link(bpy.data.objects.new('clapper', None))
    board = C.link(bpy.data.objects.new('Board', None), root)       # turns about its front foot

    slate = lacquer('Slate', 'X', image('SlateMaps', slate_maps()))
    lower_paint, upper_paint = lacquer('LowerPaint', 'X', stripes=-0.95), lacquer('UpperPaint', 'X', stripes=0.95)
    brass = metal('Brass', (0.88, 0.67, 0.34), 0.22, (3, 3, 60), (0.60, 0.39, 0.16))
    sheet = plate_brass()
    steel = metal('Magnet', (0.17, 0.175, 0.185), 0.50, (1, 1, 1), (0.09, 0.085, 0.085))

    face = prism('Slate', rrect(W, H, 7 * MM, 10), -T / 2, T / 2, board, slate, 2.4 * MM, 5, uv=(W, H))
    face.location.z = H / 2
    # The lower stick is glued and screwed along the top of the slate.
    hinge = C.link(bpy.data.objects.new('Hinge', None), board)
    hinge.location = PIVOT
    stick('LowerStick', lower_paint, hinge, -SH - 0.15 * MM)
    upper = C.link(bpy.data.objects.new('UpperStick', None), hinge)
    stick('UpperStickWood', upper_paint, upper, 0.15 * MM)

    y = ST / 2
    for side in (-1, 1):                                              # front and back leaves
        a, b = (-y - 1.5 * MM, -y + 0.1 * MM) if side < 0 else (y - 0.1 * MM, y + 1.5 * MM)
        c, d = (-y - 3.1 * MM, -y - 1.6 * MM) if side < 0 else (y + 1.6 * MM, y + 3.1 * MM)
        leaves = [strap('LeafLower', -1, a, b, hinge, sheet)]
        # The upper leaf rides over the lower one's eye: its plate is packed out by a brass shim.
        leaves.append(strap('LeafUpper', 1, c, d, upper, sheet))
        shim = prism('Shim', [(x, z) for x, z in rrect(33 * MM, 15 * MM, 2 * MM, 5)], min(a, b), max(a, b), upper, brass, 0.2 * MM, 2)
        shim.location = (28 * MM, 0, SH / 2 + 0.6 * MM)
        axis = '-Y' if side < 0 else 'Y'
        for i, x in enumerate(HOLES):
            for leaf, own, face_y, z, turn in ((leaves[0], hinge, a if side < 0 else b, -(SH / 2 + 0.6 * MM), (0.5, 1.9)[i]), (leaves[1], upper, c if side < 0 else d, SH / 2 + 0.6 * MM, (1.2, 2.6)[i])):
                at = (x, face_y, z)
                sink(leaf, at, 3.1 * MM, axis)
                screw(at, 3.1 * MM, own, brass, turn, axis, True)
        for leaf in leaves:
            bake(leaf)
        turned('PinHead', [(0, 3.0 * MM), (2.2 * MM, 2.8 * MM), (4.2 * MM, 2.0 * MM), (5.2 * MM, 0.8 * MM), (5.3 * MM, 0), (5.3 * MM, -0.3 * MM)], (0, side * (y + 3.1 * MM), 0), hinge, brass, 48, axis)
    turned('Pin', [(0, 0), (2.9 * MM, 0), (2.9 * MM, ST), (0, ST)], (0, ST / 2, 0), hinge, brass, 40, '-Y')

    # Magnets let into the closing faces hold the sticks shut.
    for mag_parent, z, axis in ((hinge, -0.15 * MM, 'Z'), (upper, 0.15 * MM, '-Z')):
        for x in (SW - 14 * MM, SW - 34 * MM):
            turned('Magnet', [(0, 0.10 * MM), (4.2 * MM, 0.10 * MM), (4.6 * MM, -0.1 * MM), (4.6 * MM, -1 * MM)], (x, 0, z), mag_parent, steel, 48, axis)
            turned('MagnetCup', [(4.7 * MM, 0.10 * MM), (5.6 * MM, 0.10 * MM), (5.8 * MM, -0.1 * MM), (5.8 * MM, -1 * MM)], (x, 0, z), mag_parent, brass, 48, axis)

    # It stands in a pair of brass easel feet.
    for x in (-1, 1):
        easel_foot(x * (W / 2 - 9 * MM), root, brass)

    # Three phones, all with the same picture.
    pic = image('Sunset', sunset(), True)
    screen = C.principled('Screen', (0, 0, 0), 0.05, Specular_IOR_Level=0.5)
    nt, bsdf = nodes(screen)
    tex = node(nt, 'TexImage', Vector=node(nt, 'UVMap').outputs[0]); tex.image = pic
    nt.links.new(tex.outputs[0], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 0.95
    alu = metal('PhoneAlu', (0.80, 0.79, 0.77), 0.22)
    front = C.principled('PhoneGlass', (0.004, 0.004, 0.005), 0.04, Coat_Weight=1.0, Coat_Roughness=0.02)
    S['phones'] = [phone(k, board, {'alu': alu, 'front': front, 'brass': brass}, screen) for k in range(3)]

    # The rail they stand on: a brass bar across the back, held clear of the slate by a bracket at either end, a sleeve in it for every rod.
    rail = S['rail'] = C.link(bpy.data.objects.new('Rail', None), board)
    x0, x1 = -88 * MM, 124 * MM
    bar = prism('RailBar', [(x, z) for x, z in rrect(x1 - x0, 15 * MM, 2.5 * MM, 5)], RAIL_Y + 3.4 * MM, RAIL_Y + 6.6 * MM, rail, brass, 0.5 * MM, 3)
    bar.location = ((x0 + x1) / 2, 0, RAIL_Z)
    for x in (x0 + 4 * MM, x1 - 4 * MM):
        arm = prism('RailArm', rrect(8 * MM, 15 * MM, 1.5 * MM, 4), ST / 2 - 0.2 * MM, RAIL_Y + 3.6 * MM, rail, brass, 0.4 * MM, 2)
        arm.location = (x, 0, RAIL_Z)
    for x, y, z, turn, _ in FAN:
        reach, turn = PT / 2 + 0.95 * MM + 3.4 * MM, math.radians(turn)
        x -= (z - RAIL_Z / MM) * math.tan(turn)
        sleeve = turned('Sleeve', [(2.7 * MM, 9 * MM), (4.3 * MM, 9 * MM), (4.6 * MM, 8.6 * MM), (4.6 * MM, -8.6 * MM), (4.3 * MM, -9 * MM), (2.7 * MM, -9 * MM)], (x * MM, y * MM + reach, RAIL_Z), rail, brass, 40, 'Z')
        sleeve.rotation_euler.y = turn
        block = prism('SleeveBlock', rrect(6 * MM, 10 * MM, 1 * MM, 3), y * MM + reach + 3.6 * MM, RAIL_Y + 3.6 * MM, rail, brass, 0.3 * MM, 2)
        block.location = (x * MM, 0, RAIL_Z)

    # Chalk dust.
    puff = puff_material()
    rng = random.Random(6)
    bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=1.0)
    ball = C.mesh_object('Puff', bm, board); C.assign(ball, puff)
    S['puffs'] = []
    for k in range(111):
        ob = ball if k == 0 else C.link(bpy.data.objects.new('Puff', ball.data), board)
        ob.visible_shadow = False
        # It is squeezed out all along the joint, most where the stick is fastest: at the free end, in a jet.
        jet = k % 3 == 0
        a = 1 - rng.random() ** 1.6 * 0.80
        S['puffs'].append((ob, SW * (1.0 if jet else a), rng.choice((-1, 1, 1)), rng.uniform(0.35, 1.0), rng.uniform(10, 62) * (0.45 + 0.75 * a) if not jet else rng.uniform(-10, 40), rng.uniform(26, 74) if jet else rng.uniform(-10, 26) * a, rng.uniform(0.55, 1.25) * (0.55 + 0.55 * a), rng.uniform(0.7, 1.0)))
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    speck = C.mesh_object('Speck', bm, board); C.assign(speck, C.principled('Speck', (0.93, 0.93, 0.91), 0.95))
    S['specks'] = []
    for k in range(170):
        ob = speck if k == 0 else C.link(bpy.data.objects.new('Speck', speck.data), board)
        S['specks'].append((ob, SW * rng.uniform(0.25, 1.0), rng.choice((-1, 1)), rng.uniform(0.06, 0.34), rng.uniform(-0.05, 0.72), rng.uniform(-0.10, 0.34), rng.uniform(0.2, 0.7) * MM * (2.4 if k % 7 == 0 else 1)))
    S['board'], S['upper'] = board, upper
    act(0)
    return root


SHUT = 0.25
RAIL_Y, RAIL_Z = 42 * MM, 203 * MM


def stick_angle(t):
    if t < SHUT:
        up = ease(part(t, 0.0, 0.13))
        fall = part(t, 0.13, SHUT)
        return (REST + math.radians(9) * up) * (1 - fall ** 2.3)
    if t < 0.37:                                                     # the bounce
        q = part(t, SHUT, 0.32)
        return math.radians(2.6) * 4 * q * (1 - q)
    e = ease(part(t, 0.37, 0.70) ** 0.86)
    q2 = part(t, 0.60, 0.92)
    return WIDE * e + math.radians(3.0) * math.sin(q2 * math.pi) * (1 - q2)


# The middle of the foot (mm from the board's middle), how far behind it, how high the foot ends, the turn (degrees), when it starts.
FAN = ((-32, 29, 229, -8.0, 0.60), (22, 16, 242, 0.0, 0.66), (76, 29, 229, 8.0, 0.72))


def act(t):
    S['upper'].rotation_euler = (0, -stick_angle(t), 0)
    # The slap goes through the board: it hops in its feet, rocks forward off their backs and falls home.
    q = part(t, SHUT, 0.44)
    knock = abs(math.sin(q * math.tau * 1.25)) * math.exp(-3.4 * q) * (1 - q)
    b = S['board']
    b.rotation_euler = (LEAN + math.radians(1.1) * knock, 0, 0)
    b.location = (0, 0, BASE + 1.6 * MM * max(0.0, math.sin(min(q * 2.4, 1) * math.pi)) * (q > 0))

    for g, (x, y, z, turn, at) in zip(S['phones'], FAN):
        c = part(t, at, at + 0.27)
        e = 1 - (1 - c) ** 3 * math.cos(c * 4.6) if c < 1 else 1.0    # springs up, a little too far, and sits
        for ob in (g, *g.children):
            ob.hide_render = c <= 0
        low = 52
        g.location = (x * MM, y * MM, (low + (z - low) * e) * MM)
        g.rotation_euler = (0, math.radians(turn) * ease(part(c, 0.35, 1.0)), 0)
    for ob in S['rail'].children:
        ob.hide_render = t < FAN[0][4]

    d = part(t, SHUT, 0.60)
    for ob, x, side, speed, up, away, size, much in S['puffs']:
        on = 0 < d < 1
        ob.hide_render = not on
        if on:
            out = 1 - (1 - d) ** 7
            ob.location = (PIVOT.x + x + away * out * MM, side * (ST / 2 + 1 * MM + 26 * MM * speed * out), PIVOT.z + ((up + (24 if side > 0 else 0)) * out + 5 * d) * MM)
            k = (7 + 27 * out * size) * MM
            ob.scale = (k * 1.15, k, 1)
            ob.rotation_euler = (math.pi / 2, 0, 0)          # flat before the stick, so that nothing cuts it
            a = 1.35 * much * min(1, d / 0.06) * (1 - d) ** 2.8
            ob.color = (a, a, a, 1)
    for ob, x, side, vy, vz, vx, r in S['specks']:
        s = (t - SHUT) * 0.9
        on = 0 < s and d < 1
        z = PIVOT.z + vz * s - 1.9 * s * s
        ob.hide_render = not on or z < 3 * MM
        drag = (1 - math.exp(-5 * max(s, 0))) / 5
        ob.location = (PIVOT.x + x + vx * drag * 2, side * (ST / 2 + 1 * MM + vy * drag * 1.6), max(z, 0))
        k = r * (1 - 0.7 * d)
        ob.scale = (k, k, k)
