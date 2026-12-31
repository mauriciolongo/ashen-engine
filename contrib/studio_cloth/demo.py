"""A force-controlled fabric comparison. Requires the standalone Studio cloth DLL and RC6 checkout."""
import argparse
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS, STEPS, SIZE = 24, 5, (1600, 900)
COLS, ROWS = 31, 37
WIDTH, LENGTH, TOP = .34, .42, .54
SWATCHES = [('cotton', '#d05b29'), ('denim', '#285785')]


def cut():
    flat, quads = cloth.sheet(WIDTH, LENGTH, COLS, ROWS)
    # Make three gentle gathers without stretching the horizontal edges.
    y = .014*np.sin(np.arange(COLS)*math.tau/10)
    x = np.r_[0, np.cumsum(np.sqrt((WIDTH/(COLS-1))**2 - np.diff(y)**2))]
    p = flat.copy()
    p[:, 0] = np.tile(x-x[-1]/2, ROWS)
    p[:, 1] = np.tile(y, ROWS)
    p[:, 2] += TOP
    fixed = np.zeros(len(p), bool)
    fixed[:COLS:10] = True
    return flat, quads, p, fixed


def force(t):
    # Half-cosine ramps; both panels get exactly this total external force in -Y.
    a = np.clip(min((t-.25)/.55, (2.45-t)/.4), 0, 1)
    return .075*(1-math.cos(math.pi*a))


def simulate(name):
    flat, quads, p, fixed = cut()
    spec = fabrics.fabric(name, flat, cloth.triangles(quads), fixed=fixed)
    c = cloth.Cloth(flat, **spec, damping=2.6, gust=0)
    c.p[:], c.pins[:] = p, p
    # Same impulse per unpinned vertex. Inverse mass in Studio is freedom / weight.
    dt = 1/(FPS*STEPS)
    kick = dt*c.freedom/(c.weight*np.count_nonzero(~fixed))
    mass = c.weight/c.freedom[~fixed]
    np.testing.assert_allclose((mass*kick[~fixed]).sum(), dt, rtol=1e-6)
    frames = []
    for i in range(-FPS*STEPS, 4*FPS*STEPS):
        c.v[:, 1] -= kick*force(i*dt)
        c.step(i*dt, dt, steps=24)
        if i >= 0 and i%STEPS == 0:
            frames.append(c.p.copy())
    frames = np.stack(frames)
    np.testing.assert_allclose(frames[:, fixed], np.broadcast_to(p[fixed], frames[:, fixed].shape), atol=1e-6)
    hem = frames[:, -COLS:, 2].mean(1)
    return frames, 100*(hem-hem[0])


def rig():
    scene = core.Scene(sun=core.Sun((-.76, -.62, .96), 2.2, (1, .94, .86)), ambient=.52, fog=0)
    metal = core.Material('#303337', .32, .55)
    brass = core.Material('#d9a659', .28, .72)
    mat = core.Material('#d4d1c9', .95, grain=.06)
    # Stock RC6 fits shadow depth to casters. Include the floor under the
    # apparatus, but not 64 metres of backdrop, in that fit. Flush tiles.
    edges = (-32., -.75, .75, 32.)
    for x0, x1 in zip(edges, edges[1:]):
        for y0, y1 in zip(edges, edges[1:]):
            scene.add(core.box(x1-x0, y1-y0, .1), mat, ((x0+x1)/2, (y0+y1)/2, -.1),
                      casts_shadow=(x0 < 0 < x1 and y0 < 0 < y1))
    axis = -.205
    scene.add(core.lathe([(.081, 0), (.081, .009), (.076, .014), (.025, .014), (.021, .018), (.021, .032), (.018, .035)], 80), metal, (axis,0,0))
    scene.add(core.ring(.067, .0012), brass, (axis,0,.014))
    scene.add(core.cylinder(.009, .54), metal, (axis,0,.035))
    scene.add(core.cylinder(.012, .01), brass, (axis,0,.035))
    scene.add(core.cylinder(.006, .402), metal, (-.22,0,.566), (0,90,0))
    scene.add(core.cylinder(.013, .027), brass, (axis,0,.552))
    for x in (-.223,.178):
        scene.add(core.cylinder(.008,.006), brass, (x,0,.566), (0,90,0))
    _, _, points, fixed = cut()
    for x, _, z in points[fixed]:
        scene.add(core.ring(.008,.002,36,10), brass, (x,0,.565), (0,90,0))
        scene.add(core.box(.015,.009,.024), metal, (x,0,z-.006))
        scene.add(core.cylinder(.003,.011,24), brass, (x,.0055,z+.006), (90,0,0))
    return scene


