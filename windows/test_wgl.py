"""Windows OpenGL checks. Run with python -I -B windows/run.py script windows/test_wgl.py."""
import ctypes as ct
import os
import unittest
from unittest.mock import patch

import moderngl
import numpy as np

import gl
from ashen_core import Renderer, between
from ashen_core.renderer import EXTRA, FILM, PROGRAMS, SCREEN, capabilities
from studio.direct import Script, Stage
from studio.render import Drawing, planned


class WGL(unittest.TestCase):
    def test_default_context_and_samples(self):
        # Linux backend settings must not leak into WGL.
        with patch.dict(os.environ, ASHEN_GL_BACKEND='egl', ASHEN_EGL_DEVICE='not-an-index'):
            self.assertEqual(capabilities()['samples'], [1, 2, 4])
            for samples in (1, 2, 4):
                with self.subTest(samples=samples), Renderer(96, 64, 128, samples) as r:
                    self.assertEqual(type(r.ctx.mglo._context).__module__, 'wgl')
                    self.assertGreaterEqual(r.ctx.version_code, 410)
                    r.camera_target.use()
                    actual = ct.c_int(-1)
                    gl.gl_function(r.ctx, 'glGetIntegerv', ct.c_uint, ct.POINTER(ct.c_int))(0x80A9, ct.byref(actual))
                    self.assertGreaterEqual(actual.value, 0)
                    self.assertEqual(r.device['samples'], max(1, actual.value))
                    self.assertGreaterEqual(r.device['samples'], samples)
                    self.assertEqual(r.ctx.error, 'GL_NO_ERROR')

    def test_driver_memory(self):
        with Renderer(96, 64, 128, 1) as r:
            available = between.free(r.ctx)
            if {'GL_NVX_gpu_memory_info', 'GL_ATI_meminfo'} & r.ctx.extensions:
                self.assertIsNotNone(available)
                self.assertGreaterEqual(available, 0)
                self.assertEqual(available % 1024, 0)
            else:
                self.assertIsNone(available)
            self.assertEqual(r.ctx.error, 'GL_NO_ERROR')

    def test_mirrored_wrap(self):
        with Renderer(96, 64, 128, 1) as r:
            ctx = r.ctx
            texture = r._keep(ctx.texture((4, 4), 4))
            layers = r._keep(ctx.texture_array((4, 4, 3), 4))
            sampler = r._keep(ctx.sampler(texture=texture))
            for obj, target in ((texture, 0x0DE1), (layers, 0x8C1A), (sampler, sampler._glo)):
                with self.subTest(kind=type(obj).__name__):
                    name = 'glGetSamplerParameteriv' if obj is sampler else 'glGetTexParameteriv'
                    get = gl.gl_function(ctx, name, ct.c_uint, ct.c_uint, ct.POINTER(ct.c_int))
                    for wraps in ((33648, 33071), (33071, 33648)):  # mirror one axis and clamp the other
                        r._sampling(obj, (*wraps, moderngl.LINEAR, moderngl.LINEAR))
                        if obj is not sampler:
                            obj.use()
                        for axis, expected in zip((0x2802, 0x2803), wraps):
                            value = ct.c_int()
                            get(target, axis, ct.byref(value))
                            self.assertEqual(value.value, expected)
                    self.assertEqual(ctx.error, 'GL_NO_ERROR')

    def test_shader_variants_and_readback(self):
        stage = Stage(.5, 1)
        stage.box('#ce4120', pos=(0, 0, -.5), rot=(0, 0, 30), name='block')
        for light in ('raster', 'gi'):
            with self.subTest(light=light), Renderer(160, 90, 128, 4, lighting=light, subframes=2,
                                                    bloom=.08, lifelike=True) as r:
                passes = PROGRAMS | EXTRA | FILM
                if light == 'gi':
                    passes.update(SCREEN)
                for name in ('smaller', 'nearest'):
                    passes[name] = 'screen.vert', name + '.frag'
                for name in ('surface city', 'surface city nature', 'surface matter', 'surface land',
                             'surface grow', 'surface paint', 'surface paint nature', 'surface nature',
                             'caster grow', 'caster paint', 'sky nature', 'air nature',
                             *(f'surface life {k} day' for k in range(1, 5))):
                    passes[name] = passes[name.split()[0]]
                pixels = r.render(stage.scene, stage.view)
                self.assertEqual(pixels.shape, (90, 160, 3))
                self.assertGreater(pixels.std(), 1)
                for name, stages in passes.items():
                    with self.subTest(program=name):
                        r._program(name, *stages)
                self.assertEqual(r.ctx.error, 'GL_NO_ERROR')


