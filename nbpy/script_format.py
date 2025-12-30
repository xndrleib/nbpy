"""Parse and render the nbpy script format."""

from __future__ import annotations

import json
import logging
import re
import shlex
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from nbpy.utils import cell_source_hash, safe_int

LOGGER = logging.getLogger(__name__)

CELL_HEADER_RE = re.compile(r"^# %%\s*(?:\[(?P<tag>[^\]]+)\])?\s*(?P<rest>.*)$")
OUTPUT_END_RE = re.compile(r"^# %%\s*\[/output\]\s*$")


@dataclass
class ScriptCell:
    """Representation of a cell in the nbpy script format."""

    cell_type: str
    cell_id: str
    source: List[str]
    metadata: Dict[str, object] = field(default_factory=dict)
    execution_count: Optional[int] = None
    outputs: List[Dict[str, object]] = field(default_factory=list)


def _parse_header(line: str) -> Tuple[Optional[str], Dict[str, str]]:
    match = CELL_HEADER_RE.match(line)
    if not match:
        return None, {}
    tag = match.group("tag") or ""
    rest = match.group("rest") or ""
    kv: Dict[str, str] = {}
    if rest.strip():
        try:
            parts = shlex.split(rest)
        except ValueError:
            parts = rest.split()
        for part in parts:
            if "=" in part:
                key, value = part.split("=", 1)
                kv[key.strip()] = value.strip()
    return tag, kv


def _strip_comment_prefix(line: str) -> str:
    stripped = line.lstrip()
    if stripped.startswith("#"):
        stripped = stripped[1:]
        if stripped.startswith(" "):
            stripped = stripped[1:]
    return stripped


def _parse_output_json(lines: Iterable[str]) -> List[Dict[str, object]]:
    content_lines = [_strip_comment_prefix(line.rstrip("\n")) for line in lines]
    content = "\n".join(content_lines).strip()
    if not content:
        return []
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        LOGGER.warning("Failed to parse output JSON: %s", exc)
        return []
    if isinstance(data, list):
        return data
    LOGGER.warning("Output JSON is not a list; ignoring")
    return []


def parse_script(text: str) -> List[ScriptCell]:
    """Parse a script into cells.

    Parameters
    ----------
    text
        Script content.

    Returns
    -------
    list of ScriptCell
        Parsed cells.
    """

    lines = text.splitlines()
    cells: List[ScriptCell] = []
    current_cell: Optional[ScriptCell] = None
    output_blocks: List[
        Tuple[Optional[str], Optional[str], List[Dict[str, object]]]
    ] = []

    line_index = 0
    while line_index < len(lines):
        line = lines[line_index]
        tag, kv = _parse_header(line)
        if tag is not None:
            normalized_tag = tag.strip().lower() if tag else None
            if normalized_tag == "output":
                output_lines: List[str] = []
                line_index += 1
                while line_index < len(lines) and not OUTPUT_END_RE.match(
                    lines[line_index]
                ):
                    output_lines.append(lines[line_index])
                    line_index += 1
                outputs = _parse_output_json(output_lines)
                cell_id = kv.get("cell_id") or kv.get("for_cell_id")
                cell_hash = kv.get("cell_hash")
                if current_cell is not None and not cell_id and not cell_hash:
                    current_cell.outputs.extend(outputs)
                elif current_cell is not None and cell_id and not current_cell.cell_id:
                    current_cell.cell_id = cell_id
                    current_cell.outputs.extend(outputs)
                else:
                    output_blocks.append((cell_id, cell_hash, outputs))
                line_index += 1
                continue
            if normalized_tag == "/output":
                line_index += 1
                continue

            cell_type = "markdown" if normalized_tag == "markdown" else "code"
            cell_id = kv.get("cell_id") or ""
            exec_count = safe_int(kv.get("exec_count"))
            current_cell = ScriptCell(
                cell_type=cell_type,
                cell_id=cell_id,
                source=[],
                metadata={},
                execution_count=exec_count,
                outputs=[],
            )
            cells.append(current_cell)
            line_index += 1
            continue

        if current_cell is None:
            current_cell = ScriptCell(
                cell_type="code",
                cell_id="",
                source=[],
                metadata={},
                execution_count=None,
                outputs=[],
            )
            cells.append(current_cell)

        if current_cell.cell_type == "markdown":
            current_cell.source.append(_strip_comment_prefix(line))
        else:
            current_cell.source.append(line)
        line_index += 1

    output_map: Dict[str, List[Dict[str, object]]] = {}
    hash_map: Dict[str, List[Dict[str, object]]] = {}
    for cell_id, cell_hash, outputs in output_blocks:
        if cell_id:
            output_map.setdefault(cell_id, []).extend(outputs)
        if cell_hash:
            hash_map.setdefault(cell_hash, []).extend(outputs)

    for cell in cells:
        if cell.cell_id and cell.cell_id in output_map:
            cell.outputs.extend(output_map[cell.cell_id])
            continue
        source_hash = cell_source_hash(cell.cell_type, cell.source)
        if source_hash in hash_map:
            cell.outputs.extend(hash_map[source_hash])
            hash_map.pop(source_hash, None)

    return cells


def _render_header(cell_type: str, cell_id: str, exec_count: Optional[int]) -> str:
    tag = "[markdown]" if cell_type == "markdown" else ""
    parts: List[str] = ["# %%"]
    if tag:
        parts.append(tag)
    if cell_id:
        parts.append(f"cell_id={cell_id}")
    if exec_count is not None:
        parts.append(f"exec_count={exec_count}")
    return " ".join(parts).rstrip()


def _render_markdown_lines(lines: Iterable[str]) -> List[str]:
    rendered: List[str] = []
    for line in lines:
        if line.strip():
            rendered.append(f"# {line}")
        else:
            rendered.append("#")
    return rendered


def render_script(cells: Iterable[ScriptCell], include_outputs: bool = False) -> str:
    """Render cells to the nbpy script format.

    Parameters
    ----------
    cells
        Cells to render.
    include_outputs
        Whether to append output blocks.

    Returns
    -------
    str
        Rendered script content.
    """

    lines: List[str] = []
    for cell in cells:
        lines.append(_render_header(cell.cell_type, cell.cell_id, cell.execution_count))
        if cell.cell_type == "markdown":
            lines.extend(_render_markdown_lines(cell.source))
        else:
            lines.extend(cell.source)

        if include_outputs and cell.cell_type == "code" and cell.outputs:
            cell_hash = cell_source_hash(cell.cell_type, cell.source)
            lines.append(f"# %% [output] cell_id={cell.cell_id} cell_hash={cell_hash}")
            json_blob = json.dumps(
                cell.outputs, ensure_ascii=True, indent=2, sort_keys=True
            )
            for json_line in json_blob.splitlines():
                lines.append(f"# {json_line}")
            lines.append("# %% [/output]")

    if lines and lines[-1] != "":
        lines.append("")
    return "\n".join(lines)
