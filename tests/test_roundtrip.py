import base64
from pathlib import Path

import nbformat

from nbpy.config import BuildOptions, ExportOptions
from nbpy.converter import build_notebook, export_notebook


def _sample_notebook() -> nbformat.NotebookNode:
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        nbformat.v4.new_markdown_cell("# Title\nSome text."),
        nbformat.v4.new_code_cell("print('hi')"),
    ]
    nb.cells[1].outputs = [
        nbformat.v4.new_output("stream", name="stdout", text="hi\n"),
        nbformat.v4.new_output(
            "execute_result", execution_count=1, data={"text/plain": "1"}, metadata={}
        ),
    ]
    nb.cells[1].execution_count = 1
    return nb


def test_export_build_roundtrip(tmp_path: Path) -> None:
    nb = _sample_notebook()
    input_path = tmp_path / "input.ipynb"
    nbformat.write(nb, str(input_path))

    script_path = tmp_path / "out.py"
    export_notebook(input_path, script_path, ExportOptions(include_outputs=False))

    assert script_path.exists()
    text = script_path.read_text(encoding="utf-8")
    assert "[output]" not in text

    rebuilt_path = tmp_path / "rebuilt.ipynb"
    build_notebook(script_path, rebuilt_path, BuildOptions(rehydrate_outputs=False))

    rebuilt = nbformat.read(str(rebuilt_path), as_version=4)
    assert len(rebuilt.cells) == 2
    assert rebuilt.cells[0]["cell_type"] == "markdown"
    assert "Title" in rebuilt.cells[0]["source"]
    assert rebuilt.cells[1]["cell_type"] == "code"


def test_externalize_outputs(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    img_bytes = b"fakepng"
    img_b64 = base64.b64encode(img_bytes).decode("ascii")
    code_cell = nbformat.v4.new_code_cell("display('x')")
    code_cell.outputs = [
        nbformat.v4.new_output("display_data", data={"image/png": img_b64}, metadata={})
    ]
    nb.cells = [code_cell]

    input_path = tmp_path / "input.ipynb"
    nbformat.write(nb, str(input_path))

    script_path = tmp_path / "out.py"
    export_notebook(
        input_path,
        script_path,
        ExportOptions(
            include_outputs=True,
            include_images=True,
            externalize=True,
            externalize_threshold=1,
        ),
    )

    script_text = script_path.read_text(encoding="utf-8")
    assert "nbpy_external" in script_text

    artifacts_dir = tmp_path / "nbpy_artifacts"
    assert artifacts_dir.exists()

    rebuilt_path = tmp_path / "rebuilt.ipynb"
    build_notebook(
        script_path,
        rebuilt_path,
        BuildOptions(rehydrate_outputs=True, strict_artifacts=True),
    )

    rebuilt = nbformat.read(str(rebuilt_path), as_version=4)
    data = rebuilt.cells[0].outputs[0]["data"]
    assert data["image/png"] == img_b64


def test_images_excluded_by_default(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    img_bytes = b"fakepng"
    img_b64 = base64.b64encode(img_bytes).decode("ascii")
    code_cell = nbformat.v4.new_code_cell("display('x')")
    code_cell.outputs = [
        nbformat.v4.new_output("display_data", data={"image/png": img_b64}, metadata={})
    ]
    nb.cells = [code_cell]

    input_path = tmp_path / "input.ipynb"
    nbformat.write(nb, str(input_path))

    script_path = tmp_path / "out.py"
    export_notebook(input_path, script_path, ExportOptions(include_outputs=True))

    script_text = script_path.read_text(encoding="utf-8")
    assert "image/png" not in script_text


def test_html_converted_to_markdown(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    html = (
        "<table>"
        "<tr><th>A</th><th>B</th></tr>"
        "<tr><td>1</td><td>2</td></tr>"
        "</table>"
    )
    code_cell = nbformat.v4.new_code_cell("display('x')")
    code_cell.outputs = [
        nbformat.v4.new_output("display_data", data={"text/html": html}, metadata={})
    ]
    nb.cells = [code_cell]

    input_path = tmp_path / "input.ipynb"
    nbformat.write(nb, str(input_path))

    script_path = tmp_path / "out.py"
    export_notebook(input_path, script_path, ExportOptions(include_outputs=True))

    script_text = script_path.read_text(encoding="utf-8")
    assert "text/markdown" in script_text
    assert "text/html" not in script_text


def test_trailing_empty_lines_trimmed(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    code_cell = nbformat.v4.new_code_cell("a = 1\n\n\n")
    nb.cells = [code_cell, nbformat.v4.new_code_cell("b = 2")]

    input_path = tmp_path / "input.ipynb"
    nbformat.write(nb, str(input_path))

    script_path = tmp_path / "out.py"
    export_notebook(input_path, script_path, ExportOptions(include_outputs=False))

    script_text = script_path.read_text(encoding="utf-8")
    assert "\na = 1\n# %%" in script_text


def test_empty_cell_dropped(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        nbformat.v4.new_code_cell("a = 1"),
        nbformat.v4.new_code_cell(""),
    ]

    input_path = tmp_path / "input.ipynb"
    nbformat.write(nb, str(input_path))

    script_path = tmp_path / "out.py"
    export_notebook(input_path, script_path, ExportOptions(include_outputs=False))

    script_text = script_path.read_text(encoding="utf-8")
    assert script_text.count("# %%") == 1