def caption(image, name, paint, rise):
    pen = ImageDraw.Draw(image)
    ink = '#20252a'
    pen.rectangle((48, 48, 55, 111), fill=paint)
    pen.text((72, 64), name.title(), font=font(44, True), fill=ink, anchor='lm')
    density = fabrics.FABRICS[name]['density']*1000
    pen.text((74, 108), f'{density:g} g/m²', font=font(23), fill=ink, anchor='lm')
    pen.text((752, 66), f'{rise:+z.1f} cm', font=font(38, True), anchor='rm', fill=ink)
    pen.text((752, 108), 'Mean hem lift', font=font(22), anchor='rm', fill=ink)


def compose(i, images):
    out = Image.new('RGB', SIZE, '#222a31')
    for j, image in enumerate(images):
        out.paste(image, (j*800, 0))
    pen = ImageDraw.Draw(out)
    pen.line((799, 32, 799, 788), '#b8b9b7', 2)
    pen.text((48, 859), '34 × 42 cm   /   identical cut', font=font(26), fill='#f0eee8', anchor='lm')
    pen.text((532, 859), 'Horizontal force', font=font(26), fill='#f0eee8', anchor='lm')
    f = force(i/FPS)
    pen.rounded_rectangle((755, 855, 990, 863), radius=4, fill='#53616b')
    if f > 0:
        pen.rounded_rectangle((755, 855, 755+235*f/.15, 863), radius=4, fill='#edbb6d')
    pen.text((1118, 859), f'{f:.2f} N', font=font(26, True), fill='#edbb6d', anchor='rm')
    pen.text((1552, 859), 'Ashen Core   /   RC6', font=font(26), fill='#f0eee8', anchor='rm')
    return out


def font(size, bold=False):
    return ImageFont.truetype(str(Path(os.environ['SystemRoot']) / 'Fonts' / ('segoeuib.ttf' if bold else 'segoeui.ttf')), size)


def render(args):
    _, quads, p, _ = cut()
    samples = []
    for name, paint in SWATCHES:
        frames, rise = simulate(name)
        print(name, 'peak lift (cm)', float(rise.max()), 'at', int(rise.argmax()), '12 frame intervals', rise[::12].round(2), flush=True)
        fabric = cloth.Fabric(quads, len(p), rounds=1, thickness=fabrics.FABRICS[name]['thickness'])
        samples.append((name, paint, frames, rise, fabric))
    camera = core.Camera.look_at((-1.9, -2.7, .94), (.035, 0, .307), fov=14.0, near=.1, far=50)
    with core.Renderer(800, 820, shadow_size=4096, samples=4) as renderer:
        print(renderer.device, flush=True)
        indices = (0, 18, 26, 32, 66, 88) if args.preview else range(4*FPS)
        for i in indices:
            images = []
            for name, paint, frames, rise, fabric in samples:
                scene = rig()
                scene.add(fabric.mesh(frames[i]), core.Material(paint, roughness=.95, grain=.3))
                image = Image.fromarray(renderer.render(scene, camera))
                caption(image, name, paint, rise[i])
                images.append(image)
            out = compose(i, images)
            if args.preview or i in (0, 26):
                out.save(args.output / f'pair-{i:02d}.png')
            yield out


def main():
    global core, cloth, fabrics
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('dll', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--contrib', type=Path, help='Parent of the studio_cloth package, if outside checkout')
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    root = args.checkout.resolve(strict=True)
    sys.path[:0] = [str(args.contrib.resolve() if args.contrib else root/'contrib'), str(root / 'Ashen Core/src')]
    import ashen_core as core
    from studio_cloth import cloth, fabrics
    cloth.load(args.dll.resolve(strict=True))
    if args.output.resolve().is_relative_to(root):
        parser.error('Output directory must be outside the checkout')
    args.output.mkdir()
    if args.preview:
        list(render(args))
        return
    command = [args.ffmpeg, '-hide_banner', '-v', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '1600x900', '-framerate', str(FPS), '-i', '-', '-an', '-c:v', 'libx264', '-crf', '16',
               '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(args.output / 'pair.mp4')]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as writer:
        for image in render(args):
            writer.stdin.write(image.tobytes())
    if writer.returncode:
        raise SystemExit(writer.returncode)


if __name__ == '__main__':
    main()
