# Modified from Studio mac/studio/cloth.py at 66d818d: Windows ABI, checked buffers,
# local recording, optional sparse operations and expanded RC6 Mesh output.
"""Cloth and strands: particles, lengths, wind and bodies, stepped natively."""
import ctypes as ct
import sys
from copy import deepcopy
from threading import Lock
import weakref
from pathlib import Path

import numpy as np

from . import Problem, indices

PTR = ct.c_void_p
_lib = None


class _Step(ct.Structure):
    _fields_ = [(k, ct.c_size_t) for k in ("particles", "links", "faces", "bodies")] + \
               [(k, PTR) for k in ("position", "velocity", "freedom", "pin_from", "pin_to", "link", "rest",
                                   "give", "face", "body_from", "body_to")] + \
               [("wind", ct.c_float*3)] + \
               [(k, ct.c_float) for k in ("gust", "time", "seconds", "weight", "lift", "damping", "grip", "floor")] + \
               [("steps", ct.c_int), ("touch", PTR), ("seat_from", PTR), ("seat_to", PTR), ("rub", ct.c_float), ("hinges", ct.c_size_t),
                ("hinge", PTR), ("angle", PTR), ("bend", PTR), ("hold", PTR)]


class _Touch(ct.Structure):
    _fields_ = [(k, ct.c_size_t) for k in ("skin_points", "skin_faces")] + \
               [(k, PTR) for k in ("skin_from", "skin_to", "skin", "flat")] + \
               [(k, ct.c_float) for k in ("apart", "away", "slide")] + \
               [("every", ct.c_int), ("left", ct.c_uint32), ("kept", PTR)]


def load(path):
    """Load one trusted build per process, before creating any cloth."""
    global _lib
    if sys.platform != 'win32' or ct.sizeof(PTR) != 8:
        raise RuntimeError('Use Windows x64')
    path = Path(path)
    if not path.is_absolute():
        raise ValueError('Give the absolute path to your studio_cloth.dll')
    path = path.resolve(strict=True)
    if _lib is not None:
        if path != Path(_lib._name):
            raise RuntimeError('Cannot switch DLLs with native contact trees in this process')
        return _lib
    lib = ct.CDLL(str(path))
    # City 2.2 uses void ** rather than void * for the contact slot. Refuse old builds.
    if not hasattr(lib, 'ashen_failed'):
        raise RuntimeError('Rebuild the City 2.2 DLL; old contact pointers are incompatible')
    lib.ashen_failed.argtypes, lib.ashen_failed.restype = [], ct.c_int
    def check_step(result, function, args):
        if lib.ashen_failed():
            raise MemoryError('The native cloth step could not allocate its working storage')
        return result
    lib.ashen_cloth.errcheck = check_step
    for call, args in ((lib.ashen_cloth, [ct.POINTER(_Step)]),
                       (lib.ashen_cloth_forget, [PTR]),
                       (lib.ashen_cloth_angles, [ct.c_size_t, PTR, PTR, PTR])):
        call.argtypes, call.restype = args, None
    _lib = lib
    return lib


def library():
    if _lib is None:
        raise RuntimeError('Call cloth.load with the DLL made by build.py first')
    return _lib


def _forget(kept):
    if kept[0]:
        library().ashen_cloth_forget(ct.addressof(kept))


def rows(value, wide, count, name, message):
    """A fresh array the native side can read `count` whole rows of. It keeps what it had when the caller changes theirs."""
    a = np.array(value, 'f4', order='C')
    if a.size % wide or count is not None and a.size != count*wide: raise Problem(name, message)
    if not np.isfinite(a).all(): raise Problem(name, 'Every point needs a finite place')
    return a.reshape(-1, wide)


# All that a step takes from the sheet itself. A sleeping sheet wakes when any of it no longer holds what it held.
TAKEN = ("v", "p", "freedom", "links", "rest", "give", "faces", "flat", "skin", "hinges", "angle", "bend", "hold",
         "weight", "lift", "damping", "grip", "gust", "floor", "apart", "away", "slide", "rub")


