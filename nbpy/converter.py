"""Conversion between notebooks and nbpy scripts."""

from __future__ import annotations

import logging
from copy import deepcopy
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
from tqdm import tqdm

from nbpy.config import BuildOptions, ExportOptions, OutputOptions
from nbpy.script_format import ScriptCell, parse_script, render_script
from nbpy.utils import (
    b64decode,
    b64encode,
    ensure_text,
    html_to_markdown,
    maybe_relative,
    read_bytes,
    read_text,
    redact_text,
    resolve_artifact,
    sha256_bytes,
    stable_cell_id,
    has_non_whitespace,
    trim_trailing_empty,
    truncate_text,
    write_bytes,
    write_text,
)

LOGGER = logging.getLogger(__name__)

BINARY_MIME_TYPES = {"image/png", "image/jpeg", "application/pdf"}
TEXT_MIME_TYPES = {
    "text/plain",
    "text/html",
    "application/json",
    "image/svg+xml",
    "text/markdown",
}
EXTENSION_MAP = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/svg+xml": "svg",
    "text/html": "html",
    "application/json": "json",
    "text/plain": "txt",
    "application/pdf": "pdf",
}


def export_notebook(
    input_path: Path, output_path: Path, options: ExportOptions
) -> None:
    """Export a notebook to an nbpy script.

    Parameters
    ----------
    input_path
        Path to the input notebook.
    output_path
        Path to the output script.
    options
        Export options.
    """

    LOGGER.info("Loading notebook: %s", input_path)
    notebook = nbformat.read(str(input_path), as_version=4)

    artifact_root = output_path.parent / options.artifacts_dir

    cells: List[ScriptCell] = []
    for index, cell in enumerate(
        tqdm(notebook.cells, desc="Exporting cells", unit="cell")
    ):
        cell_id = cell.get("id") or cell.get("metadata", {}).get("nbpy", {}).get(
            "cell_id"
        )
        cell_id = cell_id or stable_cell_id(
            f"{cell.get('cell_type','')}-{cell.get('source','')}", index
        )
        if cell["cell_type"] == "markdown":
            source = trim_trailing_empty(
                ensure_text(cell.get("source", "")).splitlines()
            )
            if not has_non_whitespace(source):
                continue
            cells.append(
                ScriptCell(
                    cell_type="markdown",
                    cell_id=cell_id,
                    source=source,
                    metadata=deepcopy(cell.get("metadata", {})),
                    execution_count=None,
                    outputs=[],
                )
            )
            continue

        if cell["cell_type"] == "code":
            source = trim_trailing_empty(
                ensure_text(cell.get("source", "")).splitlines()
            )
            outputs = []
            if options.include_outputs:
                outputs = _filter_outputs(
                    cell.get("outputs", []),
                    options,
                    artifact_root if options.externalize else None,
                    output_path.parent,
                    cell_id,
                )
            if not has_non_whitespace(source) and not outputs:
                continue
            cells.append(
                ScriptCell(
                    cell_type="code",
                    cell_id=cell_id,
                    source=source,
                    metadata=deepcopy(cell.get("metadata", {})),
                    execution_count=cell.get("execution_count"),
                    outputs=outputs,
                )
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    script_text = render_script(cells, include_outputs=options.include_outputs)
    output_path.write_text(script_text, encoding="utf-8")
    LOGGER.info("Wrote script: %s", output_path)


def build_notebook(input_path: Path, output_path: Path, options: BuildOptions) -> None:
    """Build a notebook from an nbpy script.

    Parameters
    ----------
    input_path
        Path to the input script.
    output_path
        Path to the output notebook.
    options
        Build options.
    """

    LOGGER.info("Loading script: %s", input_path)
    script_text = input_path.read_text(encoding="utf-8")
    cells = parse_script(script_text)

    nb_cells = []
    for index, cell in enumerate(tqdm(cells, desc="Building cells", unit="cell")):
        cell_id = cell.cell_id or stable_cell_id(
            f"{cell.cell_type}-{''.join(cell.source)}", index
        )
        source = trim_trailing_empty(cell.source)
        if not has_non_whitespace(source) and (
            not options.rehydrate_outputs or not cell.outputs
        ):
            continue
        if cell.cell_type == "markdown":
            nb_cell = new_markdown_cell("\n".join(source))
        else:
            nb_cell = new_code_cell("\n".join(source))
            nb_cell.execution_count = cell.execution_count
            if options.rehydrate_outputs:
                nb_cell.outputs = _rehydrate_outputs(
                    cell.outputs,
                    input_path.parent,
                    options,
                )
            else:
                nb_cell.outputs = []
        nb_cell.id = cell_id
        if cell.metadata:
            nb_cell.metadata = deepcopy(cell.metadata)
        nb_cells.append(nb_cell)

    notebook = new_notebook(cells=nb_cells, metadata={"nbpy": {"version": "0.1.0"}})
    output_path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, str(output_path))
    LOGGER.info("Wrote notebook: %s", output_path)


