"""Reuse Studio results in this process, never in a file or another worker."""
from collections import OrderedDict
from contextlib import contextmanager, suppress
from functools import cache, partial, wraps
from gc import get_referents
from hashlib import blake2b
import io
import os
import pickle
import sys
from threading import RLock, local
from types import BuiltinFunctionType, FunctionType, MethodType, ModuleType

import numpy as np

from .machine import memory, spare

shelf, trail = RLock(), local()


def _objects(thing):
    todo, seen = [thing], set()
    while todo:
        one = todo.pop()
        if id(one) in seen or isinstance(one, (type, FunctionType, MethodType, BuiltinFunctionType, ModuleType)):
            continue
        seen.add(id(one))
        yield one
        todo.extend(get_referents(one))


def bytes_of(thing, holds=None):
    """Count an array's backing allocation once within this entry."""
    size, buffers = 0, set()
    for one in _objects(thing):
        if isinstance(one, np.ndarray):
            base = one
            while isinstance(base, np.ndarray) and isinstance(base.base, (np.ndarray, memoryview)):
                base = base.base.obj if isinstance(base.base, memoryview) else base.base
            if id(base) not in buffers:
                buffers.add(id(base))
                size += max(one.nbytes, base.nbytes if isinstance(base, np.ndarray) else sys.getsizeof(base))
            size += sys.getsizeof(one) - (one.nbytes if one.flags.owndata else 0)
        else:
            size += sys.getsizeof(one)
    return size


class ByteCache:
    """Keep the most recently used entries up to a byte budget."""

    def __init__(self, room):
        self.room, self.size, self.kept = room, 0, OrderedDict()
        self.lock = RLock()

    def get(self, key):
        with self.lock:
            if key in self.kept:
                self.kept.move_to_end(key)
                return self.kept[key][0]

    def forget(self, key):
        with self.lock:
            self.size -= self.kept.pop(key, (None, 0))[1]

    def trim(self, room):
        with self.lock:
            while self.kept and self.size > room:
                self.size -= self.kept.popitem(last=False)[1][1]

    def put(self, key, value):
        size = bytes_of((key, value))
        with self.lock:
            self.forget(key)
            if size <= self.room:
                self.trim(self.room - size)
                self.kept[key] = value, size
                self.size += size
        return value


@cache
def limit():
    return memory()[0]//8


@cache
def _kept():
    return ByteCache(limit())


class _Names(pickle.Pickler):
    """Name data by value and Python callbacks by their in-process identity."""

    def __init__(self, out, function):
        super().__init__(out, protocol=5)
        self.function, self.refs = function, {}

    def persistent_id(self, one):
        if isinstance(one, (FunctionType, BuiltinFunctionType, ModuleType)) or (
                one is self.function and not isinstance(one, partial)):
            self.refs[id(one)] = one
            return "identity", id(one)
        if type(one) is np.ndarray and not one.dtype.hasobject:
            data = one.ravel(order="K").view("u1")
            return "array", one.dtype, one.shape, one.strides, blake2b(data, digest_size=16).digest()


def name(function, args):
    """A local key, or None if the call has no usable key."""
    args = tuple(args)
    try:
        out = io.BytesIO()
        pickler = _Names(out, function)
        pickler.dump((function, args))
        # Keep identities alive for as long as their key is kept. The mapping's
        # values need not be hashable (for instance, a callable instance).
        refs = tuple(_Identity(one) for one in pickler.refs.values())
        return blake2b(out.getbuffer(), digest_size=16).digest(), refs
    except MemoryError:
        raise
    except Exception:
        # Some useful objects are only hashable, not serializable.
        key = _Identity(function), tuple((type(one), one) for one in args)
        with suppress(TypeError):
            hash(key)
            return key


class _Identity:
    __slots__ = ("value",)

    def __init__(self, value):
        self.value = value

    def __hash__(self):
        return id(self.value)

    def __eq__(self, other):
        return type(other) is _Identity and self.value is other.value


