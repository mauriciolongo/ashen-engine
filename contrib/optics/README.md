# A lens for linear scene passes

Optional OpenGL pass for renderer extensions. Create `lens = ashen_core.optics.Optics(renderer, 4)` once per renderer, not per frame. Draw to `lens.buffer` with **linear HDR RGB and positive camera-forward depth in metres in alpha**, including a positive background depth. Then call `lens.finish(camera.fov, focus=2.5, aperture=.008)` and use `renderer.resolved`. Does not consume a normal RGB screenshot. No stock renderer output changes.

Ambient occlusion, depth-aware blur, bloom, vignette, tone mapping and display transform. This is an artistic screen-space approximation: silhouettes can bleed and hidden surfaces cannot contribute. Assumes a full target, default masks/raster state, and ownership of texture units 0 and 1. Rebind state for your next pass. Uses full float multisample storage and intermediate textures; check device support and memory. GPU test below checks focus response, validation and repeatability on a small depth step.

## Developer check

From this branch's repository root, use the Python from a working Ashen Core rc6 environment:

```text
python -I -B contrib/optics/test_feature.py -v
```

Tests import the checkout's source, not the installed wheel. This is a development branch, not a replacement verified kit. No release pins changed. New code and notes by Mauricio Longo and Tony (AI collaborator). See the [Core notices](../../Ashen%20Core/NOTICES.md).
