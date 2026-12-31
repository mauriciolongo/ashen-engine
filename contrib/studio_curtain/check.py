# SPDX-License-Identifier: Apache-2.0
"""Run standalone checks, optionally comparing with the pinned Studio source in memory."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType
import unittest

import numpy as np

if __name__ == '__main__':
    if len(sys.argv) not in (2, 3, 4):
        sys.exit('Usage: check.py DLL [CITY22 [CONTRIB]]')
    sys.path[:0] = [str(Path(__file__).resolve().parent.parent), *sys.argv[3:]]

from studio_cloth import cloth
import studio_curtain as port
from studio_curtain.example import fringe, sample


def reference(root):
    """Use Studio's actual Cloth class, curtain and cut detector, without starting its scheduler."""
    def source(name, digest):
        text = (root/'mac/studio'/name).read_text(encoding='utf8')
        if sha256(text.encode()).hexdigest() != digest:
            raise ValueError(f'Expected Studio City 2.2 (66d818d) source: {name}')
        return text

    cloth_py = source('cloth.py', 'ee56bf4456740ba51b0271757d58ff0cb0dd7380bc0eaa3e919c710acef0e3c4')
    drape_py = source('cast/drape.py', '6627a234e547f6c298567c7ca9937fc168e518c05998aa7ce9a6c870e3137ba1')
    curtain_py = source('curtain.py', '679f00f0d379c6040ce440a2714c2352005d3c154c97b0ffa30bc60b37fa2eae')
    # Remove imports into Studio's renderer, cache and platform modules only.
    def isolated(text):
        return '\n'.join(line for line in text.splitlines()
                         if not line.lstrip().startswith(('from .', 'from scipy ', 'from ashen_core ')))

    solver = ModuleType('studio22_cloth')
    solver.__file__ = str(root/'mac/studio/cloth.py')
    exec(compile(isolated(cloth_py), solver.__file__, 'exec'), vars(solver))
    # Get an independent ctypes function descriptor for Studio's own _Step type.
    lib = cloth.library()
    step = lib['ashen_cloth']
    step.argtypes, step.restype = [ct.POINTER(solver._Step)], None
    step.errcheck = lib.ashen_cloth.errcheck
    solver._native = lambda touch: step
    solver.library = cloth.library
    solver.Problem = ValueError
    studio = ModuleType('studio22_curtain')
    studio.np, studio.Cloth, studio.between = np, solver.Cloth, solver.between
    studio.once = lambda fn, *args: fn(*args)
    exec(drape_py[drape_py.index('def cuts_at('):drape_py.index('def settle(')], vars(studio))
    exec(compile(isolated(curtain_py), str(root/'mac/studio/curtain.py'), 'exec'), vars(studio))
    return studio


def prepare(api):
    grid = api.strung(fringe(), 0., (0., 0.))
    return api.ready(grid, np.array([[0., 0., 0., .085, 0., 0., -.30, .085]]), [0])


class Mechanics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = prepare(port)

    def test_short_and_sparse(self):
        p = fringe()
        self.assertIsNone(port.strung(p*.1, 0., (0., 0.)))
        self.assertIsNone(port.strung(p[-39:], 0., (0., 0.)))
        tail = port.strung(p[(p[:, 1] > 0) & (abs(p[:, 0]) < .012)], 0., (0., 0.))
        self.assertEqual(len(port.ropes(tail)), 1)
        self.assertLess(tail['alive'].sum(), port.WAYS)

    def test_pins_wind_and_capsule(self):
        M, N, wind = sample(np.arange(40))
        windy = port.stretch(self.c, M, N, wind, 0)
        calm = port.stretch(self.c, M, N, wind*0, 0)
        self.assertTrue(np.isfinite(windy).all())
        self.assertEqual(windy.shape, (40, 24, 14, 3))
        np.testing.assert_allclose(windy[:, :, 0], port.carried(self.c, self.c['hang'], M)[:, :, 0], atol=1e-6)
        self.assertGreater(np.linalg.norm(windy[-1, :, -1]-calm[-1, :, -1], axis=1).mean(), .01)
        # The capsule actually changes the solve, not just its metadata.
        bare = dict(self.c, bodies=np.empty((0, 8)), bone=np.empty(0, int))
        self.assertGreater(np.max(abs(windy-port.stretch(bare, M, N, wind, 0))), .005)

    def test_cut_and_table(self):
        M, _, _ = sample(np.arange(8))
        M[4:, :, 0, 3] += 3
        self.assertEqual(list(port.jumps(M, 60)), [3])
        h = self.c['hang']
        rows = port.told(self.c, h, h, h)
        p = fringe().astype('f4')
        np.testing.assert_array_equal(port.moved(rows, p, .4, 1., p), p)
        np.testing.assert_array_equal(port.ending(rows), rows)


