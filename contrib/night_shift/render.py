# SPDX-License-Identifier: Apache-2.0
"""Run with Python from an Ashen Core rc6 environment. Never replaces a take."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'Ashen Core'/'src'))
from ashen_core.delivery import Resolve, Downloads
from direction import FRAMES, FPS, lens, shutter
from stage import Workshop, ROOT, DATA

OPTIONS = {'index', 'shadow', 'cull', 'resolve', 'ring'}
CREDIT = ('The Night Shift | Mauricio Longo and Tony | Ashen Core 0.1.0rc6 by Nick, '
          'local extensions. Adapted meshes, textures, staging and motion: '
          'https://huggingface.co/datasets/standardbots/simready-core ; '
          'https://huggingface.co/datasets/Robotiq-Official/simready-assets ; '
          'https://huggingface.co/datasets/nvidia/simready-assets . '
          'CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . See CREDITS.md. No endorsement.')


def frames(engine, picks):
    """Yield completed top-down RGB8 pictures in request order."""
    fb = engine.resolved
    args = engine.ctx, fb, engine._keep
    resolve = Resolve(*args) if 'resolve' in engine.options else None
    ring = Downloads(*args) if 'ring' in engine.options else None
    engine.stats['downloads'] = 0

    def read():
        raw = fb.read(components=3, alignment=1)
        engine.stats['downloads'] += 1
        return np.frombuffer(raw, dtype='u1').reshape(engine.height, engine.width, 3)[::-1].copy()

    for k in picks:
        taps = shutter(k)
        samples = []
        for t, pose in taps:
            engine.draw(t, pose, *lens(t))
            if len(taps) > 1:
                if resolve:
                    resolve.add()
                else:
                    samples.append(read())
        if samples:
            yield k, np.mean(samples, axis=0, dtype=np.float32).round().astype('u1')
            continue
        if len(taps) > 1:
            resolve.finish()
        if ring:
            result = ring.submit(k)
            engine.stats['downloads'] += 1
            if result is not None:
                yield result
        else:
            yield k, read()
    if ring:
        while ring.busy:
            yield ring.collect()


@contextmanager
def encoder(ffmpeg, target):
    tmp = target.with_name('incomplete.mp4')
    cmd = [ffmpeg, '-v', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-video_size', '1920x1080', '-r', str(FPS), '-i', 'pipe:0',
           '-i', str(DATA/'mechanical.m4a'), '-map', '0:v', '-map', '1:a',
           '-map_metadata', '-1', '-metadata', 'title=The Night Shift',
           '-metadata', 'comment='+CREDIT, '-c:a', 'copy', '-vf',
           'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
           '-c:v', 'libx264', '-preset', 'fast', '-crf', '14', '-movflags', '+faststart', str(tmp)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        try:
            yield proc.stdin
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError('FFmpeg failed')
    tmp.rename(target)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('destination', type=Path, help='a new folder')
    job = ap.add_mutually_exclusive_group()
    job.add_argument('--movie', action='store_true', help='complete film with sound')
    job.add_argument('--frames', default='0,108,214,276,370', help='comma-separated frame numbers or all')
    ap.add_argument('--no-png', action='store_true', help='measure frames without writing stills')
    ap.add_argument('--features', default='all', help='none, all or comma-separated: '+', '.join(sorted(OPTIONS)))
    ap.add_argument('--ffmpeg', default='ffmpeg')
    ap.add_argument('--verify', action='store_true', help='exit nonzero for an RGB mismatch against the 4060 capture')
    args = ap.parse_args()
    options = {'all': OPTIONS, 'none': set()}.get(args.features, set(args.features.split(',')))
    if options - OPTIONS:
        ap.error('Unknown feature')
    try:
        picks = list(range(FRAMES)) if args.movie or args.frames == 'all' else [int(k) for k in args.frames.split(',')]
    except ValueError:
        ap.error('Use a comma-separated list of integers or all')
    if len(set(picks)) != len(picks) or min(picks) < 0 or max(picks) >= FRAMES:
        ap.error('Choose distinct frames in 0..374')
    if 'ring' in options and 'resolve' not in options and any(k < 89 for k in picks):
        ap.error('For multi-sample frames choose resolve with ring')
    if not (DATA/'set.json').is_file():
        ap.error('Full set required. Point NIGHT_SHIFT_DATA at the unpacked data directory; see README.md.')
    dest = args.destination
    dest.mkdir(exist_ok=False)
    ref = json.loads((ROOT/'reference.json').read_bytes())
    observed = {}
    begin = perf_counter()
    with Workshop(1920, 1080, 4096, 1) as engine:
        print(engine.device, flush=True)
        engine.setup(options)
        ready = perf_counter()

        def produce(pipe=None):
            for j, (k, picture) in enumerate(frames(engine, picks)):
                if k != picks[j]:
                    raise RuntimeError('Delivery out of order')
                data = np.ascontiguousarray(picture).tobytes()
                observed[k] = hashlib.sha256(data).hexdigest()
                if pipe is not None:
                    pipe.write(data)
                elif not args.no_png:
                    Image.fromarray(picture).save(dest/f'{k:03}.png')
            if list(observed) != picks:
                raise RuntimeError('Missing output')

        if args.movie:
            with encoder(args.ffmpeg, dest/'The Night Shift.mp4') as pipe:
                produce(pipe)
        else:
            produce()
        end = perf_counter()
        error = engine.ctx.error
        if error != 'GL_NO_ERROR':
            raise RuntimeError(error)
        mismatch = [k for k in picks if observed[k] != ref[k]]
        receipt = dict(device=engine.device, features=sorted(options), setup_s=ready-begin,
                       run_s=end-ready, total_s=end-begin, movie=args.movie, png=not(args.movie or args.no_png),
                       counts=engine.stats, mismatches=mismatch, rgb=observed)
    (dest/'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    print(len(picks), 'frames;', len(mismatch), 'different;', round(end-ready, 3), 's after setup;',
          round(end-begin, 3), 's total;', engine.stats)
    if mismatch and args.verify:
        sys.exit('Different RGB at '+str(mismatch[:12]))


if __name__ == '__main__':
    main()
