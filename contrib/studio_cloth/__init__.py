"""Standalone Studio CPU cloth for Windows. Import cloth and fabrics from here."""
import numpy as np


class Problem(ValueError):
    def __init__(self, name, message):
        super().__init__(f'{name}: {message}')


def indices(value, width):
    """Never silently truncate a face or wrap an index before a native call."""
    a = np.asarray([] if value is None else value)
    if a.size and (a.dtype.kind not in 'iu' or a.min() < 0 or a.max() > 0xffffffff):
        raise ValueError('Indices must be unsigned 32-bit integer values')
    return np.array(a, 'u4', order='C').reshape(-1, width)
