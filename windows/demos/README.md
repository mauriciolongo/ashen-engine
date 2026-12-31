# Three shots rendered on Windows

[Run the scenes yourself](../README.md) · [Check results](../checks.txt) · [Review the code without media](https://github.com/mauriciolongo/ashen-engine/commit/cc2c69cf2bcefc9089c7945fb32e4bc054940252)

![Frames from Flight, Glass and Night](frames.jpg)

| Download MP4 | Editable scene | What to look for |
| --- | --- | --- |
| [Flight](https://raw.githubusercontent.com/mauriciolongo/ashen-engine/studio-city-windows/windows/demos/Flight.mp4) | [Flight JSON](../../examples/flight.json) | The moving camera passes nested groups of rings and lights. Eight subframes, reflections on. |
| [Glass](https://raw.githubusercontent.com/mauriciolongo/ashen-engine/studio-city-windows/windows/demos/Glass.mp4) | [Glass JSON](../../examples/glass.json) | Bottle and floor reflections. The optional three-pose path ran on two frames; a moving lamp or cut required full sampling on the other 46. |
| [Night](https://raw.githubusercontent.com/mauriciolongo/ashen-engine/studio-city-windows/windows/demos/Night.mp4) | [Reduced metropolis](../night.json) | Wet street at night. One subframe, city size 168, no people or traffic. The full populated scene did not finish a frame in ten minutes. |

Each clip is two seconds of silent H.264, 1280 × 720 at 24 fps. FFmpeg decoded all 48 frames of each clip with no errors and 48 distinct frame checksums per clip. These are examples on one RTX 4060 Laptop GPU, not a benchmark.

Rendered from [Studio City 2.2](https://github.com/embwl0x/ashen-engine/releases/tag/studio-city-2.2) scenes by embw_l0x and contributors using the Windows developer preview. Night modifies [Metropolis](../../examples/metropolis.json). See [credits and notices](../../NOTICE) and [licence](../../LICENSE).
