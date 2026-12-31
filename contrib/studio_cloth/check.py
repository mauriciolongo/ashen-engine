"""Run against this checkout and an explicit DLL, even under python -I."""
from pathlib import Path
import sys
import unittest

if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python -I -B check.py ABSOLUTE_DLL_PATH')
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here.parent), str(here.parents[1] / 'Ashen Core/src')]
    from studio_cloth import cloth
    cloth.load(sys.argv[1])
    suite = unittest.defaultTestLoader.discover(str(here / 'tests'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful() or not result.testsRun)
