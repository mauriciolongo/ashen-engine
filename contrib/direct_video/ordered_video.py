# SPDX-License-Identifier: Apache-2.0
"""External rc6 adapter. Modified from Nick's ordered_v1 (2026): FIFO to FFmpeg."""
from collections import deque
from contextlib import ExitStack
import numpy as np
from ashen_core import ordered_v1 as ordered
from video import _sink, select_encoder


def _draw(renderer, pack, frames, send):
    if ordered.VERSION != 1 or pack.version != 1:
        raise ValueError('Expected ordered ABI 1')
    init, draw = tuple(pack.prepare), tuple(pack.stages)
    names = [getattr(fn, '__name__', '') for fn in init + draw]
    if not draw or not all(names) or len(names) != len(set(names)) or not all(map(callable, init + draw)):
        raise ValueError('Use unique named stages and at least one drawing stage')
    display = renderer.resolved
    size = renderer.width * renderer.height * 4
    with ExitStack() as stack:
        def keep(obj):
            stack.callback(obj.release)
            return obj

        # A later read is allowed to block; no dropped or overwritten frames.
        free = deque(keep(renderer.ctx.buffer(reserve=size)) for _ in range(3))
        pending = deque()

        def collect():
            slot = pending.popleft()
            send(slot.read())
            free.append(slot)

        ordered._reset(renderer)
        try:
            pack.bind(ordered.Host(renderer.ctx, display, keep))
            for fn in init:
                fn()
            for k in frames:
                samples = tuple(pack.samples(k))
                if not samples or not all(isinstance(s, ordered.Sample) for s in samples):
                    raise ValueError('Expected one or more ordered samples')
                multi = len(samples) > 1
                if multi:
                    while pending:
                        collect()
                    acc = np.zeros(size, dtype=np.float32)
                for sample in samples:
                    display.use()
                    display.clear(depth=1)
                    for fn in draw:
                        fn(sample)
                    if multi:
                        acc += np.frombuffer(display.read(components=4, alignment=1), 'u1')
                if multi:
                    # Match rc6 display-space mean. The encoder ignores alpha.
                    send((acc / len(samples) + .5).astype('u1').tobytes())
                    del acc
                else:
                    slot = free.popleft()
                    display.read_into(slot, components=4, alignment=1)
                    pending.append(slot)
                    if not free:
                        collect()
            while pending:
                collect()
            error = renderer.ctx.error
            if error != 'GL_NO_ERROR':
                raise RuntimeError(error)
        finally:
            ordered._reset(renderer)


def write_ordered(target, renderer, pack, count, fps, *, start=0, encoder='auto',
                  mbps=12, ffmpeg='ffmpeg'):
    """Consecutive project frames. Use a fresh pack with pure samples(k)."""
    if type(start) is not int or start < 0 or type(count) is not int or count < 1:
        raise ValueError('Expected non-negative start and positive frame count')
    w, h = renderer.width, renderer.height
    codec = select_encoder(w, h, fps, encoder=encoder, mbps=mbps, ffmpeg=ffmpeg, bottom_up=True)
    with _sink(target, w, h, fps, count, codec, mbps, ffmpeg, True) as send:
        _draw(renderer, pack, range(start, start + count), send)
    return codec