class Cloth:
    """A sheet or a bundle of strands.

    freedom is 1 for a free particle and 0 for one that follows its pin.
    links are pairs, give is their compliance: 0 never stretches. faces catch
    the wind. weight is kilograms per particle. bodies passed to step() are
    tapered capsules: ax ay az radius bx by bz radius. Capsules correspond
    by row across steps. Append or remove rows at the end to vary the count.

    apart keeps layers of a sheet with faces that many metres from each other,
    to resist crossings as it folds. Start it without crossings.
    skin is the triangles of a closed body, counterclockwise from outside. Give
    its points to step() as skin and the cloth stays away metres off it.
    seat is a body right under the pins: for each particle the way out of it and
    how many metres past its pin it may go in.
    slide is the friction of both. snug shortens each link to that share of
    its length, for elastic: see rib(). rub, up to .25, is the friction between
    the threads of a sheet with faces. left counts what a step could not part.

    hinges bend: each is the two ends of an edge and the point across it in the
    two triangles beside it, held at the angle of the start with compliance
    hinge_give in radians per newton metre. fabrics.fabric() makes them.

    hold draws each particle towards its pin like a spring, in 1/s^2: it sags
    9.81/hold metres under its own weight. 0 leaves it free.
    step(sleep=) leaves the sheet as it is once nothing has moved faster than
    that many metres a second for half a second and nothing around it moves. A
    change of pins, bodies, skin, seat or wind wakes it, and so does a change of
    anything it holds, such as freedom, rest or floor. Woken, it moves for half
    a second at least.
    """

    def __init__(self, points, links, *, faces=None, freedom=None, give=0, weight=2e-4, lift=1.,
                 damping=.6, grip=.3, gust=.35, floor=-1e9, snug=1., apart=0, skin=None, away=.003, slide=.3, rub=0.,
                 hinges=None, hinge_give=0, hold=0):
        self.p = np.array(points, "f4", order="C")
        self.v = np.zeros_like(self.p)
        if self.p.ndim != 2 or self.p.shape[1] != 3: raise Problem("cloth.points", "Give particles as N rows of x, y, z")
        self.links = indices(links, 2)
        self.faces = indices(faces, 3)
        if max(self.links.max(initial=0), self.faces.max(initial=0)) >= len(self.p): raise Problem("cloth.links", f"Links and faces count particles from 0 to {len(self.p)-1}")
        self.freedom = np.ones(len(self.p), "f4") if freedom is None else rows(freedom, 1, len(self.p), "cloth.freedom", f"Give one number for each of the {len(self.p)} particles").ravel()
        self.give = np.broadcast_to(np.float32(give), len(self.links)).copy()
        self.rest = np.linalg.norm(self.p[self.links[:, 0]]-self.p[self.links[:, 1]], axis=1).astype("f4")
        if np.any(np.asarray(snug) != 1): self.rest *= np.broadcast_to(np.float32(snug), len(self.links))
        self.flat, self.apart, self.away, self.slide, self.left = self.p.copy(), apart, away, slide, 0
        self.skin = indices(skin, 3)
        if apart > 0 and not len(self.faces): raise Problem("cloth.apart", "Only a sheet with faces can keep its layers apart")
        if not all(np.isfinite(x) and x >= 0 for x in (apart, away, slide)): raise Problem("cloth.apart", "apart, away and slide are numbers from 0 up")
        if not np.isfinite(self.p).all(): raise Problem("cloth.points", "Every particle needs a place")
        self.weight, self.lift, self.damping, self.grip, self.gust, self.floor, self.rub = weight, lift, damping, grip, gust, floor, rub
        self.pins, self.bodies, self.body, self.seat = self.p.copy(), None, None, None
        self.hold = np.broadcast_to(np.float32(hold), len(self.p)).copy()
        if not (np.isfinite(self.hold).all() and (self.hold >= 0).all()):
            raise Problem("cloth.hold", "hold is a number from 0 up for each particle")
        self.steps, self.calm, self.asleep = 0, 0, None
        self.hinges = indices(hinges, 4)
        if self.hinges.max(initial=0) >= len(self.p):
            raise Problem("cloth.hinges", f"Hinges count particles from 0 to {len(self.p)-1}")
        self.bend = np.broadcast_to(np.float32(hinge_give), len(self.hinges)).copy()
        self.angle = np.zeros(len(self.hinges), "f4")
        if len(self.hinges):
            library().ashen_cloth_angles(len(self.hinges), self.p.ctypes.data, self.hinges.ctypes.data, self.angle.ctypes.data)
        self._begin()

    def _begin(self):
        """One owner per sheet. The native side clears and replaces this slot directly."""
        self._kept, self._lock = (PTR*1)(), Lock()
        weakref.finalize(self, _forget, self._kept)

    def __copy__(self):
        # Sharing buffers with another independently locked sheet would race.
        return deepcopy(self)

    def __getstate__(self):
        """The kept trees are a pointer into this process and are built again where they are needed."""
        return {k: v for k, v in vars(self).items() if k not in ('_kept', '_lock')}

    def __setstate__(self, state):
        vars(self).update(state)
        self._begin()

    def forget(self):
        """Drop what is kept between steps to find contacts faster. The next step builds it again."""
        with self._lock:
            _forget(self._kept)

    def _still(self, seconds, pins, bodies, skin, seat, wind, sleep):
        """Whether this step would change nothing worth seeing."""
        if not sleep or self.calm < .5 or any(wind) or (seat is None) != (self.seat is None):
            return False
        if not all(np.array_equal(getattr(self, name), was) for name, was in zip(TAKEN, self.asleep)):
            return False
        same = lambda a, b: a is b or a is not None and b is not None and a.shape == b.shape and np.abs(a-b).max(initial=0) <= 1e-5
        if seat is not None and not same(np.asarray(seat, "f4").reshape(-1, 4), self.seat):
            return False
        return same(pins, self.pins) and same(bodies, self.bodies if self.bodies is not None else bodies) and (skin is None or same(np.asarray(skin, "f4").reshape(-1, 3), self.body))

    def _sound(self):
        # Public arrays can change between steps. C++ gets bare addresses, not strides or lengths.
        n = len(self.p)
        for key, width in [('links', 2), ('faces', 3), ('hinges', 4), ('skin', 3)]:
            a = getattr(self, key)
            if (a.shape != (len(a), width) or a.dtype != 'u4' or not a.flags.c_contiguous
                    or (key != 'skin' and a.max(initial=0) >= n)):
                raise Problem(key, 'Bad index array')
        sizes = dict(p=(n, 3), v=(n, 3), pins=(n, 3), flat=(n, 3), freedom=(n,), hold=(n,),
                     rest=(len(self.links),), give=(len(self.links),), angle=(len(self.hinges),),
                     bend=(len(self.hinges),), seat=(n, 4))
        if self.body is not None: sizes['body'] = (len(self.body), 3)
        if self.bodies is not None: sizes['bodies'] = (len(self.bodies), 8)
        for key, shape in sizes.items():
            a = getattr(self, key)
            if key == 'seat' and a is None: continue
            if a.shape != shape or a.dtype != 'f4' or not a.flags.c_contiguous or not np.isfinite(a).all():
                raise Problem(key, f'Expected packed, finite float32 {shape}')
        if not self.p.flags.writeable or not self.v.flags.writeable:
            raise ValueError('Positions and velocities must be writable')

    def step(self, time, seconds, *, pins=None, bodies=None, skin=None, seat=None, wind=(0, 0, 0), steps=24, sleep=0):
        with self._lock:
            return self._step(time, seconds, pins, bodies, skin, seat, wind, steps, sleep)

    def _step(self, time, seconds, pins, bodies, skin, seat, wind, steps, sleep):
        if not seconds > 0 or not np.isfinite(seconds):
            raise Problem('cloth.seconds', 'A step takes longer than nothing')
        if not isinstance(steps, (int, np.integer)) or not 0 < steps <= 2**31-1:
            raise Problem('cloth.steps', 'Give a positive substep count')
        if np.shape(wind) != (3,) or not np.isfinite(wind).all():
            raise Problem('cloth.wind', 'Give three finite wind components')
        if self.weight <= 0 or sleep < 0 or not np.isfinite([time, sleep, self.weight, self.floor,
                self.gust, self.lift, self.damping, self.grip, self.apart, self.away, self.slide, self.rub]).all():
            raise ValueError('Use finite inputs, positive weight and nonnegative sleep speed')
        self._sound()
        pins = self.pins if pins is None else rows(pins, 3, len(self.p), "cloth.pins", f"Give a pin of x, y, z for each of the {len(self.p)} particles")
        bodies = rows(() if bodies is None else bodies, 8, None, "cloth.bodies", "A capsule is eight numbers: ax, ay, az, radius, bx, by, bz, radius")
        if self._still(seconds, pins, bodies, skin, seat, wind, sleep):
            self.v[:] = self.asleep[0][:] = 0  # A new velocity wakes it, even on the first skipped step.
            self.steps = self.left = 0
            return self.p
        if not self.steps: self.calm = 0              # woken: what set it off may be too slow to show in one step
        before = bodies if self.bodies is None else self.bodies
        if len(before) < len(bodies): before = np.concatenate((before, bodies[len(before):]))      # one that joins has not moved
        at = lambda a: a.ctypes.data
        touch = None
        if self.apart > 0 or len(self.skin):
            count = int(self.skin.max())+1 if len(self.skin) else 0
            if count and skin is None and self.body is None: raise Problem("cloth.skin", "Give the points of the skin to every step")
            body = np.zeros((0, 3), "f4") if not count else self.body if skin is None else rows(skin, 3, None, "cloth.skin", "Give x, y, z for each point of the skin")
            if len(body) < count: raise Problem("cloth.skin", f"The skin has {len(body)} points, and its triangles name number {count-1}. They count from 0")
            if self.body is not None and len(self.body) != len(body): raise Problem("cloth.skin", f"The skin had {len(self.body)} points in the step before and has {len(body)} now")
            if not np.isfinite(body).all(): raise Problem("cloth.skin", "Every point of the skin needs a place")
            was = body if self.body is None else self.body
            touch = _Touch(len(body), len(self.skin), at(was), at(body), at(self.skin), at(self.flat), self.apart, self.away, self.slide, 4, 0, ct.addressof(self._kept))
        if seat is not None: seat = rows(seat, 4, len(self.p), "cloth.seat", f"Give the way out and the room for each of the {len(self.p)} particles")
        s = _Step(len(self.p), len(self.links), len(self.faces), len(bodies), at(self.p), at(self.v),
                  at(self.freedom), at(self.pins), at(pins), at(self.links), at(self.rest), at(self.give),
                  at(self.faces), at(before), at(bodies), (ct.c_float*3)(*wind), self.gust, time, seconds,
                  self.weight, self.lift, self.damping, self.grip, self.floor, steps, None if touch is None else ct.addressof(touch),
                  *((None, None) if seat is None else (at(seat if self.seat is None else self.seat), at(seat))), self.rub,
                  len(self.hinges), at(self.hinges), at(self.angle), at(self.bend), at(self.hold) if self.hold.any() else None)
        library().ashen_cloth(ct.byref(s))
        if touch is not None: self.body, self.left = body, touch.left
        self.pins, self.bodies, self.seat, self.steps = pins, bodies, seat, steps
        self.calm = self.calm+seconds if sleep and np.linalg.norm(self.v, axis=1).max(initial=0) < sleep else 0
        if self.calm >= .5: self.asleep = [np.array(getattr(self, name)) for name in TAKEN]
        if not np.isfinite(self.p).all() or not np.isfinite(self.v).all():
            raise ValueError('The cloth came apart. Use more steps or a gentler wind')
        return self.p

    def moving(self):
        """An independent solver without the native contact cache."""
        return deepcopy(self)

    def record(self, seconds, *, wind=(0, 0, 0), pins=None, bodies=None, skin=None, rate=60, steps=24, settle=1.):
        """Run the whole motion once and return a function of time.

        wind, pins, bodies and skin are values or functions of time, asked for before the
        cloth moves, so they cannot follow the cloth itself. Use step for that. The cloth first
        moves for `settle` seconds under the opening conditions. The recording
        uses evenly spaced intervals at least as frequent as `rate`, including
        the exact end time. Poses outside the recording hold the nearest end.
        """
        if seconds < 0 or rate <= 0 or settle < 0: raise ValueError("Cloth needs a positive rate and nonnegative duration and settle time")
        intervals, first = int(np.ceil(seconds*rate)), round(settle*rate)
        playback = intervals/seconds if seconds else rate
        values = dict(pins=pins, bodies=bodies, skin=skin, wind=wind)
        run = self.moving()
        def sample(t):
            return {k:f(t) if callable(f) else f for k,f in values.items()}

        # The opening sample is a pose, not another interval of gravity. Keep
        # one previous sample for the interpolation tangent when settling.
        opening = sample(0.)
        if first:
            for i in range(-first, 0):
                if i == -1: previous = run.p.copy()
                run.step(i/rate, 1/rate, steps=steps, **opening)
        else:
            if opening['pins'] is not None:
                run.pins = rows(opening['pins'], 3, len(run.p), 'cloth.pins', 'Give a pin per particle')
                fixed = run.freedom <= 0
                run.p[fixed] = run.pins[fixed]
            if opening['bodies'] is not None:
                run.bodies = rows(opening['bodies'], 8, None, 'cloth.bodies', 'A capsule is eight numbers')
            if opening['skin'] is not None and len(run.skin):
                run.body = rows(opening['skin'], 3, None, 'cloth.skin', 'Give xyz for each skin point')
                if len(run.body) <= int(run.skin.max()): raise Problem('cloth.skin', 'Missing skin points')
            previous = run.p.copy()
        poses = [previous, run.p.copy()]
        for i in range(1, intervals+1):
            t = seconds if i == intervals else i/playback
            run.step((i-1)/playback, 1/playback, steps=steps, **sample(t))
            poses.append(run.p.copy())
        poses.append(poses[-1])
        self.p[:], self.v[:] = run.p, run.v
        for key in ('pins', 'bodies', 'body', 'seat', 'left', 'steps', 'calm', 'asleep'):
            setattr(self, key, getattr(run, key))
        return lambda t: between(poses, intervals+1 if t >= seconds else t*playback+1)


