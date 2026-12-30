# SPDX-License-Identifier: Apache-2.0
"""Opt-in silent H.264 output. No Core edits, encoder binaries or installation."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
import os
import subprocess as sp

import numpy as np


ENCODERS = ('h264_nvenc', 'h264_qsv', 'libx264')


def _validate(width, height, fps, mbps):
    if not all(type(v) is int and v > 0 for v in (width, height, fps, mbps)):
        raise ValueError('Expected positive integer dimensions, fps and Mb/s')
    if width % 2 or height % 2:
        raise ValueError('4:2:0 needs even dimensions; no implicit crop or resize')


def _command(ffmpeg, width, height, fps, codec, mbps, bottom_up):
    cmd = [str(ffmpeg), '-nostdin', '-hide_banner', '-loglevel', 'error', '-xerror', '-n']
    if codec == 'h264_qsv' and os.name == 'nt':
        cmd += ['-init_hw_device', 'd3d11va=igpu:,vendor_id=0x8086',
                '-init_hw_device', 'qsv=qs@igpu', '-filter_hw_device', 'qs']
    pix = 'rgba' if bottom_up else 'rgb24'
    fmt = 'nv12' if codec == 'h264_qsv' else 'yuv420p'
    vf = ('vflip,' if bottom_up else '') + 'scale=out_color_matrix=bt709:out_range=tv,format=' + fmt
    cmd += ['-f', 'rawvideo', '-pixel_format', pix, '-video_size', f'{width}x{height}',
            '-framerate', str(fps), '-i', 'pipe:0', '-an', '-vf', vf, '-color_range', 'tv',
            '-color_primaries', 'bt709', '-colorspace', 'bt709', '-color_trc', 'bt709',
            '-c:v', codec, '-profile:v', 'high', '-g', str(2*fps), '-b:v', f'{mbps}M',
            '-maxrate', f'{mbps*1500}k', '-bufsize', f'{mbps*1600}k']
    if codec == 'h264_nvenc':
        cmd += ['-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-spatial-aq', '1', '-aq-strength', '7']
    else:
        cmd += ['-preset', 'medium' if codec == 'h264_qsv' else 'fast']
    return cmd


def select_encoder(width, height, fps, *, encoder='auto', mbps=12,
                   ffmpeg='ffmpeg', bottom_up=False):
    """Try an actual frame at the requested settings, not just ffmpeg -encoders."""
    _validate(width, height, fps, mbps)
    if encoder not in (*ENCODERS, 'auto'):
        raise ValueError('Unknown encoder')
    errors = []
    blank = bytes(width * height * (4 if bottom_up else 3))
    for codec in ENCODERS if encoder == 'auto' else (encoder,):
        cmd = _command(ffmpeg, width, height, fps, codec, mbps, bottom_up)
        try:
            trial = sp.run(cmd + ['-frames:v', '1', '-f', 'h264', 'pipe:1'],
                           input=blank, capture_output=True, timeout=30)
        except sp.TimeoutExpired:
            errors.append(codec + ': probe timed out')
            continue
        if trial.returncode == 0 and trial.stdout:
            return codec
        errors.append(codec + ': ' + trial.stderr[-800:].decode(errors='replace'))
    raise RuntimeError('No usable encoder at these settings:\n' + '\n'.join(errors))


@contextmanager
def _publication(target):
    dest = Path(target).absolute()
    if dest.suffix.lower() != '.mp4':
        raise ValueError('Expected .mp4')
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / 'pending.mp4'
        yield tmp
        if not tmp.is_file() or not tmp.stat().st_size:
            raise RuntimeError('No movie produced')
        # Publish without replacing a competing writer. Same filesystem.
        if os.name == 'nt':
            os.rename(tmp, dest)
        else:
            os.link(tmp, dest)


@contextmanager
def _sink(target, width, height, fps, count, codec, mbps, ffmpeg, bottom_up):
    if type(count) is not int or count <= 0:
        raise ValueError('Expected a positive frame count')
    if codec not in ENCODERS:
        raise ValueError('Select an encoder before starting a take')
    _validate(width, height, fps, mbps)
    cmd = _command(ffmpeg, width, height, fps, codec, mbps, bottom_up)
    with _publication(target) as tmp, TemporaryFile() as log:
        proc = sp.Popen(cmd + ['-movflags', '+faststart', str(tmp)], stdin=sp.PIPE, stderr=log)
        sent = 0

        def diagnostic():
            log.seek(0, 2)
            log.seek(max(0, log.tell()-2000))
            return RuntimeError('FFmpeg failed: ' + log.read().decode(errors='replace'))

        def send(frame):
            nonlocal sent
            if sent >= count:
                raise ValueError('Too many frames')
            if bottom_up:
                if not isinstance(frame, bytes) or len(frame) != width*height*4:
                    raise ValueError('Expected one packed bottom-up RGBA8 frame')
                data = frame
            else:
                image = np.asarray(frame)
                if image.shape != (height, width, 3) or image.dtype != np.uint8:
                    raise ValueError('Expected top-down H x W x 3 uint8')
                data = memoryview(np.ascontiguousarray(image)).cast('B')
            if proc.stdin.write(data) != len(data):
                raise BrokenPipeError('Short frame write')
            sent += 1

        try:
            yield send
            if sent != count:
                raise ValueError(f'Expected {count} frames, received {sent}')
            proc.stdin.close()
            if proc.wait(timeout=120) != 0:
                raise diagnostic()
        except BrokenPipeError as exc:
            proc.wait(timeout=10)
            raise diagnostic() from exc
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if not proc.stdin.closed:
                try:
                    proc.stdin.close()
                except OSError:
                    # Only on abort: Windows may report EINVAL when the killed
                    # reader disappears. Do not mask the original exception.
                    pass


def write_movie(target, images, width, height, fps, count, *, encoder='auto',
                mbps=12, ffmpeg='ffmpeg'):
    """Consume exactly count top-down RGB8 arrays. Return selected codec."""
    codec = select_encoder(width, height, fps, encoder=encoder, mbps=mbps, ffmpeg=ffmpeg)
    with _sink(target, width, height, fps, count, codec, mbps, ffmpeg, False) as send:
        for image in images:
            send(image)
    return codec
