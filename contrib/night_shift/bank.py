# SPDX-License-Identifier: Apache-2.0
"""Local on-disk layout for the converted set."""
import numpy as np


def banks(path, sizes):
    """Interleaved xyz/normal/uv float32 then local uint32 triangle indices per mesh."""
    with path.open('rb') as stream:
        for vertices, elements in sizes:
            if not (0 < vertices <= elements and elements % 3 == 0):
                raise ValueError('Invalid mesh size')
            v = np.fromfile(stream, '<f4', count=8*vertices).reshape(vertices, 8)
            indices = np.fromfile(stream, '<u4', count=elements)
            if len(indices) != elements or indices.max() >= vertices or not np.isfinite(v).all():
                raise ValueError('Invalid mesh data')
            yield v, indices
        if stream.read(1):
            raise ValueError('Unexpected data after meshes')
