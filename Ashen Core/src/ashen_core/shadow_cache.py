# SPDX-License-Identifier: Apache-2.0
"""Shadow validity for one renderer-owned map with immutable geometry."""


class ShadowState:
    """One immutable geometry/material bank, fixed target. Invalidate on replacement."""
    def __init__(self):
        self.last = None

    def invalidate(self):
        self.last = None

    def ensure(self, light, ids, models, draw):
        key = (light.tobytes(), ids.tobytes(), models[ids].tobytes())
        if key == self.last:
            return False
        self.invalidate()  # A partially drawn target is not valid, even after a failure.
        draw()
        self.last = key
        return True
