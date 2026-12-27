# Reuse an unchanged shadow pass

Create `state = ashen_core.shadow_cache.ShadowState()` per shadow target. For an immutable bank call `state.ensure(light, ids, models, draw)` at each sample. Use a NumPy light matrix, ordered one-dimensional integer caster indices and N×4×4 instance matrices. Keep array layouts, types, shapes and identity mapping fixed. `draw()` must fully clear and redraw that map, and raise on failure. The result is true for a refresh, false for reuse.

The last successful key contains bytes, not references or a frame number. The camera can move and non-casters can change independently. **Explicitly invalidate** on mesh edits, remapping IDs, changing opacity or depth rules, dynamic vertex shaders, changing the render target, or any external write. Rebind the correct drawing target and program even after a cache hit. This is a small opt-in helper, not automatic tracking of Numpy mutations in stock Core. CPU tests exercise changed lights, transforms, caster selection and partial draw failures.

## Developer check

From this branch's repository root, use the Python from a working Ashen Core rc6 environment:

```text
python -I -B contrib/shadow_cache/test_feature.py -v
```

Tests import the checkout's source, not the installed wheel. This is a development branch, not a replacement verified kit. No release pins changed. New code and notes by Mauricio Longo and Tony (AI collaborator). See the [Core notices](../../Ashen%20Core/NOTICES.md).
