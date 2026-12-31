"""Selected unmodified Studio tests for the Windows serial backend. Run via windows/run.py script."""
from pathlib import Path
import sys
import unittest

sys.path.append(str(Path(__file__).resolve().parents[1] / 'linux/tests'))
names = sys.argv[1:] or ['test_serial', 'test_panels', 'test_looks.Asked', 'test_looks.Looks',
                          'test_lifelike.Pictures', 'test_hair_detail']
suite = unittest.defaultTestLoader.loadTestsFromNames(names)
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