def between(frames, x):
    """A smooth pose at any fractional frame, for any shutter position."""
    if x >= len(frames)-2:
        return frames[-2].copy()
    if x <= 1:
        return frames[1].copy()
    i, u = int(x), float(x-int(x))
    a, b, c, d = frames[i-1:i+3]
    return b+.5*u*(c-a+u*(2*a-5*b+4*c-d+u*(3*(b-c)+d-a)))


def weave(points, quads, *, stretch=1e-8, shear=3e-7, bend=9e-6):
    """Links and compliance for a sheet of quads. Lower is stiffer."""
    p, q = np.asarray(points, float), np.asarray(quads)
    from scipy import sparse
    edges = np.unique(np.sort(np.stack((q, np.roll(q, -1, 1)), 2).reshape(-1, 2), 1), axis=0)
    diagonal = np.concatenate((q[:, [0, 2]], q[:, [1, 3]]))
    both = np.concatenate((edges, edges[:, ::-1]))
    near = sparse.csr_matrix((np.ones(len(both)), both.T), (len(p),)*2)
    span = sparse.csr_matrix((np.linalg.norm(p[both[:, 0]]-p[both[:, 1]], axis=1), both.T), near.shape)
    two = sparse.triu(near @ near, 1).tocoo()
    far = np.column_stack((two.row, two.col))
    # Only straight across a particle, never around a corner. There a quad has them both, or it is far shorter than along the edges.
    way = np.asarray((near @ span+span @ near)[two.row, two.col]).ravel()/two.data
    across = sparse.csr_matrix((np.ones(2*len(diagonal)), np.concatenate((diagonal, diagonal[:, ::-1])).T), near.shape)
    corner = np.asarray(across[two.row, two.col]).ravel() > 0
    far = far[~corner & (np.linalg.norm(p[far[:, 0]]-p[far[:, 1]], axis=1) > .875*way)]
    links = np.concatenate((edges, diagonal, far))
    give = np.repeat((stretch, shear, bend), (len(edges), len(diagonal), len(far)))
    order = np.random.default_rng(0).permutation(len(links))
    return links[order], give[order]


