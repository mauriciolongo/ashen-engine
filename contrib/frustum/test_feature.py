# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
import itertools
from ashen_core import Camera
from ashen_core.frustum import visible


class FrustumTests(unittest.TestCase):
    def test_bounds_against_corners(self):
        rng = np.random.default_rng(21)
        n = 2000
        models = np.tile(np.eye(4), (n, 1, 1))
        models[:, :3] = rng.normal(size=(n, 3, 4))
        centers = rng.normal(size=(n, 3))
        extents = rng.random((n, 3))
        vp = Camera.orbit((0,0,0), 2, 43, 12).matrix(16/9)
        corners = np.array(list(itertools.product((-1., 1.), repeat=3)))
        xyz = centers[:, None] + corners*extents[:, None]
        world = np.concatenate((xyz, np.ones((n, 8, 1))), axis=2)
        clip = world @ (vp @ models).transpose(0, 2, 1)
        outside = np.any(np.all(abs(clip[:, :, :3]) > clip[:, :, 3:], axis=1), axis=1)
        # A single plane, not merely eight individually invisible corners, must exclude a box.
        xyz, w = clip[:, :, :3], clip[:, :, 3:]
        reject = np.any(np.all(xyz > w, axis=1) | np.all(xyz < -w, axis=1), axis=1)
        kept = visible(vp, models, centers, extents)
        self.assertTrue(np.all(kept | reject))
        self.assertTrue(np.any(~kept) and np.any(kept) and np.any(outside & kept))

    def test_clip_edges(self):
        models = np.tile(np.eye(4), (4, 1, 1))
        centers = np.array([[1.5, 0, 0], [1.501, 0, 0], [0, 0, -1.5], [0, 0, 2.]])
        np.testing.assert_array_equal(visible(np.eye(4), models, centers, np.full((4, 3), .5)),
                                      [True, False, True, False])


if __name__ == '__main__':
    unittest.main()
