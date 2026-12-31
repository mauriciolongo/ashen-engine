# SPDX-License-Identifier: Apache-2.0
# Modified from Ashen Engine for Mac and Linux, copyright 2026 embw_l0x.
# Studio City 2.2 (66d818d): mac/studio/curtain.py + cuts_at from cast/drape.py.
# Use studio_cloth directly, without Studio rigs, crew, caches or rendering.
"""Hair that hangs from a head, as a curtain of strings round it.

There are strings all the way round the head, and each hangs from where the hair there comes free. They have weight, keep their
length, are stiff where they are held, take their neighbours along, feel the air and lie on the body. What they do in a scene is
one table: for each way round the head and each depth, how far the hair there has turned and gone from where head and chest
alone would take it. A hair looks up its place in that table by where it is at rest, so people, crowds, sculptures and figures
from pictures all read the same one. Standing still in calm air the table is empty."""
from __future__ import annotations

import numpy as np

from studio_cloth.cloth import Cloth, between

WAYS, DOWN = 24, 14                               # strings round the head, and knots down each
RATE, LONG, LEAD, OVER = 60, 120, 120, 24         # looks a second, how many of them one stretch has, how many it begins early, and how many it takes to come over from the one before
SHORT = .07                                       # metres. What hangs less than that stays as it is
ROPE = .06                                        # metres. Strings with nothing beside them that are together no wider than that are one tail, plait or tendril
THICK = .012                                      # metres from the middle of a lock to its side
LATE = .08                                        # seconds. Some locks are where the others were that long ago
STEPS = 16
BEND = .015                                       # how hard a lock is to bend, m^4/s^2. It leaves the head in a bow, as many metres long as the root of this over what pulls at it
RUB = .2                                          # seconds. Hairs rub on each other as a lock bends, so it does not swing for long
TIE, COMB, CALM = 100, 8, 1.5                     # how much strings beside each other go along and how much each goes back to where it was combed, 1/s^2, and how fast its swinging dies away, 1/s
FULL, SOFT = .85, .5                              # how much of the room between two strings is hair, and how much of what is missing it takes back in a look
AIRY = .8                                         # how much thicker a lock gets that flies far from where it was combed, for air comes in
FAST = 5                                          # metres a second
WIDTH = 18                                        # rows of four numbers, as wide as a bone: they lie behind the bones of a figure
MARK = 8888.


def smooth(a, b, x): x = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1); return x*x*(3-2*x)


def way(p, axis):
    """Which way from the head places lie, counted in strings."""
    return np.arctan2(p[..., 0]-axis[0], p[..., 1]-axis[1])*(WAYS/(2*np.pi)) % WAYS


