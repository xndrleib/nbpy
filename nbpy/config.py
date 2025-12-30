"""Configuration objects for nbpy conversions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence, Set


@dataclass(frozen=True)
class OutputOptions:
    """Options controlling how outputs are handled.

    Parameters
    ----------
    include_outputs
        Whether to include outputs in exported scripts.
    include_output_types
        Output types to keep (e.g., "stream", "execute_result").
    include_mime_types
        MIME types to keep inside rich outputs. None keeps all types.
    include_images
        Whether to include image MIME types (e.g., image/png).
    html_mode
        How to handle text/html outputs: "drop", "keep", or "markdown".
    max_text_chars
        Maximum number of characters for text outputs before truncation.
    truncate_marker
        Marker appended to truncated text.
    externalize
        Whether to externalize rich data (e.g., images) to files.
    externalize_threshold
        Minimum payload size (in characters) to externalize.
    artifacts_dir
        Directory (relative to script) for externalized artifacts.
    redact_patterns
        Regex patterns to redact from text outputs.
    """

    include_outputs: bool = False
    include_output_types: Set[str] = field(
        default_factory=lambda: {
            "stream",
            "execute_result",
            "display_data",
            "error",
        }
    )
    include_mime_types: Optional[Set[str]] = None
    include_images: bool = False
    html_mode: str = "markdown"
    max_text_chars: int = 4000
    truncate_marker: str = "…[truncated]"
    externalize: bool = False
    externalize_threshold: int = 40000
    artifacts_dir: str = "nbpy_artifacts"
    redact_patterns: Sequence[str] = field(default_factory=tuple)

    def with_output_types(self, types: Iterable[str]) -> "OutputOptions":
        """Return a copy with updated output types."""

        return OutputOptions(
            include_outputs=self.include_outputs,
            include_output_types=set(types),
            include_mime_types=self.include_mime_types,
            include_images=self.include_images,
            html_mode=self.html_mode,
            max_text_chars=self.max_text_chars,
            truncate_marker=self.truncate_marker,
            externalize=self.externalize,
            externalize_threshold=self.externalize_threshold,
            artifacts_dir=self.artifacts_dir,
            redact_patterns=self.redact_patterns,
        )


@dataclass(frozen=True)
class ExportOptions(OutputOptions):
    """Options for exporting notebooks to scripts."""

    pass


@dataclass(frozen=True)
class BuildOptions:
    """Options for building notebooks from scripts.

    Parameters
    ----------
    rehydrate_outputs
        Whether to rehydrate outputs from script output blocks.
    artifacts_dir
        Directory containing externalized artifacts.
    strict_artifacts
        Whether missing artifacts should raise an error.
    """

    rehydrate_outputs: bool = False
    artifacts_dir: str = "nbpy_artifacts"
    strict_artifacts: bool = False
