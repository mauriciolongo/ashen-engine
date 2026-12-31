"""A pinned cotton rectangle in a breeze. No renderer or files needed."""
from pathlib import Path
import sys

import numpy as np

if __name__ == '__main__':
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here.parent), str(here.parents[1] / 'Ashen Core/src')]

from ashen_core import Material, Scene
from studio_cloth import cloth, fabrics


def panel():
    points, quads = cloth.sheet(.4, .3, 17, 13)
    fixed = points[:, 2] == 0
    spec = fabrics.fabric('cotton', points, cloth.triangles(quads), fixed=fixed)
    sheet = cloth.Cloth(points, **spec, gust=0, damping=3)
    for frame in range(30):
        sheet.step(frame/60, 1/60, wind=(0, 1.5, 0), steps=48)
    surface = cloth.Fabric(quads, len(points), rounds=0, thickness=fabrics.FABRICS['cotton']['thickness'])
    scene = Scene()
    scene.add(surface.mesh(sheet.p), Material('#888888', roughness=.85))
    return scene, sheet


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python -I -B example.py ABSOLUTE_DLL_PATH')
    cloth.load(sys.argv[1])
    scene, sheet = panel()
    mesh = scene.objects[0].mesh
    print(f'{type(mesh).__module__}.{type(mesh).__name__}: {len(mesh.positions)//3} triangles, '
          f'{len(sheet.p)} particles, {len(sheet.hinges)} hinges, '
          f'mean hem displacement {np.mean(sheet.p[-17:, 1]):.6f} m')
