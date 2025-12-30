"""Command-line interface for nbpy."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Optional, Sequence

from nbpy.config import BuildOptions, ExportOptions, OutputOptions
from nbpy.converter import build_notebook, export_notebook
from nbpy.logging_setup import configure_logging


def _parse_csv(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _build_export_options(args: argparse.Namespace) -> ExportOptions:
    output_types = set(
        _parse_csv(args.output_types) or OutputOptions().include_output_types
    )
    mime_types = _parse_csv(args.mime_types)
    return ExportOptions(
        include_outputs=args.include_outputs,
        include_output_types=output_types,
        include_mime_types=set(mime_types) if mime_types else None,
        include_images=args.include_images,
        html_mode=args.html_mode,
        max_text_chars=args.max_text_chars,
        truncate_marker=args.truncate_marker,
        externalize=args.externalize,
        externalize_threshold=args.externalize_threshold,
        artifacts_dir=args.artifacts_dir,
        redact_patterns=args.redact or (),
    )


def _build_build_options(args: argparse.Namespace) -> BuildOptions:
    return BuildOptions(
        rehydrate_outputs=args.rehydrate_outputs,
        artifacts_dir=args.artifacts_dir,
        strict_artifacts=args.strict_artifacts,
    )


def _add_common_logging(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="Logging level (e.g., INFO, DEBUG).",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Optional path to write log output.",
    )


def _add_export_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="Input .ipynb path")
    parser.add_argument("output", type=Path, help="Output .py path")
    parser.add_argument(
        "--include-outputs",
        action="store_true",
        help="Include outputs in the script.",
    )
    parser.add_argument(
        "--output-types",
        default=None,
        help="Comma-separated output types to include.",
    )
    parser.add_argument(
        "--mime-types",
        default=None,
        help="Comma-separated MIME types to include in rich outputs.",
    )
    parser.add_argument(
        "--include-images",
        action="store_true",
        help="Include image MIME types (e.g., image/png).",
    )
    parser.add_argument(
        "--html-mode",
        choices=["drop", "keep", "markdown"],
        default="markdown",
        help="Handle text/html outputs: drop, keep, or convert to markdown.",
    )
    parser.add_argument(
        "--max-text-chars",
        type=int,
        default=4000,
        help="Maximum number of characters for text outputs.",
    )
    parser.add_argument(
        "--truncate-marker",
        default="…[truncated]",
        help="Marker appended to truncated text.",
    )
    parser.add_argument(
        "--externalize",
        action="store_true",
        help="Externalize rich outputs into artifacts.",
    )
    parser.add_argument(
        "--externalize-threshold",
        type=int,
        default=40000,
        help="Minimum payload size to externalize.",
    )
    parser.add_argument(
        "--artifacts-dir",
        default="nbpy_artifacts",
        help="Directory for externalized artifacts.",
    )
    parser.add_argument(
        "--redact",
        action="append",
        default=[],
        help="Regex pattern to redact from text outputs (repeatable).",
    )


def _add_build_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="Input .py path")
    parser.add_argument("output", type=Path, help="Output .ipynb path")
    parser.add_argument(
        "--rehydrate-outputs",
        action="store_true",
        help="Rehydrate outputs from script output blocks.",
    )
    parser.add_argument(
        "--artifacts-dir",
        default="nbpy_artifacts",
        help="Directory containing externalized artifacts.",
    )
    parser.add_argument(
        "--strict-artifacts",
        action="store_true",
        help="Fail if artifacts are missing.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nbpy")
    subparsers = parser.add_subparsers(dest="command", required=True)

    export_parser = subparsers.add_parser("export", help="Export notebook to script")
    _add_export_args(export_parser)
    _add_common_logging(export_parser)

    build_parser = subparsers.add_parser("build", help="Build notebook from script")
    _add_build_args(build_parser)
    _add_common_logging(build_parser)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    log_file = args.log_file
    if log_file is None and hasattr(args, "output") and isinstance(args.output, Path):
        suffix = args.output.suffix or ""
        log_file = args.output.with_suffix(suffix + ".nbpy.log")
    configure_logging(args.log_level, log_file)

    if args.command == "export":
        export_notebook(args.input, args.output, _build_export_options(args))
        return 0
    if args.command == "build":
        build_notebook(args.input, args.output, _build_build_options(args))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