def rib(links, give, band, *, snug=.9, stretch=2e-5):
    """Elastic for a hem or a cuff. band says of each particle whether it belongs. Returns give and snug for Cloth.

    Links inside the band pull together to the share snug of their length and stretch further than the cloth around them."""
    inside = np.ravel(np.asarray(band, bool))[np.asarray(links)].all(1)
    return np.where(inside, stretch, give), np.where(inside, snug, 1.)


def sheet(width, height, columns, rows):
    """A flat panel in XZ, hanging down from z=0. Returns points and quads."""
    x, z = np.meshgrid(np.linspace(-width/2, width/2, columns), -np.linspace(0, height, rows))
    ids = np.arange(rows*columns).reshape(rows, columns)
    quads = np.stack((ids[:-1, :-1], ids[1:, :-1], ids[1:, 1:], ids[:-1, 1:]), -1).reshape(-1, 4)
    return np.column_stack((x.ravel(), 0*x.ravel(), z.ravel())), quads


def triangles(quads):
    q = np.asarray(quads)
    return np.concatenate((q[:, [0, 1, 2]], q[:, [0, 2, 3]]))


class Fabric:
    """Turns coarse particles into a smooth two-sided mesh with real thickness."""

    def __init__(self, quads, count, *, rounds=2, thickness=.003):
        self.thickness = thickness
        self.count = count
        self.smooth, self.tri, self.a, self.b, self.corners = self.tables(np.asarray(quads), count, rounds)

    @staticmethod
    def tables(quads, count, rounds):
        smooth, n = None, count
        for _ in range(rounds):
            w, quads = subdivide(quads, n)
            smooth = w if smooth is None else (w @ smooth).tocsr()
            n = smooth.shape[0]
        t = triangles(quads)
        e = np.stack((quads, np.roll(quads, -1, 1)), 2).reshape(-1, 2)
        _, first, uses = np.unique(np.sort(e, 1), axis=0, return_index=True, return_counts=True)
        a, b = e[first[uses == 1]].T
        m = len(a)
        s = 2*n+np.arange(m)
        # Wind the closing rim outwards too: front a, back a, front b.
        corners = np.concatenate((t.reshape(-1), (t[:, ::-1]+n).reshape(-1),
                                  np.stack((s, s+m, s+2*m, s+m, s+3*m, s+2*m), 1).reshape(-1))).astype("u4")
        return smooth, t, a, b, corners

    def mesh(self, points):
        """Return a fresh RC6 Mesh; supply the Material separately to Scene.add."""
        from ashen_core import Mesh
        unit = lambda v: v/np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
        p, t, a, b = np.asarray(points, 'f4'), self.tri, self.a, self.b
        if p.shape != (self.count, 3): raise ValueError('Expected one xyz row per particle')
        if self.smooth is not None: p = self.smooth @ p
        origin = p[t[:, 0]]
        edges = p[t[:, 1]]-origin, p[t[:, 2]]-origin
        del origin
        n = np.zeros_like(p)
        np.add.at(n, t, np.cross(*edges)[:, None, :])
        n = unit(n)
        del edges
        offset = n*self.thickness/2
        out, back = p+offset, p-offset
        del offset
        side = unit(np.cross(p[b]-p[a], n[a]+n[b]))
        points = np.concatenate((out, back, out[a], back[a], out[b], back[b]))
        normals = np.concatenate((n, -n, side, side, side, side))
        return Mesh(points[self.corners], normals[self.corners])


