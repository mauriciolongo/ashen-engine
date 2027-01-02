import unittest
import numpy as np
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from meter import Meter


class Diagnostics(unittest.TestCase):
    def test_moving_truth_does_not_score(self):
        m = Meter()
        for k in range(8):
            image = np.roll(np.eye(8), k, axis=0)
            m.add(k, image, image)
        self.assertEqual(m.result()['change_rmse'], 0)
        self.assertEqual(m.result()['mean_absolute_error'], 0)

    def test_known_flash(self):
        m = Meter()
        zero = np.zeros((2, 2), 'u1')
        for k in range(3):
            image = zero.copy()
            image[1, 0] = 255 if k == 1 else 0
            m.add(k+3, image, zero)
        self.assertAlmostEqual(m.result()['change_rmse'], .5)
        self.assertAlmostEqual(m.result()['over_5pct'], .25)
        self.assertAlmostEqual(m.result()['mean_absolute_error'], 1/12)
        self.assertEqual(m.result()['worst_to_frame'], 4)
        self.assertEqual(tuple(m.heatmap()[1,0]), (255,255,235))

    def test_constant_missing_light(self):
        m = Meter()
        a = np.full((3,3,3), .5)
        for k in range(3):
            m.add(k, a*.5, a)
        self.assertEqual(m.result()['change_rmse'], 0)
        self.assertEqual(m.result()['mean_absolute_error'], .25)
        self.assertEqual(m.result()['mean_bias'], -.25)

    def test_interior_contrast(self):
        from measure_hair import contrast_gain
        a = np.zeros((2, 80, 80, 3))
        a[:, ::2] = 1
        self.assertAlmostEqual(contrast_gain(a, a), 1)
        self.assertAlmostEqual(contrast_gain(.25 + .5*a, a), .5)
        self.assertAlmostEqual(contrast_gain(1-a, a), -1)
        with self.assertRaises(ValueError):
            contrast_gain(a, 0*a)

    def test_rejects(self):
        m = Meter()
        a = np.eye(2)
        m.add(1,a,a)
        with self.assertRaises(ValueError): m.result()
        for k, b in [(3,a), (2,a*2), (2,np.eye(3)), (2,a*np.nan), (2,a.astype('i4'))]:
            with self.assertRaises(ValueError): m.add(k, b, a)
        self.assertEqual(m.count, 1)


if __name__ == '__main__': unittest.main()
