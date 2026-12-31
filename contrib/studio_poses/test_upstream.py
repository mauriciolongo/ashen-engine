# SPDX-License-Identifier: Apache-2.0
"""Optional Windows parity against a pinned local Studio City source tree, CPU only."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from threading import local
from types import ModuleType, SimpleNamespace
import unittest
from unittest import mock

import numpy as np

if __package__:
    from .example import KEYS, LIMBS, Track
else:
    if __name__ == '__main__':
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from example import KEYS, LIMBS, Track


# studio-city-2.2 (66d818d), normalized to LF. Never execute unpinned files.
PINS = {
    'mac/studio/bones.py': '512ea529ce84ce79c5e5a27e89077318736686451f9af192f4d8fef673b2b32d',
    'mac/studio/capture.py': 'db5a7f4d4d942755961435975ffc969a8bf691289c47312927670e1542044f4c',
    'mac/studio/moves.py': '2cc0a700e7e0f6a1f04fb6525c296ae43911cdead20e1c4933a0804104a3c679',
    'mac/studio/stride.py': '10839cba7937db0e6724d102ef023b1393d5653bfb11eb2e6120b7b9272529e6',
    'mac/studio/steps.py': 'efedf4f94a5fad72b3e5f0e8e1763c4cfeb625035919a1d64fc1d172a363cf05',
    'mac/studio/sculpt.py': 'aa62229314d3814862f04b4e6f201bc0048c27feaccf7e495ea49e4b4ded5bbb',
    'linux/tests/test_steady_blend.py': '701aeb17076d0e5a6534b001463fcd7d040629ce8d4ef7dc0fd92564f91ec9cc',
}


def reference(root):
    # Keep standing -> placed -> moved/stand -> blend, including the real Path.
    # Skip module initializers needing Mac native code, schema or film assets.
    stride, capture = ModuleType('stride'), ModuleType('capture')
    ns = dict(np=np, json=json, os=os, unittest=unittest, mock=mock, MOVES=(), LIMBS={},
              local=local, stride=stride, capture=capture)

    def load(file, names=None, namespace=ns):
        path = root/file
        source = path.read_bytes().replace(b'\r\n', b'\n')
        if sha256(source).hexdigest() != PINS[file]:
            raise ValueError(f'Expected Studio City 2.2 (66d818d): {path}')
        tree = ast.parse(source, str(path))
        # steps.py gets its relative stride import from the pinned module below.
        tree.body = [n for n in tree.body if not (isinstance(n, ast.ImportFrom) and n.level)]
        if names:
            def selected(node):
                if isinstance(node, ast.Assign):
                    return getattr(node.targets[0], 'id', None) in names
                return getattr(node, 'name', None) in names
            tree.body = [node for node in tree.body if selected(node)]
        exec(compile(tree, str(path), 'exec'), namespace)

    load('mac/studio/stride.py', namespace=vars(stride))
    load('mac/studio/capture.py', {'recorded', 'revised'}, vars(capture))
    steps = ModuleType('steps')
    steps.stride = stride
    load('mac/studio/steps.py', namespace=vars(steps))
    for name in ('UP', 'WALK', 'RUN', 'Leg', 'Path', 'between', 'ease', 'flat', 'spin'):
        ns[name] = getattr(steps, name)
    ns.update(paced=stride.paced, revised=capture.revised)
    load('mac/studio/sculpt.py', {'rotate'})
    load('mac/studio/moves.py', {'I', 'CLOSE', 'steady', 'part', 'across', 'facing',
                                 'listed', 'steered', 'turning', 'through', 'Mover'})
    load('mac/studio/bones.py', {'Joints', 'Skeleton', 'between_poses', 'past_poses'})
    load('linux/tests/test_steady_blend.py', {'STEP', 'SteadyBlend'})

    def rig(limbs):
        items = []
        for name, points in limbs.items():
            items.append(SimpleNamespace(name=name, kind=None, on=None if name == 'body' else 'body',
                                         joints=np.array(points, float), radii=np.full(len(points), .025)))
        s = ns['Skeleton']().string(items, 1.5)
        s._grown = [0]*len(items)  # explicit single-segment parent, no native proximity query
        return s

    def port():
        # The upstream tests read skeleton metadata, but ask the port for *all* samples.
        s = rig(LIMBS)
        s.standing = lambda t, pose: Track(LIMBS, pose).sample(t)
        return s

    ns['person'] = port
    return rig, ns['SteadyBlend']


@unittest.skipUnless(os.environ.get('STUDIO_SOURCE'), 'set STUDIO_SOURCE to the Studio City 2.2 checkout')
class Upstream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rig, cls.checks = reference(Path(os.environ['STUDIO_SOURCE']))
        cls.rig = staticmethod(rig)

    def test_original_motion_assertions(self):
        names = unittest.defaultTestLoader.getTestCaseNames(self.checks)
        names = [name for name in names if not name.startswith('test_a_film')]
        self.assertEqual(len(names), 10)
        self.checks.setUpClass()
        for name in names:
            with self.subTest(name=name):
                getattr(self.checks(name), name)()

    def test_all_bones(self):
        limbs = dict(LIMBS, arm=[[0, 0, 1.2], [.3, 0, 1.2], [.6, 0, 1.2]],
                     other_arm=[[0, 0, 1.2], [-.3, 0, 1.2], [-.6, 0, 1.2]])
        s = self.rig(limbs)
        apart = {'left_leg': [0, -35, 0], 'right_leg': [0, 35, 0]}
        placed = {'body': {'move': [4, 2, -3], 'turn': [2, 3, -7]},
                  'arm.1': [24, -3, 11], 'head': [0, 5, 4], 'left_leg.2': [5, 0, 9]}
        clips = [KEYS, [{'at': 0}, {'at': 1, 'pose': apart}],
                 [{'at': 0, 'hold': .7}, {'at': .74, 'heading': 4, 'pose': placed},
                  {'at': 1.5, 'heading': -15, 'pose': apart}],
                 [{'at': 0}, {'at': 1/24, 'pose': apart}],
                 # Unequal spacing, opposite axes, staggered arms, a hold, and hip reach.
                 [{'at': t, 'hold': hold, 'heading': j*3, 'pose': {
                     'body': {'move': [j*3, -j, -2], 'turn': [j, 2*j, 3*j]},
                     'head': [2*j, -4*j, 15*j], 'arm': [-j, 11*j, 0],
                     'other_arm.1': [j, 4*j, -6*j], 'left_leg': [0, 6*j, 0]}}
                  for t, j, hold in [(-.35, -1, 0), (0, 0, 0), (.7, 2, 0), (1., 1, .2), (1.6, 3, 0)]]]
        peak, count, contact = 0., 0, 0.
        for steady in (False, True):
            with mock.patch.dict(os.environ, ASHEN_STEADY_BLEND='1' if steady else ''):
                for keys in clips:
                    track = Track(limbs, keys)
                    for a, b in zip(keys, keys[1:]):
                        for t in np.linspace(a['at']+a.get('hold', 0), b['at'], 9):
                            rt = s.standing(float(t), pose=keys)
                            sampled = track.sample(t)
                            for actual, expected in zip(sampled, rt):
                                np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-10)
                                peak = max(peak, float(np.abs(actual-expected).max()))
                            actual, expected = track.places(*sampled), s.places(*rt)
                            for name in ('body', 'left_leg', 'right_leg', 'left_leg.2', 'right_leg.2'):
                                contact = max(contact, float(np.linalg.norm(actual[name]-expected[name])))
                            count += 1
        self.assertLess(contact, 1e-10)
        print(f'{count} R,T comparisons ({s.start[-1]} bones), max abs diff {peak:.3g}; '
              f'max root/hip/ankle distance {contact*1000:.3g} mm')


if __name__ == '__main__':
    unittest.main(verbosity=2)
