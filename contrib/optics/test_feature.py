# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
from ashen_core import Renderer
from ashen_core.optics import Optics


class LensTests(unittest.TestCase):
    def test_depth_and_focus(self):
        with Renderer(160, 96, shadow_size=64, samples=1) as r:
            lens = Optics(r, 4)
            lens.buffer.use()
            lens.buffer.clear(.03, .08, .1, 4.)
            lens.buffer.clear(3., 1., .1, .5, viewport=(0, 0, 80, 96))
            def image(focus):
                lens.finish(45, focus, .03)
                return r.resolved.read()
            before = image(.5)
            self.assertNotEqual(before, image(4.))
            self.assertEqual(before, image(.5))
            with self.assertRaises(ValueError):
                image(0)
            self.assertEqual(r.ctx.error, 'GL_NO_ERROR')


if __name__ == '__main__':
    unittest.main()
