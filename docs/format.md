# nbpy Script Format

A script is a sequence of cell blocks separated by `# %%` headers. Each header may carry metadata such as `cell_id` and `exec_count`.

## Cell headers

- Code cell:

```
# %% cell_id=abc123 exec_count=3
```

- Markdown cell:

```
# %% [markdown] cell_id=def456
# # Title
# Some text
```

Markdown content is represented as commented lines. Blank markdown lines become `#`.

## Output blocks

Code cells may include output blocks immediately after the cell body:

```
# %% [output] cell_id=abc123 cell_hash=1a2b3c4d5e6f
# [
#   {"output_type": "stream", "name": "stdout", "text": "hello\n"}
# ]
# %% [/output]
```

Outputs are stored as a JSON array inside comments. `cell_hash` enables hash-based association if `cell_id` is missing. `text/html` may be converted to `text/markdown` during export. Rich data entries may be externalized with an `nbpy_external` descriptor:

```
# [
#   {
#     "output_type": "display_data",
#     "data": {
#       "image/png": {"nbpy_external": {"path": "nbpy_artifacts/abc/000_00.png", "sha256": "..."}}
#     },
#     "metadata": {}
#   }
# ]
```

When rebuilding notebooks, `nbpy` rehydrates these descriptors by loading the referenced artifact files.
