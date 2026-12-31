"""Studio work stays on the calling thread on Windows."""
from contextlib import contextmanager

from .machine import Machine
from .once import once


class Refused(RuntimeError):
    """The chip will take no more work from this process."""


class Work:
    """Work with a start/finish/take protocol. The caller owns any resources.

    The upstream open/close hooks are for helpers, not the calling process.
    """

    def chip(self):
        return ()

    def take(self, item, answer):
        return answer


def _one(work, item):
    try:
        if not isinstance(work, Work):
            return work(item)
        answer = work.start(item)()
        Machine.note(0, work.chip())
        return work.take(item, answer)
    except MemoryError as wrong:
        wrong.item = item
        raise


def each(work, items):
    """Apply work to each item in input order, stopping at the first error."""
    return [_one(work, item) for item in items]


def every(function, items):
    return [once(function, item) for item in items]


def several(calls):
    """Run each (function, *args) in order, retaining calls of once."""
    out = []
    for call in calls:
        function, *args = call
        try:
            out.append(function(*args))
        except MemoryError as wrong:
            wrong.item = call
            raise
    return out


def flow(work, items):
    """Do not consume another input until the next result is requested."""
    for item in items:
        yield _one(work, item)


def within():
    return True


def hands():
    return 1


@contextmanager
def command():
    """A command has no helper processes to manage."""
    yield


def _shared(*args, **kwargs):
    raise NotImplementedError("The Windows serial backend cannot run work in another process")


elsewhere = helper = serve = _shared