def stamp(path):
    with suppress(OSError):
        s = os.stat(path)
        return s.st_size, s.st_mtime_ns, s.st_ino, s.st_ctime_ns


def _carry(asked):
    if stack := getattr(trail, "asked", None):
        for call, answer in asked.items():
            stack[-1].setdefault(call, answer)


def hung(answer, function, *args):
    if stack := getattr(trail, "asked", None):
        stack[-1].setdefault((function, args), answer)
    return answer


def hangs(function, *args):
    return hung(function(*args), function, *args)


def tracked(function, *args):
    stack = getattr(trail, "asked", ())
    asked = {}
    trail.asked = [*stack, asked]
    try:
        return function(*args), asked
    except BaseException:
        # An enclosing calculation may catch the error and use a fallback.
        trail.asked = stack
        _carry(asked)
        raise
    finally:
        trail.asked = stack


def _valid(asked):
    return all(function(*args) == answer for (function, args), answer in asked.items())


def reads(function):
    """Carry forward what a reader's own cache actually used, even on a hit."""
    told = ByteCache(8 << 20)

    @wraps(function)
    def again(*args):
        key = name(function, args)
        value, asked = tracked(function, *args)
        if key is not None:
            if asked:
                told.put(key, asked)
            else:
                asked = told.get(key) or {}
        _carry(asked)
        return value
    return again


def lasting(function):
    """Mark an upstream cacheable function; Windows retains it only in RAM."""
    function.lasts = True
    return function


def _hit(cache, key):
    if key is not None and (entry := cache.get(key)) is not None:
        if _valid(entry[1]):
            return entry
        cache.forget(key)


def _find(cache, key, function, args):
    if key is None:
        return function(*args)
    entry = _hit(cache, key)
    if entry is None:
        entry = tracked(function, *args)
        for one in _objects(entry[0]):
            if isinstance(one, np.ndarray):
                one.flags.writeable = False
        cache.put(key, entry)
    value, asked = entry
    _carry(asked)
    return value


def once(function, *args):
    return _find(_kept(), name(function, args), function, args)


def here(key, function):
    """Whether a usable once() result is already in this process."""
    return key is not None and _hit(_kept(), key) is not None


@contextmanager
def film():
    """Give whole() a fresh local shelf for one run, including nested runs."""
    old = getattr(trail, "film", None)
    trail.film = ByteCache(limit())
    try:
        yield
    finally:
        trail.film = old


def whole(function, *args, local=None):
    """Reuse a calculation within this film; use the caller's fallback outside it."""
    if (current := getattr(trail, "film", None)) is not None and (key := name(function, args)) is not None:
        return _find(current, key, function, args)
    return local(function, *args) if local is not None else function(*args)


def _shelves():
    if _kept.cache_info().currsize:
        yield _kept()
    if (current := getattr(trail, "film", None)) is not None:
        yield current


def fresh():
    """Discard results whose dependencies have changed."""
    for one in _shelves():
        for key, ((_, asked), _) in list(one.kept.items()):
            if not _valid(asked):
                one.forget(key)


def went():
    """Drop the oldest results if Windows reports memory pressure."""
    for one in _shelves():
        one.trim(max(0, min(one.room, one.size + spare())))


class Agreed:
    """Stable process-local indices, in insertion order."""

    def __init__(self, name):
        self.name, self.lines, self.places = name, [], {}

    def place(self, line):
        with shelf:
            if line not in self.places:
                self.places[line] = len(self.lines)
                self.lines.append(line)
            return self.places[line]

    def meet(self, new):
        _shared()

    def begin(self):
        _shared()


def _shared(*args, **kwargs):
    raise NotImplementedError("The Windows serial backend has no shared files or persistent cache")


open_folder = join = packed = unpack = post = tear = posted = tidy = lend = _shared
leave = begin = pick = drop = clear = sweep = offered = accept = again = _shared
file = store = stays = fetched = _shared
