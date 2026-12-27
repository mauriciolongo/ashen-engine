# SPDX-License-Identifier: Apache-2.0
"""Shot decisions in seconds and metres. Independent of the animation bank."""
from ashen_core import Camera

FPS = 30
FRAMES = 375
PULL = (6.44, 8.16)


def ease(t, a, b):
    x = min(1, max(0, (t - a) / (b - a)))
    return x*x*x*(10 + x*(6*x - 15))


def shutter(frame):
    """Return (time, pose index) pairs. Four exposures only for fast pulley motion."""
    if not 0 <= frame < FRAMES:
        raise ValueError('Frame outside the cut')
    if frame < 89:
        return [((frame + dt)/FPS, 4*frame + j) for j, dt in enumerate((.04, .18, .32, .46))]
    return [((frame + .24)/FPS, frame + 267)]


def lens(t):
    if t < 3.5:  # Watch the mark slow down.
        camera = Camera.orbit((-.23, -.057, .38), .59+.047*t, -73-2*t, 13., 20)
        return camera, .51+.047*t+.08*ease(t, 2.36, 3.45), .0043
    if t < 6:  # Leave an unfinished job on the bench.
        u = (t-3.5)/2.5
        camera = Camera.orbit((.043+.054*u, -.038+.09*u, .051), .91, -109, 40, 24)
        return camera, .83+.19*ease(t, 3.65, 5.87), .0068
    # Hold the camera. The lens hands the shot to the robot.
    camera = Camera.orbit((.067, .028, .254), 1.48, -102, 7, 31)
    return camera, 1.435+1.39*ease(t, *PULL), .0085
