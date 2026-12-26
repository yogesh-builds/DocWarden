import ast
from pathlib import Path


def _format_docstring_lines(docstring: str, indent: str) -> list[str]:
    """Format a raw docstring into properly indented triple-quoted lines."""
    safe_doc = docstring.strip().replace('"""', r'\"\"\"')
    lines = safe_doc.splitlines()

    if len(lines) <= 1:
        return [f'{indent}"""{safe_doc}"""']

    formatted = [f'{indent}"""{lines[0]}']
    for line in lines[1:]:
        formatted.append(f"{indent}{line}" if line.strip() else "")
    formatted.append(f'{indent}"""')
    return formatted


def _get_docstring_node(node: ast.FunctionDef | ast.AsyncFunctionDef) -> ast.Expr | None:
    """Return the AST Expr node of an existing docstring, or None."""
    if not node.body:
        return None
    first = node.body[0]
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        return first
    return None


def _leading_whitespace(line: str) -> str:
    return line[: len(line) - len(line.lstrip())]


def patch_source(source: str, updates: dict[int, str]) -> str:
    """Insert or replace docstrings for functions keyed by their 1-indexed def lineno."""
    if not updates:
        return source

    tree = ast.parse(source)
    targets: dict[int, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno in updates:
            targets[node.lineno] = node

    if not targets:
        return source

    lines = source.splitlines()
    ends_with_newline = source.endswith("\n")

    # Apply edits bottom-to-top so earlier line indices remain accurate
    for lineno in sorted(targets.keys(), reverse=True):
        node = targets[lineno]
        new_doc = updates[lineno]
        existing_doc = _get_docstring_node(node)

        if existing_doc is not None:
            start_idx = existing_doc.lineno - 1
            end_idx = existing_doc.end_lineno or existing_doc.lineno
            indent = _leading_whitespace(lines[start_idx])
            replacement = _format_docstring_lines(new_doc, indent)
            lines[start_idx:end_idx] = replacement
        else:
            first_stmt = node.body[0]
            if first_stmt.lineno == node.lineno:
                # Single-line function like: def f(x): return x
                raw_line = lines[node.lineno - 1]
                header = raw_line[: first_stmt.col_offset].rstrip()
                body_stmt = raw_line[first_stmt.col_offset :]
                body_indent = _leading_whitespace(raw_line) + "    "
                doc_lines = _format_docstring_lines(new_doc, body_indent)
                lines[node.lineno - 1 : node.lineno] = [
                    header,
                    *doc_lines,
                    f"{body_indent}{body_stmt}",
                ]
            else:
                insert_idx = first_stmt.lineno - 1
                indent = _leading_whitespace(lines[insert_idx])
                doc_lines = _format_docstring_lines(new_doc, indent)
                lines[insert_idx:insert_idx] = doc_lines

    patched = "\n".join(lines) + ("\n" if ends_with_newline else "")
    # Safety check: verify patched code is valid Python before returning
    ast.parse(patched)
    return patched


def patch_file(file_path: str | Path, updates: dict[int, str]) -> bool:
    """Apply docstring updates to a Python file on disk. Returns True if modified."""
    path = Path(file_path)
    original = path.read_text(encoding="utf-8")
    patched = patch_source(original, updates)
    if patched == original:
        return False
    path.write_text(patched, encoding="utf-8")
    return True