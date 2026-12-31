# Studio City 2.2 dense optical flow for Windows x64

Given **before** and **after**, `studio-flow` writes a displacement for every pixel
of **before**. This is the CPU solver from Studio City, not a call to OpenCV or a
renderer. No Studio, Core, Python, GPU, external codecs or model files are needed
at runtime. The executable uses Windows Imaging Component (WIC) and the adjacent
`studio-pictures.dll`.

## Build, run and check

From this directory in an **x64 Native Tools Command Prompt for VS 18** (Desktop
C++ and Windows SDK), use a private build folder **outside** the checkout:

```bat
set "OUT=%TEMP%\ashen-picture-build"
build.cmd "%OUT%"
```

The default compiler is MSVC. For VS's optional x64 LLVM tools use
`build.cmd "%OUT%" clang-cl` instead. The build uses C++17, precise floating
point and the static CRT. Keep the EXE and DLL together. Example with two
same-size pictures and a **new** output path:

```bat
"%OUT%\studio-flow.exe" "C:\work\before.png" "C:\work\after.png" "%OUT%\shift.flo"
```

For a self-contained example and numerical checks, run the following with an
x64 Python that already has NumPy and Pillow (10.1+ for the visual example).
The tests use temporary synthetic inputs. `test-memory.exe` is only for the
tests; its allocation failure injection is not in the DLL or CLI.

```bat
python -I -B test_flow.py "%OUT%" -v
python -I -B flow_example.py "%OUT%" "%OUT%\flow-proof.png"
```

The example writes one new comparison PNG with source A, target B, warped A,
sampling vectors and two error maps. It calls `moved(build, b, a)` **in reverse**:
to reconstruct B, `warp(a, flow)` needs the location to sample in A for each
pixel of B. Endpoint errors exclude newly exposed pixels with no match in A;
the reported full-image mean absolute RGB errors (MAE) include them.

**Output:** Middlebury `.flo`, little endian: ASCII `PIEH`, signed 32-bit width
and height, then `height * width` interleaved float32 `(dx, dy)` pairs, top row
first. A source pixel `(x, y)` is estimated to arrive at `(x+dx, y+dy)` in the
second image; positive is right and down. The CLI returns 0 on success, 2 for
usage, 1 on a processing error. It does not overwrite existing files.

**DLL:** `picture.h` declares the C ABI. Pass contiguous top-down RGBA8 inputs
(`4*w*h` bytes each) and a separate writable `2*w*h` float array to
`ashen_picture_moved`. Check for **1** before reading the result. The caller is
responsible for buffer sizes. The DLL also retains Studio's in-place fill and
sharpen exports; fill uses **0** for success, unlike moved. Sharpen accepts
1–128 rounds, width 0.001–128 and finite strength.

**Studio 2.2 memory protocol:** Call `ashen_failed()` on the **same thread**
immediately after each operation, including void sharpen. It returns and clears
a pending native failure (1), or returns 0. As in Studio, caught exceptions are
treated as allocation failures. No output is committed on failure. The CLI reports
insufficient memory; the ctypes example in `test_flow.py` raises `MemoryError`.
Argument rejection does not set the flag. This port retains `-1` for fill failure
in addition to the flag; upstream fill returns 0 even on allocation failure.

## Provenance and limits

