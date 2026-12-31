"""Native end-to-end checks. Run via windows/run.py script with WGL and FFmpeg available."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import movie

ROOT = Path(__file__).resolve().parents[1]


class Movies(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / 'new movie.mp4'

    def run_cli(self, scene='glass', *options, fail=False, **env):
        cmd = [sys.executable, '-I', '-B', 'windows/run.py', 'script', 'windows/movie.py',
               f'examples/{scene}.json', self.output, '--width', '320', *options]
        result = subprocess.run(cmd, cwd=ROOT, env={**os.environ, 'ASHEN_THREE_POSES': '0', **env},
                                capture_output=True, text=True, timeout=120)
        self.assertFalse(list(self.folder.glob('.movie-*')))
        self.assertNotIn('Traceback', result.stderr)
        if fail:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_shutter_and_playback(self):
        report = self.run_cli('glass', '--fps', '12', '--light', 'reflections', '--subframes', '16', '--three-poses')
        plan = report['plan']
        self.assertEqual((plan['output'], plan['scene_samples'], plan['shutter']), ([320, 180], 384, 180))
        self.assertEqual(report['device']['lighting'], 'reflections')
        poses = report['three_poses']
        self.assertEqual(sum(poses['filled_from'].values()) + sum(poses['not_because'].values()), 24)
        self.assertIn('a cut within the shutter', poses['not_because'])
        result = subprocess.run([movie.ffmpeg(), '-nostdin', '-v', 'error', '-xerror', '-i', self.output,
                                 '-map', '0', '-fps_mode', 'passthrough', '-f', 'framemd5', '-'],
                                capture_output=True, text=True, check=True)
        self.assertNotIn('audio', result.stdout)
        self.assertIn('#dimensions 0: 320x180', result.stdout)
        self.assertIn('#tb 0: 1/12', result.stdout)
        hashes = [line.split(',')[-1] for line in result.stdout.splitlines() if line.startswith('0,')]
        self.assertEqual(len(hashes), 24)
        self.assertNotEqual(hashes[0], hashes[-1])

    def test_no_overwrite(self):
        self.output.write_bytes(b'keep')
        self.assertIn('Keeping existing', self.run_cli(fail=True))
        self.assertEqual(self.output.read_bytes(), b'keep')

    def test_no_overwrite_during_encoding(self):
        verify = movie.verify
        def competing_file(*args):
            verify(*args)
            self.output.write_bytes(b'other')
        args = SimpleNamespace(scene=ROOT / 'examples/start.json', output=self.output,
                               fps=1, width=320, light='gi', subframes=1, three_poses=False)
        with patch.object(movie, 'verify', competing_file), self.assertRaises(FileExistsError):
            movie.movie(args)
        self.assertEqual(self.output.read_bytes(), b'other')
        self.assertFalse(list(self.folder.glob('.movie-*')))

    def test_encoder_missing_or_exits_before_input(self):
        for exe in (str(self.folder / 'missing.exe'), sys.executable):
            with self.subTest(exe=exe):
                self.assertIn('FFmpeg', self.run_cli(fail=True, ASHEN_FFMPEG=exe))
                self.assertFalse(self.output.exists())

    def test_flight_with_nested_groups(self):
        report = self.run_cli('flight', '--fps', '1', '--subframes', '1')
        self.assertEqual(report['frames'], 2)
        self.assertGreater(report['objects'], 1000)
        with self.assertRaisesRegex(ValueError, 'row.bad'):
            movie.check_objects({'row': {'objects': {'bad': {'shape': 'unknown'}}}})

    def test_growth_single_sample(self):
        report = self.run_cli('growth', '--fps', '2', '--subframes', '1')
        self.assertEqual((report['frames'], report['seconds']), (6, 3))
        self.assertEqual(report['plan']['shutter'], 0)
        self.assertFalse(report['audio'])

    def test_bad_settings(self):
        for option in [('--fps', '0'), ('--width', '333'), ('--light', 'paths'),
                       ('--subframes', '129'), ('--three-poses', '--subframes', '4')]:
            with self.subTest(option=option):
                self.run_cli('glass', *option, fail=True)
                self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
