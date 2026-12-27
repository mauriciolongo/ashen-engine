# The Night Shift

**An Ashen Core workshop study · 12½ seconds · 1080p30 · review candidate**

**Source example.** This branch integrates the five experimental Core modules. No need to merge other branches or change the installed Core. The full set is a separate asset pack.

One job has stopped. Another is still going. Watch the broken orange mark on the pulley, then the focus change in the last shot. The camera doesn't move during that handoff.

## First run

Check out the `night-shift-example` branch in a development folder. Work from `contrib/night_shift` below the repository root. The scripts load `Ashen Core/src` from this branch. Use a Python environment with [Ashen Core 0.1.0rc6](https://github.com/nkieswetter/ashen-engine/releases/tag/v0.1.0rc6) and its runtime dependencies installed. Use the environment's Python in place of `python` below. This example calls private rc6 helpers; other versions may need adaptation. No kit edits or prior takes required. The tests work without the set. Use trusted materials only.

```text
python -I -B test_shift.py -v
python -I -B test_shift.py --gpu -v
```

**For actual pictures:** ask Mauricio for the separate Night Shift review pack. Extract it outside the repository. Point the `NIGHT_SHIFT_DATA` environment variable at the absolute path of its `NightShift/data` folder (containing `set.json`, `motion.npy`, `mesh.bin`, textures and mechanical audio). Use the Python scripts in this branch, not the earlier ones in that archive. No automatic downloads. Check [data.sha256](data.sha256) against the extracted files from the data folder, after authenticating the pack independently. This separates the large converted assets from code review. No stock sample or other film is silently substituted.

Required: working desktop OpenGL 3.3 context, four-sample float targets, 4096 shadow map and sufficient GPU memory. On hybrid laptops select the discrete GPU for this Python executable; check the printed GL device. For movies use FFmpeg with libx264 on PATH or add `--ffmpeg` followed by the full executable path. No encoder is bundled. From the extracted example directory, use a **new destination** for each run:

```text
python -I -B render.py stills --frames 60,128,180,276
python -I -B render.py first-film --movie
```

Movie mode writes an H.264 film with the original mechanical sound effects. It streams frames directly to FFmpeg, not to a PNG sequence. For a render-only run use `--frames all --no-png`. Every completed run writes a JSON receipt including device, features, timings, counters and top-down RGB8 SHA-256 hashes. Add `--verify` for a nonzero exit on differences against the supplied 4060 reference. On another driver compare the two local runs first: cross-device bit identity is not guaranteed.

## Try directing the last shot

1. Render `python -I -B render.py before --frames 180,214,245,276`. Keep this result.
2. In a working copy of [direction.py](direction.py), move `PULL` from `(6.44, 8.16)` to `(7.20, 8.92)`. Run the same command with `after` instead of `before`. The arm moves exactly as before. When do you first notice it? Expect changed hashes in the middle, not at either end. Restore the original timing for benchmarks.
3. To change the worn pulley mark, find the brushstroke in [shop.frag](shop.frag), mode 21. Its coordinate system follows the pulley, so the missing fleck should rotate with it. The wrench has wear where the jaws meet a fastener, not a uniform coating of dirt. The hammer's soft contact map, unlike the paint, is baked on the bench. Moving the hammer requires a new footprint.

## How the example works

- [Stage](stage.py): 453 instances, 436 meshes, 3,900,896 triangles before visibility rejection. Static and moving parts share persistent GPU storage. The 85 moving instances use sampled rigid transforms. This is a **baked performance**, not an editable joint solver or a robot controller. The animation is independent of camera, focus and shaders. Changing the action means editing or replacing the motion bank and checking sound sync.
- Set (`set.json` in the data pack): metres, Z up. Each mesh has two counts: vertex records and indices. In the binary bank, each mesh is eight little-endian float32 values per vertex (position, normal, UV) followed by its little-endian uint32 triangle indices. Per-instance `matrix` is the first three rows of an affine matrix. Each row of `moving` selects an instance for the corresponding column in the 642 × 85 × 3 × 4 NumPy float64 pose bank. No pickle. Texture rows start at the bottom. Shader modes select hand-authored finishes.
- [Geometry](../../Ashen%20Core/src/ashen_core/indexed.py), [visibility](../../Ashen%20Core/src/ashen_core/frustum.py) and [shadow cache](../../Ashen%20Core/src/ashen_core/shadow_cache.py): frustum rejection only for the color pass. Shadow reuse assumes fixed geometry, materials and target; the key includes light matrix, caster identities and transforms. Rebuild or invalidate if those assumptions change. Only foreground objects cast into the shadow map.
- [Optics](../../Ashen%20Core/src/ashen_core/optics.py): HDR, screen-space occlusion, depth blur, bloom and grade. Expect limitations at silhouettes. [Delivery](../../Ashen%20Core/src/ashen_core/delivery.py): average **already quantized** display samples with ties to even, unlike the half-up rule of Ashen ordered passes. Four shutter samples for frames 0–88, then one. Four-sample spatial MSAA throughout.

## Measure on your machine

```text
python -I -B benchmark.py pair
python -I -B benchmark.py trials --full
python -I -B benchmark.py reverse --full --reverse
```

Allow space for two movies per pair or seven per full pass. Each trial starts a fresh process. Reverse changes trial order, not playback direction. A local RGB mismatch fails the comparison. [Results and limitations](RESULTS.md) · [Attribution and review status](CREDITS.md)
