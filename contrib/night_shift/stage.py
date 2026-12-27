# SPDX-License-Identifier: Apache-2.0
"""The Night Shift: a local specialization of Ashen Core 0.1.0rc6 Renderer."""
import json
import os
from pathlib import Path

import moderngl as gl
import numpy as np
from PIL import Image
from ashen_core import Renderer
from ashen_core.renderer import _matrix, _sun_matrix, unit

from bank import banks
from ashen_core.indexed import upload
from ashen_core.frustum import visible
from ashen_core.shadow_cache import ShadowState
from ashen_core.optics import Optics

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('NIGHT_SHIFT_DATA', ROOT/'data')).resolve()


class Workshop(Renderer):
    def setup(self, options):
        self.options = options
        self.stats = dict(samples=0, shadow_passes=0, surface_draws=0,
                          triangles=0, mesh_bytes=0, shadow_draws=0)
        self.optics = Optics(self, 4)
        self.surface_program = p = self._keep(self.ctx.program(
            vertex_shader=(ROOT/'shop.vert').read_text(encoding='utf8'),
            fragment_shader=(ROOT/'shop.frag').read_text(encoding='utf8')))
        scene = json.loads((DATA/'set.json').read_bytes())
        self.items = scene['items']
        self.meshes = []
        bounds = []
        for v, ix in banks(DATA/'mesh.bin', scene['meshes']):
            lo, hi = v[:, :3].min(0).astype(float), v[:, :3].max(0).astype(float)
            bounds.append(((hi+lo)*.5, (hi-lo)*.5))
            buf, indices, size = upload(self.ctx, self._keep, v, ix, indexed='index' in options)
            self.stats['mesh_bytes'] += size
            color = self._keep(self.ctx.vertex_array(p, [(buf, '3f 3f 2f', 'point', 'normal', 'st')], indices))
            depth = self._keep(self.ctx.vertex_array(self.depth, [(buf, '3f 20x', 'point')], indices))
            self.meshes.append((color, depth, len(ix)//3))
        ids = [item['mesh'] for item in self.items]
        self.centers, self.extents = np.asarray(bounds)[ids].transpose(1, 0, 2)
        self.models = np.tile(np.eye(4), (len(ids), 1, 1))
        self.models[:, :3] = [item['matrix'] for item in self.items]
        self.motion = np.load(DATA/'motion.npy', allow_pickle=False)
        self.moving = np.asarray(scene['moving'])
        if self.motion.shape != (642, len(self.moving), 3, 4) or not np.isfinite(self.motion).all():
            raise ValueError('Unexpected pose bank')
        self.casters = np.flatnonzero([item['shadow'] for item in self.items])
        self.cache = ShadowState()
        self.light = _sun_matrix(np.array([[-.94, -.46, -.23], [.88, .49, .55]]), unit(scene['sun'], 'key'))
        _matrix(p, 'sun_matrix', self.light)
        _matrix(p, 'reference', np.eye(4))
        for name, value in dict(shadow_map=0, caster_slope_map=2, pigment_map=3,
                                orm_map=4, bump_map=5, shadows_on=True,
                                soft_bounds=tuple(scene['bounds'])).items():
            p[name].value = value
        self.maps = [self.texture(f'map{i:02}.png', 3) for i in range(scene['maps'])]
        for slot, (file, name) in enumerate([('weight', 'punch'), ('plate', 'asset_plate'),
                                              ('contact', 'soft_mask')], 6):
            self.texture(file+'.png', 1).use(slot)
            p[name].value = slot
        self.parts = [self.meshes[i] for i in ids]
        self.normal = np.linalg.inv(self.models[:, :3, :3]).transpose(0, 2, 1).copy()

    def texture(self, name, channels):
        with Image.open(DATA/name) as image:
            t = self._keep(self.ctx.texture(image.size, channels, image.tobytes(), alignment=1))
        t.build_mipmaps()
        if channels == 1:
            t.repeat_x = t.repeat_y = False
        else:
            t.anisotropy = 8
        return t

    def shadows(self):
        self.shadow_target.use()
        self.shadow_target.clear(depth=1)
        self.stats['shadow_passes'] += 1
        self.stats['shadow_draws'] += len(self.casters)
        for i in self.casters:
            _matrix(self.depth, 'sun_matrix', self.light @ self.models[i])
            self.parts[i][1].render()

    def draw(self, t, pose, camera, focus, aperture):
        self.stats['samples'] += 1
        self.models[self.moving, :3] = self.motion[pose]
        self.normal[self.moving] = np.linalg.inv(self.models[self.moving, :3, :3]).transpose(0, 2, 1)
        self.ctx.enable_only(gl.DEPTH_TEST)
        if 'shadow' in self.options:
            self.cache.ensure(self.light, self.casters, self.models, self.shadows)
        else:
            self.shadows()
        self.optics.buffer.use()
        self.optics.buffer.clear(.001, .004, .01, 15., depth=1)
        self.shadow.use(0)
        self.caster_slope.use(2)
        p = self.surface_program
        vp = camera.matrix(self.width/self.height)
        _matrix(p, 'camera_matrix', vp)
        p['eye'].value = tuple(camera.eye)
        p['forward0'].value = tuple(unit(np.subtract(camera.target, camera.eye), 'aim'))
        p['clock0'].value = t
        if 'cull' in self.options:
            selected = np.flatnonzero(visible(vp, self.models, self.centers, self.extents))
        else:
            selected = range(len(self.items))
        self.stats['surface_draws'] += len(selected)
        for i in selected:
            obj = self.items[i]
            _matrix(p, 'model', self.models[i])
            _matrix(p, 'normal_matrix', self.normal[i])
            p['pigment'].value = tuple(obj['rgb'])
            p['finish'].value = tuple(obj['finish'])
            p['mode'].value = obj['mode']
            p['maps'].value = len(obj['maps'])
            for slot, key in enumerate(obj['maps'], 3):
                self.maps[key].use(slot)
            if 'reference' in obj:
                _matrix(p, 'reference', np.asarray(obj['reference']))
                p['extent_mm'].value = tuple(obj['extent'])
                p['seed'].value = obj['seed']
            vao, _, triangles = self.parts[i]
            self.stats['triangles'] += triangles
            vao.render()
        self.optics.finish(camera.fov, focus, aperture, 3.6)
