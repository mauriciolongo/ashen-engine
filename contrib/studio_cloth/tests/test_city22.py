"""City 2.2 regressions and the native exception boundary on Windows."""
from copy import copy
import ctypes as ct
import unittest
import numpy as np

from studio_cloth import cloth, fabrics


class City22(unittest.TestCase):
    def test_constructor_inputs_and_copies_are_private(self):
        points, quads = cloth.sheet(.2, .2, 3, 3)
        spec = fabrics.fabric('cotton', points, cloth.triangles(quads))
        hold = np.arange(len(points), dtype='f4')
        a = cloth.Cloth(points, **spec, hold=hold, skin=spec['faces'])
        for k, source in [('links', 'links'), ('faces', 'faces'), ('skin', 'faces'),
                          ('hinges', 'hinges'), ('bend', 'hinge_give')]:
            self.assertFalse(np.shares_memory(getattr(a, k), spec[source]))
        self.assertFalse(np.shares_memory(a.hold, hold))
        other = copy(a)
        for k, data in vars(a).items():
            if isinstance(data, np.ndarray):
                self.assertFalse(np.shares_memory(data, getattr(other, k)), k)
        self.assertIsNot(a._lock, other._lock)
        self.assertIsNot(a._kept, other._kept)

    def test_sheet_serializes_step_and_forget(self):
        p, q = cloth.sheet(.1, .1, 3, 3)
        c = cloth.Cloth(p, [], faces=cloth.triangles(q), apart=.003)
        step = c._step
        def checked(*args):
            self.assertTrue(c._lock.locked())
            return step(*args)
        c._step = checked
        c.step(0, 1/60)
        slot = c._kept
        self.assertIsNotNone(slot[0])
        c.forget()
        self.assertIsNone(slot[0])
        c.forget()
        c.step(1/60, 1/60)
        self.assertIs(c._kept, slot)
        self.assertIsNotNone(slot[0])

    def test_velocity_change_at_sleep_boundary_survives(self):
        c = cloth.Cloth([[0, 0, 0]], [], floor=0)
        for i in range(4):
            c.step(i/8, 1/8, sleep=.001)
        self.assertEqual(c.calm, .5)
        self.assertNotEqual(c.steps, 0)
        c.v[0, 2] = 1
        c.step(.5, .01, sleep=.001)
        self.assertGreater(c.p[0, 2], .005)

    def test_record_simulates_intervals_not_samples(self):
        for settling in (0, .1):
            for seconds in (0, .12):
                with self.subTest(settle=settling, seconds=seconds):
                    c = cloth.Cloth([[0, 0, 1]], [])
                    control = copy(c)
                    pose = c.record(seconds, settle=settling, rate=10)
                    if settling:
                        control.step(-.1, .1)
                    np.testing.assert_array_equal(pose(0), control.p)
                    if seconds:
                        for i in range(2):
                            control.step(i*.06, .06)
                    np.testing.assert_array_equal(pose(seconds), control.p)
                    np.testing.assert_array_equal(c.v, control.v)

    def test_masks_can_be_grids(self):
        p, q = cloth.sheet(.1, .1, 3, 3)
        band = np.arange(9).reshape(3, 3) < 3
        spec = fabrics.fabric('denim', p, cloth.triangles(q), fixed=band)
        np.testing.assert_array_equal(spec['freedom'] == 0, band.ravel())
        with self.assertRaises(ValueError):
            fabrics.fabric('denim', p, cloth.triangles(q), fixed=band[:2])
        _, snug = cloth.rib([[0, 1], [3, 4]], [0, 0], band)
        np.testing.assert_allclose(snug, [.9, 1])

    def test_exception_is_caught_and_consumed(self):
        lib = cloth.library()
        self.assertEqual(lib.ashen_failed(), 0)
        # Exceed vector<V>::max_size(), forcing length_error before allocation or buffer access.
        huge = cloth._Step(particles=ct.c_size_t(-1).value, seconds=.01, steps=1)
        with self.assertRaises(MemoryError):
            lib.ashen_cloth(ct.byref(huge))
        self.assertEqual(lib.ashen_failed(), 0)
        c = cloth.Cloth([[0, 0, 0]], [])
        self.assertLess(c.step(0, .01)[0, 2], 0)
