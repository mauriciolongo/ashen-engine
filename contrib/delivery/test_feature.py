# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
class DeliveryTests(unittest.TestCase):
    def test_every_sum_and_ring_order(self):
        for mode in ('even', 'up'):
            with self.subTest(mode=mode):
                self.verify(mode)

    def verify(self, mode):
        from ashen_core import Renderer
        from ashen_core.delivery import Resolve, Downloads
        width, height = 683, 17
        rng = np.random.default_rng(47)
        with Renderer(width, height, samples=1, shadow_size=64) as r:
            ctx, keep, display = r.ctx, r._keep, r.resolved
            display.use()
            src = keep(ctx.texture((width, height), 4))
            fb = keep(ctx.framebuffer([src]))
            avg = Resolve(ctx, display, keep, rounding=mode)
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
                expected.append((np.rint(total/n) if mode == 'even' else total/n+.5).astype('u1'))
                result = pipe.submit(n)
                if result is not None:
                    seen.append(result)
            while pipe.busy:
                seen.append(pipe.collect())
            self.assertEqual([k for k, _ in seen], list(range(1, 9)))
            for (_, image), correct in zip(seen, expected):
                np.testing.assert_array_equal(image, correct)
            self.assertEqual(ctx.error, 'GL_NO_ERROR')



    def test_ordered(self):
        import tempfile
        from ashen_core import Renderer
        from ashen_core.ordered_v1 import render, Sample
        class Pack:
            version = 1
            prepare = ()
            def __init__(self):
                self.stages = (self.draw,)
            def bind(self, host):
                self.host = host
            def samples(self, frame):
                return tuple(Sample(j) for j in range(frame))
            def draw(self, sample):
                self.host.display.clear(sample.seconds/255, .2, .7, 1.)
        with tempfile.TemporaryDirectory() as tmp, Renderer(71, 31, shadow_size=64) as r:
            frames = [8, 1, 2, 4, 3]
            def batch(gpu):
                paths = [Path(tmp)/str(gpu)/f'{k}.png' for k in frames]
                trace = render(r, Pack(), zip(frames, paths), gpu_delivery=gpu)
                self.assertEqual([x['frame'] for x in trace['frames']], frames)
                return [p.read_bytes() for p in paths]
            self.assertEqual(batch(False), batch(True))
            with self.assertRaises(ValueError):
                render(r, Pack(), [(9, Path(tmp)/'bad.png')], gpu_delivery=True)
            self.assertEqual(r.ctx.error, 'GL_NO_ERROR')


if __name__ == '__main__':
    unittest.main()
