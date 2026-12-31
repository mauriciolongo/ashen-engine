"""One Studio worker and the memory reported by Windows itself."""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes
from functools import cache
import os
import sys
from time import monotonic, process_time

TEST_ROOM = int(os.environ.get("ASHEN_TEST_ROOM", sys.maxsize))


class _Memory(ct.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (field, ct.c_ulonglong) for field in (
            "physical", "available", "page", "page_available", "virtual", "virtual_available", "extended"
        )
    ]


@cache
def _memory_status():
    # This is an OS query, not an Ashen native extension.
    status = ct.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
    status.argtypes, status.restype = (ct.POINTER(_Memory),), wintypes.BOOL
    return status


def memory():
    """Total and available physical memory, in bytes."""
    info = _Memory()
    info.length = ct.sizeof(info)
    if not _memory_status()(ct.byref(info)):
        raise ct.WinError(ct.get_last_error())
    return info.physical, info.available


def affordable():
    total, free = memory()
    return max(free - total//10, total//4)


def fits(size):
    return size <= TEST_ROOM and (size < 64 << 20 or size <= affordable())


def spare():
    total, free = memory()
    return free - total//10


@cache
def share(most):
    return min(most, memory()[0]//(32*cores()))


def cores():
    """The worker budget, not the hardware core count."""
    return 1


@contextmanager
def held(most):
    """No extra worker is available, including to studio.threads.together."""
    yield 0


@contextmanager
def film(waits=None):
    """A local render never waits for or reserves a shared film slot."""
    yield lambda: None


def union(spans, low=0., high=float("inf")):
    total = 0.
    for a, b in sorted(spans):
        a, low = max(a, low), max(low, min(b, high))
        total += max(0., low-a)
    return total


class Machine:
    """Measure work done by this process and any GPU spans it reports."""
    accounts = []

    def __enter__(self):
        self.began, self.cpu = monotonic(), process_time()
        self.spans, self.late = [], 0.
        self.accounts.append(self)
        return self

    def __exit__(self, *problem):
        self.accounts.remove(self)

    @classmethod
    def note(cls, cpu, spans):
        if cpu:
            _shared()
        spans = tuple(spans)
        for one in cls.accounts:
            one.spans.extend(spans)

    def waited(self, seconds):
        self.began += seconds
        self.late += seconds

    def told(self):
        wall = max(1e-9, monotonic()-self.began)
        out = {"cores": round((process_time()-self.cpu)/wall, 1), "helpers": 0, "frame_helpers": 0}
        if self.late: out["waited"] = round(self.late, 1)
        if self.spans: out["chip"] = round(union(self.spans, self.began)/wall, 2)
        return out


def _shared(*args, **kwargs):
    raise NotImplementedError("The Windows serial backend has no shared worker or film ledger")


ledger = seat = seats = taken = promise = told = largest = _shared
