from docwarden.core.ast_analyzer import analyze_source
from docwarden.core.llm_engine import clean_docstring_output
from docwarden.core.validator import generate_and_validate, validate_docstring
from docwarden.models import FunctionMeta

SAMPLE_FN_CODE = """
def fetch_user(user_id: int, include_roles: bool = False) -> dict:
    return {}
"""


class FakeLLM:
    def __init__(self, first_response: str, retry_response: str = "") -> None:
        self.model = "fake-coder:3b"
        self.first_response = first_response
        self.retry_response = retry_response
        self.retry_calls = 0
        self.last_hallucinated: list[str] = []

    def generate_docstring(self, fn: FunctionMeta, git_context: str | None = None) -> str:
        return self.first_response

    def retry_docstring(
        self,
        fn: FunctionMeta,
        previous_docstring: str,
        hallucinated_params: list[str],
        git_context: str | None = None,
    ) -> str:
        self.retry_calls += 1
        self.last_hallucinated = hallucinated_params
        return self.retry_response


def test_clean_docstring_output_strips_fences_and_quotes():
    raw = '```python\n"""Add two numbers.\n\nArgs:\n    a: First number.\n"""\n```'
    assert clean_docstring_output(raw) == "Add two numbers.\n\nArgs:\n    a: First number."


def test_passes_on_first_attempt_without_retry():
    fn = analyze_source(SAMPLE_FN_CODE, "users.py")[0]
    good_doc = (
        "Fetch a user record.\n\n"
        "Args:\n"
        "    user_id: Unique user ID.\n"
        "    include_roles: Whether to include assigned roles.\n"
    )
    llm = FakeLLM(first_response=good_doc)

    result = generate_and_validate(fn, llm)

    assert result.attempt_1_valid is True
    assert result.attempt_2_valid is None
    assert result.accepted is True
    assert result.new_docstring == good_doc
    assert llm.retry_calls == 0


def test_retries_once_and_accepts_fixed_docstring():
    fn = analyze_source(SAMPLE_FN_CODE, "users.py")[0]
    bad_doc = (
        "Fetch a user record.\n\n"
        "Args:\n"
        "    user_id: Unique user ID.\n"
        "    timeout: Request timeout in seconds.\n"
    )
    fixed_doc = (
        "Fetch a user record.\n\n"
        "Args:\n"
        "    user_id: Unique user ID.\n"
        "    include_roles: Whether to include assigned roles.\n"
    )
    llm = FakeLLM(first_response=bad_doc, retry_response=fixed_doc)

    result = generate_and_validate(fn, llm)

    assert result.attempt_1_valid is False
    assert result.attempt_2_valid is True
    assert result.hallucinated_params_attempt_1 == ["timeout"]
    assert result.hallucinated_params_attempt_2 == []
    assert result.accepted is True
    assert result.new_docstring == fixed_doc
    assert llm.retry_calls == 1
    assert llm.last_hallucinated == ["timeout"]


def test_rejects_after_second_hallucination():
    fn = analyze_source(SAMPLE_FN_CODE, "users.py")[0]
    bad_doc = "Fetch user.\n\nArgs:\n    fake_arg: Does not exist.\n"
    still_bad_doc = "Fetch user.\n\nArgs:\n    another_fake: Still wrong.\n"
    llm = FakeLLM(first_response=bad_doc, retry_response=still_bad_doc)

    result = generate_and_validate(fn, llm)

    assert result.attempt_1_valid is False
    assert result.attempt_2_valid is False
    assert result.accepted is False
    assert result.new_docstring is None
    assert result.hallucinated_params_attempt_2 == ["another_fake"]
    assert llm.retry_calls == 1


def test_validate_empty_docstring_fails():
    fn = analyze_source(SAMPLE_FN_CODE, "users.py")[0]
    val = validate_docstring(fn, "   ")
    assert val.is_valid is False