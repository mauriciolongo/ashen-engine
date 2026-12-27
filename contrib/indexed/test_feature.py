# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
from ashen_core.indexed import index_rows, upload


class BankTests(unittest.TestCase):
    def test_roundtrip(self):
        v = np.zeros((6, 8), 'f4')
        v[1, 0] = -0.
        v[2, 7] = 1.
        v[3, 3] = 1.
        rows, ix = index_rows(v)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[ix].tobytes(), v.tobytes())
        class Context:
            buffer = staticmethod(bytes)
        for mode in (True, False):
            buf, indices, size = upload(Context(), lambda x: x, rows, ix, indexed=mode)
            self.assertEqual(size, len(buf)+len(indices or b''))
            self.assertEqual(buf, (rows if mode else v).tobytes())

    def test_bad_data(self):
        for bad in (np.zeros((4, 2), 'f4'), np.zeros((3, 2)), np.full((3, 2), np.nan, 'f4')):
            with self.assertRaises(ValueError):
                index_rows(bad)
        with self.assertRaises(ValueError):
            upload(None, None, np.ones((3, 2), 'f4'), np.array([0, 1, 3], 'u4'))


if __name__ == '__main__':
    unittest.main()
