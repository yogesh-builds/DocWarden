from typing import Literal

from pydantic import BaseModel, Field

ParamKind = Literal[
    "positional_only",
    "positional_or_keyword",
    "var_positional",
    "keyword_only",
    "var_keyword",
]

DriftIssueType = Literal["missing_docstring", "missing_param", "extra_param"]

CommitCategory = Literal["feat", "fix", "refactor", "docs", "other"]


class ParamMeta(BaseModel):
    name: str
    kind: ParamKind
    annotation: str | None = None
    default: str | None = None


class FunctionMeta(BaseModel):
    name: str
    qualname: str
    file_path: str
    lineno: int
    end_lineno: int
    is_async: bool = False
    is_method: bool = False
    params: list[ParamMeta] = Field(default_factory=list)
    return_annotation: str | None = None
    docstring: str | None = None
    source: str

    @property
    def documentable_param_names(self) -> list[str]:
        """Return parameter names expected in docstrings (excluding self/cls on methods)."""
        names: list[str] = []
        for idx, param in enumerate(self.params):
            if self.is_method and idx == 0 and param.name in {"self", "cls"}:
                continue
            names.append(param.name)
        return names


class DriftIssue(BaseModel):
    file_path: str
    function_name: str
    lineno: int
    issue_type: DriftIssueType
    param_name: str | None = None
    message: str


class ValidationResult(BaseModel):
    is_valid: bool
    hallucinated_params: list[str] = Field(default_factory=list)
    missing_params: list[str] = Field(default_factory=list)


class GenerationResult(BaseModel):
    file_path: str
    function_name: str
    lineno: int
    model_name: str
    old_docstring: str | None = None
    new_docstring: str | None = None
    attempt_1_valid: bool
    attempt_2_valid: bool | None = None
    hallucinated_params_attempt_1: list[str] = Field(default_factory=list)
    hallucinated_params_attempt_2: list[str] = Field(default_factory=list)
    accepted: bool


class CommitInfo(BaseModel):
    hash: str
    short_hash: str
    date: str
    author: str
    subject: str
    category: CommitCategory
    modified_files: list[str] = Field(default_factory=list)