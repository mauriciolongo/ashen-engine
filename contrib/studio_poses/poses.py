# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 embw_l0x and contributors (including ptyll).
# Modified from Studio City 2.2 mac/studio/{bones,moves,steps,sculpt}.py for Windows RC6:
# explicit attachments, precomputed standing keys, two-link legs, no paths or renderer.
"""Sample local turns as rest-to-world transforms, in metres."""
from bisect import bisect_right
import os

import numpy as np

CLOSE = 1/23
_I = np.eye(3)
_UP = np.array([0., 0., 1.])
_AHEAD = np.array([0., -1., 0.])
_SIDE = np.cross(_AHEAD, _UP)
_LATE = {'eye': 0, 'head': 0, 'neck': .02, 'body': .03, 'shoulder': .05, 'arm': .06, 'finger': .15}


def _xyz(value):
    v = np.asarray(value, float)
    if v.shape != (3,) or not np.isfinite(v).all():
        raise ValueError('expected three finite numbers')
    return v


def _rotate(x, y, z):
    sx, sy, sz = np.sin(np.radians([x, y, z]))
    cx, cy, cz = np.cos(np.radians([x, y, z]))
    # Studio rounds Euler matrices to float32 before the double-precision solve.
    return np.array(((cz*cy, cz*sy*sx-sz*cx, cz*sy*cx+sz*sx),
                     (sz*cy, sz*sy*sx+cz*cx, sz*sy*cx-cz*sx),
                     (-sy, cy*sx, cy*cx)), dtype='f4').astype(float)


def _spin(v):
    a = np.radians(np.linalg.norm(v))
    if a < 1e-9:
        return _I
    x, y, z = v/np.linalg.norm(v)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return _I+np.sin(a)*k+(1-np.cos(a))*k @ k


def _turning(r):
    """Relative turn as an axis scaled by the angle in degrees."""
    v = np.array([r[2, 1]-r[1, 2], r[0, 2]-r[2, 0], r[1, 0]-r[0, 1]])
    n = np.linalg.norm(v)
    trace = np.trace(r)
    if trace < -.99999:
        # Near pi the skew part vanishes. The symmetric part still gives the
        # axis: use its strongest column, positive on the dominant axis at a tie.
        outer = r+r.T+(1-trace)*_I
        axis = _unit(outer[:, np.argmax(outer.diagonal())])
        if axis @ v < -1e-9:
            axis = -axis
    elif n <= 1e-9:
        return np.zeros(3)
    else:
        axis = v/n
    return axis*np.degrees(np.arctan2(n, trace-1))


def _mix(a, b, w):
    return a @ _spin(_turning(a.T @ b)*w)


def _through(a, b):
    """Shared angular velocity in gap units. An exact reversal comes to rest."""
    x, y = np.linalg.norm(a), np.linalg.norm(b)
    return (a/x+b/y)*x*y/(x+y) if min(x, y) > 1e-6 else np.zeros(3)


def _share(delay, u):
    v = float(np.clip((u-delay)/.82, 0, 1))
    return v**3*(10-15*v+6*v*v)


def _unit(v):
    length = np.linalg.norm(v)
    if length < 1e-12:
        raise ValueError('undefined leg direction')
    return v/length


def _align(a, b):
    a, b = _unit(a), _unit(b)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    if s < 1e-6:
        if a @ b > 0:
            return _I
        # Opposite directions need a perpendicular axis, not always Y.
        return _spin(180.*_unit(np.cross(a, _I[np.argmin(np.abs(a))])))
    return _spin(c/s*np.degrees(np.arctan2(s, a @ b)))


def _facing(d, knee):
    """Take down to the leg axis and forward to the projected knee direction."""
    d = _unit(d)
    for v in (knee, _align(-_UP, d) @ _AHEAD):
        front = v-d*(d @ v)
        if np.linalg.norm(front) > 1e-6*np.linalg.norm(v):
            front = _unit(front)
            return np.column_stack((np.cross(front, d), -front, -d))
    raise ValueError('undefined knee direction')


def _ease(a, b, u):
    t = float(np.clip((u-a)/(b-a), 0, 1))
    return t*t*(3-2*t)


