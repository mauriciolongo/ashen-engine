# Direct video delivery · Ashen Core rc6 experiment

Stream frames to a silent H.264 MP4 while drawing the next frames. No PNGs required in the direct path. No edits to Core, release checks, PNG APIs or installed kits. This is a companion experiment, not a release. It needs an existing trusted FFmpeg installation with the requested encoder. No download or installation by these scripts.

## Try it on Mobile

From the repository root, use Python from a working Core rc6 development environment. The scripts import this checkout's Core. Tests use a real GL context and FFmpeg with libx264. The benchmark creates a **new** directory and deliberately keeps both movies and all control PNGs. The default 48-frame example used about 9 MB in PNGs here. Choose a new destination each time.

```text
python -I -B contrib/direct_video/test_video.py
python -I -B contrib/direct_video/benchmark.py ../mobile-a
python -I -B contrib/direct_video/benchmark.py ../mobile-b --reverse
python -I -B contrib/direct_video/benchmark.py ../mobile-c --encoder libx264 --frames 24 --fps 24 --width 640 --height 360 --mbps 4
```

`--encoder auto` tries `h264_nvenc`, `h264_qsv`, then `libx264` by actually encoding a blank frame at the requested size and settings. Use an explicit name to forbid substitution. Hardware selection concerns **encoding**, not which GPU draws. On Windows the QSV command selects the Intel adapter via D3D11. Other platforms depend on local FFmpeg device selection and permissions. `--ffmpeg` accepts a trusted executable path. No decoder, driver, FFmpeg build or hardware is bundled. Check the selected codec in the receipt; a probe is not a guarantee the full job will succeed. No mid-take retry or silent switch.

## Use outside the benchmark

Place this directory on your project's import path. Supply an existing renderer, a new MP4 filename in an existing private directory, and a generator of **top-down RGB8** arrays. This path only needs the public renderer API.

```python
from ashen_core import Renderer
from ashen_core.examples.studies import mobile
from video import write_movie

with Renderer(1280, 720) as r:
    frames = (r.render(*mobile(i/24)) for i in range(48))
    codec = write_movie('new.mp4', frames, 1280, 720, 24, 48, mbps=12)
```

For a trusted ordered pack with its own clock, use the optional adapter instead:

```python
from ordered_video import write_ordered

with Renderer(1920, 1080, samples=1) as r:
    codec = write_ordered('other.mp4', r, pack, count=120, fps=30, start=0)
```

`fps` controls playback, not the times returned by `pack.samples(k)`. Use a fresh pack with pure, independent sample selection and no dependency on earlier files. Unlike stock preflight, samples are requested after bind, one frame at a time. The adapter duplicates some rc6 orchestration and depends on the private `ordered_v1._reset` helper; a public output callback could remove that dependency. Check it on each upgrade. It does not patch the engine or return a Core trace.

- Single-sample ordered output: three FIFO readback buffers (about 95 MiB total at 4K, plus host and encoder memory), raw bottom-up RGBA8 with FFmpeg vertical flip. **Not zero-copy.** Multi-sample frames drain queued reads and use a CPU display-space mean with rc6 half-up rounding. It is not a GPU multisample optimization.
- Integer fps and target Mb/s, even dimensions, BT.709 limited-range 4:2:0, High profile, two-second GOP. Alpha discarded. Presets and bitrate targets don't equalize quality across encoders. Use PNGs for lossless frames, restartability or compositing.
- Backpressure blocks instead of dropping frames. The producer must supply the requested count. The final filename appears only after successful encoder exit and nonempty output. No replacement: Windows rename or POSIX hard link (requires filesystem support). Use a fresh destination on local storage. Encoder input is synchronous; a hung driver or blocked pipe may need manual interruption. Validate important outputs independently.

## Measurements, not a speed guarantee

Mobile, 48 frames at 1280×720, 24 fps, 12 Mb/s. Windows 11, RTX 4060 Laptop GL 3.3 NVIDIA 621.14 rendering, Intel UHD available for QSV. Python 3.14.11, NumPy 2.5.4, Pillow 13.0.0, ModernGL 5.13.0, glcontext 3.1.0, FFmpeg 9.0.2. Each row is one paired run. Both routes include a fresh renderer, the same RGB input hashing, one encoder probe and final drain. Initial codec selection and post-run decoding are outside the clocks. The control uses unmodified `render_sequence`, then Pillow reads the PNGs into the same writer. This tests the **standard scene API**, not the ordered FIFO. No audio or external artwork.

| Encoder | Via PNG (s) | Direct (s) | Decoded RGB identical within pair |
|---|---:|---:|---|
| NVENC | 3.97 | 1.18 | yes |
| QSV | 4.96 | 2.56 | yes |
| libx264 | 3.36 | 1.06 | no |
| Auto → NVENC, direct first | 3.69 | 1.74 | yes |

Raw input hashes agreed within every pair. Both software movies decoded completely but differed (FFmpeg all-plane SSIM 0.999932 between them). This is not a lossless codec. Results vary with scene, resolution, compression, startup, driver and run order. No independent 3060, Linux or macOS validation. Nine tests cover real and simulated failures, RGB shape and count, failed producer, no-clobber publication, fallback, orientation, ordered FIFO drain and mixed sample parity with stock PNGs.

## Credits

New code and documentation by Mauricio Longo and Tony (AI collaborator), Apache-2.0. `ordered_video.py` adapts Nick's rc6 ordered pass sequencing for streamed output. The unmodified Mobile scene and Ashen Core are by Nick, copyright 2026. Retain [Core notices](../../Ashen%20Core/NOTICES.md), [NOTICE](../../Ashen%20Core/NOTICE) and [license](../../Ashen%20Core/LICENSE.txt). Third-party dependencies and codecs have their own terms. No endorsement or warranty.
