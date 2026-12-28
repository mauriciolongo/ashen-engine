# Soundings · Whitewater

A 37-second flight through Nick’s Ashen Reach. Fly through the gate, dive between the falls, pass under the western viaduct, turn and climb back to the abbey. The lowest pass is about 4.5 m above the river’s reference level. The flight runs at 1920 × 1080, 30 fps, eight shutter samples per frame, with no audio.

This is a community example on an independent branch. No changes to Ashen Core, its release checks, or the installed Bridge. No other contributor branches required. [Sources, changes and credits](CREDITS.md).

## First flight · Windows

1. Use the **Windows 0.1.0rc6** [Core and Bridge downloads](https://github.com/nkieswetter/ashen-engine/releases/tag/v0.1.0rc6). Follow their instructions to verify and install both in a separate directory. Keep the artwork, terrain and its XML metadata together with that distribution. Use its Python environment below. The example uses private rc6 internals and the Windows layout; the source checkout alone is not the installed kit.
2. Select your discrete GPU for that interpreter. You need desktop OpenGL 3.3 with float targets, 3D textures, texture arrays and 4096-pixel shadow maps. The original was rendered on an RTX 4060 Laptop GPU. Check the device printed on your machine. The `--device` option checks a substring, it does not select an adapter. No Linux or RTX 3060 result claimed.
3. Build [MapSynth](https://github.com/xirtus/mapsynth/tree/f214b8ba8571c7a2834779e0368d5d0a961302d5) separately with Rust. From a fresh checkout of that revision run `cargo build --release --locked --bin mapsynth`. The six rock materials are generated from presets. No reference scans, review asset pack or prior frames needed.
4. In PowerShell, from `contrib/whitewater` in this branch, substitute your paths. `$bridge` is the **inner** Bridge folder containing `pins.json` and `reach`. Use only trusted code, kits and tools. The render audit is not a sandbox.

```powershell
$py = 'D:\Ashen\env\Scripts\python.exe'
$bridge = 'D:\Ashen\Bridge'
$grow = 'D:\mapsynth\target\release\mapsynth.exe'
& $py -I -B grow.py $grow
& $py -I -B flight.py detail takes/detail --bridge $bridge
& $py -I -B flight.py dive takes/dive --bridge $bridge
& $py -I -B encode.py takes/dive dive.mp4
```

`grow.py` runs once and checks 24 PNGs against this example’s reference build. Build variations can change hashes. Each render requires a new output folder. `detail` makes nine stills. `dive` makes frames 330–509 (six seconds). Open `View.html` in a completed take for a quick frame review, not a timing reference. `encode.py` uses FFmpeg with libx264 on PATH, or pass `--ffmpeg` with the full executable path. No encoder is bundled.

```powershell
& $py -I -B flight.py full takes/flight --bridge $bridge --writers 6
& $py -I -B encode.py takes/flight Whitewater.mp4
```

Allow several GB for the 1,110 PNGs. The take receipt records the device, scene, stages, sampling and timings. The local ordered-pass adapter defaults to `--path ring` (GPU accumulation of display-rounded RGB8 samples and buffered downloads); `gpu` reads immediately and `cpu` averages the same display samples on the host. `--writers 0` saves synchronously. These are example-local experiments, not new engine defaults.

## Try directing the river

Render `detail` once. In a working copy of [plunge.glsl](plunge.glsl), lower the `lift` multiplier in `return lift*s;` to `return .25*lift*s;` and render `detail` to another folder. Compare frame 442, then try both in motion with `dive`. The waterfall and camera still follow their original paths. Does the weight of the falling water feel different? Restore the original expression before a reference run.

- [traverse.py](traverse.py): the original eight-second camera route followed by a spline and banked return. [ranges.py](ranges.py), [crags.py](crags.py), [strata.py](strata.py) and [footing.py](footing.py): mountain transects, jointed cliffs, carved channels and fitted masonry.
- [weather.py](weather.py): builds the sky dome, cuts the bank-distance field from the final cliffs and renders a reflected view from below the reference plane. The dome drifts; it does not drive the town’s existing shadow pattern. The mirror captures nearby surfaces and falls, not every distant or volumetric effect.
- [river.glsl](river.glsl), [plunge.glsl](plunge.glsl) and [drops.vert](drops.vert): agitated surface, foam and spray around six impact zones, calmer water between them. The reflection plane stays level. These are directed effects, not a fluid solver.

The pinned release is read only. The example replaces parts of the scene in memory and uses its own shaders and capture code. Run it as a standalone process; its resource audit, GL state and scene adapters are scoped to that process. Do not install these files into the official kit.
