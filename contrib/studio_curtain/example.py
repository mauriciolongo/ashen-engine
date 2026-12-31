# SPDX-License-Identifier: Apache-2.0
"""A geometric fringe around a moving cylinder. No scene, files or renderer."""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np

if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        sys.exit('Usage: example.py DLL [CONTRIB]')
    sys.path[:0] = [str(Path(__file__).resolve().parent.parent), *sys.argv[2:]]

from studio_cloth import cloth
import studio_curtain as curtain


def fringe():
    # 96 vertical lines of 41 points. Z up, metres. All come free at z = 0.
    angle, z = np.meshgrid(np.arange(96)*np.pi/48, np.linspace(0., -.36, 41))
    radius = .10-.04*z
    return np.stack((radius*np.sin(angle), radius*np.cos(angle), z), -1).reshape(-1, 3)


def sample(frames):
    t = frames/curtain.RATE
    M = np.tile(np.eye(3, 4), (len(t), 1, 1, 1))
    M[:, 0, 0, 3] = .04*np.sin(5*t)
    wind = np.broadcast_to([3., .5, 0.], (len(t), 3))
    return M, M, wind  # the same transform carries the fringe and the capsule


def main(dll):
    cloth.load(dll)
    p = fringe()
    grid = curtain.strung(p, 0., (0., 0.))
    capsule = np.array([[0., 0., 0., .085, 0., 0., -.30, .085]])
    c = curtain.ready(grid, capsule, [0])

    @lru_cache(maxsize=3)
    def run(k):
        return curtain.flown(c, k, sample)

    t = .5
    M = sample(np.array([t*curtain.RATE]))[0][0]
    at = p + M[0, :, 3]
    rows = curtain.rows(c, t, M, run)
    free = np.clip(-p[:, 2]/.08, 0, 1)
    xyz = curtain.moved(rows, p, .25, free, at)
    tips = p[:, 2] == p[:, 2].min()
    travel = np.linalg.norm(xyz[tips]-at[tips], axis=1).mean()
    print(f'{len(xyz)} points, {c["alive"].sum()} guides; mean tip offset at {t} s: {travel:.6f} m')
    return xyz


if __name__ == '__main__':
    main(sys.argv[1])
