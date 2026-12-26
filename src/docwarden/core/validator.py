from typing import Protocol

from docwarden.core.drift_detector import extract_documented_params
from docwarden.models import FunctionMeta, GenerationResult, ValidationResult


class DocstringGenerator(Protocol):
    model: str

    def generate_docstring(self, fn: FunctionMeta, git_context: str | None = None) -> str: ...

    def retry_docstring(
        self,
        fn: FunctionMeta,
        previous_docstring: str,
        hallucinated_params: list[str],
        git_context: str | None = None,
    ) -> str: ...


def validate_docstring(fn: FunctionMeta, docstring: str) -> ValidationResult:
    """Validate an LLM-generated docstring against the function's AST parameters."""
    if not docstring.strip():
        return ValidationResult(
            is_valid=False,
            missing_params=sorted(fn.documentable_param_names),
        )

    actual = set(fn.documentable_param_names)
    documented = set(extract_documented_params(docstring))

    hallucinated = sorted(documented - actual)
    missing = sorted(actual - documented)

    return ValidationResult(
        is_valid=len(hallucinated) == 0,
        hallucinated_params=hallucinated,
        missing_params=missing,
    )


def generate_and_validate(
    fn: FunctionMeta,
    llm: DocstringGenerator,
    git_context: str | None = None,
) -> GenerationResult:
    """Generate a docstring, validate for hallucinated parameters, and retry once if rejected."""
    attempt_1 = llm.generate_docstring(fn, git_context=git_context)
    val_1 = validate_docstring(fn, attempt_1)

    if val_1.is_valid:
        return GenerationResult(
            file_path=fn.file_path,
            function_name=fn.qualname,
            lineno=fn.lineno,
            model_name=llm.model,
            old_docstring=fn.docstring,
            new_docstring=attempt_1,
            attempt_1_valid=True,
            accepted=True,
        )

    # Attempt 2: Retry once with explicit feedback on the hallucinated parameters
    attempt_2 = llm.retry_docstring(
        fn=fn,
        previous_docstring=attempt_1,
        hallucinated_params=val_1.hallucinated_params,
        git_context=git_context,
    )
    val_2 = validate_docstring(fn, attempt_2)

    return GenerationResult(
        file_path=fn.file_path,
        function_name=fn.qualname,
        lineno=fn.lineno,
        model_name=llm.model,
        old_docstring=fn.docstring,
        new_docstring=attempt_2 if val_2.is_valid else None,
        attempt_1_valid=False,
        attempt_2_valid=val_2.is_valid,
        hallucinated_params_attempt_1=val_1.hallucinated_params,
        hallucinated_params_attempt_2=val_2.hallucinated_params,
        accepted=val_2.is_valid,
    )