def _filter_outputs(
    outputs: Iterable[Dict[str, object]],
    options: OutputOptions,
    artifact_root: Optional[Path],
    base_dir: Path,
    cell_id: str,
) -> List[Dict[str, object]]:
    filtered: List[Dict[str, object]] = []
    for output_index, output in enumerate(outputs):
        output_type = output.get("output_type")
        if output_type not in options.include_output_types:
            continue
        if output_type == "stream":
            text = ensure_text(output.get("text", ""))
            text = redact_text(text, options.redact_patterns)
            text = truncate_text(text, options.max_text_chars, options.truncate_marker)
            filtered.append(
                {
                    "output_type": "stream",
                    "name": output.get("name", "stdout"),
                    "text": text,
                }
            )
            continue
        if output_type == "error":
            trace_text = ensure_text(output.get("traceback", ""))
            trace_text = redact_text(trace_text, options.redact_patterns)
            trace_text = truncate_text(
                trace_text, options.max_text_chars, options.truncate_marker
            )
            filtered.append(
                {
                    "output_type": "error",
                    "ename": output.get("ename", ""),
                    "evalue": output.get("evalue", ""),
                    "traceback": trace_text.splitlines(keepends=True),
                }
            )
            continue

        if output_type in {"execute_result", "display_data"}:
            data = _filter_data(
                output.get("data", {}),
                options,
                artifact_root,
                base_dir,
                cell_id,
                output_index,
            )
            filtered_output: Dict[str, object] = {
                "output_type": output_type,
                "data": data,
                "metadata": deepcopy(output.get("metadata", {})),
            }
            if output_type == "execute_result":
                filtered_output["execution_count"] = output.get("execution_count")
            filtered.append(filtered_output)
            continue

        LOGGER.debug("Skipping unsupported output type: %s", output_type)

    return filtered


def _filter_data(
    data: Dict[str, object],
    options: OutputOptions,
    artifact_root: Optional[Path],
    base_dir: Path,
    cell_id: str,
    output_index: int,
) -> Dict[str, object]:
    filtered: Dict[str, object] = {}
    html_mode = options.html_mode
    if html_mode not in {"drop", "keep", "markdown"}:
        LOGGER.warning("Unknown html_mode '%s'; falling back to keep.", html_mode)
        html_mode = "keep"
    for data_index, (mime, value) in enumerate(sorted(data.items())):
        if (
            options.include_mime_types is not None
            and mime not in options.include_mime_types
        ):
            continue
        if mime.startswith("image/") and not options.include_images:
            continue
        if mime == "text/html":
            if html_mode == "drop":
                continue
            if html_mode == "markdown":
                markdown = html_to_markdown(ensure_text(value))
                if markdown:
                    markdown = redact_text(markdown, options.redact_patterns)
                    markdown = truncate_text(
                        markdown, options.max_text_chars, options.truncate_marker
                    )
                    if "text/markdown" not in filtered:
                        filtered["text/markdown"] = markdown
                continue
        if mime in TEXT_MIME_TYPES:
            text = ensure_text(value)
            text = redact_text(text, options.redact_patterns)
            if artifact_root is None:
                text = truncate_text(
                    text, options.max_text_chars, options.truncate_marker
                )
            value = text
        else:
            value = ensure_text(value) if value is not None else ""

        if artifact_root is not None and _should_externalize(mime, value, options):
            try:
                descriptor = _externalize_data(
                    mime,
                    value,
                    artifact_root,
                    base_dir,
                    cell_id,
                    output_index,
                    data_index,
                )
                filtered[mime] = {"nbpy_external": descriptor}
            except Exception as exc:  # noqa: BLE001 - best-effort fallback
                LOGGER.warning("Failed to externalize %s: %s", mime, exc)
                filtered[mime] = value
        else:
            filtered[mime] = value
    return filtered


def _should_externalize(mime: str, value: object, options: OutputOptions) -> bool:
    if mime in BINARY_MIME_TYPES:
        return True
    if isinstance(value, str):
        return len(value) >= options.externalize_threshold
    return False


def _externalize_data(
    mime: str,
    value: object,
    artifact_root: Path,
    base_dir: Path,
    cell_id: str,
    output_index: int,
    data_index: int,
) -> Dict[str, object]:
    extension = EXTENSION_MAP.get(mime, "bin")
    artifact_dir = artifact_root / cell_id
    artifact_name = f"{output_index:03d}_{data_index:02d}.{extension}"
    artifact_path = (artifact_dir / artifact_name).resolve()

    if mime in BINARY_MIME_TYPES:
        payload = ensure_text(value)
        data_bytes = b64decode(payload)
        write_bytes(artifact_path, data_bytes)
        sha = sha256_bytes(data_bytes)
        encoding = "base64"
        is_text = False
    else:
        text = ensure_text(value)
        data_bytes = text.encode("utf-8")
        write_text(artifact_path, text)
        sha = sha256_bytes(data_bytes)
        encoding = "utf-8"
        is_text = True

    return {
        "path": maybe_relative(artifact_path, base_dir),
        "sha256": sha,
        "mime": mime,
        "encoding": encoding,
        "text": is_text,
    }


