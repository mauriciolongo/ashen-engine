"""Adapted from mac/studio/reel.py for local Windows shots, not film jobs."""
from .crew import Work


class Reader(Work):
    """All input is already in this process. No job records or dependency manifests."""
    def __init__(self, function):
        self.function = function

    def start(self, item):
        return lambda: self.function(item)

    def read(self):
        """Drawing.pictures collects worker file records. There are no workers here."""
        return ()


def heard(files):
    if files:
        raise NotImplementedError('The Windows serial renderer cannot receive worker file records')
