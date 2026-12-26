from pathlib import Path

from docstring_parser import parse as parse_docstring

from docwarden.core.ast_analyzer import analyze_path
from docwarden.models import DriftIssue, FunctionMeta


def extract_documented_params(docstring: str) -> list[str]:
    """Parse a docstring (Google/NumPy/reST) and return normalized parameter names."""
    parsed = parse_docstring(docstring)
    params: list[str] = []
    for param in parsed.params:
        if param.arg_name:
            # Normalize "*args" / "**kwargs" to "args" / "kwargs" to match AST names
            normalized = param.arg_name.lstrip("*").strip()
            if normalized:
                params.append(normalized)
    return params


def detect_function_drift(fn: FunctionMeta) -> list[DriftIssue]:
    """Compare a single function's AST signature against its existing docstring."""
    if not fn.docstring or not fn.docstring.strip():
        return [
            DriftIssue(
                file_path=fn.file_path,
                function_name=fn.qualname,
                lineno=fn.lineno,
                issue_type="missing_docstring",
                message="Function has no docstring.",
            )
        ]

    actual_params = set(fn.documentable_param_names)
    documented_params = set(extract_documented_params(fn.docstring))
    issues: list[DriftIssue] = []

    for missing in sorted(actual_params - documented_params):
        issues.append(
            DriftIssue(
                file_path=fn.file_path,
                function_name=fn.qualname,
                lineno=fn.lineno,
                issue_type="missing_param",
                param_name=missing,
                message=f"Parameter '{missing}' is in the signature but missing from docstring.",
            )
        )

    for extra in sorted(documented_params - actual_params):
        issues.append(
            DriftIssue(
                file_path=fn.file_path,
                function_name=fn.qualname,
                lineno=fn.lineno,
                issue_type="extra_param",
                param_name=extra,
                message=f"Parameter '{extra}' is documented but does not exist in signature.",
            )
        )

    return issues


def detect_path_drift(target: str | Path) -> tuple[list[FunctionMeta], list[DriftIssue]]:
    """Scan a file or directory and return all analyzed functions and detected drift issues."""
    functions = analyze_path(target)
    issues: list[DriftIssue] = []
    for fn in functions:
        issues.extend(detect_function_drift(fn))
    return functions, issues