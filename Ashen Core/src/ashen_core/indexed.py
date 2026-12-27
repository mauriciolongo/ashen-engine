# SPDX-License-Identifier: Apache-2.0
"""Lossless per-mesh indexing and persistent upload for static vertex records."""
import numpy as np


def index_rows(rows):
    """Convert an expanded float32 triangle list to unique rows and local indices."""
    rows = np.ascontiguousarray(rows)
    if (rows.ndim != 2 or not rows.shape[1] or not len(rows) or len(rows) % 3
            or rows.dtype != np.float32 or not np.isfinite(rows).all()):
        raise ValueError('Expected a nonempty finite float32 triangle list')
    width = rows.shape[1]
    records = rows.view(np.dtype((np.void, 4 * width))).ravel()
    unique, indices = np.unique(records, return_inverse=True)
    if len(unique) > 2**32:
        raise ValueError('Mesh exceeds uint32 index range')
    return unique.view(np.float32).reshape(-1, width), indices.astype('u4')


def upload(ctx, keep, rows, indices, *, indexed=True):
    """Return (vertex buffer, optional element buffer, logical bytes)."""
    rows = np.ascontiguousarray(rows)
    indices = np.ascontiguousarray(indices)
    if (rows.ndim != 2 or not rows.shape[1] or rows.dtype != np.float32
            or not np.isfinite(rows).all() or indices.ndim != 1 or not len(indices)
            or len(indices) % 3 or indices.dtype != np.uint32 or indices.max() >= len(rows)):
        raise ValueError('Invalid float32 rows or uint32 triangle indices')
    vertices = rows if indexed else rows[indices]
    elements = keep(ctx.buffer(indices)) if indexed else None
    return keep(ctx.buffer(vertices)), elements, vertices.nbytes + (indices.nbytes if indexed else 0)
