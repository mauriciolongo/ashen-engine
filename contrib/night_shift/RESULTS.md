# The Night Shift · a repeatable test scene

**Pre-extraction study.** These timings are for the consolidated local prototype before its helpers were moved into the five Core modules, not timings of this checkout.

27 December 2026 · **16.85 → 8.98 seconds mean process wall** for 375 finished 1920 × 1080 frames at 30 fps with H.264 and the same AAC audio. 46.7% less elapsed time for this example on this computer. Faster than its 12.5-second running time overall, not a guarantee of interactive playback or constant frame latency.

| Features | First (s) | Reverse trial order (s) |
|---|---:|---:|
| None | 16.147 | 17.560 |
| Indexed geometry alone | 15.381 | 16.251 |
| Shadow reuse alone | 16.484 | 16.913 |
| Camera culling alone | 16.551 | 17.394 |
| GPU sample averaging alone | 12.358 | 12.556 |
| GPU averaging and buffered downloads | 9.938 | 9.940 |
| All five | 9.096 | 8.867 |

Each cell is a new process, including imports, scene loading, checksums, full drawing, encoder startup, picture encoding, sound mux, receipt and exit. Two passes of `benchmark.py --full`, the second with `--reverse`. Warm machine, no cache flushing. Preparation of the distribution assets is not timed. **None** is the consolidated example with the five features disabled, not stock `Renderer.render()`. Both versions use the same preconverted meshes, sampled motion, persistent GPU buffers, batched normal matrices, shader and camera. No PNG compression, writer pool, video decoding or conversion from USD inside those clocks. No claim about other films or hardware.

The biggest repeatable difference was in frame delivery. The first 89 frames each have four shutter samples. The new averaging step uses exact integer-valued sums in half floats and ties-to-even rounding. The second step delays collection via three bounded pixel buffers on the rendering thread. Together these cut downloads from 642 to 375 and allow overlap with the next draw. The intermediate images and buffers cost about 41.5 MiB at 1080p.

Indexed submission keeps the exact triangle order while sharing bit-identical vertices. Vertex and index buffer storage drops from 352.3 to 144.1 MiB, **not** a measurement of total VRAM. Only the pulley and nut move among 103 shadow casters. Reusing unchanged maps removes 277 of 642 shadow passes. Rejecting whole objects outside the camera reduces color draws from 290,826 to 116,225 and submitted surface triangles from 2,504,375,232 to 1,655,441,321. Neither shadow reuse nor culling alone gave a consistent time reduction. Do not add up individual timings to predict the combined result.

**Checks.** The reference was captured from the original approved scene at the input to the encoder, not by decoding a lossy movie. The instrumented original regenerated the same picture-only MP4 byte for byte. All 5,250 measured RGB frames across the 14 trials matched their respective references, including shutter, cut and shadow transitions. A separate mixed-order selection of 12 frames also produced byte-identical PNG pairs. Tests cover camera/pose timing, all attainable 1–8 sample channel sums, output orientation, FIFO order, shadow invalidation after a failed draw, mesh errors and conservative clipping. An independent replay compared both encoded packet payloads and decoded video and audio to the approved film. Different container metadata is expected.

**Environment.** Windows 11 x64, Intel Core i7-14650HX, NVIDIA GeForce RTX 4060 Laptop GPU, OpenGL 3.3 NVIDIA 621.14. Ashen Core 0.1.0rc6, CPython 3.14.11, NumPy 2.5.4, Pillow 13.0.0, ModernGL 5.13.0, glcontext 3.1.0, FFmpeg 9.0.2 (libx264 fast, CRF 14). No RTX 3060 or Linux measurements. [Credits](CREDITS.md).
