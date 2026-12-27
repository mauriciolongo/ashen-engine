# SPDX-License-Identifier: Apache-2.0
"""Reproducible local A/B. Compares RGB hashes across processes on your machine."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
# One change from none except ring, which is measured relative to resolve.
TRIALS = ['none', 'index', 'shadow', 'cull', 'resolve', 'resolve,ring', 'all']


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder', type=Path)
    ap.add_argument('--ffmpeg', default='ffmpeg')
    ap.add_argument('--full', action='store_true', help='also isolate the five features')
    ap.add_argument('--reverse', action='store_true', help='reverse the order of trials')
    args = ap.parse_args()
    args.folder.mkdir(exist_ok=False)
    trials = TRIALS if args.full else ['none', 'all']
    rows = []
    reference = None
    for mode in trials[::-1] if args.reverse else trials:
        dest = args.folder/mode.replace(',', '-')
        begin = perf_counter()
        subprocess.run([sys.executable, '-I', '-B', str(HERE/'render.py'), str(dest),
                        '--features', mode, '--movie', '--ffmpeg', args.ffmpeg], check=True)
        wall = perf_counter()-begin
        obj = json.loads((dest/'receipt.json').read_bytes())
        rgb = obj.pop('rgb')
        if list(rgb) != [str(i) for i in range(375)]:
            raise RuntimeError('Incomplete receipt')
        if reference is None:
            reference = rgb
        changed = [k for k in rgb if rgb[k] != reference[k]]
        rows.append(dict(mode=mode, wall_s=wall, local_changes=changed, **obj))
        (args.folder/'summary.json').write_text(json.dumps(rows, indent=2), encoding='utf8')
    for row in rows:
        print(f"{row['mode']:14} {row['wall_s']:7.3f} s wall, {len(row['local_changes'])} different locally")
    if any(row['local_changes'] for row in rows):
        sys.exit('Not all configurations agree on this device')


if __name__ == '__main__':
    main()
