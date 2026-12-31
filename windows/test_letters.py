"""Use Windows' own fonts. Run via windows/run.py script windows/test_letters.py."""
import os
from pathlib import Path
import sys
import unittest

import numpy as np

from studio import letters


@unittest.skipUnless(sys.platform == "win32", "Needs Windows fonts")
class NativeLetters(unittest.TestCase):
    def setUp(self):
        self.system = Path(os.environ.get("SystemRoot") or os.environ["WINDIR"]) / "Fonts"

    def test_font_folders(self):
        folders = set(map(Path, letters.folders()))
        self.assertIn(self.system, folders)
        if local := os.environ.get("LOCALAPPDATA"):
            self.assertIn(Path(local) / "Microsoft/Windows/Fonts", folders)

    def test_family_style_and_collection(self):
        for name, file, index in (("Arial", "arial.ttf", 0), ("Arial Bold", "arialbd.ttf", 0),
                                  ("Cambria Math", "cambria.ttc", 1)):
            with self.subTest(name=name):
                which = letters.face(name)
                self.assertIsNotNone(which)
                self.assertEqual((Path(which[0]), which[1]), (self.system / file, index))

    def test_default_uses_native_bold(self):
        which = letters.face(letters.FONT)
        self.assertIsNotNone(which)
        if letters.plain(letters.FONT) not in letters.fonts()[0]:
            self.assertEqual(which, letters.face("Arial Bold"))

    def test_flat_title(self):
        which = letters.face("Arial Bold")
        self.assertIsNotNone(which)
        ink, first, last = letters.cover("Windows\nStudio City", "Arial Bold", "center", 0, 1.25, 32)
        self.assertGreater(ink.max(), .9)
        self.assertGreater(last, first)

    def test_solid_letters(self):
        which = letters.face("Arial Bold")
        self.assertIsNotNone(which)
        mesh = letters.solid("BOLD", "Arial Bold", depth=.2, bevel=.025)
        self.assertGreater(len(mesh.positions), 6)
        np.testing.assert_allclose(np.ptp(mesh.positions[:, 1]), .2, atol=1e-6)
        letters_ = letters.singles("BOLD", "Arial Bold")
        self.assertEqual([char for _, _, char in letters_], list("BOLD"))
        self.assertTrue(all(a[1][0] < b[1][0] for a, b in zip(letters_, letters_[1:])))


if __name__ == "__main__":
    unittest.main()
