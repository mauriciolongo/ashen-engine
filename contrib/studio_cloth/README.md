# Studio City 2.2 cloth for Ashen Core 0.1.0rc6 · Windows x64

An independent, source-only CPU port. No Studio checkout, Mac renderer, WSL, Python extension, Core edit or online setup is needed. The numerical solver is Studio's C++, not a replacement spring demo. The example creates a real RC6 `Scene` and `Mesh` in memory; it does not open a graphics context or render a picture.

## Build and check

From the repository root in PowerShell, set `$py` to the full path of an **existing** x64 Python environment with RC6's runtime dependencies. The full tests also need SciPy (not part of Core's lock). Building needs Visual Studio 18 Community in its standard location with x64 MSVC tools, LLVM (clang-cl + lld-link) and Windows SDK. No Developer Prompt or environment activation required. Nothing here installs dependencies.

```powershell
$src = (Resolve-Path .\contrib\studio_cloth).Path
$out = Join-Path $env:TEMP ('studio-cloth-' + [guid]::NewGuid())
& $py -I -B "$src\build.py" $out
if ($LASTEXITCODE) { throw 'Build failed' }
$dll = Join-Path $out 'studio_cloth.dll'
& $py -I -B "$src\example.py" $dll
if ($LASTEXITCODE) { throw 'Example failed' }
& $py -I -B "$src\check.py" $dll
if ($LASTEXITCODE) { throw 'Checks failed' }
```

Build uses a private temporary subdirectory and moves only the linked DLL to the requested output folder. It refuses an in-checkout target or an existing DLL. Use a fresh external directory for each rebuild. Delete that directory after consumers exit. Only load your own trusted build from this exact source version; the interface passes raw pointers. **Rebuild the DLL and replace the Python adapter together**. City 2.2 changed the contact ABI from `void *` to `void **`; the previous Windows DLL lacks `ashen_failed` and is refused. Do not reuse old pickles or cached solvers.

Tested on Windows x64, VS clang-cl 22.1.3, MSVC tools 14.52.37025, SDK 10.0.26100.0, CPython 3.14.11, NumPy 2.5.4 and SciPy 1.18.1. Example: 221 particles, 548 hinges, 880 expanded triangles, about 0.233 m mean hem travel after half a second. `check.py` imports this checkout's `Ashen Core/src` and runs `unittest` tests of area mass, cantilever deflection at two resolutions, fabric ordering and anisotropy, pin motion, wind, self-contact and skin, capsule and floor contact, cached tree lifetime, playback, soft holds, sleep/wake, geometry and the separate CPU `ashen_fall` entry point. These are numerical/geometry checks, not a cross-OS comparison or the Windows kit's graphics qualification.

## City 2.2 changes

* `a0365a4`: one lock and one native contact slot per sheet. C++ clears the slot on release and replaces it directly on rebuild. Contact buffers trim excess capacity. Constructor arrays are independent, `fixed` and `rib` accept grid masks, and velocity belongs to the sleep snapshot so a kick just before the first skipped step is not lost. The Windows adapter also copies arrays on shallow copy and checks exact buffer sizes, C order, dtype, bounds and finite values instead of silently converting malformed replacement buffers.
* `c15091b`: the portable dispatch header carries exceptions back to the caller and provides the thread-local `ashen_failed` flag. Upstream did not wrap `ashen_cloth` itself. This port adds a C++ exception boundary to that allocating entry point, releases any partially renewed tree, and consumes the flag via `ctypes.errcheck` on the calling thread. Like Studio's dispatch convention it maps exceptions to `MemoryError`; it cannot diagnose every cause or recover from invalid raw pointers.
* The Windows suite includes six regressions in `tests/test_city22.py` (array ownership, lock and contact slot lifetime, first-skip wake, grid masks, recording duration and failure recovery). Unlike upstream, the standalone recorder does not advance gravity by one extra step when sampling the opening pose. Settling uses round(settle × rate) steps under the opening conditions; zero duration without settling leaves free points at rest if they started at rest. The exception test exercises a deterministic native vector size rejection, **not** actual system memory exhaustion. No background dispatch workers are enabled.

## Use

With `contrib` and `Ashen Core/src` on the application import path (the example sets these under `-I`):

```python
from studio_cloth import cloth, fabrics
from ashen_core import Material, Scene

cloth.load(absolute_dll_path)  # once per process before creating a sheet
p, q = cloth.sheet(.4, .3, 17, 13)  # metres, XZ, Z up
spec = fabrics.fabric('denim', p, cloth.triangles(q), fixed=p[:, 2] == 0)
solver = cloth.Cloth(p, **spec, hold=20.)
surface = cloth.Fabric(q, len(p), rounds=0, thickness=fabrics.FABRICS['denim']['thickness'])
for i in range(60):
    solver.step(i/60, 1/60, steps=48, sleep=.002)
scene = Scene()
scene.add(surface.mesh(solver.p), Material('#888888'))
```

