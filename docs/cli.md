# CLI Usage

## Export notebook to script

```
nbpy export analysis.ipynb analysis.py
```

Include outputs and externalize large rich data:

```
nbpy export --include-outputs --externalize analysis.ipynb analysis.py
```

Common flags:

- `--output-types stream,execute_result,display_data,error`
- `--mime-types text/plain,image/png`
- `--include-images` (include image MIME types; default is off)
- `--html-mode drop|keep|markdown` (default: markdown)
- `--max-text-chars 4000`
- `--redact "token_[A-Za-z0-9]+"`

## Build notebook from script

```
nbpy build analysis.py analysis.ipynb
```

Rehydrate outputs if output blocks exist:

```
nbpy build --rehydrate-outputs analysis.py analysis.ipynb
```

If externalized artifacts are missing, add `--strict-artifacts` to fail fast.

Logs are written to `OUTPUT.<ext>.nbpy.log` by default. Use `--log-file` to override.
