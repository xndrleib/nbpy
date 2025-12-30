"""Utility helpers for nbpy."""

from __future__ import annotations

import base64
import hashlib
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable, List, Optional, Tuple


def ensure_text(value: object) -> str:
    """Normalize a text field from notebook outputs.

    Parameters
    ----------
    value
        Text-like field, either a string or list of strings.

    Returns
    -------
    str
        Normalized text.
    """

    if isinstance(value, list):
        return "".join(str(item) for item in value)
    return str(value)


def truncate_text(text: str, max_chars: int, marker: str) -> str:
    """Truncate text to a maximum number of characters.

    Parameters
    ----------
    text
        Input text.
    max_chars
        Maximum number of characters to keep.
    marker
        Marker appended to truncated text.

    Returns
    -------
    str
        Possibly truncated text.
    """

    if max_chars <= 0:
        return marker
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + marker


def redact_text(text: str, patterns: Iterable[str]) -> str:
    """Redact matching patterns from text.

    Parameters
    ----------
    text
        Input text.
    patterns
        Regex patterns to redact.

    Returns
    -------
    str
        Redacted text.
    """

    redacted = text
    for pattern in patterns:
        redacted = re.sub(pattern, "[REDACTED]", redacted)
    return redacted


def trim_trailing_empty(lines: Iterable[str]) -> list[str]:
    """Trim trailing empty or whitespace-only lines.

    Parameters
    ----------
    lines
        Input lines.

    Returns
    -------
    list of str
        Lines with trailing empty entries removed.
    """

    trimmed = list(lines)
    while trimmed and not trimmed[-1].strip():
        trimmed.pop()
    return trimmed


def has_non_whitespace(lines: Iterable[str]) -> bool:
    """Return True if any line contains non-whitespace characters."""

    return any(line.strip() for line in lines)


def sha256_bytes(data: bytes) -> str:
    """Compute SHA256 hash.

    Parameters
    ----------
    data
        Input bytes.

    Returns
    -------
    str
        Hex digest.
    """

    return hashlib.sha256(data).hexdigest()


def stable_cell_id(seed: str, index: int) -> str:
    """Generate a stable cell id when one is missing.

    Parameters
    ----------
    seed
        Seed content for hashing.
    index
        Cell index.

    Returns
    -------
    str
        Stable cell id.
    """

    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8]
    return f"nbpy-{index:04d}-{digest}"


def cell_source_hash(cell_type: str, source: Iterable[str]) -> str:
    """Compute a stable hash for a cell's source.

    Parameters
    ----------
    cell_type
        Cell type (e.g., code, markdown).
    source
        Source lines.

    Returns
    -------
    str
        Hash string for matching outputs when IDs are missing.
    """

    payload = f"{cell_type}\\n" + "\\n".join(source)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


class _HTMLTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._in_table = False
        self._in_row = False
        self._in_cell = False
        self._current_table: list[list[str]] = []
        self._current_row: list[str] = []
        self._cell_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "table":
            self._in_table = True
            self._current_table = []
        elif self._in_table and tag == "tr":
            self._in_row = True
            self._current_row = []
        elif self._in_table and tag in {"td", "th"}:
            self._in_cell = True
            self._cell_chunks = []
        elif self._in_table and self._in_cell and tag == "br":
            self._cell_chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self._in_table:
            self._in_table = False
            if self._current_table:
                self.tables.append(self._current_table)
            self._current_table = []
        elif tag == "tr" and self._in_row:
            self._in_row = False
            if self._current_row:
                self._current_table.append(self._current_row)
            self._current_row = []
        elif tag in {"td", "th"} and self._in_cell:
            self._in_cell = False
            text = unescape("".join(self._cell_chunks))
            text = " ".join(text.split())
            self._current_row.append(text)
            self._cell_chunks = []

    def handle_data(self, data: str) -> None:
        if self._in_table and self._in_cell:
            self._cell_chunks.append(data)


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in {"br", "p", "div", "li"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"p", "div", "li"}:
            self.parts.append("\n")


def html_to_markdown(html: str) -> str:
    """Convert basic HTML to Markdown (tables only) or plain text.

    Parameters
    ----------
    html
        HTML string.

    Returns
    -------
    str
        Markdown representation when tables are detected, otherwise plain text.
    """

    parser = _HTMLTableParser()
    parser.feed(html)
    if parser.tables:
        markdown_tables: list[str] = []
        for table in parser.tables:
            if not table:
                continue
            header = table[0]
            rows = table[1:] if len(table) > 1 else []
            header_line = "| " + " | ".join(header) + " |"
            separator = "| " + " | ".join("---" for _ in header) + " |"
            row_lines = ["| " + " | ".join(row) + " |" for row in rows]
            markdown_tables.append("\n".join([header_line, separator] + row_lines))
        if markdown_tables:
            return "\n\n".join(markdown_tables).strip()

    text_parser = _HTMLTextExtractor()
    text_parser.feed(html)
    text = unescape("".join(text_parser.parts))
    text = "\n".join(line.rstrip() for line in text.splitlines())
    text = "\n".join(line for line in text.splitlines() if line.strip())
    return text.strip()


def write_text(path: Path, text: str) -> None:
    """Write text to a file, creating parent directories.

    Parameters
    ----------
    path
        Destination path.
    text
        Text to write.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_bytes(path: Path, data: bytes) -> None:
    """Write bytes to a file, creating parent directories."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def read_bytes(path: Path) -> bytes:
    """Read bytes from a file."""

    return path.read_bytes()


def read_text(path: Path) -> str:
    """Read text from a file."""

    return path.read_text(encoding="utf-8")


def b64encode(data: bytes) -> str:
    """Base64-encode bytes as ASCII string."""

    return base64.b64encode(data).decode("ascii")


def b64decode(data: str) -> bytes:
    """Decode base64 string to bytes."""

    return base64.b64decode(data.encode("ascii"))


def maybe_relative(path: Path, base_dir: Path) -> str:
    """Return a relative path if possible."""

    try:
        return str(path.relative_to(base_dir))
    except ValueError:
        return str(path)


def resolve_artifact(path_value: str, base_dir: Path) -> Path:
    """Resolve an artifact path relative to a base directory."""

    path = Path(path_value)
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()


def safe_int(value: Optional[str]) -> Optional[int]:
    """Parse an integer, returning None on failure."""

    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None