* `fabrics.fabric` turns triangles into mass, stretch/shear and angular hinge constraints. `cloth.Fabric` instead turns a **quad** panel into two faces and a closed rim, with per-vertex normals. Supply RC6 material separately. `rounds=0` and the measured solver require no SciPy. `weave` (alternative unmeasured quad links), Catmull-Clark subdivision (`rounds>0`, default 2) and the tests use SciPy.
* `step` updates positions in place. Copy a pose to retain it, or use `record` for local, in-memory playback. Pass new pin positions to `step`; do not overwrite the previous pins. `freedom=0` is a hard pin. `hold` is a scalar or per-particle spring strength in s⁻²; zero is free, an isolated spring sags about `9.81/hold` metres. `sleep` is optional in m/s: after half a second of calm, an unchanged sheet can skip the solve (`solver.steps == 0`). Moving pins, wind or changed constraints wake it. `step` and `forget` serialize on one sheet; do not concurrently access its arrays, copy or record it.
* Use physically reasonable, finite inputs and enough substeps (try 96 for 1 cm spacing). Float32 results depend on mesh, timestep and compiler. Strong wind and sparse anchors can overstretch. Start without intersections; `apart` and closed outward-facing `skin` help, not a guarantee. Check `left` for unresolved pairs. Smoothing and thickness are display geometry, not extra collisions. Degenerate geometry can fail RC6 normal validation. The native code assumes valid buffers and sufficient memory; not for untrusted inputs.

## Reusing the compiler work in Studio

For a separate Windows port of Studio **at the same revision**, reuse the built DLL directly. Or reuse the argument list in `build.py`: clang-cl C++17 `/EHsc /O2 /MT /LD /D_USE_MATH_DEFINES`, explicit `/vctoolsdir` and `/winsdkdir`, `-fuse-ld=lld`, `/I native` for Linux's portable headers, and `/EXPORT:` for each C entry. Use `Cloth.cpp` and the CPU-only `Fall.cpp` here, not Objective-C++ `Fall.mm` (unconditional POSIX include); the vector types in `Fall.h` require Clang extensions. Keep all native inputs and the build recipe in any Studio cache key.

In **Studio's own** `mac/studio/cloth.py`, keep `_Step`, `_Touch`, recording hooks, `Figure` and the existing platform branches. At the start of the cached `library()` add a `sys.platform == 'win32'` branch returning `ct.CDLL(str(trusted_absolute_dll_path))`. Leave `LIBRARY` alone: other subsystems import it. In `_native` use `lib.ashen_cloth` directly on Windows; move the `.threads.Library` import inside the Linux-only branch. The DLL exports `ashen_cloth`, `ashen_cloth_angles`, `ashen_cloth_forget`, `ashen_fall` and `ashen_failed`; no `ashen_crew` or extra contact workers. Copy the same `ashen_failed` signature and `ashen_cloth.errcheck` logic from `cloth.load` here; do not let a failed step look successful. Keep City 2.2's `ct.addressof(self._kept)` and `ct.addressof(kept)` convention and keep one DLL alive per process through finalization.

`mac/studio/cast/drape.py` uses `ashen_fall`, not `Cloth.step`. Keep its `ct.c_long` byte counts paired with C++ `long` (32 bits on Windows); the CPU path ignores these counts and returns 0. Use contiguous, 16-byte aligned vector buffers. See `tests/test_windows.py` for a call with gravity, thread contraction, seam averaging and pose output. Studio's cache currently reads `Fall.mm` even off Mac; include the actual CPU sources in the Windows key. No standalone garment authoring API or full Studio startup was tested. The DLL alone does **not** port Studio: its Python scheduler still uses POSIX `resource`, `fcntl`, `/proc`, file-descriptor passing, etc.; sculpting and other native subsystems need their own Windows paths. Do not replace Studio's Python module wholesale with this RC6 adapter.

## Provenance and changes

Source: [embwl0x/ashen-engine](https://github.com/embwl0x/ashen-engine/tree/66d818d543212bd53e631d3f12e48a2c795f6a2d), tag `studio-city-2.2`, commit `66d818d543212bd53e631d3f12e48a2c795f6a2d`. Copyright 2026 embw_l0x; independent adaptation of Ashen Engine, copyright 2026 Nick. Apache-2.0; keep the verbatim upstream `LICENSE` and `NOTICE` here, including the Physika attribution and additional notices. Only cloth-related software and tests are included. Fabric numbers are from Physika as detailed in `fabrics.py` and `NOTICE`; only leather's bending and thickness are measured. Core remains separate with its own notices.

| Here | Upstream and changes |
|---|---|
| `native/Contact.h`, `native/Fall.h` | `mac/metal/`, unchanged |
| `native/Cloth.cpp` | `mac/metal/Cloth.cpp`, Windows exception boundary; solver math unchanged |
| `native/simd/simd.h`, `native/dispatch/dispatch.h` | `linux/native/`, unchanged |
| `native/Fall.cpp` | `mac/metal/Fall.mm`, CPU loop only; removed Metal, POSIX include and GPU retry machinery |
| `cloth.py`, `fabrics.py` | `mac/studio/`, standalone imports, explicit DLL, input checks, local recording rather than Studio cache/crew, NumPy normal accumulation, expanded RC6 Mesh and outward rim winding |
| `tests/test_cloth*.py`, `tests/test_fabrics.py` | `linux/tests/`, imports and platform gates adapted; no Linux compiler test; release-call check replaces `/proc` RSS probe, RC6 geometry replaces Studio render |
| Other files | New Windows build, package helpers, example, test runner, Windows tests and documentation under Apache-2.0 |