def strung(p, begin, axis, much=1., hold=None):
    """The strings of a head from places all over its hair: `begin` is how high the hair there comes free, `much` how free it is and
    `hold` what carries it, a share for each bone. None if nothing hangs."""
    p, begin, much = np.asarray(p, float), np.broadcast_to(begin, len(p)), np.broadcast_to(much, len(p))
    some = np.flatnonzero((much > .05) & (p[:, 2] < begin)); some = some[::max(1, len(some)//200000)]
    if len(some) < 40: return
    p, begin = p[some], begin[some]; low, top = np.quantile(p[:, 2], .004), np.quantile(begin, .98)
    if top-low < SHORT: return
    step = (top-low)/(DOWN-1); a, d = way(p, axis), np.clip((top-p[:, 2])/step, 0, DOWN-1); i, j = np.floor(a).astype(int), np.minimum(d.astype(int), DOWN-2); u, v = a-i, d-j
    share, at, held = np.zeros((WAYS, DOWN)), np.zeros((WAYS, DOWN, 2)), None if hold is None else np.zeros((WAYS, DOWN, hold.shape[1])); start = np.zeros((2, WAYS))
    for x, wx in ((i, 1-u), (i+1, u)):
        np.add.at(start, (0, x % WAYS), wx*begin); np.add.at(start, (1, x % WAYS), wx)
        for y, wy in ((j, 1-v), (j+1, v)):
            w = wx*wy; np.add.at(share, (x % WAYS, y), w); np.add.at(at, (x % WAYS, y), w[:, None]*p[:, :2])
            if held is not None: np.add.at(held, (x % WAYS, y), w[:, None]*hold[some])
    # A few that strayed are no string. It hangs as far down as there is hair one below the other.
    there = share > .06*np.quantile(share[share > 0], .9); first = np.clip(np.ceil((top-start[0]/np.maximum(start[1], 1e-9))/step-.5), 0, DOWN-1).astype(int); last = first.copy(); runs = {}
    for n in range(WAYS):
        run = np.flatnonzero(there[n]); run = run[run >= first[n]]
        if len(run): cut = np.flatnonzero(np.diff(run) > 1); runs[n] = run[:cut[0]+1] if len(cut) else run; last[n] = runs[n][-1]
    alive = (last-first)*step >= SHORT-step/2
    if not alive.any(): return
    x = np.zeros((WAYS, DOWN, 3)); x[..., 2] = top-step*np.arange(DOWN); x[..., :2] = at/np.maximum(share, 1e-9)[..., None]
    for n in range(WAYS):
        if not alive[n]: continue
        for c in (0, 1): x[n, :, c] = np.interp(np.arange(DOWN), runs[n], x[n, runs[n], c])
        # A string is as smooth as the lock it stands for.
        for _ in range(2): x[n, first[n]+1:last[n], :2] = .5*x[n, first[n]+1:last[n], :2]+.25*(x[n, first[n]:last[n]-1, :2]+x[n, first[n]+2:last[n]+1, :2])
    some_hair = start[1] > .02*start[1].max(); far = np.abs((np.arange(WAYS)[:, None]-np.flatnonzero(alive)+WAYS//2) % WAYS-WAYS//2)
    # Between two strings hair goes with both. Where only short hair is, it stays, and where none is, the next string says how the edge of the curtain moves.
    source = np.where(alive, np.arange(WAYS), np.where(some_hair & (far.min(1) > 0), -1, np.flatnonzero(alive)[far.argmin(1)]))
    if held is None: hold = np.ones((WAYS, DOWN, 1))
    else:
        hold = held/np.maximum(held.sum(2, keepdims=True), 1e-9)
        for n in np.flatnonzero(alive): run = runs[n]; hold[n] = np.stack([np.interp(np.arange(DOWN), run, hold[n, run, b]) for b in range(hold.shape[2])], 1)
    return dict(axis=np.asarray(axis, float)[:2], top=float(top), step=float(step), rest=x, first=first, last=last, alive=alive, source=source, hold=hold)


def rounds(a, b, wide, deep, bone):
    """Capsules that fill a limb which is broader than deep: its two ends, and how far it reaches there to the side and to the front."""
    out = []
    many = 1 if np.max(np.divide(wide, deep)) < 1.15 else 5
    for u in np.linspace(-1, 1, many) if many > 1 else (0.,):
        ends = []
        for p, w, d in zip((a, b), wide, deep):
            far = max(w*w-d*d, 0)/w*u; ends += [p[0]+far, p[1], p[2], d*np.sqrt(max(1-far*far/max(w*w-d*d, 1e-12), 0)) if w > d*1.01 else min(w, d)]
        out.append(ends)
    return np.array(out, float), np.full(len(out), bone)


def fitted(c, bodies):
    """Hair is thick, and a string runs down its middle, so it stays that far off the body. Where it lies closer at rest, each piece of
    the body gives way a little."""
    b = bodies.copy(); x = np.concatenate([c["rest"][n, c["first"][n]:c["last"][n]+1] for n in np.flatnonzero(c["alive"])])
    for k in range(len(b)):
        a, e = b[k, :3], b[k, 4:7]-b[k, :3]; u = np.clip(((x-a) @ e)/max(e @ e, 1e-12), 0, 1); room = (np.linalg.norm(x-a-u[:, None]*e, axis=1)-(b[k, 3]*(1-u)+b[k, 7]*u)).min()
        b[k, [3, 7]] = np.maximum(b[k, [3, 7]]+np.clip(room-.002, -.03, THICK), .01)
    return b


def ropes(c):
    """The strings that hang as one: a tail, a plait or a lone tendril."""
    alive = c["alive"]; out = []
    if alive.all(): return out
    for w in (np.flatnonzero(~alive)[0]+np.arange(WAYS)) % WAYS:
        if alive[w]: out.append([w]) if not alive[w-1] else out[-1].append(w)
    wide = lambda g: max(np.linalg.norm(q[:, None]-q[None], axis=2).max(initial=0) for y in range(DOWN) if len(q := np.array([c["rest"][w, y, :2] for w in g if c["first"][w] <= y <= c["last"][w]]).reshape(-1, 2)))
    return [g for g in out if wide(g) <= ROPE]


def cloth(c, x):
    """The strings as threads: those beside each other pull a little."""
    n = WAYS*DOWN; at = np.arange(n).reshape(WAYS, DOWN); free = np.zeros((WAYS, DOWN), bool)
    for w in np.flatnonzero(c["alive"]): free[w, c["first"][w]+1:c["last"][w]+1] = True
    links, give = [], []
    for w in np.flatnonzero(c["alive"]):
        i = np.arange(c["first"][w], c["last"][w]); links.append(np.c_[at[w, i], at[w, i+1]]); give.append(np.zeros(len(i)))
    for w in range(WAYS):
        i = np.flatnonzero(free[w] & free[(w+1) % WAYS]); links.append(np.c_[at[w, i], at[(w+1) % WAYS, i]]); give.append(np.full(len(i), 1/200.))
    s = Cloth(c["rest"].reshape(-1, 3), np.concatenate(links), freedom=free.ravel(), give=np.concatenate(give), hold=.5*free.ravel(), damping=.05, grip=.02)
    s.p[:] = x; s.rod, s.pairs = rods(c), pairs(c); return s


def rods(c):
    """What bending does to each string in one look: a matrix for how it moves and one for how far it is from where it was combed,
    which give how it moves then. It leaves the head the way it grows, so it never hangs there as from a nail."""
    move, back = np.tile(np.eye(DOWN), (WAYS, 1, 1)), np.zeros((WAYS, DOWN, DOWN))
    for w in np.flatnonzero(c["alive"]):
        n = c["last"][w]-c["first"][w]; D = np.eye(n)-2*np.eye(n, k=-1)+np.eye(n, k=-2)      # the knot it hangs from and the hair above that stay
        K = BEND/c["step"]**4*D.T @ D; M = np.linalg.inv(np.eye(n)+K*(1/RATE**2+RUB/RATE)); own = slice(c["first"][w]+1, c["last"][w]+1); move[w, own, own], back[w, own, own] = M, -M @ K/RATE
    return move.astype("f4"), back.astype("f4")


def beside(x, w, y, v):
    """The nearest place to knots y of strings w on the strings v beside them: from there to them, how far, and between which knots."""
    i, j = np.arange(len(w)), np.clip(y[:, None]+np.arange(-4, 4), 0, DOWN-2); a = x[v[:, None], j]; e = x[v[:, None], j+1]-a; q = x[w, y][:, None]-a
    u = np.clip((q*e).sum(2)/np.maximum((e*e).sum(2), 1e-9), 0, 1); q = q-u[..., None]*e; far = (q*q).sum(2); k = far.argmin(1); return q[i, k], np.sqrt(far[i, k]), j[i, k], u[i, k]


def pairs(c):
    """The knots with a string beside them, which one, and how near that may come."""
    alive, first, last = c["alive"], c["first"], c["last"]
    out = [(w, y, v) for w in np.flatnonzero(alive) for v in [(w+1) % WAYS] if alive[v] for y in range(max(first[w], first[v])+1, min(last[w], last[v])+1)]
    if out: w, y, v = np.array(out).T; return w, y, v, FULL*np.minimum(beside(c["rest"], w, y, v)[1], .03)


def parted(s):
    """Hair fills room. Locks beside each other slide along, and none goes into the next, so all of them never swing into one rope."""
    if s.pairs is None: return
    w, y, v, room = s.pairs; way, far, j, u = beside(s.p.reshape(WAYS, DOWN, 3), w, y, v); on = np.flatnonzero(far < room)
    if not len(on): return
    w, y, v, j, u = w[on], y[on], v[on], j[on], u[on]; d = way[on]*(SOFT/2*(room[on]/np.maximum(far[on], 1e-4)-1))[:, None]      # both give way
    at, much = np.r_[w*DOWN+y, v*DOWN+j, v*DOWN+j+1], np.r_[np.ones(len(on)), u-1, -u]; d = np.concatenate((d, d, d))*much[:, None]
    go = np.stack([np.bincount(at, d[:, k], WAYS*DOWN) for k in range(3)], 1)*(s.freedom > 0)[:, None]; s.p += go; s.v += go*RATE/2


def stirred(x, t, wind):
    """Wind comes in gusts, and not the same everywhere."""
    speed = np.linalg.norm(wind)
    if speed < 1e-3: return np.broadcast_to(wind, x.shape)
    q = x-.6*wind*t; a = np.array([1.7, 2.3, 1.9])*t*(1+.12*speed); X, Y, Z = q.T
    waves = np.stack((np.sin(a[0]+3.1*Y+2*Z)+.6*np.sin(2.1*a[1]+5*X), np.sin(a[1]+2.7*Z+3*X)+.6*np.sin(1.7*a[2]+5*Y), .5*np.sin(a[2]+2.9*X+3*Y)), 1)/1.6
    return wind*(1+.4*waves[:, 1:2])+.28*speed*waves


def ticked(s, x, bodies, wind, push, t, go):
    """One look further. The air carries hair along, more the faster it blows, and hair rubs against hair."""
    # Nobody runs faster than FAST. Who does sits in or on something that keeps the rest of the air off him.
    free = s.freedom > 0; v = s.v[free]; way = go[free].mean(0); off = stirred(s.p[free], t, wind)+way*max(0, 1-FAST/max(np.linalg.norm(way), 1e-9))-v; speed = np.linalg.norm(off, axis=1, keepdims=True)
    v = v+off*(1-np.exp(-(.35+.2*speed)/RATE)); v += (go[free]-v)*(1-np.exp(-CALM/RATE)); s.v[free] = v+push[free]/RATE
    grid = lambda a: a.reshape(WAYS, DOWN, 3)
    move, back = s.rod; u, near = grid(s.p-s.pins), s.freedom.reshape(WAYS, DOWN, 1); tie = sum(np.roll(near, k, 0)*(np.roll(u, k, 0)-u) for k in (1, -1))
    s.v[free] = (go+(move @ (grid(s.v-go)+(TIE/2*tie-COMB*u)/RATE)+back @ u).reshape(-1, 3))[free]
    s.step(t, 1/RATE, pins=x, bodies=bodies, steps=STEPS); parted(s)


def settled(rest, first, last, alive, step, bodies):
    """The push that every knot needs to hang at rest as it was combed, and how it hangs then."""
    c = dict(rest=rest, first=first, last=last, alive=alive, step=step); x = rest.reshape(-1, 3).astype("f4"); s = cloth(c, x); b = bodies.astype("f4"); push, none = np.zeros_like(x), np.zeros(3)
    for r in range(60):
        for _ in range(6): ticked(s, x, b, none, push, 0., np.zeros_like(x)); s.v *= .8
        # Only aside: a string that is held up as well weighs nothing and falls over at the first touch.
        push += 8*(x-s.p)*np.float32([1, 1, 0]); size = np.linalg.norm(push, axis=1, keepdims=True); push *= np.minimum(1, 4/np.maximum(size, 1e-9))
    for _ in range(60): ticked(s, x, b, none, push, 0., np.zeros_like(x)); s.v *= .9
    return push.reshape(rest.shape), s.p.reshape(rest.shape).copy()


def ready(c, bodies, bone):
    """The curtain with the body it may lie on: capsules at rest and the bone that carries each."""
    b = fitted(c, bodies); push, hang = settled(c["rest"], c["first"], c["last"], c["alive"], c["step"], b)
    return dict(c, bodies=b, bone=np.asarray(bone, int), push=push, hang=hang.astype(float), spread=spread(c),
                ropes=list(range(WAYS)) if c.get("bound") else [w for g in ropes(c) for w in g])      # where all of it is locs or small plaits, none may open


def carried(c, x, M, turn=False):
    """Where bones alone take the knots, or only which way with `turn`. M is a place and a turn for each bone, (..., bones, 3, 4)."""
    out = np.einsum("wdb,...bij,wdj->...wdi", c["hold"], M[..., :3], x)
    return out if turn else out+np.einsum("wdb,...bi->...wdi", c["hold"], M[..., 3])


def placed(b, bone, M):
    out = np.empty((len(M), len(b), 8)); out[..., [3, 7]] = b[:, [3, 7]]
    for k in (0, 4): out[..., k:k+3] = np.einsum("fnij,nj->fni", M[:, bone][..., :3], b[:, k:k+3])+M[:, bone][..., 3]
    return out


def before(M, many):
    """Whoever moves when a scene begins was already on his way: as many looks before the first, at the pace and the turn he has there.
    Who only sets out then stood a moment earlier."""
    def pace(i):
        # A head looks round long before the body goes along, so what turns least tells.
        turn = M[i+2, :, :, :3] @ M[i, :, :, :3].swapaxes(1, 2); yaw = np.arctan2(turn[:, 1, 0]-turn[:, 0, 1], turn[:, 0, 0]+turn[:, 1, 1])/2
        return np.r_[yaw[np.abs(yaw).argmin()], (M[i+2, 0, :2, 3]-M[i, 0, :2, 3])/2, 0]
    now, soon = pace(0), pace(6); k = -np.arange(many, 0, -1)
    if np.linalg.norm(now[1:])*RATE > 40 or abs(now[0])*RATE > 40: now = now*0
    def way(v, u):
        gain = (np.linalg.norm(u)-np.linalg.norm(v))/max(np.linalg.norm(v), 1e-9)/6*smooth(.3, .6, np.linalg.norm(u-v)/max(np.linalg.norm(v), 1e-9)); gain = max(gain, 0)
        share = np.maximum(0, 1+gain*np.arange(-many+.5, 0)); return -np.cumsum(share[::-1])[::-1, None]*v
    yaw, go = way(now[:1], soon[:1])[:, 0], way(now[1:], soon[1:]); a = M[0, 0]
    c, s, o = np.cos(yaw), np.sin(yaw), k*0.; R = np.moveaxis(np.array([[c, -s, o], [s, c, o], [o, o, o+1]]), 2, 0)
    out = R[:, None] @ M[:1]; out[..., 3] += (a[:, 3]-R @ a[:, 3]+go)[:, None]; return out


def cuts_at(points,frames,seconds,going=None,lead=0):
    """A jump in the chest frame, in the coordinates the cloth is falling in."""
    speed = np.diff(points,axis=0)/seconds[:,None]
    # Fast travel in a car or in flight continues on at least one side of a key.
    change = np.linalg.norm(np.diff(speed,axis=0),axis=1)
    jump = np.linalg.norm(speed,axis=1)>15
    jump[1:] &= change>15
    jump[:-1] &= change>15
    turn = frames[1:]@frames[:-1].transpose(0,2,1)
    angle = np.arccos(((turn.trace(axis1=1,axis2=2)-1)*.5).clip(-1,1))
    # At 30 keys/s a quarter turn in one key is already 7.5 turns/s.
    jump |= angle>6*2*np.pi*seconds
    if going is not None: points = points-going
    return {i+lead:(turn[i],points[i+1]-turn[i]@points[i]) for i in np.flatnonzero(jump)}


def jumps(M, rate):
    """Where a script puts somebody elsewhere from one look to the next. Hair comes along then and is not thrown."""
    return cuts_at(M[:, 0, :, 3], M[:, 0, :, :3], np.full(len(M)-1, 1/rate))


def doubled(M):
    """Twice as many looks, each new one on a smooth way between two."""
    cut = np.zeros(len(M)-1, bool); cut[[i for i in jumps(M, RATE/2)]] = True
    a, b = np.concatenate((2*M[:1]-M[1:2], M[:-2])), np.concatenate((M[2:], 2*M[-1:]-M[-2:-1])); before, after = np.r_[False, cut[:-1]], np.r_[cut[1:], False]
    a[before], b[after] = (2*M[:-1]-M[1:])[before], (2*M[1:]-M[:-1])[after]; mid = (9*(M[:-1]+M[1:])-a-b)/16; mid[cut] = M[:-1][cut]
    U, _, V = np.linalg.svd(mid[..., :3]); mid[..., :3] = U @ V; out = np.empty((2*len(M)-1, *M.shape[1:])); out[::2], out[1::2] = M, mid; return out


def stretch(c, M, N, wind, first):
    """The strings at every look of a stretch, in metres of the scene. M is where the bones are that hold the hair, N those of the body, wind the air at each."""
    at = M[0, 0, :, 3].copy(); M, N = M.copy(), N.copy(); M[..., 3] -= at; N[..., 3] -= at
    x, push, bodies = carried(c, c["hang"], M).reshape(len(M), -1, 3).astype("f4"), carried(c, c["push"], M, True).reshape(len(M), -1, 3).astype("f4"), placed(c["bodies"], c["bone"], N).astype("f4")
    cut = jumps(M, RATE); s = cloth(c, x[0]); s.pins, s.bodies = x[0], bodies[0]; out = np.empty_like(x); out[0] = x[0]; s.v[:] = (x[1]-x[0])*RATE*(0 not in cut)
    for i in range(1, len(x)):
        if i-1 in cut:
            R, r = cut[i-1]; s.p[:], s.v[:], s.pins, s.bodies = s.p @ R.T+r, s.v @ R.T, x[i], bodies[i]; ticked(s, x[i], bodies[i], wind[i], push[i], (first+i)/RATE, s.v); out[i] = s.p; continue
        ticked(s, x[i], bodies[i], wind[i], push[i], (first+i)/RATE, (x[i]-x[i-1])*RATE); out[i] = s.p
    return out.reshape(len(x), WAYS, DOWN, 3)+at


def flown(c, k, sample, off=False):
    """One stretch, as the hair lies seen from the head. sample(looks) gives M, N and the wind at those looks, all from 0 up. With `off` only how far it is `apart`."""
    first = k*LONG-LEAD; looks = np.arange(max(0, first), (k+1)*LONG+OVER+2); M, N, wind = sample(looks)
    if first < 0: both = before(np.concatenate((M, N), 1), -first); M, N, wind = np.concatenate((both[:, :M.shape[1]], M)), np.concatenate((both[:, M.shape[1]:], N)), np.concatenate((np.repeat(wind[:1], -first, 0), wind))
    M, x = M[LEAD-3:], stretch(c, M, N, wind, first)[LEAD-3:]; x = seen(x, M); return apart(c, x, M) if off else x.astype("f4")


def seen(x, M):
    """Strings as the head has them before it."""
    return np.einsum("fji,fwdj->fwdi", M[:, 0, :, :3], x-M[:, 0, None, None, :, 3])


def apart(c, x, M):
    """How far strings, seen from the head, are from where head and chest alone take them. That holds as well when the head looks elsewhere."""
    H = M[:, 0]; R = np.einsum("fji,fbjk->fbik", H[:, :, :3], M[..., :3]); T = np.einsum("fji,fbj->fbi", H[:, :, :3], M[..., 3]-H[:, None, :, 3])
    return (x-carried(c, c["hang"], np.concatenate((R, T[..., None]), 3))).astype("f4")


def between_turns(M, x, closed=False):
    """Where bones are at moments x, counted in the poses M of an even row. A closed one begins again where it ends."""
    x = np.asarray(x, float); i = np.floor(x).astype(int); u = (x-i)[:, None, None, None]; at = lambda k: M[(i+k) % len(M) if closed else np.clip(i+k, 0, len(M)-1)]
    a, b, d, e = map(at, (-1, 0, 1, 2)); out = b+.5*u*(d-a+u*(2*a-5*b+4*d-e+u*(3*(b-d)+e-a)))
    U, _, V = np.linalg.svd(out[..., :3]); out[..., :3] = U @ V; return out


def hangs(t, run):
    """The strings at a time, seen from the head. run(k) gives a stretch. Each comes over from the one before, so any of them can be made without the rest."""
    at = max(t, 0)*RATE; k = int(at//LONG); look = lambda k: between(run(k), at-k*LONG+3).astype(float); x = look(k); u = (at-k*LONG)/OVER
    return x if not k or u >= 1 else x+(look(k-1)-x)*(1-float(smooth(0, 1, u)))


def spread(c):
    """Which knots say what the hair at each place of the table does: a share of every knot for each place."""
    at = np.arange(WAYS*DOWN).reshape(WAYS, DOWN); W = np.zeros((WAYS, DOWN, WAYS*DOWN), "f4"); alive, first, last = c["alive"], c["first"], c["last"]
    for w in np.flatnonzero(alive):
        for y in range(first[w]+1, DOWN):
            if y <= last[w]: W[w, y, at[w, y]] = 1; continue
            # Hair that reaches further down than the string beside it belongs to one that does as well.
            by = next((q for d in (1, 2, 3) if (q := [k for k in ((w-d) % WAYS, (w+d) % WAYS) if alive[k] and last[k] >= y])), [w]); u = min(1, (y-last[w])/2)
            W[w, y, at[w, last[w]]] += 1-u
            for k in by: W[w, y, at[k, min(y, last[k])]] += u/len(by)
    for g in ropes(c): W[g] = W[g].mean(0)                             # and hair that is tied moves as one
    s = c["source"]; return np.where((s < 0)[:, None, None], 0, W[s]).reshape(-1, WAYS*DOWN)


def table(c, x, base):
    """How far each knot at x has gone from `base`, as a turn and a shift that also hold for the hair round it."""
    w, y = np.arange(WAYS)[:, None], np.arange(DOWN); lo, hi = np.maximum(y-1, c["first"][:, None]), np.minimum(y+1, c["last"][:, None])
    u, v = (d/np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-9) for d in (p[w, hi]-p[w, np.minimum(lo, DOWN-1)] for p in (base, x)))
    # The least turn that takes one way to the other.
    m, cos = np.cross(u, v), (u*v).sum(2); K = np.zeros((WAYS, DOWN, 3, 3)); K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -m[..., 2], m[..., 1], -m[..., 0]; K -= K.swapaxes(2, 3); A = K+K @ K/np.maximum(1+cos, .05)[..., None, None]
    air = AIRY*smooth(.04, .3, np.linalg.norm(x-base, axis=2)); air[c["ropes"]] = 0; A = A+air[..., None, None]*((A+np.eye(3)) @ (np.eye(3)-u[..., None]*u[..., None, :]))
    return (c["spread"] @ np.concatenate((A, (x-base-np.einsum("wdij,wdj->wdi", A, base))[..., None]), 3).reshape(WAYS*DOWN, 12)).reshape(WAYS, DOWN, 3, 4)


def told(c, x, was, base):
    """The curtain as the GPU reads it: with the strings at x, some locks still where they `was`, and `base` where head and chest alone take them."""
    now, ago = table(c, x, base), table(c, was, base); one = np.isin(c["source"], c["ropes"]); ago[one] = now[one]
    out = packed(c, now, ago); both = np.stack((x, was))[:, c["alive"]].reshape(-1, 3); out[0, 2, :3], out[0, 3, :3] = both.min(0), both.max(0); return out


def packed(c, now, ago):
    """Both tables as the GPU reads them, coreFlow in Core.metal: five knots in the width of a bone. Its last rows stay empty, for
    behind the bones of a figure this must not look like one, and at the very end they say how much of it there is."""
    cells = np.concatenate((now, ago)).reshape(-1, 12); rows = -(-len(cells)//5); out = np.zeros((rows+1, WIDTH, 4), "f4"); full = np.zeros((rows*5, 12), "f4"); full[:len(cells)] = cells
    out[1:, :15] = full.reshape(rows, 15, 4); out[0, 0] = *c["axis"], c["top"], 1/c["step"]; out[0, 1, 1:3] = WAYS, DOWN; out[-1, 16] = MARK, rows+1, c.get("only", -1)+1, 0; return out


def moved(rows, rest, own, much, at, n=None):
    """coreFlow in Core.metal: where hair at `rest` goes that head and chest took to `at`, and which way it looks."""
    x0, y0, top, scale = rows[0, 0]; ways, down = rows[0, 1, 1:3].astype(int); cells = rows[1:, :15].reshape(-1, 3, 4)
    a = np.arctan2(rest[:, 0]-x0, rest[:, 1]-y0)*np.float32(ways/(2*np.pi)); d = (top-rest[:, 2])*scale; M = 0; own, much = (np.broadcast_to(np.asarray(v, "f4"), len(rest)) for v in (own, much))
    near = [np.rint(v).astype(int) for v in (a, d)]; share = [np.stack((.5*(.5-f)**2, .75-f*f, .5*(.5+f)**2)) for f in (v-i for v, i in zip((a, d), near))]
    for i in range(3):
        for j in range(3):
            cell = (near[0]+i-1) % ways*down+np.clip(near[1]+j-1, 0, down-1); w = share[0][i]*share[1][j]*much
            M = M+(w*(1-own))[:, None, None]*cells[cell]+(w*own)[:, None, None]*cells[cell+ways*down]
    out = (at+np.einsum("nij,nj->ni", M[:, :, :3], at)+M[:, :, 3]).astype("f4")
    return out if n is None else (out, n+np.einsum("nij,nj->ni", M[:, :, :3], n).astype("f4"))


def strayed(rows):
    """The corners of a box round all the hair the curtain has taken along."""
    lo, hi = rows[0, 2, :3]-.12, rows[0, 3, :3]+.12; return np.where(np.arange(8)[:, None] & [1, 2, 4], lo, hi)


def ending(bones):
    """The rows of a curtain behind the bones of a figure, if there are any."""
    if bones[-1, 16, 0] == MARK: return bones[-int(bones[-1, 16, 1]):]


def rows(c, t, M, run):
    """As Hair.rows, without a skeleton: M is the current carrier pose, run(k) returns flown(c, k, sample)."""
    head = M[0]
    def world(x): return x @ head[:, :3].T + head[:, 3]
    x = world(hangs(t, run))
    was = world(hangs(max(0, t-LATE), run))
    return told(c, x, was, carried(c, c["hang"], M))
