# Studio City 2.2 long hair · Windows x64

CPU mechanics for already sampled points. Requires Python, NumPy and the **City 2.2** `studio_cloth` companion with its own matching Windows DLL. Not pure NumPy. No Studio runtime, Core, SciPy, character assets or renderer needed. No automatic DLL loading or file cache.

## Reproduce

This branch includes the [matching cloth solver](../studio_cloth/) as its first commit. If taking only the hair commit, place `studio_curtain` beside `studio_cloth` in `contrib`. Use an existing x64 Python environment (`$py`), the VS 18 Community LLVM/MSVC and SDK prerequisites described by `studio_cloth`, a fresh scratch build directory outside the checkout (`$out`), and optionally the read-only Studio 2.2 checkout (`$city`). From the repository root in PowerShell:

```powershell
& $py -I -B .\contrib\studio_cloth\build.py $out
if ($LASTEXITCODE) { throw 'Build failed' }
$dll = (Resolve-Path (Join-Path $out 'studio_cloth.dll')).Path
& $py -I -B .\contrib\studio_curtain\example.py $dll
& $py -I -B .\contrib\studio_curtain\check.py $dll $city
```

Omit `$city` for standalone checks only. If the packages are not siblings, append the directory containing `studio_cloth` to the example and full check commands. Load only a trusted matching build; the pre-2.2 ABI is incompatible. CPython 3.14.11 / NumPy 2.5.4 here: 3,936 points, 24 guides, mean tip offset **0.107007 m** from rigid motion at 0.5 s. Float results may vary by build. The example returns XYZ in memory and prints a measurement only.

## Geometry contract

1. Call `studio_cloth.cloth.load(absolute_dll_path)` once. `import studio_curtain as c`. Supply finite arrays in metres, Z up. `g = c.strung(p, begin, axis, much=1., hold=None)` takes `(P,3)` rest points, release height(s), XY centre, freedom and optional `(P,B)` carrier weights. It returns `None` for insufficient support (including fewer than 40 eligible samples or under 7 cm of drop). Set `g['bound'] = True` before settling for bound locks.
2. `g = c.ready(g, bodies, bone)` fits tapered capsules and settles the 24 × 14 guide grid. Give floating `(K,8)` rows `[ax,ay,az,rA,bx,by,bz,rB]` and K zero-based indices into the body transforms; use `np.empty((0,8)), []` for none. Reuse this result.
3. `sample(frames)` must supply carrier transforms `(F,B,3,4)` with head first, body transforms `(F,J,3,4)` and wind `(F,3)` in m/s for the requested 60 Hz frame indices, including lookahead. Use rigid `[R|T]` matrices. `run(k)` should cache `c.flown(g,k,sample)` per motion. `c.rows(g,t,M,run)` takes seconds and the current `(B,3,4)` pose. It blends overlapping stretches and samples the 80 ms lag in the current head frame. For raw world guides use `c.stretch(g,M_series,N_series,wind,first_frame)` with at least two frames instead; this has no pre-roll.
4. `c.moved(rows,p,own,much,at,n=None)` applies the table to already posed points `at`. `own` blends current and delayed motion, `much` fades motion near roots; both scalar or per-point in [0,1]. Optional posed directions return alongside positions; normalize separately if needed. As upstream, contact constrains guides, not every output point.

## Verification and provenance

The full checks verify normalized source digests before executing the actual Studio curtain, Cloth class and cut detector in memory. They omit unrelated imports, bypass the scheduler/cache, point Studio's own step descriptor at the same Windows DLL, and feed precomputed runs to `Hair.rows`. Comparisons require array equality for settlement, jumps, bound locks, two carriers, overlapping stretches, packed rows, points and directions. This checks the extraction and adapter, not a second native implementation, full Studio startup or cross-OS rendering.

Source: [embwl0x/ashen-engine](https://github.com/embwl0x/ashen-engine/tree/66d818d543212bd53e631d3f12e48a2c795f6a2d), tag `studio-city-2.2`, commit `66d818d543212bd53e631d3f12e48a2c795f6a2d`. Copyright 2026 embw_l0x; independent adaptation of Ashen Engine, copyright 2026 Nick. Apache-2.0; retain the accompanying verbatim upstream LICENSE and NOTICE.

The package adapts `mac/studio/curtain.py` and `cuts_at` from `mac/studio/cast/drape.py`. It calls `studio_cloth` and settles directly, replaces the rig-bound `Hair.rows` interface with explicit poses and a playback callback, and omits skeleton fitting, wardrobe adjustments, cast-specific loops, crew and renderer integration. Example, checks and documentation are new under Apache-2.0. Build the native dependency from the companion source; no binaries included.
