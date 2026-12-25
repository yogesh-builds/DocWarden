import ast
from pathlib import Path

from docwarden.models import FunctionMeta, ParamMeta

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "build",
    "dist",
    ".pytest_cache",
    ".ruff_cache",
    ".docwarden",
}


def _unparse(node: ast.AST | None) -> str | None:
    return ast.unparse(node) if node is not None else None


def _extract_params(args: ast.arguments) -> list[ParamMeta]:
    params: list[ParamMeta] = []

    # Positional-only and standard positional/keyword args share right-aligned defaults
    positional = args.posonlyargs + args.args
    default_offset = len(positional) - len(args.defaults)
    posonly_count = len(args.posonlyargs)

    for idx, arg in enumerate(positional):
        kind = "positional_only" if idx < posonly_count else "positional_or_keyword"
        default_node = args.defaults[idx - default_offset] if idx >= default_offset else None
        params.append(
            ParamMeta(
                name=arg.arg,
                kind=kind,
                annotation=_unparse(arg.annotation),
                default=_unparse(default_node),
            )
        )

    if args.vararg is not None:
        params.append(
            ParamMeta(
                name=args.vararg.arg,
                kind="var_positional",
                annotation=_unparse(args.vararg.annotation),
            )
        )

    for arg, default_node in zip(args.kwonlyargs, args.kw_defaults):
        params.append(
            ParamMeta(
                name=arg.arg,
                kind="keyword_only",
                annotation=_unparse(arg.annotation),
                default=_unparse(default_node),
            )
        )

    if args.kwarg is not None:
        params.append(
            ParamMeta(
                name=args.kwarg.arg,
                kind="var_keyword",
                annotation=_unparse(args.kwarg.annotation),
            )
        )

    return params


class _FunctionCollector(ast.NodeVisitor):
    def __init__(self, source: str, file_path: str) -> None:
        self.source = source
        self.lines = source.splitlines()
        self.file_path = file_path
        self.class_stack: list[str] = []
        self.functions: list[FunctionMeta] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()

    def _collect_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, is_async: bool) -> None:
        is_method = bool(self.class_stack)
        qualname = ".".join([*self.class_stack, node.name])
        end_lineno = node.end_lineno or node.lineno
        snippet = "\n".join(self.lines[node.lineno - 1 : end_lineno])

        self.functions.append(
            FunctionMeta(
                name=node.name,
                qualname=qualname,
                file_path=self.file_path,
                lineno=node.lineno,
                end_lineno=end_lineno,
                is_async=is_async,
                is_method=is_method,
                params=_extract_params(node.args),
                return_annotation=_unparse(node.returns),
                docstring=ast.get_docstring(node, clean=True),
                source=snippet,
            )
        )
        # Intentionally do not call generic_visit() here so nested helper functions are skipped.

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._collect_function(node, is_async=False)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._collect_function(node, is_async=True)


def analyze_source(source: str, file_path: str = "<memory>") -> list[FunctionMeta]:
    """Parse Python source code and return metadata for all top-level functions and class methods."""
    tree = ast.parse(source, filename=file_path)
    collector = _FunctionCollector(source=source, file_path=file_path)
    collector.visit(tree)
    return collector.functions


def analyze_file(file_path: str | Path) -> list[FunctionMeta]:
    """Read and analyze a single Python file."""
    path = Path(file_path)
    source = path.read_text(encoding="utf-8")
    return analyze_source(source, file_path=str(path))


def analyze_path(target: str | Path) -> list[FunctionMeta]:
    """Analyze a single Python file or recursively scan a directory."""
    path = Path(target)
    if path.is_file():
        return analyze_file(path) if path.suffix == ".py" else []

    results: list[FunctionMeta] = []
    for py_file in sorted(path.rglob("*.py")):
        if any(part in IGNORED_DIRS for part in py_file.parts):
            continue
        try:
            results.extend(analyze_file(py_file))
        except SyntaxError:
            # Skip files with invalid Python syntax rather than crashing the whole scan
            continue
    return results