class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not city:
            raise unittest.SkipTest('Supply a Studio City 2.2 checkout to compare')
        cls.ref = reference(Path(city))
        cls.a, cls.b = prepare(port), prepare(cls.ref)

    def test_settle_and_cut(self):
        self.assertEqual(self.a.keys(), self.b.keys())
        for name in self.a:
            np.testing.assert_array_equal(self.a[name], self.b[name], err_msg=name)
        M, _, wind = sample(np.arange(40))
        M[20:, :, 0, 3] += 1.
        M[20:, 0, :2, :2] = [[0., -1.], [1., 0.]]
        np.testing.assert_array_equal(port.doubled(M), self.ref.doubled(M))
        np.testing.assert_array_equal(port.stretch(self.a, M, M, wind, 0), self.ref.stretch(self.b, M, M, wind, 0))

    def test_two_carriers_and_bound_tail(self):
        p = fringe()
        p = p[(p[:, 1] > 0) & (abs(p[:, 0]) < .012)]
        u = -p[:, 2]/.36
        M, _, air = sample(np.arange(18))
        M = np.repeat(M, 2, axis=1)
        M[:, 1, 0, 3] *= -.4
        def solve(api):
            c = api.strung(p, 0., (0., 0.), hold=np.column_stack((1-u, u)))
            c['bound'] = True
            c = api.ready(c, np.empty((0, 8)), [])
            x = api.stretch(c, M, M, air, 0)
            return api.told(c, x[-1], x[0], api.carried(c, c['hang'], M[-1]))
        rows = solve(port)
        np.testing.assert_array_equal(rows, solve(self.ref))
        np.testing.assert_array_equal(port.moved(rows, p, 0., 1., p), port.moved(rows, p, 1., 1., p))

    def test_playback_and_points(self):
        runs = {k: port.flown(self.a, k, sample) for k in (0, 1)}
        expected = {k: self.ref.flown(self.b, k, sample) for k in (0, 1)}
        for k in runs:
            np.testing.assert_array_equal(runs[k], expected[k])
        # Supply completed runs to the real Hair.rows instead of scheduling a rig.
        hair = self.ref.Hair(dict(self.b, own=np.array([0])), None)
        hair.runs[(json.dumps([None]*3), None, None, None)] = expected
        t = 2.125  # inside the crossfade, at a fractional frame
        M = sample(np.array([60*t]))[0][0]
        rows = port.rows(self.a, t, M, runs.__getitem__)
        reference_rows = hair.rows(t, M[..., :3], M[..., 3], None, None, None, None, None, None)
        np.testing.assert_array_equal(rows, reference_rows)
        p = fringe()
        args = p, .37, np.clip(-p[:, 2]/.08, 0, 1), p+M[0, :, 3], np.tile([1., 0., 0.], (len(p), 1))
        for actual, target in zip(port.moved(rows, *args), self.ref.moved(reference_rows, *args)):
            self.assertTrue(np.isfinite(actual).all())
            np.testing.assert_array_equal(actual, target)


if __name__ == '__main__':
    cloth.load(sys.argv[1])
    city = sys.argv[2] if len(sys.argv) > 2 else None
    unittest.main(argv=sys.argv[:1], verbosity=2)