class _Leg:
    """Studio's sampled bend table for hip, knee, ankle and an optional toe."""
    def __init__(self, points, start):
        self.joints, self.start = points, start
        self.long = points[0, 2]-points[-1, 2]
        if (len(points) not in (3, 4) or self.long < .001 or
                points[2, 2]-points[-1, 2] >= .16*self.long):
            raise ValueError('use hip, knee, ankle and optionally a low toe')
        bones = np.diff(points[:3], axis=0)
        angles = np.radians(np.linspace(-40, 150, 191))
        ang = angles[:, None, None]*np.array([0., -1.])[None, :, None]
        along = np.outer(bones @ _SIDE, _SIDE)
        off = bones-along
        ends = (np.cos(ang)*off+np.sin(ang)*np.cross(_SIDE, off)+along).sum(1)
        reach = np.linalg.norm(ends, axis=1)
        top = int(np.argmax(reach))
        keep = np.r_[True, np.diff(np.minimum.accumulate(reach[top:])) < 0]
        self.angles, self.ends, self.reach = (q[top:][keep] for q in (angles, ends, reach))

    def bend(self, hip, ankle, way):
        d = way.T @ (ankle-hip)
        r = -np.linalg.norm(d)
        x = np.interp(r, -self.reach, self.angles)
        end = np.array([np.interp(r, -self.reach, row) for row in self.ends.T])
        aim = way @ _align(end, d)
        return [aim, aim @ _spin(-_SIDE*np.degrees(x))]

    def height(self, delta):
        return np.sqrt(max((.997*self.reach[0])**2-np.sum(delta[:2]**2), (.3*self.reach[0])**2))

    def endpoint(self, transforms, body, yaw, length):
        """Endpoint hip, ankle, knee frame and rotations in the current heading."""
        R, T = transforms
        z = _spin(_UP*yaw)
        s = slice(self.start, self.start+len(self.joints)-1)
        r, t = z @ R[s], (T[s]+body) @ z.T
        hip, knee, ankle = (r[min(i, len(r)-1)] @ p+t[min(i, len(r)-1)]
                            for i, p in enumerate(self.joints[:3]))
        d, out = _unit(ankle-hip), knee-hip
        pole = r[0] @ _AHEAD*.15*length+(out-d*(out @ d))
        return hip, ankle, _facing(d, pole), r

    def solve(self, turn, before, hip, ankle, v, ends):
        way = _mix(ends[0][2], ends[1][2], v)
        way = _align(way @ -_UP, ankle-hip) @ way
        rows = self.bend(hip, ankle, way)
        # Keep each key's own twist relative to the solved bend.
        held = [self.bend(h, a, w) for h, a, w, _ in ends]
        for k in range(2):
            a, b = (held[i][k].T @ ends[i][3][k] for i in range(2))
            rows[k] = rows[k] @ _mix(a, b, v)
        if len(self.joints) == 4:
            rows.append(_mix(ends[0][3][2], ends[1][3][2], v))
        for k, row in enumerate(rows):
            turn[self.start+k] = before.T @ row
            before = row


