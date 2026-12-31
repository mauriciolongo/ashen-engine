"""Windows DLL and CLI checks on synthetic arrays only. Apache-2.0; see LICENSE and NOTICE."""
import ctypes as ct
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image


def pattern(x, y):
    """Continuous texture so that displacements need not be whole pixels."""
    values = [127 + 48*np.sin(.53*x + .21*y) + 48*np.cos(.32*y - .1*x),
              127 + 52*np.cos(.09*x - .57*y) + 55*np.sin(.25*y + .24*x),
              127 + 48*np.sin(.37*x - .28*y) + 40*np.cos(.11*x + .13*y),
              np.full(x.shape, 255)]
    return np.stack(values, axis=-1).round().astype(np.uint8)


class Pictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = BUILD / 'studio-flow.exe'
        cls.dll = ct.CDLL(str(BUILD / 'studio-pictures.dll'))
        p, i, f = ct.c_void_p, ct.c_int, ct.c_float
        cls.dll.ashen_picture_moved.argtypes = [p, p, i, i, p]
        cls.dll.ashen_picture_moved.restype = i
        cls.dll.ashen_picture_fill.argtypes = [p, p, p, i, i]
        cls.dll.ashen_picture_fill.restype = i
        cls.dll.ashen_picture_sharpen.argtypes = [p, i, i, i, f, f]
        cls.dll.ashen_picture_sharpen.restype = None
        cls.dll.ashen_failed.argtypes = []
        cls.dll.ashen_failed.restype = i

        def checked(result, function, args):
            if cls.dll.ashen_failed():  # consume on the calling thread, even for void functions
                raise MemoryError(function.__name__)
            return result

        for fn in (cls.dll.ashen_picture_moved, cls.dll.ashen_picture_fill, cls.dll.ashen_picture_sharpen):
            fn.errcheck = checked

    def test_memory_failure_signal(self):
        self.assertEqual(self.dll.ashen_failed(), 0)
        subprocess.run([BUILD / 'test-memory.exe'], check=True)

    def moved(self, a, b):
        self.assertEqual(a.shape, b.shape)
        h, w, channels = a.shape
        self.assertEqual(channels, 4)
        for image in a, b:
            self.assertEqual(image.dtype, np.uint8)
            self.assertTrue(image.flags.c_contiguous)
        out = np.full((h, w, 2), np.nan, dtype=np.float32)
        self.assertEqual(self.dll.ashen_picture_moved(a.ctypes.data, b.ctypes.data, w, h, out.ctypes.data), 1)
        self.assertTrue(np.isfinite(out).all())
        return out

    def test_translation_and_cli(self):
        y, x = np.mgrid[:83, :117]
        a, b = pattern(x, y), pattern(x-5, y+3)
        expected = self.moved(a, b)
        for flow, shift in [(expected, [5, -3]), (self.moved(b, a), [-5, 3])]:
            interior = flow[10:-10, 10:-10]
            np.testing.assert_allclose(np.median(interior, axis=(0, 1)), shift, atol=.1)
            error = np.linalg.norm(interior - shift, axis=2)
            print(f'{shift}: median {np.median(error):.5f} px; p90 {np.percentile(error, 90):.5f} px')
            self.assertLess(np.percentile(error, 90), .2)
        with tempfile.TemporaryDirectory() as tmp:
            first, second, output = (Path(tmp) / name for name in ('a 1.png', 'b 2.png', 'field Δ.flo'))
            Image.fromarray(a).save(first)
            Image.fromarray(b[..., :3]).save(second)
            command = [self.exe, first, second, output]
            subprocess.run(command, check=True)
            data = output.read_bytes()
            self.assertEqual(struct.unpack_from('<4sii', data), (b'PIEH', 117, 83))
            self.assertEqual(data[12:], expected.tobytes())
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), data)
            output.unlink()
            Image.fromarray(b[1:]).save(second)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertFalse(output.exists())

    def test_nonuniform_subpixel_motion(self):
        # Before[x,y] = After[x+dx,y+dy]. The two halves move in opposite directions.
        y, x = np.mgrid[:109, :127]
        dx = 2.7*np.sin(y/18)
        dy = 1.9*np.cos(x/22)
        a, b = pattern(x+dx, y+dy), pattern(x, y)
        flow = self.moved(a, b)
        error = np.hypot(flow[..., 0]-dx, flow[..., 1]-dy)[8:-8, 8:-8]
        print(f'bend: median {np.median(error):.5f} px; p90 {np.percentile(error, 90):.5f} px')
        self.assertLess(np.median(error), .3)
        self.assertLess(np.percentile(error, 90), .7)
        np.testing.assert_array_equal(flow, self.moved(a, b))

    def test_still_and_small(self):
        for h, w in ((1, 1), (1, 9), (13, 1), (3, 4), (16, 33), (55, 79)):
            y, x = np.mgrid[:h, :w]
            a, b = pattern(x, y), pattern(x, y)
            b[..., 3] = 0
            np.testing.assert_allclose(self.moved(a, b), 0, atol=1e-4)
            self.moved(a, pattern(x-1, y+1))
        np.testing.assert_array_equal(self.moved(np.zeros_like(a), np.full_like(b, 255)), 0)

    def test_rejected_without_write(self):
        source = np.zeros((4, 4, 4), np.uint8)
        out = np.full((4, 4, 2), 17, np.float32)
        p, q = source.ctypes.data, out.ctypes.data
        for w, h in ((0, 1), (1, -1), (8193, 1), (8192, 4096), (2**31-1, 1)):
            self.assertEqual(self.dll.ashen_picture_moved(p, p, w, h, q), 0)
        for a, b, c in ((None, p, q), (p, None, q), (p, p, None)):
            self.assertEqual(self.dll.ashen_picture_moved(a, b, 4, 4, c), 0)
        np.testing.assert_array_equal(out, 17)
        self.assertEqual(self.dll.ashen_picture_fill(q, p, p, -1, 4), -1)
        self.dll.ashen_picture_sharpen(q, 4, 4, 1, np.nan, 900.)
        np.testing.assert_array_equal(out, 17)
        self.assertEqual(self.dll.ashen_failed(), 0)

    def test_studio_helpers(self):
        rgb = np.full((32, 32, 4), .625, np.float32)
        hole = np.zeros((32, 32), np.uint8)
        hole[12:20, 12:20] = 1
        rgb[hole == 1] = 0
        known = 1 - hole
        self.assertEqual(self.dll.ashen_picture_fill(rgb.ctypes.data, hole.ctypes.data, known.ctypes.data, 32, 32), 0)
        np.testing.assert_allclose(rgb[..., :3], .625, atol=1e-5)
        np.testing.assert_array_equal(rgb[..., 3], 0)
        edge = np.tile(np.array([0, 0, .25, .75, 1, 1], np.float32), (8, 1))
        self.dll.ashen_picture_sharpen(edge.ctypes.data, 6, 8, 5, .8, 900.)
        self.assertLess(edge[4, 2], .25)
        self.assertGreater(edge[4, 3], .75)
        np.testing.assert_array_equal(edge[0], [0, 0, .25, .75, 1, 1])


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('usage: python -I -B test_flow.py BUILD_DIR [-v]')
    BUILD = Path(sys.argv.pop(1)).resolve(strict=True)
    unittest.main()
