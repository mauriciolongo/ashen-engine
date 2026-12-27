# Indexed triangle banks

`from ashen_core.indexed import index_rows, upload`. Once per immutable mesh, call `v, ix = index_rows(expanded)` with **all** float32 attributes interleaved. Or load pre-indexed records from disk. Then `vertices, elements, size = upload(ctx, keep, v, ix)` and `keep(ctx.vertex_array(program, [(vertices, *layout)], elements))`. The `keep` callback registers release and returns the resource. Call with `indexed=False` to expand for comparison. Keep these buffers and VAOs alive across draws. Rebuild on mesh changes. Move rigid instances with transform uniforms, not vertex uploads.

Preserves the byte pattern of every input row in draw order, including signed zero, hard normals and UV seams. The shader must not depend on sequential `gl_VertexID`. Indexing costs setup time and can increase memory when nearly all vertices differ. Compare logical buffer sizes, not total VRAM. No changes to stock scene mutation semantics. This complements rather than replaces the incremental update proposal in [upstream #4](https://github.com/nkieswetter/ashen-engine/issues/4). Tests need no graphics context.

## Developer check

From this branch's repository root, use the Python from a working Ashen Core rc6 environment:

```text
python -I -B contrib/indexed/test_feature.py -v
```

Tests import the checkout's source, not the installed wheel. This is a development branch, not a replacement verified kit. No release pins changed. New code and notes by Mauricio Longo and Tony (AI collaborator). See the [Core notices](../../Ashen%20Core/NOTICES.md).
