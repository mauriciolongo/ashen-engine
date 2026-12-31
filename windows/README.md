# Studio City 2.2 — Windows developer preview

Render a still or a short silent movie from a Studio City JSON shot on Windows x64. This independent port uses the OpenGL renderer in `linux/lib`, shared scene code in `mac/studio`, a serial scheduler and Windows WGL. No WSL, Mac, server or separate Ashen installation is required. The original Windows film kits are unchanged.

Based on [Studio City 2.2](https://github.com/embwl0x/ashen-engine/tree/66d818d543212bd53e631d3f12e48a2c795f6a2d). The preview covers a subset of the engine, not the whole app. [See the three Windows renders](https://github.com/mauriciolongo/ashen-engine/tree/studio-city-windows/windows/demos) or jump to [scope and limits](#scope).

## Run from PowerShell

Start with Git, x64 **CPython 3.14** and an OpenGL 4.1 driver (4.3 for GPU pose interpolation). Use trusted source, DLLs and local inputs only: script mode executes Python, and neither the JSON loader nor the native code is a sandbox.

```powershell
git clone --depth 1 --single-branch --branch studio-city-windows https://github.com/mauriciolongo/ashen-engine.git city-windows
if ($LASTEXITCODE) { throw 'Clone failed' }
Set-Location city-windows
```

From the checkout root, create a fresh environment outside the repository. Start with the glass still; it needs neither the C++ compiler nor FFmpeg.

```powershell
$out = Join-Path $env:TEMP ('city22-' + [guid]::NewGuid())
New-Item -ItemType Directory $out -ErrorAction Stop | Out-Null
py -3.14 -m venv "$out\env"
if ($LASTEXITCODE) { throw 'Check the Python installation' }
$py = Join-Path $out 'env\Scripts\python.exe'
& $py -m pip install --only-binary=:all: -r windows/requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
function city { & $py -I -B windows/run.py @args; if ($LASTEXITCODE) { throw 'City command failed' } }
city doctor
city preview examples/glass.json "$out\Glass.png" --light reflections --at 1 --width 1280
```

For movies and the full set of checks, put a recent FFmpeg with libx264 and framecrc on PATH or set `$env:ASHEN_FFMPEG` to the full path to a trusted ffmpeg.exe. Continue in the same shell:

```powershell
city script windows/movie.py examples/glass.json "$out\Glass.mp4" --width 1280 --light reflections --subframes 16 --three-poses
city script windows/movie.py examples/flight.json "$out\Flight.mp4" --width 1280 --light reflections --subframes 8
```

The [package versions](requirements.txt) are the ones tested, not a hash lock. The launcher sets OpenBLAS to one thread before import. Windows fonts differ from Linux; the font tests expect Arial, Arial Bold and Cambria Math.

Check the device printed by `doctor` and by each render. OpenGL 4.1 minimum, 4.3 for GPU pose interpolation; this is not RC6's GL 3.3 path. On the hybrid development laptop, `$env:SHIM_MCCOMPAT='0x800000001'` selected the RTX 4060 Laptop GPU for that shell. This hint is driver-specific. No RTX 3060 or other-machine qualification. No speedup promised. Interpolation is optional; very brief motion or flashes can be missed. For comparison leave `ASHEN_THREE_POSES` unset and omit `--three-poses` at the same subframe count.

## Optional CPU kernels and city shot

These builds require VS 18 Community in its default location with x64 C++ tools, LLVM clang-cl + lld-link, and Windows SDK. The build scripts refuse in-checkout outputs and existing DLLs. Use a fresh external folder and matching sources each time. Do not substitute similarly named DLLs from the standalone RC6 contributions. The Windows ABI is checked at load. Do not switch DLLs in a running process.

```powershell
& $py -I -B windows/sculpt_native.py $out
if ($LASTEXITCODE) { throw 'Sculpt build failed' }
& $py -I -B windows/cloth_native.py $out
if ($LASTEXITCODE) { throw 'Cloth build failed' }
$env:ASHEN_SCULPT_DLL = Join-Path $out 'studio_sculpt.dll'
$env:ASHEN_CLOTH_DLL = Join-Path $out 'studio_cloth.dll'
city preview windows/night.json "$out\Night.png" --at 1.25 --width 1280
city script windows/movie.py windows/night.json "$out\Night.mp4" --width 1280 --fps 24 --subframes 1
city script windows/check.py test_serial test_wgl test_hair_detail test_once_for test_panels test_looks.Asked test_looks.Looks test_lifelike.Pictures test_sculpt_native test_letters test_movie test_cloth_native test_cloth_options test_cloth_kept
```

`night.json` is a reduced version of `examples/metropolis.json`: size 168, people and traffic off. It tests the city, not crowd throughput. The original populated metropolis exceeded a ten-minute trial here. Do not infer that populated films or complex character shots work. The selected tests include a Linux-only `/proc` check which skips on Windows. `test_cloth_native` exercises a real falling panel via Studio's garment planner, the separate cloth solver's exception boundary, and DLL selection. The exception test uses a rejected vector size, not actual memory exhaustion. Treat the native interfaces as trusted, not hardened against arbitrary input.

## Windows verification

Windows 11 x64, RTX 4060 Laptop GPU, NVIDIA 621.14, CPython 3.14.11, FFmpeg 9.0.2. Rebuilt both DLLs from source, rendered the glass still and ran the selected checks in a new Python environment without an installed Ashen package. [Full test output](checks.txt).

Three silent 1280 × 720 clips rendered on Windows, each 48 frames at 24 fps. Glass: reflections with 16 subframes; only two frames used three poses, 45 fell back for the moving light and one for a cut. Flight: nested groups, moving camera and reflections, eight subframes. Night: reduced city, one subframe. All three were decoded separately with FFmpeg `-xerror` and frame checksums. The selected suite ran 97 checks, 96 passing and one Linux-only skip. These are development examples, not a cross-platform performance comparison.

## Scope

- `preview`: one frame, wide trusted self-contained Studio JSON, new PNG. `script windows/movie.py`: wide silent H.264 SDR MP4, integer 1–120 fps, nested object groups, box/sphere/cylinder/ring/bottle/plant/city. Tested with glass, flight, growth and a reduced city, not all combinations. Output must be new. Writes to a temporary location, checks packet timestamps and count, then renames on the same volume. Packet verification is not a full decode.
- Serial, in-process cache and scheduler only. No worker pool, shared sessions, agent service, viewer, Mac Direct, sound, film assembly, picture-to-figure pipeline, installer or parity guarantee. Upstream Linux and Mac execution not requalified. This is a developer preview, not an official release.
- Based on Ashen Engine for Mac and Linux, copyright 2026 embw_l0x and contributors, adapted from Ashen Engine, copyright 2026 Nick. Apache-2.0; retain the source tree LICENSE, NOTICE and all applicable third-party and artwork notices. This adaptation changes platform selection, GL calls, renderer data handling, fonts, native library bindings and cache behavior, and adds Windows entry points, a CPU adaptation of Fall.mm, serial versions of Studio helpers, a modified JSON example and tests. The separate original Core kit is not modified.
