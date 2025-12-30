# Overview

## Purpose

`nbpy` provides a deterministic, LLM-friendly way to round-trip between `.ipynb` and a notebook-flavored `.py` script format. The script format keeps cell boundaries and stable cell identifiers, and can optionally carry outputs as structured comments or external artifacts.

## How to run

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

Rehydrate outputs from output blocks:

```
nbpy build --rehydrate-outputs analysis.py analysis.ipynb
```

## Install and PATH

Pick one of the following to run `nbpy` from any folder.

Option 1: editable install in a virtual environment (recommended for development)

```
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

While the virtual environment is active, `nbpy` is on PATH.

Option 2: user-level install (no venv)

```
python -m pip install --user -e .
```

Ensure your user base bin directory is on PATH:

- macOS (CPython): `~/Library/Python/3.x/bin`
- Linux: `~/.local/bin`

If needed, add this to `~/.zshrc`:

```
export PATH="$HOME/.local/bin:$PATH"
```

Option 3: pipx (isolated global install)

```
pipx install .
```

## Key design decisions

- Stable `cell_id` is preserved from notebooks; when missing, a deterministic ID is generated.
- Output blocks are delimited with `# %% [output]` / `# %% [/output]` and contain JSON in comments.
- `cell_hash` is emitted for hash-based association if a `cell_id` is missing.
- Rich outputs can be externalized to artifact files to keep scripts small.
- Outputs are optional: default builds create clean notebooks without outputs.
- Image MIME types are excluded by default; use `--include-images` to keep them.
- `text/html` outputs default to `markdown`; use `--html-mode drop` to skip them.
- Trailing empty lines are trimmed from cell sources during conversion.
- Cells with no non-whitespace source (and no outputs) are dropped.

## Expected inputs/outputs

Inputs:

- `.ipynb` notebooks with markdown/code cells and optional outputs
- `.py` scripts in nbpy format

Outputs:

- `.py` script with cell markers and optional output blocks
- `.ipynb` notebooks rebuilt with or without outputs
- Optional artifact directory (e.g., `nbpy_artifacts/`) containing externalized rich data
