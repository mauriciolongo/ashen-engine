"""Reference-relative screen-space motion diagnostics; NumPy only."""
import numpy as np


def _frame(image):
    a = np.asarray(image)
    if a.ndim == 2:
        a = a[..., None]
    if a.ndim != 3 or a.shape[-1] not in (1, 3) or not a.size:
        raise ValueError('expected nonempty H×W or H×W×{1,3}')
    if a.dtype == np.uint8:
        return a.astype('f4') / 255
    if a.dtype.kind != 'f' or not np.isfinite(a).all() or a.min() < 0 or a.max() > 1:
        raise ValueError('expected uint8 or finite floats in [0,1]')
    return a.astype('f4', copy=False)


class Meter:
    """Feed synchronous pairs in order. No flow, timing guesses or implicit gamma."""
    def __init__(self):
        self.count = 0
        self._prev = None
        self._total = self._abs = self._bias = self._hot = 0.
        self._peak, self._worst = -1., None

    def add(self, frame, candidate, reference):
        if type(frame) is not int or (self.count and frame != self._last + 1):
            raise ValueError('expected consecutive integer frame numbers, one shot per meter')
        a, b = _frame(candidate), _frame(reference)
        if a.shape != b.shape or (self.count and a.shape != self._prev.shape):
            raise ValueError('shape changed or pair not matched')
        err = a - b
        if self.count:
            d = err - self._prev
            energy = (d*d).mean(axis=2)
            self._map += energy
            # Fraction of pixel-transitions over a 5% full-scale RMS channel error.
            self._hot += np.count_nonzero(energy > .05**2) / energy.size
            score = energy.mean(dtype='f8').item()
            if score > self._peak:
                self._peak, self._worst = score, frame
            self._total += score
        else:
            self._map = np.zeros(err.shape[:2], 'f8')
        self._abs += np.abs(err).mean(dtype='f8').item()
        self._bias += err.mean(dtype='f8').item()
        self._last, self._prev = frame, err
        self.count += 1

    def result(self):
        if self.count < 2:
            raise ValueError('need at least one transition')
        n = self.count - 1
        return dict(frames=self.count, width=self._map.shape[1], height=self._map.shape[0],
                    change_rmse=(self._total/n)**.5, mean_absolute_error=self._abs/self.count,
                    mean_bias=self._bias/self.count, over_5pct=self._hot/n,
                    worst_to_frame=self._worst, worst_change_rmse=self._peak**.5)

    def heatmap(self, ceiling=.15):
        """Black → red → gold → white. Use one absolute scale for both sides."""
        if self.count < 2 or not np.isfinite(ceiling) or ceiling <= 0:
            raise ValueError('need at least two frames and a positive scale')
        level = np.sqrt(self._map/(self.count-1)) / ceiling
        ramp = np.array([[9,15,24],[98,28,61],[225,65,52],[255,179,56],[255,255,235]])
        rgb = [np.interp(level, np.linspace(0, 1, len(ramp)), c) for c in ramp.T]
        return np.stack(rgb, axis=2).round().astype('u1')