def subdivide(quads, count):
    """One Catmull-Clark round as a sparse matrix, plus the finer quads."""
    from scipy import sparse
    q = np.asarray(quads)
    f = len(q)
    e = np.sort(np.stack((q, np.roll(q, -1, 1)), 2).reshape(-1, 2), 1)
    edges, which, uses = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    which = which.reshape(-1)
    m, side = len(edges), np.repeat(np.arange(f), 4)
    F = sparse.csr_matrix((np.full(4*f, .25), (side, q.reshape(-1))), (f, count))
    mid = sparse.csr_matrix((np.full(2*m, .5), (np.repeat(np.arange(m), 2), edges.reshape(-1))), (m, count))
    rim = uses == 1
    touch = sparse.csr_matrix((np.ones(4*f), (which, side)), (m, f))
    E = sparse.diags(np.where(rim, 1., .5)) @ mid + sparse.diags(np.where(rim, 0., .25)) @ touch @ F
    # Interior points: (F + 2R + (n-3)P)/n. A hem only listens to itself.
    vf = sparse.csr_matrix((np.ones(4*f), (q.reshape(-1), side)), (count, f))
    ve = sparse.csr_matrix((np.ones(2*m), (edges.reshape(-1), np.repeat(np.arange(m), 2))), (count, m))
    n = np.maximum(np.asarray(vf.sum(1)).ravel(), 1)
    inner = sparse.diags(1/n) @ (sparse.diags(1/n) @ vf @ F) + sparse.diags(2/n) @ (sparse.diags(1/n) @ ve @ mid) \
        + sparse.diags((n-3)/n)
    hem = np.zeros(count, bool)
    hem[edges[rim].reshape(-1)] = True
    k = np.maximum(np.asarray((ve @ sparse.diags(rim*1.)).sum(1)).ravel(), 1)
    outer = sparse.diags(.5*np.ones(count)) + sparse.diags(.5/k) @ ve @ sparse.diags(rim*1.) @ mid
    V = sparse.diags(1.-hem) @ inner + sparse.diags(hem*1.) @ outer
    W = sparse.vstack((V, E, F)).tocsr().astype("f4")
    ei = count+which.reshape(f, 4)
    c = count+m+np.arange(f)
    fine = np.stack([np.stack((q[:, k], ei[:, k], c, ei[:, k-1]), 1) for k in range(4)], 1).reshape(-1, 4)
    return W, fine


