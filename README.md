# nbpy

Deterministic conversion between Jupyter notebooks and a notebook flavored Python script format that can optionally carry outputs as structured comments. The goal is to keep notebooks easy to execute and share, while making them LLM friendly and diffable in plain text.

## Why nbpy

- LLMs work best on plain text files.
- Notebooks are great for narrative, visual outputs, and sharing results.
- Output context (tables, prints, errors) is often the missing link during refactors.

nbpy keeps cell boundaries and stable IDs in a single .py file, with optional output blocks you can keep for context or drop for privacy and clean rebuilds.

## What it does

- ipynb -> py: export code and markdown cells with stable cell IDs.
- py -> ipynb: rebuild notebooks deterministically.
- Outputs are optional: include them for LLM context, or drop them for clean notebooks.
- Rich outputs can be externalized to artifacts so scripts stay small.

## Script format (short version)

Cells are delimited by # %% headers. Markdown cells are commented.

```
# %% [markdown] cell_id=abc123
# # Title
# Some text

# %% cell_id=def456 exec_count=3
print("hello")

# %% [output] cell_id=def456 cell_hash=1a2b3c4d5e6f
# [
#   {"output_type": "stream", "name": "stdout", "text": "hello\n"}
# ]
# %% [/output]
```

Outputs are stored as JSON inside comments. cell_hash is used as a fallback if a cell_id is missing. Full details: `docs/format.md`.

## Install

Option 1: editable install in a virtual environment (recommended for dev)

```
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Option 2: user install (no venv)

```
python -m pip install --user -e .
```

Ensure your user base bin directory is on PATH:

- macOS (CPython): ~/Library/Python/3.x/bin
- Linux: ~/.local/bin

Option 3: pipx (isolated global install)

```
pipx install .
```

## Quickstart

Export a notebook to a script:

```
nbpy export analysis.ipynb analysis.py
```

Include outputs and externalize rich data:

```
nbpy export --include-outputs --externalize analysis.ipynb analysis.py
```

Build a notebook from a script:

```
nbpy build analysis.py analysis.ipynb
```

Rehydrate outputs:

```
nbpy build --rehydrate-outputs analysis.py analysis.ipynb
```

## CLI reference (most used flags)

Export

- --include-outputs
- --output-types stream,execute_result,display_data,error
- --mime-types text/plain,text/markdown,image/png
- --include-images (default: off)
- --html-mode drop|keep|markdown (default: markdown)
- --max-text-chars 4000
- --externalize
- --externalize-threshold 40000
- --artifacts-dir nbpy_artifacts
- --redact REGEX (repeatable)

Build

- --rehydrate-outputs
- --artifacts-dir nbpy_artifacts
- --strict-artifacts

Logs are written to OUTPUT.<ext>.nbpy.log by default. Use --log-file to override.

## Output handling defaults

- Images are excluded by default to reduce token usage.
- text/html is converted to text/markdown by default; use --html-mode keep or drop as needed.
- Trailing empty lines are trimmed from cell sources.
- Empty cells (no non whitespace source and no outputs) are dropped.

## Example workflow

1. Export analysis.ipynb to analysis.py with selected outputs for context.
2. Let an LLM modify analysis.py while preserving cell headers.
3. Build analysis.ipynb from analysis.py and re run to regenerate outputs.

## Docs

- `docs/overview.md`: purpose, design decisions, and usage
- `docs/format.md`: script format details
- `docs/cli.md`: CLI usage and flags

## Tests

```
python -m pytest
```

## Contributing

Issues and PRs are welcome. Please keep changes small and focused, add tests for behavior changes, and update docs if you change the format or CLI.

## License

MIT
