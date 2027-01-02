"""Matched-pose check for Studio City's optional hair coverage; no film or external assets.
Original study by Mauricio Longo and Tony (AI collaborator), Greisson.
Uses the engine's own test_hair_coverage.strands, asking and HOW.
"""
import argparse
import importlib.metadata as meta
import json
from pathlib import Path
import platform
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from meter import Meter


# Same native raster and rendering pipeline at all sample counts. No resizing.
FRAMES = 17
BOX = np.s_[40:120, 40:120]
RUNS = [('reference', 64, 0), ('half', 32, 0), ('off', 4, 0),
        ('light', 4, .35), ('proposed', 4, .65), ('full', 4, 1)]


def take(samples, strength):
    from ashen_core import Renderer
    from studio.direct import Stage
    from test_hair_coverage import HOW, asking, strands
    parts = strands()
    settings = dict(HOW)
    light, direction = settings.pop('lighting'), settings.pop('sun')
    results = []
    with asking(strength), Renderer(160, 160, 1024, 1, subframes=samples,
                                    lifelike=True, lighting=light) as r:
        for frame in range(FRAMES):
            shift = (frame-8)*.00017
            stage = Stage(0, 1)
            stage.camera((0, -.01+shift, .8), (0, shift, 0), 10)
            stage.light(direction, **settings, color=(1, 1, 1), fog=0)
            stage.add(parts, name='hair')
            pixels = r.render(stage.scene, stage.view)
            if pixels.shape != (160, 160, 3) or pixels.dtype != np.uint8:
                raise RuntimeError('Expected native RGB8')
            if (r.device.get('looks') or {}).get('ASHEN_HAIR_COVERAGE', 0) != strength:
                raise RuntimeError('Wrong coverage setting in renderer receipt')
            if r.ctx.error != 'GL_NO_ERROR':
                raise RuntimeError('OpenGL error')
            results.append(pixels[BOX].copy())
        device = {k: r.ctx.info[k] for k in ('GL_VENDOR', 'GL_RENDERER', 'GL_VERSION')}
    if all(np.array_equal(results[0], a) for a in results[1:]):
        raise RuntimeError('Motion missing')
    return results, device


def contrast_gain(frames, truth):
    """Slope of vertical RGB differences against the reference, within the lock."""
    def edges(sequence):
        return np.diff(np.asarray(sequence, dtype='f8')[:, 16:64, 16:64], axis=1)
    x, y = edges(truth), edges(frames)
    power = np.sum(x*x)
    if not power:
        raise ValueError('No reference edges')
    return float(np.sum(x*y) / power)


def score(frames, truth):
    m = Meter()
    for i, (a, b) in enumerate(zip(frames, truth, strict=True)):
        m.add(i, a, b)
    return dict(m.result(), interior_edge_gain=contrast_gain(frames, truth))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('studio', type=Path, help='Trusted Studio City checkout root')
    parser.add_argument('report', type=Path, help='New JSON path')
    args = parser.parse_args()
    if args.report.exists():
        parser.error('Use a new report path')
    root = args.studio.resolve(strict=True)
    sys.path[:0] = [str(root/'linux/tests')]
    if sys.platform != 'win32':
        sys.path[1:1] = [str(root/d) for d in ('linux/lib', 'linux', 'mac')]
    import ashen_core
    if Path(ashen_core.__file__).resolve().parent != root/'linux/lib/ashen_core':
        raise RuntimeError('Expected the Studio OpenGL backend, not installed Core')
    data = dict(platform=platform.platform(), python=platform.python_version(),
                versions={p: meta.version(p) for p in ('numpy','moderngl','glcontext','Pillow')},
                frames=FRAMES, crop_xywh=[40,40,80,80], shift_metres_per_frame=.00017,
                runs=RUNS, metrics={})
    takes = {}
    for name, n, strength in RUNS:
        print(name, n, strength, flush=True)
        frames, device = take(n, strength)
        if data.setdefault('device', device) != device:
            raise RuntimeError('Different graphics devices')
        takes[name] = frames
    if all(np.array_equal(a,b) for a,b in zip(takes['off'], takes['proposed'])):
        raise RuntimeError('Coverage had no effect')
    for ref in ('reference', 'half'):
        data['metrics'][ref] = {k:score(v, takes[ref]) for k,v in takes.items() if k != ref}
    with args.report.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, allow_nan=False)
    for name, row in data['metrics']['reference'].items():
        print(name, 'change RMS, spatial MAE (8-bit levels):',
              *(round(row[k]*255, 4) for k in ('change_rmse', 'mean_absolute_error')))


if __name__ == '__main__':
    main()
