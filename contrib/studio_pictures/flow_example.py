"""See dense flow and its limits: python -I -B flow_example.py BUILD_DIR NEW.png

Needs NumPy and Pillow >= 10.1. Pass the build directory containing studio-flow.exe
and studio-pictures.dll. The only persistent output is one new PNG. Apache-2.0.
"""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def moved(build, first, second):
    """Call the Windows CLI. Return float32 [y,x,(dx,dy)] from first to second."""
    if first.shape != second.shape or first.ndim != 3 or first.shape[2] != 3:
        raise ValueError('expected two equal-size RGB images')
    if first.dtype != np.uint8 or second.dtype != np.uint8:
        raise ValueError('expected uint8 pixels')
    h, w = first.shape[:2]
    with tempfile.TemporaryDirectory() as tmp:
        a, b, out = (Path(tmp) / name for name in ('a.png', 'b.png', 'motion.flo'))
        Image.fromarray(first).save(a)
        Image.fromarray(second).save(b)
        subprocess.run([Path(build).resolve() / 'studio-flow.exe', a, b, out], check=True)
        data = out.read_bytes()
    if len(data) != 12 + 8*w*h or struct.unpack_from('<4sii', data) != (b'PIEH', w, h):
        raise ValueError('unexpected .flo header or length')
    flow = np.frombuffer(data, '<f4', offset=12).reshape(h, w, 2)
    if not np.isfinite(flow).all():
        raise ValueError('nonfinite flow')
    return flow


def warp(source, target_to_source):
    """Gather source[y+dy,x+dx] for each target pixel, bilinear with clamped edges."""
    h, w = source.shape[:2]
    y, x = np.mgrid[:h, :w]
    u = np.clip(x + target_to_source[..., 0], 0, w-1)
    v = np.clip(y + target_to_source[..., 1], 0, h-1)
    i, j = u.astype(int), v.astype(int)
    a, b = (u-i)[..., None], (v-j)[..., None]
    k, l = np.minimum(i+1, w-1), np.minimum(j+1, h-1)
    top = (1-a)*source[j, i] + a*source[j, k]
    bottom = (1-a)*source[l, i] + a*source[l, k]
    return ((1-b)*top + b*bottom).round().astype(np.uint8)


# Layer 0 is stationary. Vectors here are forward A -> B, in pixels (right, down).
SHIFTS = np.array([[0, 0], [17, -8], [-13, 10]])


def scene(t):
    """Draw the two frames independently; keep the layer IDs for evaluation only."""
    y, x = np.mgrid[:200, :336]
    grid = (x % 24 == 0) | (y % 24 == 0)
    dots = (x % 24 - 12)**2 + (y % 24 - 12)**2 <= 4
    value = 32 + 23*grid + 68*dots + 8*np.sin(x*.18+y*.12)
    rgb = np.stack([value*.78, value, value*1.28], axis=2).astype(np.uint8)
    ids = np.zeros(x.shape, np.uint8)
    u, v = x-92-t*SHIFTS[1, 0], y-118-t*SHIFTS[1, 1]
    r = np.hypot(u, v)
    ids[r < 57] = 1
    rgb[r < 57] = [250, 142, 72]
    rgb[(r < 51) & (r >= 48) | (r < 35) & ((u//12 + v//12) % 2 == 0)] = [139, 60, 34]
    rgb[(r < 10) | ((r < 46) & ((abs(u) < 2) | (abs(v) < 2)))] = [255, 238, 191]
    u, v = x-246-t*SHIFTS[2, 0], y-75-t*SHIFTS[2, 1]
    box = (abs(u) < 59) & (abs(v) < 45)
    ids[box] = 2
    rgb[box] = [64, 202, 195]
    rgb[box & (abs(u) < 42) & (abs(v) < 28) & ((u+v) % 16 < 7)] = [24, 84, 99]
    rgb[(abs(u)-49)**2 + (abs(v)-35)**2 <= 16] = [230, 255, 243]
    return rgb, ids


def arrows(target, flow):
    image = Image.fromarray((target*.46).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for y in range(10, image.height, 20):
        for x in range(10, image.width, 20):
            dx, dy = flow[y, x]
            if np.hypot(dx, dy) < 2:
                continue
            u, v = x+dx, y+dy
            draw.line((x, y, u, v), 'white', 1)
            for s in (-1, 1):
                draw.line((u, v, u-.25*dx+s*.16*dy, v-.25*dy-s*.16*dx), 'white', 1)
    return image


def example(build, output):
    a, old = scene(0)
    b, now = scene(1)
    # Gather, don't scatter: the CLI's FIRST frame is the grid on which it returns vectors.
    flow = moved(build, b, a)
    estimate = warp(a, flow)
    truth = -SHIFTS[now]
    visible = (now != 0) | (old == 0)  # background uncovered in B has no match in A
    if not np.array_equal(warp(a, truth)[visible], b[visible]):
        raise AssertionError('invalid synthetic correspondences')
    epe = np.linalg.norm(flow-truth, axis=2)
    before, after = [np.abs(im.astype(float)-b).mean(axis=2) for im in (a, estimate)]
    print(f'All pixels, mean absolute RGB error (0..255): {before.mean():.3f} -> {after.mean():.3f}')
    print(f'After: visible {after[visible].mean():.3f}; newly revealed {after[~visible].mean():.3f}')
    for i, name in enumerate(('background', 'disk', 'plate')):
        mask = visible & (now == i)
        median = np.median(flow[mask], axis=0)
        print(f'{name}: B->A truth {-SHIFTS[i]}, median {median.round(2)}, median endpoint error {np.median(epe[mask]):.3f} px')
        np.testing.assert_allclose(median, -SHIFTS[i], atol=1.)
    if after.mean() >= before.mean():
        raise AssertionError('warp did not improve on copying A')

    def residual(errors):
        return Image.fromarray(np.minimum(255, 2*errors).round().astype(np.uint8))

    panels = [('A    Source', Image.fromarray(a)), ('B    Target', Image.fromarray(b)),
              ('B    Estimated from A', Image.fromarray(estimate)),
              ('B to A    Sampling vectors', arrows(b, flow)),
              (f'Before    MAE {before.mean():.2f}', residual(before)),
              (f'After    MAE {after.mean():.2f}', residual(after))]
    sheet = Image.new('RGB', (1080, 616), '#101823')
    draw = ImageDraw.Draw(sheet)

    def label(x, y, text, size=16, color='#edf3f8'):
        draw.text((x, y), text, fill=color, font=ImageFont.load_default(size=size))

    label(24, 16, 'Dense optical flow', 25)
    label(349, 22, 'Motion A to B in pixels:   disk (+17, -8)     plate (-13, +10)     background (0, 0)', 16, '#abd0da')
    for i, (title, image) in enumerate(panels):
        x, y = 24 + (i % 3)*348, 64 + (i // 3)*248
        label(x, y, title, 17)
        sheet.paste(image, (x, y+28))
    label(24, 562, 'Arrows point back to A (lengths in pixels). White shows larger residuals: mean absolute RGB error x2, clipped at 255.')
    label(24, 586, 'Exposed background has no match in A. A small residual does not prove correct motion on flat or repeated patterns.', 15, '#abd0da')
    with output.open('xb') as file:
        sheet.save(file, format='PNG')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    example(args.build, args.output)
