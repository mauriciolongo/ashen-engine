"""Windows ABI and RC6 integration checks; no graphics context."""
import ctypes as ct
from pathlib import Path
import unittest

import numpy as np
import ashen_core
from studio_cloth import cloth, fabrics, example


class WindowsPort(unittest.TestCase):
    def test_example_uses_checkout_core(self):
        core = Path(__file__).resolve().parents[3] / 'Ashen Core/src'
        self.assertTrue(Path(ashen_core.__file__).resolve().is_relative_to(core))
        scene, panel = example.panel()
        mesh = scene.objects[0].mesh
        self.assertIs(type(mesh), ashen_core.Mesh)
        self.assertEqual(mesh.positions.shape, (880*3, 3))
        self.assertEqual(len(panel.hinges), 548)
        np.testing.assert_array_equal(panel.p[:17], panel.flat[:17])
        self.assertGreater(float(panel.p[-17:, 1].mean()), .1)
        self.assertFalse(np.shares_memory(mesh.positions, panel.p))

    def test_mesh_front_back_and_rim_face_outward(self):
        p, q = cloth.sheet(.1, .2, 2, 2)
        mesh = cloth.Fabric(q, len(p), rounds=0, thickness=.002).mesh(p)
        a, b, c = mesh.positions.reshape(-1, 3, 3).transpose(1, 0, 2)
        self.assertEqual(len(a), 12)
        self.assertAlmostEqual(float(np.ptp(mesh.positions[:, 1])), .002)
        normals = np.cross(b-a, c-a)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        np.testing.assert_allclose(mesh.normals, normals.repeat(3, axis=0), atol=1e-6)

    def test_reject_unsafe_buffers(self):
        p, q = cloth.sheet(.1, .2, 2, 2)
        for index in (-1, 2**32, .25):
            with self.assertRaises(ValueError):
                cloth.Cloth(p, [[0, index]])
        with self.assertRaises(ValueError):
            fabrics.fabric('cotton', p, cloth.triangles(q), warp=(0, 0, 0))
        panel = cloth.Cloth(p, [[0, 1]], freedom=np.zeros(4))
        pins = np.asfortranarray(p+.125)
        np.testing.assert_allclose(panel.step(0, .01, pins=pins), pins)
        for steps in (0, -1, 2**32):
            with self.assertRaises(ValueError):
                panel.step(0, .01, steps=steps)
        panel.links[0, 1] = len(p)
        with self.assertRaises(ValueError):
            panel.step(0, .01)
        panel.links[0, 1] = 1
        panel.v = panel.v[:, ::-1]
        with self.assertRaises(ValueError):
            panel.step(0, .01)

    def test_studio_fall_cpu(self):
        # Studio's separate garment path: one step with a horizontal thread and a seam.
        fall = cloth.library().ashen_fall
        ptr = ct.c_void_p
        fall.argtypes = [ct.c_char_p, ct.POINTER(ptr), ct.POINTER(ct.c_long), ptr, ptr, ptr,
                         ct.c_int, ptr, ct.c_int]
        fall.restype = ct.c_int
        state = np.zeros((5, 3, 4), 'f4')
        state[:4, :, 0] = [0, 2, 3]
        state[:4, :, 2] = 1
        beside = np.full((3, 3, 4), -1, 'i4')
        beside[:, 2] = 0
        beside[0, 0, 1], beside[1, 0, 0] = 1, 0
        yarn = np.array([[0, 1, 0, 0], [1, 1, 0, 0]], 'f4')
        seam = np.array([[1, 2, -1, -1]], 'i4')
        film = np.zeros_like(state[0])
        data = [state, beside, yarn, seam, np.full((2, 3, 3), -1, 'i4'),
                np.zeros((2, 4), 'f4'), np.full(8, -1, 'i4'), state[0].copy(), film]
        load = np.array([[0]*4, [0, 0, 1, 0], [0]*4, [3, 1, .01, .01], [.01, 0, 0, 0]], 'f4')
        plan = np.array([[0, 0, 1, 1], [-1, 0, 0, 0]], 'i4')
        air = np.zeros((2, 4), 'f4')
        ends = np.array([0, 1, 1, 1, 1], 'i4')
        chip = fall(None, (ptr*9)(*(a.ctypes.data for a in data)), (ct.c_long*9)(*(a.nbytes for a in data)),
                    load.ctypes.data, plan.ctypes.data, air.ctypes.data, 1, ends.ctypes.data, 1)
        self.assertEqual(chip, 0)
        np.testing.assert_allclose(film[:, 2], .99, atol=1e-6)
        # Thread length 2 -> 1, then seam averages x = 1.5 and 3.
        np.testing.assert_allclose(film[:, 0], [.5, 2.25, 2.25], atol=1e-6)
