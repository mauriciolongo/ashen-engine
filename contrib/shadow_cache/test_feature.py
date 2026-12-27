# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
from ashen_core.shadow_cache import ShadowState


class ShadowTests(unittest.TestCase):
    def test_membership_light_motion_and_failure(self):
        state = ShadowState()
        light = np.eye(4)
        ids = np.array([0])
        models = np.tile(light, (2, 1, 1))
        def update(action=lambda: None):
            return state.ensure(light, ids, models, action)
        self.assertTrue(update())
        models[1, 0, 3] += 1
        self.assertFalse(update())
        models[0, 2, 3] -= 1
        self.assertTrue(update())
        light[0, 3] += 1
        self.assertTrue(update())
        ids[0] = 1
        self.assertTrue(update())
        light[0, 3] += 1
        with self.assertRaises(ZeroDivisionError):
            update(lambda: 1/0)
        light[0, 3] -= 1
        self.assertTrue(update())
        state.invalidate()
        self.assertTrue(update())


if __name__ == '__main__':
    unittest.main()
