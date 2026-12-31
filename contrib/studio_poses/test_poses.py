# SPDX-License-Identifier: Apache-2.0
# Modified from Studio City linux/tests/test_steady_blend.py (embw_l0x, ptyll):
# instrument instead of person, plus timing edges, contacts and Windows RC6 checks.
import importlib
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

import numpy as np
from numpy.testing import assert_allclose as close, assert_array_equal as equal

if __package__:
    from .example import LIMBS, KEYS, Track, add_frame, measure
else:
    if __name__ == '__main__':
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from example import LIMBS, KEYS, Track, add_frame, measure


HEAD = {'head': LIMBS['head']}


def angles(track, times):
    r = np.array([track.sample(t)[0][track.names.index('head')] for t in times])
    return np.degrees(np.arctan2(r[:, 1, 0], r[:, 0, 0]))


class Poses(unittest.TestCase):
    def test_even_turn_and_quiet_base(self):
        for steady in (False, True):
            shake, error = measure(steady)
            if steady:
                self.assertLess(shake, .05)
                self.assertLess(error, .1)
            else:
                self.assertGreater(shake, .5)
                self.assertAlmostEqual(error, 2.029821, delta=.00001)
        track = Track(HEAD, KEYS, steady=True)
        close(angles(track, np.linspace(2, 3, 9)/120), np.linspace(20, 30, 9), atol=.1)

    def test_rounded_film_rates(self):
        for rate in (24, 24000/1001, 25, 30):
            for digits in (None, 4, 3):
                times = [i/rate if digits is None else round(i/rate, digits) for i in range(9)]
                track = Track(HEAD, [dict(k, at=t) for k, t in zip(KEYS, times)], steady=True)
                for i, (a, b) in enumerate(zip(times, times[1:])):
                    close(angles(track, np.linspace(a, b, 5)), 10*i+np.arange(5)*2.5, atol=1e-4)

    def test_strict_cutoff_and_remaining_gap_after_hold(self):
        for gap in (1/23, 1/22, 1/20, 1/12, .5):
            keys = [KEYS[0], dict(KEYS[1], at=gap)]
            off, on = [angles(Track(HEAD, keys, steady=v), [gap/2])[0] for v in (False, True)]
            self.assertEqual(off, on)
            self.assertAlmostEqual(on, 6.992774, delta=.00001)
        track = Track(HEAD, [dict(KEYS[1], at=1.), dict(KEYS[0], hold=.96)], steady=True)
        close(angles(track, [-1., 0., .96, .97, .98, 1., 2.]), [0, 0, 0, 2.5, 5, 10, 10], atol=1e-5)

    def test_through_unheld_keys_only(self):
        # 2.2: the angular speeds on both sides are 20 deg/s even though
        # the intervals differ. A hold or direction reversal stops the turn.
        for steady in (False, True):
            for hold, end, speed in ((0., 30, 20.), (.1, 30, 0.), (0., -10, 0.)):
                keys = [{'at': 0}, {'at': .5, 'hold': hold, 'pose': {'head': [0, 0, 10]}},
                        {'at': 1.5+hold, 'pose': {'head': [0, 0, end]}}]
                track = Track(HEAD, keys, steady=steady)
                dt = .0001
                left, at, right = angles(track, [.5-dt, .5, .5+hold+dt])
                close([(at-left)/dt, (right-at)/dt], speed, atol=.005)

    def test_env_is_exact_and_snapshotted_per_track(self):
        with patch.dict(os.environ, clear=True):
            self.assertFalse(Track(HEAD, KEYS).steady)
            for value in ('0', 'false', 'no', ' ', '1 ', '1'):
                os.environ['ASHEN_STEADY_BLEND'] = value
                track = Track(HEAD, KEYS)
                self.assertEqual(track.steady, value == '1')
            os.environ['ASHEN_STEADY_BLEND'] = '0'
            self.assertTrue(track.steady)
            self.assertTrue(Track(HEAD, KEYS, steady=True).steady)

    def test_key_equality_and_ankle_contact(self):
        tracks = [Track(LIMBS, KEYS, steady=v) for v in (False, True)]
        for k in KEYS:
            for off, on in zip(*(track.sample(k['at']) for track in tracks)):
                equal(off, on)
        for t in np.linspace(2/120, 5/120, 13):
            for track in tracks:
                at = track.places(*track.sample(t))
                for name in ('left_leg', 'right_leg'):
                    close(at[name+'.2'], LIMBS[name][2], atol=.0005)

    def test_no_invented_step_in_dense_motion(self):
        for gap in (1/24, .5):
            keys = [{'at': 0}, {'at': gap, 'pose': {'left_leg': [0, -10, 0]}}]
            track = Track(LIMBS, keys, steady=True)
            a, mid, b = [track.places(*track.sample(t))['left_leg.2'] for t in (0, gap/2, gap)]
            if gap < .05:
                close(mid, (a+b)/2, atol=.0005)
            else:
                self.assertGreater(mid[2], b[2]+.01)

    def test_short_arc_hierarchy_and_root_move(self):
        keys = [{'at': 0, 'pose': {'head': [0, 0, 170]}},
                {'at': .04, 'pose': {'head': [0, 0, -170]}}]
        self.assertAlmostEqual(abs(angles(Track(HEAD, keys, steady=True), [.02])[0]), 180., places=4)
        limbs = {'arm': [[0, 0, 0], [0, 0, 1], [0, 0, 2]],
                 'tip': {'on': 'arm.1', 'points': [[0, 0, 2], [0, 0, 3]]}}
        keys = [{'at': 0, 'pose': {'arm': {'move': [0, 10, 0]}, 'arm.1': [0, 90, 0]}}]
        track = Track(limbs, keys)
        close(track.places(*track.sample(0))['tip.1'], [2, .1, 1])

    def test_half_turn_no_freeze_or_jump(self):
        for turn in ([180, 0, 0], [0, -180, 0], [0, 0, 180], [180, 0, 63]):
            track = Track(HEAD, [{'at': 0}, {'at': .04, 'pose': {'head': turn}}], steady=True)
            rotations = [track.sample(t)[0][0] for t in np.linspace(0, .04, 5)]
            for a, b in zip(rotations, rotations[1:]):
                close(np.trace(a.T @ b), 1+2*np.cos(np.pi/4), atol=1e-6)
        for z in (-179.99999, 179.99999):
            track = Track(HEAD, [{'at': 0}, {'at': .04, 'pose': {'head': [0, 0, z]}}], steady=True)
            close(angles(track, [.02]), [z/2], atol=1e-6)

    def test_negative_times_and_hold(self):
        track = Track(HEAD, [dict(KEYS[1], at=-.01), dict(KEYS[0], at=-.2, hold=.15)], steady=True)
        close(angles(track, [-1, -.2, -.1, -.05, -.03, -.01, 0]), [0, 0, 0, 0, 5, 10, 10], atol=1e-5)

    def test_rigid_transforms_only(self):
        track = Track(LIMBS, KEYS, steady=True)
        R, T = track.sample(1.5/120)
        close(np.linalg.det(R), 1., atol=1e-6)
        for bad in (np.zeros((3, 3)), np.diag([1., 1., -1.]), np.diag([2., 1., .5]),
                    np.full((3, 3), np.nan)):
            with self.assertRaises(ValueError):
                Track(HEAD, [{'at': 0, 'pose': {'head': bad}}])
            R[0] = bad
            with self.assertRaises(ValueError):
                track.places(R, T)
        with self.assertRaises(ValueError):
            track.places(*Track(HEAD, KEYS).sample(0))
        with self.assertRaises(ValueError):
            track.places(track.sample(0)[0], np.full_like(T, np.inf))

    def test_invalid_inputs(self):
        for keys in ([], [{'at': 0}]*2, [{'at': np.inf}], [{'at': 0, 'hold': -1}],
                     [{'at': 0, 'pose': {'head.1': [0, 0, 0]}}], [{'at': 1, 'bogus': 1}]):
            with self.assertRaises(ValueError):
                Track(HEAD, keys)
        for limbs in ({}, {'body': [[0, 0, 1]]*2}, dict(HEAD, arm=LIMBS['body']),
                      {'body': LIMBS['body'], 'leg': LIMBS['left_leg']}):
            with self.assertRaises(ValueError):
                Track(limbs, KEYS)
        with self.assertRaises(ValueError):
            Track(HEAD, KEYS).sample(np.nan)

    def test_rc6_scene(self):
        # Load only the checkout's CPU classes. Do not import the GL renderer.
        default = Path(__file__).resolve().parents[2]/'Ashen Core'/'src'/'ashen_core'
        folder = Path(os.environ.get('RC6_PACKAGE', default))
        if 'RC6_PACKAGE' not in os.environ and not folder.is_dir():
            self.skipTest('set RC6_PACKAGE to the RC6 ashen_core source directory')
        core = types.ModuleType('_rc6')
        core.__path__ = [str(folder)]
        with patch.dict(sys.modules, {'_rc6': core}):
            scene = importlib.import_module('_rc6.scene')
            core.box = importlib.import_module('_rc6.geometry').box
            core.Mesh = scene.Mesh
            track = Track(LIMBS, KEYS, steady=True)
            for t in np.linspace(0, 8/120, 17):
                frame = scene.Scene()
                add_frame(core, frame, track, t, scene.Material('#877453'))
                self.assertEqual(len(frame.objects), 6)
                for item in frame.objects:
                    self.assertEqual(item.mesh.positions.shape, (36, 3))
                    close(np.linalg.norm(item.mesh.normals, axis=1), 1, atol=2e-6)
                x, y, _ = frame.objects[1].mesh.positions.mean(0)
                self.assertAlmostEqual(np.degrees(np.arctan2(x, -y)), 1200*t, delta=.001)


if __name__ == '__main__':
    unittest.main(verbosity=2)