# A 180-degree shutter at 24 fps. At successive quarter seconds, the same rigid bar
# spins through a parabola, a sharp V, then a wave hidden between all five keys.
ROTOR = b'''from math import pi, sin
DURATION = 1

def build(s, t):
    beat = round(4*t)
    u = 48*(t - beat/4)
    lift = .6*u*u if beat == 1 else .65*abs(u) if beat == 2 else .2*sin(4*pi*u)
    s.camera((0, -4, 1.2), (0, 0, 1), 35, near=.05)
    s.light((.3, -.5, .8), 2, ambient=.25)
    s.box('#f24822', pos=(.6*u, -.25, .9+lift), scale=(1.4, .2, .2), rot=(0, 130*u, 0), name='bar')
    s.ring('#48bde0', pos=(0, 0, 1), scale=.95, rot=(90, 0, 0), name='rim')
'''


class Shutter(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ASHEN_THREE_POSES='1', ASHEN_THREE_POSES_MIB='64'))
        shot = Script('-', text=ROTOR)
        size = 192, 108
        plan, settings, _ = planned(shot, 'render', dict(subframes=16, shutter=180), 'draft', size, 24, 24)
        self.assertTrue(plan['three_poses'])
        self.draw = self.enterContext(Drawing(shot, plan, settings, size, 'draft'))
        self.r = self.draw.renderer
        if self.r.ctx.version_code < 430:
            self.skipTest('GPU shutter requires OpenGL 4.3')

    def exact(self, t):
        # Independent reference: build all sixteen poses at the centres of their time bins.
        return self.r.expose((self.draw.pose_at(t + ((i+.5)/16-.5)/48) for i in range(16)), t)

    def test_three_and_five_pose_exposures(self):
        for t, count in ((.25, 3), (.5, 5)):
            with self.subTest(poses=count):
                filled = self.draw.exposure(t)()
                self.assertEqual(self.draw.few[t], count)
                self.assertTrue(self.r._span.turning)
                exact = self.exact(t).astype(int)
                error = np.abs(filled - exact)
                self.assertLessEqual(error.mean(), .1)
                self.assertLessEqual((error.max(axis=2) > 8).mean(), .002)
                frozen = self.r.render(*self.draw.pose_at(t))
                self.assertGreater(np.abs(frozen - exact).mean(), 1)
                self.assertEqual(self.r.ctx.error, 'GL_NO_ERROR')

    def test_changed_geometry_rejects_the_span(self):
        times = (-.5, 0., .5)
        poses = [self.draw.pose_at(.25 + u/48) for u in times]
        poses[-1][0].objects.pop()
        with self.assertRaisesRegex(between.Unlike, 'other rows'):
            self.r.span(poses, times)
        self.assertFalse(self.r._keys)

    def test_wave_rejected_and_posed_exactly(self):
        pixels = self.draw.exposure(.75)()
        self.assertIn('rows stray', self.draw.few[.75])
        self.assertFalse(self.r._keys)
        np.testing.assert_array_equal(pixels, self.exact(.75))

    def test_memory_cap_releases_keys_and_falls_back(self):
        accepted = self.draw.exposure(.25)()
        self.assertEqual(self.draw.few[.25], 3)
        self.assertGreater(sum(key.size for key in self.r._keys.values()), 1 << 20)
        with patch.dict(os.environ, ASHEN_THREE_POSES_MIB='1'):
            limited = self.draw.exposure(.25)()
        self.assertIn('no room', self.draw.few[.25])
        self.assertFalse(self.r._keys)
        np.testing.assert_array_equal(limited, self.exact(.25))
        np.testing.assert_array_equal(self.draw.exposure(.25)(), accepted)
        self.assertEqual(self.draw.few[.25], 3)


if __name__ == '__main__':
    unittest.main()
