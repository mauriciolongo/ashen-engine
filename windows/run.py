"""Windows Studio City development launcher. No setup, updater or background workers."""
import argparse
import json
import math
import os
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def prepare():
    if not (sys.flags.isolated and sys.dont_write_bytecode and sys.platform == 'win32'
            and sys.version_info[:2] == (3, 14) and sys.maxsize > 2**32):
        raise SystemExit('Use Windows x64 CPython 3.14 with -I -B.')
    if os.getenv('ASHEN_ASKED'):
        raise SystemExit('Use this launcher locally, not from a viewer or agent service.')
    os.environ['OPENBLAS_NUM_THREADS'] = '1'
    sys.path[:0] = [str(p) for p in (HERE, ROOT / 'linux/lib', ROOT / 'linux', ROOT / 'mac')]


def preview(args):
    from ashen_core import Renderer
    from studio.grow import seen
    from studio.scene import Shot
    from PIL import Image
    if args.output.suffix.lower() != '.png' or args.output.exists():
        raise SystemExit('Choose a new .png file.')
    if args.scene.suffix.lower() != '.json':
        raise SystemExit('Expected a local Studio City scene (.json).')
    data = json.loads(args.scene.read_text(encoding='utf-8-sig'))
    if not math.isfinite(args.at) or not 0 <= args.at <= data['duration']:
        raise SystemExit('Choose a time within the shot in seconds.')
    width, height = args.width, args.width * 9 // 16
    shot = Shot(data, city_pixels=height)
    scene, camera = shot.frame(args.at)
    # Like Drawing, prepare vegetation cutouts before choosing the surface shader.
    seen(scene, camera, width / height, height)
    with Renderer(width, height, 1024, 4, subframes=4, lighting=args.light, lifelike=args.lifelike) as renderer:
        pixels = renderer.render(scene, camera)
        with args.output.open('xb') as f:
            Image.fromarray(pixels).save(f, 'PNG')
        print(json.dumps(dict(output=str(args.output.resolve()), at=args.at, device=renderer.device), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest='command')
    commands.add_parser('doctor', help='Check the WGL context')
    script = commands.add_parser('script', help='Execute a trusted local Python program with the Studio API')
    script.add_argument('file', type=Path)
    script.add_argument('args', nargs=argparse.REMAINDER)
    picture = commands.add_parser('preview', help='One frame of a trusted, self-contained JSON scene')
    picture.add_argument('scene', type=Path)
    picture.add_argument('output', type=Path)
    picture.add_argument('--at', type=float, default=0.0)
    picture.add_argument('--width', default=960, type=int, choices=[320, 640, 960, 1280, 1920])
    picture.add_argument('--light', default='raster', choices=['raster', 'reflections', 'gi'])
    picture.add_argument('--lifelike', action='store_true')
    args = parser.parse_args()
    prepare()
    if args.command == 'doctor':
        import gl
        ctx = gl.create_standalone_context(require=410)
        try:
            print(json.dumps({k: ctx.info[k] for k in ('GL_VENDOR', 'GL_RENDERER', 'GL_VERSION')}, indent=2))
        finally:
            ctx.release()
    elif args.command == 'script':
        path = args.file.resolve(strict=True)
        if path.suffix.lower() != '.py' or not path.is_file():
            parser.error('Expected a trusted Python file.')
        sys.argv = [str(path), *args.args]
        runpy.run_path(str(path), run_name='__main__')
    else:
        preview(args)


if __name__ == '__main__':
    main()