class Track:
    """Declare parents first. Each limb is a polyline or {points, on, as}."""
    def __init__(self, limbs, keys, *, steady=None):
        if steady is None:
            steady = os.environ.get('ASHEN_STEADY_BLEND') == '1'
        if not isinstance(steady, bool):
            raise ValueError('steady must be a boolean')
        self.steady = steady
        self._parents, self._joints, self._delays, self._legs = [], [], [], []
        self._index, self._places = {}, {}
        self._leg_bones, self._arms = set(), 0
        for name, spec in limbs.items():
            self._limb(name, spec)
        if not self._index or len(self._legs) not in (0, 2):
            raise ValueError('provide a root and either zero or two legs')
        self.names = tuple(self._index)
        if self._legs:
            self._length = max(leg.long for leg in self._legs)
        rest = self._stand({}, np.zeros(3))
        self._keys = sorted((self._key(key, rest) for key in keys), key=lambda k: k[0])
        self._times = [key[0] for key in self._keys]
        if not self._times or len(set(self._times)) != len(self._times):
            raise ValueError('provide keys at distinct times')

    def _limb(self, name, spec):
        if not isinstance(name, str) or not name or '.' in name:
            raise ValueError('use nonempty limb names without dots')
        spec = spec if isinstance(spec, dict) else {'points': spec}
        p = np.array(spec.get('points'), float, copy=True)
        if (set(spec)-{'on', 'as', 'points'} or p.ndim != 2 or p.shape[1] != 3 or len(p) < 2
                or not np.isfinite(p).all() or np.any(np.linalg.norm(np.diff(p, axis=0), axis=1) < 1e-9)):
            raise ValueError(f'{name}: expected points (distinct adjacent XYZ), optional on and as')
        start = len(self._index)
        parent = spec.get('on', 'body' if start else None)
        if (start and parent not in self._index) or (not start and parent is not None):
            raise ValueError(f'{name}: declare a single root first, then attach to earlier bones')
        before = self._index.get(parent)
        kinds = ('leg', 'arm', 'wing', 'head', 'neck', 'tail', 'shoulder')
        kind = spec.get('as') or next((k for k in kinds if k in name), None)
        if kind == 'leg':
            if before != 0:
                raise ValueError('legs must attach to the root pivot')
            self._legs.append(_Leg(p, start))
            self._leg_bones.update(range(start, start+len(p)-1))
        if kind == 'arm':
            self._arms += 1
        for i, point in enumerate(p):
            key = name if not i else f'{name}.{i}'
            self._places[key] = start+min(i, len(p)-2), point
            if i < len(p)-1:
                self._index[key] = start+i
                self._joints.append(point)
                self._parents.append(before)
                before = start+i
                delay = _LATE.get(kind, .06)
                if kind == 'arm':
                    delay += .04*i+.02*(self._arms > 1)
                self._delays.append(min(.18, delay))

    def _turns(self, turn):
        R, T = np.empty((len(self.names), 3, 3)), np.empty((len(self.names), 3))
        for i, (parent, j) in enumerate(zip(self._parents, self._joints)):
            r, t = (_I, np.zeros(3)) if parent is None else (R[parent], T[parent])
            if i in turn:
                q = turn[i]
                r, t = r @ q, t+r @ (j-q @ j)
            R[i], T[i] = r, t
        return R, T

    def _give(self, excess):
        k = .004*self._length
        return -k*np.logaddexp(0, min(500., excess/k))

    def _stand(self, turn, body):
        """Stationary Mover.stand: no path, gait, stance overrides or foot roll."""
        if self._legs:
            R, T = self._turns(turn)
            hips = [R[0] @ leg.joints[0]+T[0] for leg in self._legs]
            room = min(leg.joints[2, 2]+leg.height(h+body-leg.joints[2])-h[2]
                       for leg, h in zip(self._legs, hips))
            body[2] += self._give(body[2]-room)
            for leg, hip in zip(self._legs, hips):
                before = R[0]
                rows = leg.bend(hip+body, leg.joints[2], _I)
                for i, r in enumerate((rows+[_I])[:len(leg.joints)-1]):
                    turn[leg.start+i] = before.T @ r
                    before = r
        return turn, body

    def _key(self, key, rest):
        if 'at' not in key or set(key)-{'at', 'hold', 'heading', 'pose'}:
            raise ValueError('use at, hold, heading and pose')
        at, hold, face = map(float, (key['at'], key.get('hold', 0), key.get('heading', 0)))
        if not np.isfinite([at, hold, face]).all() or hold < 0:
            raise ValueError('times and heading must be finite; hold must be nonnegative')
        pose = dict(key.get('pose', {}))
        root = self.names[0]
        if isinstance(pose.get(root), dict):
            put = pose.pop(root)
            if set(put)-{'move', 'turn'}:
                raise ValueError('root placement takes move (cm) and turn (degrees)')
            turn, body = self._stand({0: _rotate(*_xyz(put.get('turn', (0, 0, 0))))},
                                     .01*_xyz(put.get('move', (0, 0, 0))))
        else:
            turn, body = rest[0].copy(), rest[1]
        for name, value in pose.items():
            if name not in self._index:
                raise ValueError(f'unknown pivot: {name}')
            i = self._index[name]
            turn[i] = turn.get(i, _I) @ _rotate(*_xyz(value))
        return at, hold, (turn, body, face)

    def _gap(self, k):
        return self._times[k+1]-self._times[k]-self._keys[k][1]

    def _blend(self, k, u):
        _, hold, a = self._keys[k]
        _, next_hold, b = self._keys[k+1]
        gap = self._gap(k)
        even = self.steady and gap < CLOSE
        # City 2.2 uses neighbours only outside even gaps, never across a hold.
        before = not even and k > 0 and not hold
        after = not even and k+2 < len(self._keys) and not next_hold
        leave, come = u-u**3*(6-8*u+3*u*u), -u**3*(4-7*u+3*u*u)
        turn = {}
        # Legs get their own ankle interpolation and bend solve below.
        for i in (a[0].keys() | b[0].keys()) - self._leg_bones:
            A, B = a[0].get(i, _I), b[0].get(i, _I)
            way = _turning(A.T @ B)
            on = _spin(way*(u if even else _share(self._delays[i], u)))
            if before:
                previous = self._keys[k-1][2][0].get(i, _I)
                ratio = max(self._gap(k-1), 1e-6)/max(gap, 1e-6)
                on = _spin(leave*_through(_turning(previous.T @ A)/ratio, way)) @ on
            if after:
                following = self._keys[k+2][2][0].get(i, _I)
                ratio = max(self._gap(k+1), 1e-6)/max(gap, 1e-6)
                on = on @ _spin(come*_through(way, _turning(B.T @ following)/ratio))
            turn[i] = A @ on
        w = u if even else _share(_LATE['body'], u)
        body = a[1]+(b[1]-a[1])*w
        face = a[2]+(b[2]-a[2])*w
        if not self._legs:
            return turn, body, face

        R, T = self._turns(turn)
        endpoints = [(self._turns(q), g, f-face) for q, g, f in (a, b)]
        feet, room, over = [], [], [[], []]
        for n, leg in enumerate(self._legs):
            ends = [leg.endpoint(rt, g, yaw, self._length) for rt, g, yaw in endpoints]
            for e, (hip, ankle, _, _) in enumerate(ends):
                over[e].append(hip[2]-ankle[2]-leg.height(hip-ankle))
            v = u if even else _ease(.04+.30*n, .66+.30*n, u)
            delta = ends[1][1]-ends[0][1]
            q = ends[0][1]+delta*v
            if not even:
                far = np.linalg.norm(delta)
                rel = ends[0][3][-1].T @ ends[1][3][-1]
                angle = np.degrees(np.arccos(np.clip((np.trace(rel)-1)/2, -1, 1)))
                if far > .02*self._length or angle > 8:
                    q[2] += min(.16*self._length, .30*far+.0012*self._length*angle)*np.sin(np.pi*v)
            hip = R[0] @ leg.joints[0]+T[0]
            room.append(q[2]+leg.height(hip+body-q)-hip[2])
            feet.append((leg, hip, q, v, ends))

        x = body[2]-min(room)
        if self.steady:
            # Both endpoints already paid for their own reach. Only lower further
            # for the excess in between, even on gaps that still ease and step.
            left, right = map(max, over)
            paid = self._give(left)+(self._give(right)-self._give(left))*w
            body[2] += min(self._give(x)-paid, max(0., left+(right-left)*w)-x, 0.)
        else:
            body[2] += self._give(x)*min(1., 3*(1-np.cos(2*np.pi*u)))
        for leg, hip, q, v, ends in feet:
            leg.solve(turn, R[0], hip+body, q, v, ends)
        return turn, body, face

    def sample(self, t):
        """At seconds t, return R, T in names order. Apply R[i] @ point + T[i]."""
        t = float(t)
        if not np.isfinite(t):
            raise ValueError('time must be finite')
        i = max(0, bisect_right(self._times, t)-1)
        at, hold, made = self._keys[i]
        if i+1 < len(self._keys) and t > at+hold:
            u = (t-(at+hold))/max(self._times[i+1]-(at+hold), 1e-6)
            made = self._blend(i, u)
        turn, body, face = made
        R, T = self._turns(turn)
        F = _rotate(0, 0, face)
        return F @ R, (T+body) @ F.T

    def places(self, R, T):
        """World positions of named pivots and ends, including unrotatable tips."""
        R, T = np.asarray(R, float), np.asarray(T, float)
        count = len(self.names)
        if (R.shape != (count, 3, 3) or T.shape != (count, 3) or
                not np.isfinite(R).all() or not np.isfinite(T).all() or
                not np.allclose(R.transpose(0, 2, 1) @ R, _I, atol=1e-5, rtol=0) or
                np.any(np.linalg.det(R) <= 0)):
            raise ValueError('expected one proper rotation and finite translation per bone')
        return {name: R[i] @ p+T[i] for name, (i, p) in self._places.items()}