def surface_nets(field, low, high, step):
    """Quads on the zero level of field(points). Vertices settle on the surface."""
    axes = [np.arange(a, b+step, step) for a, b in zip(low, high)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    d = field(grid.reshape(-1, 3)).reshape(grid.shape[:3])
    corners = np.stack([d[i:d.shape[0]-1+i, j:d.shape[1]-1+j, k:d.shape[2]-1+k] for i, j, k in np.ndindex(2, 2, 2)], -1)
    inside = corners < 0
    live = inside.any(-1) & ~inside.all(-1)
    ids = np.full(live.shape, -1)
    ids[live] = np.arange(live.sum())
    p = grid[:-1, :-1, :-1][live]+step/2
    for _ in range(12):
        g = np.stack([field(p+e)-field(p-e) for e in np.eye(3)*step*.2], 1)
        g /= np.linalg.norm(g, axis=1, keepdims=True)
        p = p-np.clip(field(p), -step/2, step/2)[:, None]*g
    quads = []
    for ax in range(3):
        a, b = np.moveaxis(d, ax, 0)[:-1], np.moveaxis(d, ax, 0)[1:]
        cross = np.argwhere((a < 0) != (b < 0))
        u, v = [k for k in range(3) if k != ax]
        cross = cross[(cross[:, 1] > 0) & (cross[:, 2] > 0) & (cross[:, 1] < d.shape[u]-1) & (cross[:, 2] < d.shape[v]-1)]
        cell = np.zeros((len(cross), 4, 3), int)
        cell[:, :, ax] = cross[:, :1]
        for k, (du, dv) in enumerate(((-1, -1), (0, -1), (0, 0), (-1, 0))):
            cell[:, k, u], cell[:, k, v] = cross[:, 1]+du, cross[:, 2]+dv
        q = ids[cell[..., 0], cell[..., 1], cell[..., 2]]
        out = a[tuple(cross.T)] < 0
        out = out != (ax == 1)
        q[~out] = q[~out][:, ::-1]
        quads.append(q)
    return p, np.concatenate(quads)
