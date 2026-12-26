"""What the objects share: the earlier model scripts as modules, and the shapes of motion."""
import math, os, re, sys, types

HD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hd')


def hd(name):
    """tools/blender/hd/<name>.py as a module, without running it: its build() and materials are the start of the object here."""
    path = os.path.join(HD, name + '.py')
    mod = types.ModuleType('hd_' + name)
    mod.__file__ = path
    source = re.sub(r'^main\(\)\s*$', '', open(path).read(), flags=re.M)
    exec(compile(source, path, 'exec'), mod.__dict__)
    return mod


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def part(t, a, b):
    """How far t is from a to b, 0 to 1."""
    return clamp((t - a) / (b - a))


def ease(t):
    """Starts and stops softly."""
    t = clamp(t)
    return t * t * t * (t * (6 * t - 15) + 10)


def spring(t, bounce=0.16, turns=1.6):
    """Goes to 1, past it, and settles."""
    t = clamp(t)
    return 1 - math.exp(-6 * t) * math.cos(turns * math.tau * t) * (1 - t) if bounce else ease(t)


def swing(t, turns=3, fade=3.2):
    """Swings about 0 and comes to rest at t = 1."""
    t = clamp(t)
    return math.sin(turns * math.tau * t) * math.exp(-fade * t) * (1 - t)
