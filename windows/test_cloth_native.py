"""Use the actual Studio garment planner as well as the sheet solver on Windows."""
import ctypes as ct
import os
from unittest.mock import patch
import unittest

import numpy as np

import cloth_native
from studio import cloth
from studio.cast import drape


class NativeCloth(unittest.TestCase):
    def test_garment_falls_and_replays(self):
        # A 5 x 5 panel in free fall, no contacts. This exercises Fall, not Cloth.step.
        p, _ = cloth.sheet(.12, .12, 5, 5)
        p[:, 2] += 1
        panel = (p.reshape(5, 5, 3), np.full((5, 4), .03), np.full((4, 5), .03), np.zeros((5, 5, 2)))
        body = np.zeros((2, 1, 2, 4), 'f4')
        skin = body, np.full((1, 8), -1), np.full((2, len(p)), -1)
        home = np.zeros((2, len(p), 4), 'f4')
        home[..., :3] = p
        def run():
            return drape.settle([panel], [], home, {}, skin, np.arange(3)/30, [0, 0], rest=.1, keep=False)[0]
        film = run()
        self.assertEqual(film.shape, (2, 25, 3))
        self.assertTrue(np.isfinite(film).all())
        self.assertTrue(np.all(film[0, :, 2] < p[:, 2] - .01))
        self.assertTrue(np.all(film[1, :, 2] < film[0, :, 2]))
        np.testing.assert_array_equal(run(), film)

    def test_failed_step_does_not_poison_next_call(self):
        # A vector length above max_size rejects immediately, before any pointer access.
        step = cloth._Step(particles=ct.c_size_t(-1).value, seconds=.01, steps=1)
        with self.assertRaises(MemoryError):
            cloth._native(False)(ct.byref(step))
        c = cloth.Cloth([[0, 0, 1]], [])
        self.assertLess(c.step(0, .01)[0, 2], 1)

    def test_explicit_path_required(self):
        with patch.dict(os.environ, ASHEN_CLOTH_DLL='studio_cloth.dll'):
            with self.assertRaisesRegex(RuntimeError, 'ASHEN_CLOTH_DLL'):
                cloth_native.library.__wrapped__()
