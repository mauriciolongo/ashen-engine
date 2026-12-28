"""Encode a completed Whitewater dive or full flight with an external FFmpeg."""
import argparse
import json
from pathlib import Path
import subprocess

CREDIT = ('Ashen Reach by Nick, Copyright 2026 Nick. Art: CC BY 4.0 '
          'https://creativecommons.org/licenses/by/4.0/ (no warranty). '
          'https://github.com/nkieswetter/ashen-engine/releases/tag/v0.1.0rc6 . '
          'Changed camera, sky, river, falls, spray, impact waves and droplets, '
          'canyon atmosphere and lighting, mountains, cliffs, fitted city wall, '
          'planting, shadowing, materials and post; H.264. USGS 3DEP n44w111 '
          '20250122 fictional adaptation. No endorsement. MapSynth by xirtus.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('take', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    opt = parser.parse_args()
    folder = opt.take.resolve()
    output = opt.output.resolve()
    if output.exists() or output.suffix.lower() != '.mp4':
        parser.error('Choose a new .mp4 output.')
    receipt = json.loads((folder / 'receipt.json').read_bytes())
    frames = {'full': range(1110), 'dive': range(330, 510)}.get(receipt['mode'])
    if not frames or receipt['denied'] or receipt['fps'] != 30 or (folder / 'Incomplete.html').exists():
        parser.error('Expected a successful full or dive take.')
    names = [f'F{k:03}.png' for k in frames]
    if [r['png'] for r in receipt['frames']] != names or any(not (folder / n).is_file() for n in names):
        parser.error('Missing or unexpected frames.')
    # Keep printf-style input patterns independent of the absolute directory name.
    ffmpeg = str(Path(opt.ffmpeg).resolve()) if Path(opt.ffmpeg).is_file() else opt.ffmpeg
    cmd = [ffmpeg, '-v', 'error', '-xerror', '-n', '-nostdin', '-framerate', '30',
           '-start_number', str(frames.start), '-i', 'F%03d.png', '-frames:v', str(len(names)),
           '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-an',
           '-c:v', 'libx264', '-preset', 'fast', '-crf', '15', '-colorspace', 'bt709',
           '-color_trc', 'bt709', '-color_primaries', 'bt709', '-movflags', '+faststart',
           '-metadata', 'title=Soundings | Whitewater', '-metadata', 'comment=' + CREDIT, str(output)]
    subprocess.run(cmd, cwd=folder, check=True)


if __name__ == '__main__':
    main()
