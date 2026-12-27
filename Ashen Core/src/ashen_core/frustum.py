# SPDX-License-Identifier: Apache-2.0
"""Conservative per-instance frustum tests for OpenGL clip coordinates."""
import numpy as np


def visible(vp, models, centers, extents):
    """Reject only boxes wholly outside one plane. Test in object space.

    Pull each clip plane back through its object's transform. The extreme
    signed distance of a box is its center distance plus its support radius.
    Keep uncertain near-plane cases and never apply camera culling to shadows.
    """
    m = vp @ models
    planes = np.concatenate((m[:, 3:4] + m[:, :3], m[:, 3:4] - m[:, :3]), axis=1)
    n = planes[:, :, :3]
    mid = np.einsum('ijk,ik->ij', n, centers) + planes[:, :, 3]
    radius = np.einsum('ijk,ik->ij', abs(n), extents)
    # Conservative slack for different host/GPU arithmetic and transformed origins.
    scale = (abs(vp) @ abs(models) @ np.column_stack((abs(centers)+extents,
             np.ones(len(models))))[:, :, None]).max(axis=(1, 2))
    return np.all(mid+radius >= -1.e-5*(1+scale[:, None]), axis=1)
