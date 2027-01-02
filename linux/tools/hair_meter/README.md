# Hair coverage: stability and edge contrast

Study for [Studio City #134](https://github.com/embwl0x/ashen-engine/pull/134) · 2 January 2027 · Mauricio Longo with AI assistance from Tony, Greisson · [Apache-2.0](../../../LICENSE). An optional measurement tool, not a change to production rendering. The scene is Pavel’s existing procedural `test_hair_coverage.strands()` fixture, used by import. No models or engine code included. Meter is our NumPy diagnostic, independent of Studio.

**Question:** when a camera moves, how much *extra* change is there compared with a more densely sampled render at the same poses? How much does smoothing weaken edges that are present in that reference?

| Subframes | Hair coverage | Change RMS ↓ | Spatial MAE ↓ | Interior edge gain (target 1) |
|---:|---:|---:|---:|---:|
| 4 | off | 6.929 | 3.070 | 1.055 |
| 4 | 0.35 | 5.887 | 2.635 | 0.792 |
| 4 | 0.65 | 5.135 | 2.349 | 0.568 |
| 4 | 1.00 | 4.518 | 2.161 | 0.309 |
| 32 | off | 0.587 | 0.144 | 0.992 |

At 0.65 the change RMS fell 25.9% and spatial MAE fell 23.5% against four subframes with coverage off. But interior edge contrast aligned with the reference was 0.568×. Among the four-subframe runs, the strongest filter minimized both errors yet had the weakest edges. Test 0.35 alongside 0.65 on a real moving hairline before picking a strength. No default change suggested.

### What the numbers mean

- Same 160 straight strands and seed, lifelike GI, 160×160, 1024 shadow map, one MSAA sample. Camera and aim translate together by 0.17 mm per step across the strands for 17 poses. Same 80×80 centre crop every time. Reference: coverage off, 64 subframes at native resolution. The ranking also held with 32 subframes as reference. A repeat sweep reproduced every original Meter score exactly; the interior metric was added on that repeat.
- For display RGB let `e[t] = candidate[t] - reference[t]`. Change RMS is `sqrt(mean((e[t] - e[t-1])²))` over transitions, pixels and channels. Spatial MAE is `mean(abs(e))`. Table in 8-bit levels; [JSON](results.json) uses unit scale. Neither measures perception. A static error can have zero temporal score.
- Interior edge gain is `sum(Δy candidate × Δy reference) / sum(Δy reference²)` for signed differences between adjacent rows within the central 48×48 over all frames and RGB channels. This avoids the ends of the lock. It is the slope through zero, not a percentage of hairs or a direct measure of resolution. It can exceed 1. Reference error and correlated sampling patterns affect it.
- A converging control, not ground truth. A single direction of motion across parallel strands is unusually sensitive to vertical smoothing. No claim about faces, other colours, strand angles, hair dynamics, other drivers, native Linux performance or artistic preference. Unlike Studio’s reference-free flicker analysis this requires matching camera, geometry, lighting and time.

### Reproduction

Use a trusted checkout of [0815292](https://github.com/embwl0x/ashen-engine/tree/0815292379e273297b6f7704a66791c57329cbb5) and an existing Studio environment with native kernels. Set `city` to the checkout’s absolute path and `py` to the environment’s Python. From this study folder, use a new JSON destination. Expected Linux invocation (not tested here):

```sh
"$py" -I -B test_meter.py -v
"$py" -I -B measure_hair.py "$city" trial.json
```

On Windows use the development launcher, not stock Core. The local adapter was made from `mauriciolongo/ashen-engine` at `b1ff9508` (Windows serial studio package, run, check and sculpt builder; live and clay platform changes only). Added `ashen_meet` to the sculpt binding and bumped local ABI to 2; rebuilt the DLL from the pinned Studio sources. `ASHEN_GL_BACKEND=x11` leaves the backend unspecified in upstream GL selection, so ModernGL chooses WGL here. No renderer, test geometry, shader or kit changes. The public 2.2 port alone lacks this feature.

```powershell
$env:ASHEN_GL_BACKEND='x11'
$env:ASHEN_SCULPT_DLL=(Resolve-Path "$build/studio_sculpt.dll").Path
& $py -I -B "$city/windows/run.py" script "$city/windows/check.py" test_hair_coverage
& $py -I -B "$city/windows/run.py" script .\measure_hair.py $city trial.json
```

Windows 11 build 26300, RTX 4060 Laptop, GL 4.1 NVIDIA 621.14, Python 3.14.11, ModernGL 5.13.0, glcontext 3.1.0, Pillow 13.0.0, NumPy 2.5.4. Four upstream hair coverage checks and five local diagnostic tests passed. No Linux or Mac run. The Windows adapter and native binaries are not part of this benchmark.
