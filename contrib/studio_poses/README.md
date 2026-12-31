# Studio Poses — optional CPU sampler for Windows Ashen Core 0.1.0rc6

A track recorded at 24–120 Hz should not pause or dip between every pair of
poses. Set `steady=True` for these tracks. On the example stand, over 61 samples
between keys 2 and 5 at 120 Hz, peak turn error fell from 2.029821° to 0.000001°
and the base's vertical range from 1.879076 mm to <0.000001 mm. This compares
Studio's two modes on the same rig, **not** a change to Core's renderer.

With the folder containing `studio_poses` on your application's import path:

```python
from studio_poses.poses import Track
from studio_poses.example import LIMBS, KEYS, add_frame

track = Track(LIMBS, KEYS, steady=True)  # build once; NumPy only
t = 2.5/120
R, T = track.sample(t)
tip = track.places(R, T)['head.1']
# In an existing RC6 application with a fresh scene and material:
# add_frame(ashen_core, scene, track, t, material)
```

`sample` accepts negative times and clamps outside the keys. For rest point `p` in metres, use
`R[i] @ p + T[i]` with `i = track.names.index('head')`. Declare polylines in
absolute XYZ (+Z up, −Y front), parents first. Optional `{points, on, as}` names
a parent **segment** (`body` by default) and timing kind. Segment names are
`arm`, `arm.1`, …; the last point is queryable but not rotatable. Keys have
`at`, optional `hold` (seconds), `heading` (degrees) and `pose` (XYZ degrees by
pivot). Root `{move: [x,y,z], turn: [...]}` uses **cm** for move, before leg IK.

- Default off; when `steady` is omitted only `ASHEN_STEADY_BLEND=1` enables it,
  read once per track. A remaining gap **strictly below 1/23 s after hold** uses
  uniform rotation progress, body/heading and ankle timing, without step lift.
  With the option on, **all** gaps lower the hips only for reach beyond that
  already accounted for at the two endpoints.
- All other gaps use City 2.2's quintic easing and staggered arms. Neighbouring
  poses set angular speed through unheld non-leg joints; reversals and holds
  stop the turn. Feet keep separate step timing. The new walking hip bounce
  and airborne foot release don't apply to these stationary rigs.
- Use zero or two upright legs attached to the root pivot (hip, knee, ankle,
  optional toe). No walks, custom stance, hand/foot targets, skinning, film
  cache/receipts or renderer changes. No recorded-move or skin collision solver.
- Numerical differences from Studio: near 180° both modes recover the axis
  from the symmetric part of the relative rotation instead of freezing. At a
  half-turn tie the dominant axis component is positive; insert an intermediate
  key to choose the direction. Opposite leg directions use a perpendicular axis.
  `places` checks rigid transforms; coincident leg targets can raise `ValueError`.

## Check from this directory (PowerShell; `$py` is your Python with NumPy)

```powershell
& $py -I -B example.py
& $py -I -B test_poses.py
# Optional parity: SciPy and STUDIO_SOURCE set to the studio-city-2.2 checkout.
& $py -I -B test_upstream.py
```

The RC6 test looks for `../../Ashen Core/src/ashen_core` relative to this
folder. Elsewhere set `RC6_PACKAGE` to that `ashen_core` directory. Checks skip
when the corresponding checkout is not configured or found by default. Parity
verifies LF-normalized SHA-256 pins and runs the original CPU definitions without
Studio package initialization. It compares 12 bones plus root, hips and ankles
across 288 samples covering both modes. It also runs the ten motion
checks in `linux/tests/test_steady_blend.py` against the port on the stand,
not the original human fixture or the two film tests. No Studio runtime imports.

Modified from [embwl0x/ashen-engine, studio-city-2.2](https://github.com/embwl0x/ashen-engine/tree/66d818d543212bd53e631d3f12e48a2c795f6a2d).
Steady blend: `5583e18` (ptyll) and `99a8adc` (embwl0x) from `0bbb696c..f518c9b`;
through-key easing: `49daa8b` (embwl0x), verified at `66d818d`.
`mac/studio/{bones,moves,steps,sculpt}.py` reduced to explicit standing rigs,
precomputed keys and NumPy transforms. Copyright 2026 embw_l0x and contributors.
Apache-2.0; retain the unchanged upstream LICENSE and NOTICE. No assets included.
