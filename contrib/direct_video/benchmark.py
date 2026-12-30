# SPDX-License-Identifier: Apache-2.0
"""Render Nick's Mobile twice. Include PNG read/encode and direct pipe drain."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess as sp
import sys
from time import perf_counter

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'Ashen Core' / 'src')]
from ashen_core import Renderer
from ashen_core.examples.studies import mobile
from ashen_core.output import render_sequence
from video import ENCODERS, select_encoder, write_movie


def decode(ffmpeg, path, size, count):
    # Hash decoded RGB, not container metadata. Bound stdout to one frame.
    cmd = [ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', str(path),
           '-map', '0:v:0', '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    digest = hashlib.sha256()
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for _ in range(count):
                data = proc.stdout.read(size)
                if len(data) != size:
                    raise RuntimeError('Missing frame')
                digest.update(data)
            if proc.stdout.read(1) or proc.wait() != 0:
                raise RuntimeError('Unexpected length or decode error')
        finally:
            if proc.poll() is None:
                proc.kill()
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--encoder', choices=('auto', *ENCODERS), default='auto')
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--reverse', action='store_true')
    for key, value in dict(width=1280, height=720, frames=48, fps=24, mbps=12).items():
        parser.add_argument('--'+key, type=int, default=value)
    args = parser.parse_args()
    folder = args.destination
    w, h, fps, count = args.width, args.height, args.fps, args.frames
    if count < 1:
        parser.error('Expected at least one frame')
    folder.mkdir()
    opts = dict(mbps=args.mbps, ffmpeg=args.ffmpeg)
    codec = select_encoder(w, h, fps, encoder=args.encoder, **opts)
    result = dict(encoder=codec, mbps=args.mbps, dimensions=[w, h], fps=fps, frames=count,
                  python=platform.python_version(), system=platform.system(), reverse=args.reverse)
    order = ['png', 'direct']
    if args.reverse:
        order.reverse()
    hashes, inputs = {}, {}
    for route in order:
        source = hashlib.sha256()
        tick = perf_counter()
        with Renderer(w, h) as renderer:
            if route == 'png':
                paths = render_sequence(renderer, mobile, folder, count, fps)

                def images():
                    for p in paths:
                        with Image.open(p) as im:
                            yield np.asarray(im.convert('RGB'))
            else:
                def images():
                    for i in range(count):
                        yield renderer.render(*mobile(i/fps))

            def measured():
                for rgb in images():
                    source.update(np.ascontiguousarray(rgb))
                    yield rgb

            target = folder / (route + '.mp4')
            write_movie(target, measured(), w, h, fps, count, encoder=codec, **opts)
            inputs[route] = source.hexdigest()
            if renderer.ctx.error != 'GL_NO_ERROR':
                raise RuntimeError('GL error')
            if result.setdefault('device', renderer.device) != renderer.device:
                raise RuntimeError('Device mismatch')
        result[route + '_seconds'] = perf_counter() - tick
    for route in order:
        hashes[route] = decode(args.ffmpeg, folder/(route+'.mp4'), w*h*3, count)
    result['png_bytes'] = sum(p.stat().st_size for p in paths)
    result['input_rgb_sha256'] = inputs
    result['decoded_rgb_sha256'] = hashes
    result['identical'] = hashes['png'] == hashes['direct']
    result['ratio'] = result['png_seconds'] / result['direct_seconds']
    report = json.dumps(result, indent=2)
    (folder/'results.json').write_text(report, encoding='utf8')
    print(report)
    if inputs['png'] != inputs['direct']:
        raise RuntimeError('Different uncompressed frames; do not compare timings as identical inputs')
    if not result['identical']:
        print('Decoded bytes differ; inspect both movies. Encoder output can vary.', file=sys.stderr)


if __name__ == '__main__':
    main()