def _rehydrate_outputs(
    outputs: List[Dict[str, object]],
    base_dir: Path,
    options: BuildOptions,
) -> List[Dict[str, object]]:
    hydrated: List[Dict[str, object]] = []
    for output in outputs:
        output_copy = deepcopy(output)
        if output_copy.get("output_type") in {"execute_result", "display_data"}:
            data = output_copy.get("data", {})
            if isinstance(data, dict):
                output_copy["data"] = _rehydrate_data(data, base_dir, options)
        hydrated.append(nbformat.from_dict(output_copy))
    return hydrated


def _rehydrate_data(
    data: Dict[str, object],
    base_dir: Path,
    options: BuildOptions,
) -> Dict[str, object]:
    hydrated: Dict[str, object] = {}
    for mime, value in data.items():
        if isinstance(value, dict) and "nbpy_external" in value:
            descriptor = value["nbpy_external"]
            path_value = descriptor.get("path")
            if not path_value:
                continue
            artifact_path = resolve_artifact(path_value, base_dir)
            if not artifact_path.exists():
                message = f"Missing artifact: {artifact_path}"
                if options.strict_artifacts:
                    raise FileNotFoundError(message)
                LOGGER.warning(message)
                continue
            if descriptor.get("encoding") == "base64" or mime in BINARY_MIME_TYPES:
                data_bytes = read_bytes(artifact_path)
                hydrated[mime] = b64encode(data_bytes)
            else:
                hydrated[mime] = read_text(artifact_path)
        else:
            hydrated[mime] = value
    return hydrated


def export_to_string(notebook: nbformat.NotebookNode, options: ExportOptions) -> str:
    """Export notebook content to a script string (no artifacts).

    Parameters
    ----------
    notebook
        Notebook object.
    options
        Export options.

    Returns
    -------
    str
        Script text.
    """

    export_options = ExportOptions(
        include_outputs=options.include_outputs,
        include_output_types=options.include_output_types,
        include_mime_types=options.include_mime_types,
        include_images=options.include_images,
        html_mode=options.html_mode,
        max_text_chars=options.max_text_chars,
        truncate_marker=options.truncate_marker,
        externalize=False,
        externalize_threshold=options.externalize_threshold,
        artifacts_dir=options.artifacts_dir,
        redact_patterns=options.redact_patterns,
    )

    cells: List[ScriptCell] = []
    for index, cell in enumerate(notebook.cells):
        cell_id = cell.get("id") or stable_cell_id(
            f"{cell.get('cell_type','')}-{cell.get('source','')}", index
        )
        if cell["cell_type"] == "markdown":
            source = trim_trailing_empty(
                ensure_text(cell.get("source", "")).splitlines()
            )
            if not has_non_whitespace(source):
                continue
            cells.append(ScriptCell("markdown", cell_id, source, {}))
        elif cell["cell_type"] == "code":
            source = trim_trailing_empty(
                ensure_text(cell.get("source", "")).splitlines()
            )
            outputs = []
            if export_options.include_outputs:
                outputs = _filter_outputs(
                    cell.get("outputs", []),
                    export_options,
                    None,
                    Path("."),
                    cell_id,
                )
            if not has_non_whitespace(source) and not outputs:
                continue
            cells.append(
                ScriptCell(
                    "code",
                    cell_id,
                    source,
                    {},
                    cell.get("execution_count"),
                    outputs,
                )
            )
    return render_script(cells, include_outputs=export_options.include_outputs)


def build_from_string(script_text: str, options: BuildOptions) -> nbformat.NotebookNode:
    """Build a notebook object from script text (no artifacts).

    Parameters
    ----------
    script_text
        Script content.
    options
        Build options.

    Returns
    -------
    nbformat.NotebookNode
        Notebook object.
    """

    cells = parse_script(script_text)
    nb_cells = []
    for index, cell in enumerate(cells):
        cell_id = cell.cell_id or stable_cell_id(
            f"{cell.cell_type}-{''.join(cell.source)}", index
        )
        source = trim_trailing_empty(cell.source)
        if not has_non_whitespace(source) and (
            not options.rehydrate_outputs or not cell.outputs
        ):
            continue
        if cell.cell_type == "markdown":
            nb_cell = new_markdown_cell("\n".join(source))
        else:
            nb_cell = new_code_cell("\n".join(source))
            nb_cell.execution_count = cell.execution_count
            if options.rehydrate_outputs:
                nb_cell.outputs = [nbformat.from_dict(o) for o in cell.outputs]
            else:
                nb_cell.outputs = []
        nb_cell.id = cell_id
        nb_cells.append(nb_cell)
    return new_notebook(cells=nb_cells, metadata={"nbpy": {"version": "0.1.0"}})
