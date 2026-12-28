"""Build Whitewater's six rock materials locally using a trusted MapSynth binary."""
import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESETS = ('cliff_side', 'rock_face_04', 'marble_cliff_03', 'dark_rock',
           'rock_boulder_cracked', 'worn_rock_natural_01')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    options = parser.parse_args()
    tool = options.executable.resolve(strict=True)
    if (HERE / 'maps').exists():
        parser.error('maps already exists. Keep earlier maps and use a fresh checkout.')
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        output = Path(work) / 'maps'
        output.mkdir()
        for name in PRESETS:
            subprocess.run([str(tool), 'preset', name, '--size', '1024', '--out', str(output)], check=True)
        expected = (HERE / 'maps.sha256').read_text(encoding='ascii').splitlines()
        matches = 0
        for row in expected:
            digest, name = row.split()
            path = output / Path(name).name
            if hashlib.sha256(path.read_bytes()).hexdigest() == digest:
                matches += 1
        print(f'{matches}/{len(expected)} PNG files match the reference build.')
        if matches != 24:
            raise SystemExit('Different maps. Check the MapSynth revision and toolchain.')
        output.rename(HERE / 'maps')


if __name__ == '__main__':
    main()
