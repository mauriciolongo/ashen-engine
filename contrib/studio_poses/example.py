# SPDX-License-Identifier: Apache-2.0
"""Two-support instrument stand. No renderer, files or models needed."""
from pathlib import Path
import sys

import numpy as np

if __package__:
    from .poses import Track
else:
    if __name__ == '__main__':
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from poses import Track


LIMBS = {
    'body': [[0, 0, 1], [0, 0, 1.4]],
    'head': [[0, 0, 1.4], [0, -.3, 1.4]],
    'left_leg': [[.18, 0, 1], [.18, -.02, .55], [.18, 0, .1], [.18, -.2, .02]],
    'right_leg': [[-.18, 0, 1], [-.18, -.02, .55], [-.18, 0, .1], [-.18, -.2, .02]],
}
KEYS = [{'at': i/120, 'pose': {'head': [0, 0, 10*i]}} for i in range(9)]


def add_frame(core, scene, track, t, material):
    """Add the instrument to a fresh RC6 scene using only public mesh APIs."""
    R, T = track.sample(t)
    # Rest-space boxes: base plate, pointer and two supporting links per side.
    for name, size, offset in [
        ('body', (.44, .08, .4), (0, 0, 1)),
        ('head', (.05, .32, .06), (0, -.15, 1.4)),
        ('left_leg', (.05, .05, .45), (.18, -.01, .55)),
        ('left_leg.1', (.05, .05, .45), (.18, -.01, .10)),
        ('right_leg', (.05, .05, .45), (-.18, -.01, .55)),
        ('right_leg.1', (.05, .05, .45), (-.18, -.01, .10)),
    ]:
        i = track.names.index(name)
        mesh = core.box(*size)
        posed = core.Mesh((mesh.positions+offset) @ R[i].T+T[i], mesh.normals @ R[i].T)
        scene.add(posed, material)


def measure(steady):
    track = Track(LIMBS, KEYS, steady=steady)
    i = track.names.index('head')
    samples = [track.sample(t/120) for t in np.linspace(2, 5, 61)]
    heights = [track.places(*sample)['body'][2] for sample in samples]
    turns = [np.degrees(np.arctan2(r[i, 1, 0], r[i, 0, 0])) for r, _ in samples]
    return 1000*np.ptp(heights), np.max(np.abs(turns-np.linspace(20, 50, len(turns))))


if __name__ == '__main__':
    for mode in (False, True):
        shake, error = measure(mode)
        print(f'steady={mode}: vertical range {shake:.6f} mm, peak turn error {error:.6f} deg')
