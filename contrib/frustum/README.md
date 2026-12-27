# Camera frustum rejection

`ashen_core.frustum.visible(vp, models, centers, extents)` returns a boolean mask in instance order. Pass NumPy floating point matrices (4×4 view-projection and N×4×4 local-to-world) and N×3 object-space box centres and half sizes. Use `np.flatnonzero(mask)` to select surface draws. The mask retains straddling boxes and uncertain boundaries; it does not test occlusion. Keep bounds current, including shader displacement. Never reuse a camera list for shadows or a different view such as a reflection.

This opt-in helper moves work out of the draw loop when many objects are outside the shot. It does not change `Renderer.render()` or automatically make small scenes faster. Test: CPU only, including a comparison with all eight corners of 2,000 transformed boxes.

## Developer check

From this branch's repository root, use the Python from a working Ashen Core rc6 environment:

```text
python -I -B contrib/frustum/test_feature.py -v
```

Tests import the checkout's source, not the installed wheel. This is a development branch, not a replacement verified kit. No release pins changed. New code and notes by Mauricio Longo and Tony (AI collaborator). See the [Core notices](../../Ashen%20Core/NOTICES.md).
