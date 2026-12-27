# GPU delivery for ordered passes

Use `ashen_core.ordered_v1.render(renderer, pack, jobs, gpu_delivery=True)` **only** for independent samples and outputs. Default remains the existing CPU path. Rejects >8 taps before binding; use the default for unsupported packs or devices. Three bounded readback buffers keep FIFO publication and drain before return. Draw timing covers command issue and possible oldest-read wait, not pure GPU time. Use process wall time for comparisons. Inline PNG encoding here, independent of PR #7.

The pack must establish its draw state each sample, including rebinding texture unit zero, using full viewport, default rasterisation, writable display and no sampler overrides. The mean replaces display, and earlier files may not exist yet. Do not opt in for persistent GL state dependencies or stages which inspect previous outputs. On stage failure pending images can be discarded. Use a fresh private output directory.

RGB is quantised **before** accumulation. Ordered uses half-up. `Resolve(..., rounding='even')` also supports NumPy ties-to-even for other callers. `Downloads.submit(key)` can return an older pair; call `collect()` while `busy` to drain. OpenGL 3.3, half-float blending, about 41.5 MiB additional logical buffers at 1080p. GL test: 1–8 samples including every possible channel sum, both rounding rules, orientation, FIFO, and ordered pack comparisons.

## Developer check

From this branch's repository root, use the Python from a working Ashen Core rc6 environment:

```text
python -I -B contrib/delivery/test_feature.py -v
```

Tests import the checkout's source, not the installed wheel. This is a development branch, not a replacement verified kit. No release pins changed. New code and notes by Mauricio Longo and Tony (AI collaborator). See the [Core notices](../../Ashen%20Core/NOTICES.md).
