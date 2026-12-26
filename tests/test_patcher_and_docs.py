from pathlib import Path

from docwarden.core.ast_analyzer import analyze_source
from docwarden.core.docs_builder import build_mkdocs_site
from docwarden.core.llm_engine import clean_docstring_output
from docwarden.core.patcher import patch_source


def test_clean_docstring_strips_echoed_def_header():
    raw = (
        "def _unparse(node: ast.AST | None) -> str | None:\n"
        '    """Convert an AST node to a string.\n'
        "\n"
        "    Args:\n"
        "        node: The AST node.\n"
        '    """\n'
    )
    cleaned = clean_docstring_output(raw)
    assert cleaned == "Convert an AST node to a string.\n\nArgs:\n    node: The AST node."


def test_patch_inserts_and_replaces_without_losing_comments():
    code = (
        "def add(a: int, b: int) -> int:\n"
        "    # Keep this comment\n"
        "    return a + b\n"
        "\n"
        "def sub(a: int, b: int) -> int:\n"
        '    """Old stale docstring."""\n'
        "    return a - b\n"
        "\n"
        "def double(x: int) -> int: return x * 2\n"
    )
    funcs = {f.name: f.lineno for f in analyze_source(code, "calc.py")}

    patched = patch_source(
        code,
        {
            funcs["add"]: "Add two integers.\n\nArgs:\n    a: First.\n    b: Second.",
            funcs["sub"]: "Subtract b from a.",
            funcs["double"]: "Double a number.",
        },
    )

    assert "# Keep this comment" in patched
    re_parsed = {f.name: f.docstring for f in analyze_source(patched, "calc.py")}
    assert re_parsed["add"] == "Add two integers.\n\nArgs:\n    a: First.\n    b: Second."
    assert re_parsed["sub"] == "Subtract b from a."
    assert re_parsed["double"] == "Double a number."


def test_build_mkdocs_site_creates_expected_files(tmp_path: Path):
    src_dir = tmp_path / "pkg"
    src_dir.mkdir()
    (src_dir / "helpers.py").write_text(
        'def greet(name: str) -> str:\n    """Say hello."""\n    return f"hi {name}"\n',
        encoding="utf-8",
    )

    out_dir = tmp_path / "site_out"
    written = build_mkdocs_site(source_path=src_dir, output_dir=out_dir, site_name="Demo Docs")

    assert (out_dir / "mkdocs.yml").exists()
    assert (out_dir / "docs" / "index.md").exists()
    assert (out_dir / "docs" / "changelog.md").exists()
    assert (out_dir / "docs" / "api" / "helpers.md").exists()
    assert len(written) == 4
    assert "def greet(name: str) -> str" in (out_dir / "docs" / "api" / "helpers.md").read_text(encoding="utf-8")