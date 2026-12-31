"""Windows Studio 2.2 sculpting checks, with ASHEN_SCULPT_DLL set to a local build.

Run with python -I -B windows/run.py script windows/test_sculpt_native.py.
"""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from sculpt_native import ENV, library


class Sculpting(unittest.TestCase):
    def test_without_an_explicit_dll_sculpting_says_how_to_enable_it(self):
        with patch.dict(os.environ, {ENV: "studio_sculpt.dll"}):
            with self.assertRaisesRegex(RuntimeError, ENV + ".*absolute path"):
                library.__wrapped__()

    def test_a_lid_has_a_gap_and_leaves_distant_eye_points_open(self):
        from ashen_core.openness import lidded
        eye = SimpleNamespace(alive=10, positions=np.array([[0, 0, 0], [.008, 0, 0]], "f4"))
        skin = SimpleNamespace(alive=9, corners=np.array([0, 1, 2, 0, 2, 3], "u4"), positions=np.array([
            [-.002, -.002, .001], [.002, -.002, .001], [.002, .002, .001], [-.002, .002, .001]
        ], "f4"))
        scene = SimpleNamespace(objects=[SimpleNamespace(mesh=m, transform=np.eye(3), position=np.zeros(3))
                                         for m in (eye, skin)])
        posed = lidded(scene)
        np.testing.assert_allclose(posed.objects[0].mesh.open[1], [.001, .004], atol=1e-7)
        self.assertFalse(hasattr(eye, "open"))
        self.assertIs(scene.objects[0].mesh, eye)

    def test_native_sculpture_renders_in_a_stage(self):
        from ashen_core import Renderer
        from studio.direct import Stage

        stage = Stage(0, 1)
        stage.camera((0, -.4, .06), (0, 0, .02), 28)
        stage.light(power=1.5, ambient=.3, fog=0)
        with Renderer(80, 80, 256, 1, lifelike=True) as renderer:
            empty = renderer.render(stage.scene, stage.view).astype(int)
            stage.sculpt({"skin": {"look": "skin", "ball": {"add": "ball", "size": 2}}}, life=0)
            pixels = renderer.render(stage.scene, stage.view).astype(int)
        self.assertGreater(np.count_nonzero(np.abs(pixels-empty).max(2) > 20), 80)


if __name__ == "__main__":
    unittest.main()
