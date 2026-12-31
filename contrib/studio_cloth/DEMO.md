# Cotton and denim · controlled load

`pair.mp4`: 4 seconds, 1600 × 900, 24 fps, H.264, no audio. `pair-00.png` and `pair-26.png` are the lossless input frames at rest and maximum sampled lift. All 3D geometry is procedural, rendered twice from exactly the same camera with unmodified Ashen Core RC6 (four samples, 4096² shadow map). Pillow adds labels from Windows Segoe UI and places the two views side by side.

Identical 34 × 42 cm cuts, 31 × 37 points, same initial gathers and four fixed points. After a one-second settling period both receive the same horizontal pulse, distributed equally among the free vertices as impulses at 120 Hz. `demo.py` checks total impulse using the solver's inverse masses. The Studio City 2.2 solver integrates gravity, drag, stretch, shear and bending at 24 substeps per call. The displayed load (0 to 0.15 N and back) is the **applied** force, not the net force including gravity and drag. The stand illustrates the fixed points; it is not a collider. Hem lift is the change in mean Z over the last row relative to frame zero, not a screen measurement. Sampled peaks: cotton 21.0 cm, denim 3.3 cm. This illustrates two simulated presets, not a physical measurement.

The floor is tiled flush. Only the central 1.5 m square casts shadows. This keeps the receiving surface in stock RC6's shadow depth range without fitting the shadow map to the full 64 m backdrop. No shader edits are required.

## Repeat on Windows x64

Use a trusted existing RC6 environment with SciPy, OpenGL 3.3, local ffmpeg with libx264 and the matching City 2.2 cloth DLL built as in the package README. From this folder, set `$py`, `$checkout`, `$dll` to the Python executable, RC6 checkout root and DLL path. Choose a fresh scratch destination outside the checkout.

```powershell
$dest = Join-Path $env:TEMP ('fabric-demo-' + [guid]::NewGuid())
& $py -I -B .\demo.py $checkout $dll $dest
```

Add `--contrib PATH` to read `studio_cloth` from a different parent folder than the checkout's `contrib`, `--ffmpeg PATH` for a non-PATH executable, or `--preview` for six stills without encoding. This standalone demo script is new Apache-2.0 code. No third-party media or fonts are bundled.
