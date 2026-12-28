"""Lossless RGB8 output. One producer; submit transfers ownership of the array.

The context must finish successfully before consumers may use the sequence.
Already published files survive errors; never retry in the same folder.
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

import numpy as np
from PIL import Image


def save_new(path, rgb, level):
    """Publish a closed PNG without replacing even a concurrently created file."""
    start = perf_counter()
    with NamedTemporaryFile(dir=path.parent, delete=False, suffix='.tmp') as tmp:
        name = Path(tmp.name)
    try:
        Image.fromarray(rgb).save(name, format='PNG', compress_level=level)
        if os.name == 'nt':
            os.rename(name, path)  # Windows fails if path exists
        else:
            os.link(name, path)  # same filesystem, fail closed if unsupported
    except BaseException:
        name.unlink(missing_ok=True)
        raise
    if os.name != 'nt':
        name.unlink()
    return perf_counter() - start


class PngSink:
    """Single-use context. Zero writers = synchronous; -1 = Pillow default.

    At most 2 * writers unfinished frames, including those being encoded.
    Each submit returns a timing record, complete only after successful exit.
    Workers never call graphics APIs. The producer must not reuse RGB buffers.
    """
    def __init__(self, writers=3, level=-1):
        if type(writers) is not int or writers < 0:
            raise ValueError('Expected a nonnegative integer writer count')
        if type(level) is not int or not -1 <= level <= 9:
            raise ValueError('Expected -1 or PNG compression level 0..9')
        self.writers = writers
        self.level = level
        self.pending = deque()
        self.pool = None
        self.active = self.used = False
        self.peak_pending = 0
        self.wait_s = self.drain_s = 0.0

    def __enter__(self):
        if self.used:
            raise RuntimeError('Use a new sink for each sequence')
        if self.writers:
            self.pool = ThreadPoolExecutor(self.writers, thread_name_prefix='png')
        self.active = self.used = True
        return self

    def _collect(self):
        future, record = self.pending.popleft()
        record['save_s'] = future.result()

    def submit(self, path, rgb):
        if not self.active:
            raise RuntimeError('Use inside the sink context')
        path = Path(path)
        if path.suffix.lower() != '.png' or rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
            raise ValueError('Expected .png destination and H x W x 3 uint8')
        path.parent.mkdir(parents=True, exist_ok=True)
        if self.pool is None:
            return dict(save_s=save_new(path, rgb, self.level))
        start = perf_counter()
        while self.pending and (len(self.pending) >= 2*self.writers or self.pending[0][0].done()):
            self._collect()
        self.wait_s += perf_counter() - start
        record = {}
        self.pending.append((self.pool.submit(save_new, path, rgb, self.level), record))
        self.peak_pending = max(self.peak_pending, len(self.pending))
        return record

    def __exit__(self, exc_type, exc, tb):
        self.active = False
        if self.pool is None:
            return
        start = perf_counter()
        try:
            if exc_type is None:
                while self.pending:
                    self._collect()
        finally:
            self.pool.shutdown(wait=True, cancel_futures=True)
            self.pending.clear()
            self.drain_s = perf_counter() - start