- [Studio City 2.2, embwl0x/ashen-engine at 66d818d](https://github.com/embwl0x/ashen-engine/tree/66d818d543212bd53e631d3f12e48a2c795f6a2d),
  `linux/native/picture.cpp` and the per-thread failure protocol in
  `linux/native/dispatch/dispatch.h` (c15091b), Apache-2.0. The initial port
  targeted f518c9b. The 2.2 root `LICENSE` and `NOTICE` are
  included unchanged; keep both with any copies. No assets or other Studio
  modules included. Windows additions here are Apache-2.0.
- Changes are marked at the top of `picture.cpp`: C exports, serial execution
  preserving band boundaries, size/parameter checks, exception guards and one
  unused counter removed. The multiscale patch search and TV-L1 refinement
  arithmetic are unchanged. The build, header, WIC CLI and tests are new.
- WIC reads frame zero (e.g. PNG, JPEG, BMP). No EXIF rotation or explicit color
  management. Alpha is ignored; use opaque RGB. Each side must be 1–8192 pixels,
  total at most 16,777,216 pixels. Many full-frame arrays are live during the
  solve; large frames can require over a gigabyte and take considerable time.
- Use similar lighting and modest motion. The solver uses brightness, not
  semantic tracking. Repetition, flat regions, occlusion and large displacement
  can give wrong vectors. No confidence, depth, geometry or animation output.
- `mac/studio/sides.py` is not a four-image mesher: `load` uses `plainly.stand`,
  `around.dressed`, figure construction, binding and coat/overlay machinery.
  Porting that workflow would require much more of Studio. This contribution
  instead isolates the two-picture solver used by `mac/studio/around.py`.

### Reusing the compiler work inside Studio (not integrated here)

In a separate Windows Studio port, branch on `sys.platform == "win32"` in
`mac/studio/place.py:native` **before** the cloth-library import. Cache a
`ctypes.CDLL` of the **absolute trusted path** to `studio-pictures.dll`, not
`threads.Library` (that wrapper also requires `ashen_crew`). Bind signatures
and the `ashen_failed()` errcheck as in `test_flow.py`, handle return codes
and validate sizes. `native()` checks for
`ashen_picture_fill`, so a moved-only DLL is insufficient. Leave
`ashen_picture_notice` absent: `place.notice` and `plainly.needed` use that
absence to select the no-Vision behavior. Do not point unrelated cloth or clay
loaders at this DLL. The other Studio imports and platform dependencies still
need Windows support.

Alternatively, the **unmodified** upstream picture source and dispatch header
compiled here in the same x64 prompt with explicit linker exports. From a
fresh scratch folder, with `STUDIO` set to the pinned upstream root:

```bat
"%VCINSTALLDIR%Tools\Llvm\x64\bin\clang-cl.exe" /nologo /std:c++17 /O2 /fp:precise /EHsc /MT /LD /I"%STUDIO%\linux\native" "%STUDIO%\linux\native\picture.cpp" /Fe:upstream.dll /link /EXPORT:ashen_picture_moved /EXPORT:ashen_picture_fill /EXPORT:ashen_picture_sharpen /EXPORT:ashen_crew /EXPORT:ashen_failed
```

This replaces the Unix shared-library flags in `place._linux_library` and
preserves both dispatch exports required by 2.2 `threads.Library`. For on-demand builds, use
an architecture/compiler/flags/source/header-keyed DLL in a private cache,
build in a separate temporary directory and never replace a loaded DLL.
The comparison build was tested **only without worker threads**. Before using
`threads.Library`, address Windows thread-pool teardown (do not join workers
under the DLL loader lock) and test crew accounting and shutdown.

### Windows checks

VS 18 Community, MSVC 14.52 tools and clang-cl 22.1.3, x64, Python 3.14.11,
NumPy 2.5.4 and Pillow 13.0.0: six tests passed per compiler, including injected
allocation failure in all three operations, intact buffers, thread isolation,
read-and-clear semantics and recovery. On the interior
of the 117×83 translation (+5, −3), median endpoint error was 0.00017 px;
on the 127×109 spatially varying bend, 0.05926 px (90th percentile 0.13229 px).
Both builds also matched the unmodified clang-cl build byte-for-byte on those
two fields and one 79×65 random pair. The visual example reduced full-image MAE
from 22.950 to 0.976 (0–255 scale); after warping, visible pixels averaged 0.470
versus 8.321 in newly revealed regions. These checks are not a guarantee of
cross-platform bit identity. No Studio session, Core renderer or artwork tested.
