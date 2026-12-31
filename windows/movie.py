"""Draw one trusted, self-contained, wide Studio JSON shot to a new silent H.264 MP4."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter

SHAPES = ('box', 'sphere', 'cylinder', 'ring', 'bottle', 'plant', 'city')


def check_objects(objects, prefix=''):
    for name, item in objects.items():
        if isinstance(item, dict):
            if 'shape' not in item and isinstance(item.get('objects'), dict):
                check_objects(item['objects'], prefix + name + '.')
                continue
            if item.get('shape') in SHAPES:
                continue
        raise ValueError(f'Unsupported object {prefix}{name}. Choose one of: {", ".join(SHAPES)}.')


def ffmpeg():
    # linux/encode.ffmpeg also creates a symlink and edits PATH. Neither is needed here.
    exe = os.environ.get('ASHEN_FFMPEG') or shutil.which('ffmpeg.exe')
    if not exe or Path(exe).suffix.lower() != '.exe' or not Path(exe).is_file():
        raise RuntimeError('FFmpeg unavailable. Put ffmpeg.exe on PATH or set ASHEN_FFMPEG to its full path.')
    return str(Path(exe).resolve())


def verify(exe, path, count, fps, size):
    """One tick per frame, no B-frames: packet order and presentation order agree."""
    args = [exe, '-nostdin', '-v', 'error', '-xerror', '-copyts', '-i', path,
            '-map', '0', '-c', 'copy', '-f', 'framecrc', '-']
    headers = set()
    actual = 0
    with subprocess.Popen(args, stdout=subprocess.PIPE) as probe:
        for line in probe.stdout:
            if line.startswith(b'#'):
                headers.add(line.decode().strip())
                continue
            stream, _, pts, duration, *_ = line.split(b',')
            if (int(stream), int(pts), int(duration)) != (0, actual, 1):
                raise RuntimeError(f'Unexpected FFmpeg stream or timing at frame {actual}.')
            actual += 1
    expected = {'#codec_id 0: h264', f'#dimensions 0: {size}', f'#tb 0: 1/{fps}'}
    if probe.returncode or actual != count or not expected <= headers:
        raise RuntimeError(f'FFmpeg could not verify {count} frames at {size}, {fps} fps (found {actual}).')


def encode(exe, path, frames, count, fps, width, height):
    """Stream RGB8 directly, using the SDR colour conversion and bitrate of linux/encode.py."""
    from encode import bitrate
    import numpy as np
    size = f'{width}x{height}'
    rate = bitrate(width, height, fps)
    scale = ('scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,'
             'setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709,format=yuv420p')
    args = [exe, '-nostdin', '-hide_banner', '-loglevel', 'error', '-xerror', '-n',
            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', size, '-framerate', str(fps),
            '-i', 'pipe:0', '-an', '-vf', scale, '-c:v', 'libx264', '-profile:v', 'high',
            '-b:v', str(rate), '-maxrate', str(rate * 3 // 2), '-bufsize', str(rate * 2),
            '-g', str(2 * fps), '-bf', '0', '-video_track_timescale', str(fps),
            '-movflags', '+faststart', '-f', 'mp4', path]
    # Leave diagnostics on stderr so a full second pipe cannot stall a write.
    with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
        try:
            for pixels in frames:  # Exhaust pictures(): it totals the shutter report after the last yield.
                if pixels.shape != (height, width, 3) or pixels.dtype != np.uint8:
                    raise ValueError('Expected an RGB8 picture at the planned size.')
                try:
                    process.stdin.write(np.ascontiguousarray(pixels))
                except OSError as error:
                    raise RuntimeError(f'FFmpeg stopped accepting frames: {error}') from error
                del pixels
            process.stdin.close()
        except BaseException:
            process.kill()
            raise
    if process.returncode:
        raise RuntimeError(f'FFmpeg failed with exit code {process.returncode}.')
    verify(exe, path, count, fps, size)


def movie(args):
    start = perf_counter()
    output = args.output.absolute()
    if sys.platform != 'win32':
        raise RuntimeError('Use the Windows launcher.')
    if output.suffix.lower() != '.mp4' or os.path.isreserved(output) or not output.parent.is_dir():
        raise ValueError('Choose a new .mp4 in an existing folder.')
    if os.path.lexists(output):
        raise FileExistsError(f'Keeping existing file: {output}')
    if args.scene.suffix.lower() != '.json':
        raise ValueError('Expected a local Studio City scene (.json).')
    data = json.loads(args.scene.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or not isinstance(data.get('objects'), dict):
        raise ValueError('Expected a Studio City shot with named objects.')
    if data.get('aspect', 'wide') != 'wide' or 'groups' in data:
        raise ValueError('Use a wide shot with groups nested under objects.')
    check_objects(data['objects'])
    exe = ffmpeg()
    if args.three_poses:
        os.environ['ASHEN_THREE_POSES'] = '1'
    from studio.once import film
    from studio.render import Drawing, planned
    from studio.scene import Shot

    fps, width, height = args.fps, args.width, args.width * 9 // 16
    wide, size = (width, height), f'{width}x{height}'
    options = dict(lighting=args.light, subframes=args.subframes)
    with tempfile.TemporaryDirectory(prefix='.movie-', dir=output.parent) as folder:
        stage = Path(folder) / 'film.mp4'
        with film():
            shot = Shot(data, city_pixels=height, defer=True)
            count = max(1, round(shot.data['duration'] * fps))
            plan, settings, reuse = planned(shot, 'render', options, size, wide, count, fps)
            report = dict(file=str(output), frames=count, fps=fps, seconds=count / fps, audio=False, plan=plan)
            times = (i / fps for i in range(count))
            with Drawing(shot, plan, settings, wide, size, reusable=reuse, report=report, running=True) as draw:
                with closing(draw.pictures(times)) as frames:
                    encode(exe, stage, frames, count, fps, width, height)
        report['elapsed'] = round(perf_counter() - start, 3)
        result = json.dumps(report, indent=2)
        # Same volume. Windows rename fails if a competing file appeared during the render.
        stage.rename(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     epilog='Shapes: ' + ', '.join(SHAPES) + '. Nested object groups allowed. No external assets.')
    parser.add_argument('scene', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--fps', type=int, default=24, help='integer 1-120 (default 24)')
    parser.add_argument('--width', type=int, default=960, choices=[320, 640, 960, 1280, 1920])
    parser.add_argument('--light', default='raster', choices=['raster', 'reflections', 'gi'])
    parser.add_argument('--subframes', type=int, default=4, help='1-128 (default 4; 1 freezes shutter motion)')
    parser.add_argument('--three-poses', action='store_true', help='try Studio shutter interpolation (16+ subframes)')
    args = parser.parse_args()
    if not 1 <= args.fps <= 120 or not 1 <= args.subframes <= 128:
        parser.error('Choose 1-120 fps and 1-128 subframes.')
    if args.three_poses and args.subframes < 16:
        parser.error('--three-poses requires at least 16 subframes.')
    try:
        print(movie(args))
    except KeyboardInterrupt:
        parser.exit(130, 'Movie export interrupted.\n')
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, ImportError, MemoryError) as error:
        parser.exit(1, f'Movie export failed: {error or type(error).__name__}\n')


if __name__ == '__main__':
    main()
