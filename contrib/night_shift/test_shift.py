# SPDX-License-Identifier: Apache-2.0
"""Fast independent checks. Add --gpu to exercise GL without the full set."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
from bank import banks
from direction import FRAMES, shutter, lens

GPU = '--gpu' in sys.argv
if GPU:
    sys.argv.remove('--gpu')


class DirectionTests(unittest.TestCase):
    def test_all_samples(self):
        schedule = [s for k in range(FRAMES) for s in shutter(k)]
        self.assertEqual([i for _, i in schedule], list(range(642)))
        self.assertTrue(np.all(np.diff([t for t, _ in schedule]) > 0))
        for k in (-1, FRAMES):
            with self.assertRaises(ValueError):
                shutter(k)

    def test_focus_moves_while_camera_holds(self):
        a, b = lens(6.2), lens(8.25)
        np.testing.assert_array_equal(a[0].matrix(16/9), b[0].matrix(16/9))
        self.assertGreater(b[1], a[1])


class GeometryTests(unittest.TestCase):
    def test_invalid_bank(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'test.bin'
            for bad in (bytes(43), bytes(44)+b'x', bytes(32)+bytes([1])+bytes(11)):
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    list(banks(path, [(1, 3)]))


@unittest.skipUnless(GPU, 'add --gpu to enable')
class DeliveryTests(unittest.TestCase):
    def test_every_sum_and_ring_order(self):
        from ashen_core import Renderer
        from ashen_core.delivery import Resolve, Downloads
        width, height = 683, 17
        rng = np.random.default_rng(47)
        with Renderer(width, height, samples=1, shadow_size=64) as r:
            ctx, keep, display = r.ctx, r._keep, r.resolved
            display.use()
            src = keep(ctx.texture((width, height), 4))
            fb = keep(ctx.framebuffer([src]))
            avg = Resolve(ctx, display, keep)
            pipe = Downloads(ctx, display, keep)
            expected = []
            seen = []
            with self.assertRaises(ValueError):
                avg.finish()
            for n in range(1, 9):
                total = np.zeros((height, width, 3), 'f4')
                for i in range(n):
                    pixels = rng.integers(256, size=(height, width, 4), dtype='u1')
                    pixels[:4, :, :3] = np.clip(np.arange(4*width).reshape(4, width, 1)-255*i, 0, 255)
                    src.write(pixels.tobytes())
                    ctx.copy_framebuffer(display, fb)
                    total += pixels[::-1, :, :3]
                    avg.add()
                if n == 8:
                    with self.assertRaises(ValueError):
                        avg.add()
                avg.finish()
                expected.append(np.rint(total/n).astype('u1'))
                result = pipe.submit(n)
                if result is not None:
                    seen.append(result)
            while pipe.busy:
                seen.append(pipe.collect())
            self.assertEqual([k for k, _ in seen], list(range(1, 9)))
            for (_, image), correct in zip(seen, expected):
                np.testing.assert_array_equal(image, correct)
            self.assertEqual(ctx.error, 'GL_NO_ERROR')


if __name__ == '__main__':
    unittest.main()
