# SPDX-License-Identifier: Apache-2.0
"""Local checks: rc6 development environment and FFmpeg with libx264."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'Ashen Core' / 'src')]
from ashen_core import Renderer, ordered_v1
from ordered_video import _draw, write_ordered
from video import select_encoder, write_movie, _publication, _sink


class Bars:
    version = 1
    prepare = ()

    def __init__(self):
        self.stages = (self.paint,)

    def samples(self, k):
        return tuple(ordered_v1.Sample(k+j/4) for j in range(2 if k == 4 else 1))

    def bind(self, host):
        self.target = host.display

    def paint(self, sample):
        level = (int(sample.seconds) * 27 + (1 if sample.seconds % 1 else 0)) / 255
        self.target.clear(0, 0, 1)
        self.target.clear(level, 0, 0, viewport=(0, 32, 96, 32))


class VideoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / 'new movie.mp4'
        self.rgb = np.zeros((64, 96, 3), np.uint8)

    def decode(self):
        data = sp.check_output(['ffmpeg', '-v', 'error', '-xerror', '-i', str(self.dest),
                                '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'])
        return np.frombuffer(data, np.uint8).reshape(-1, 64, 96, 3)

    def sink(self, count=1):
        return _sink(self.dest, 96, 64, 24, count, 'libx264', 1, 'ffmpeg', False)

    def test_shape_and_count(self):
        for images in [[], [self.rgb, self.rgb], [self.rgb[:2]], [self.rgb.astype(float)]]:
            with self.assertRaises(ValueError), self.sink() as send:
                for image in images:
                    send(image)
            self.assertFalse(self.dest.exists())

    def test_failed_producer(self):
        with self.assertRaisesRegex(RuntimeError, 'interrupted'), self.sink() as send:
            send(self.rgb)
            raise RuntimeError('interrupted')
        self.assertEqual(list(self.dest.parent.iterdir()), [])

    def test_race_and_existing_file(self):
        with self.assertRaises(FileExistsError), _publication(self.dest) as tmp:
            tmp.write_bytes(b'ours')
            self.dest.write_bytes(b'theirs')
        with self.assertRaises(FileExistsError), self.sink():
            self.fail('opened encoder')
        self.assertEqual(self.dest.read_bytes(), b'theirs')

    def test_reject_invalid(self):
        for spec in [(95, 64, 24), (96, 65, 24), (96, 64, 0), (96, 64, True)]:
            with self.assertRaises(ValueError):
                select_encoder(*spec)
        with self.assertRaises(ValueError):
            select_encoder(96, 64, 24, encoder='unknown')

    def test_probe_fallback_and_explicit_failure(self):
        bad = sp.CompletedProcess([], 1, b'', b'unavailable')
        good = sp.CompletedProcess([], 0, b'packet', b'')
        with patch('video.sp.run', side_effect=[bad, bad, good, bad]) as run:
            self.assertEqual(select_encoder(96, 64, 24), 'libx264')
            with self.assertRaisesRegex(RuntimeError, 'unavailable'):
                select_encoder(96, 64, 24, encoder='h264_nvenc')
            self.assertEqual(run.call_count, 4)

    def test_failed_encoder(self):
        cmd = [sys.executable, '-I', '-B', '-c', 'import sys;sys.stdin.buffer.read();sys.exit(4)']
        with patch('video._command', return_value=cmd), self.assertRaises(RuntimeError), self.sink() as send:
            send(self.rgb)
        self.assertFalse(self.dest.exists())

    def test_rgb(self):
        self.rgb[:32, :, 0] = 255
        write_movie(self.dest, [self.rgb, self.rgb[::-1]], 96, 64, 24, 2, encoder='libx264', mbps=1)
        frames = self.decode()
        self.assertEqual(len(frames), 2)
        self.assertGreater(frames[0, 8, 8, 0], 220)
        self.assertLess(frames[1, 8, 8, 0], 20)

    def test_order_and_rounding(self):
        with Renderer(96, 64, 32, 1) as r:
            paths = [(k, self.dest.with_name(f'{k}.png')) for k in range(8)]
            ordered_v1.render(r, Bars(), paths)
            data = []
            _draw(r, Bars(), range(8), data.append)
            self.assertEqual(len(data), len(paths))
            for (k, path), raw in zip(paths, data):
                rgb = np.frombuffer(raw, np.uint8).reshape(64, 96, 4)[::-1, :, :3]
                with Image.open(path) as im:
                    np.testing.assert_array_equal(rgb, np.asarray(im))

    def test_ordered_movie(self):
        with Renderer(96, 64, 32, 1) as r:
            write_ordered(self.dest, r, Bars(), 6, 24, start=2, encoder='libx264', mbps=1)
        frames = self.decode()
        self.assertEqual(len(frames), 6)
        self.assertTrue(np.all(np.diff(frames[:, 8, 8, 0].astype(int)) > 12))
        self.assertTrue(np.all(frames[:, 56, 8, 2] > 220))


if __name__ == '__main__':
    unittest.main(verbosity=2)
