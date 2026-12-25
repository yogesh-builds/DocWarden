from docwarden.core.ast_analyzer import analyze_source


SAMPLE_CODE = '''
def simple_add(a: int, b: int = 5) -> int:
    """Add two numbers."""
    def inner_helper(x):
        return x * 2
    return inner_helper(a) + b


async def fetch_data(
    url: str,
    /,
    retries: int = 3,
    *tags: str,
    timeout: float = 10.0,
    **headers: str,
) -> dict:
    return {}


class APIClient:
    def request(self, endpoint: str, method: str = "GET") -> None:
        """Send an HTTP request."""
        pass

    @classmethod
    def from_env(cls, prefix: str = "APP") -> "APIClient":
        return cls()
'''


def test_extracts_top_level_and_skips_nested():
    funcs = analyze_source(SAMPLE_CODE, "sample.py")
    qualnames = [f.qualname for f in funcs]

    assert qualnames == [
        "simple_add",
        "fetch_data",
        "APIClient.request",
        "APIClient.from_env",
    ]


def test_simple_function_metadata():
    funcs = analyze_source(SAMPLE_CODE, "sample.py")
    fn = funcs[0]

    assert fn.name == "simple_add"
    assert fn.is_async is False
    assert fn.is_method is False
    assert fn.return_annotation == "int"
    assert fn.docstring == "Add two numbers."
    assert [(p.name, p.annotation, p.default) for p in fn.params] == [
        ("a", "int", None),
        ("b", "int", "5"),
    ]


def test_complex_async_signature():
    funcs = analyze_source(SAMPLE_CODE, "sample.py")
    fn = funcs[1]

    assert fn.is_async is True
    assert fn.docstring is None
    assert [(p.name, p.kind, p.default) for p in fn.params] == [
        ("url", "positional_only", None),
        ("retries", "positional_or_keyword", "3"),
        ("tags", "var_positional", None),
        ("timeout", "keyword_only", "10.0"),
        ("headers", "var_keyword", None),
    ]
    assert fn.documentable_param_names == ["url", "retries", "tags", "timeout", "headers"]


def test_methods_exclude_self_and_cls_from_documentable_params():
    funcs = analyze_source(SAMPLE_CODE, "sample.py")
    request_fn = funcs[2]
    from_env_fn = funcs[3]

    assert request_fn.is_method is True
    assert request_fn.documentable_param_names == ["endpoint", "method"]

    assert from_env_fn.is_method is True
    assert from_env_fn.documentable_param_names == ["prefix"]