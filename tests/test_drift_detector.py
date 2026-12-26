from docwarden.core.ast_analyzer import analyze_source
from docwarden.core.drift_detector import detect_function_drift


def test_clean_google_docstring_has_no_drift():
    code = '''
def add(a: int, b: int) -> int:
    """Add two integers.

    Args:
        a: First integer.
        b: Second integer.

    Returns:
        Sum of a and b.
    """
    return a + b
'''
    fn = analyze_source(code, "math_utils.py")[0]
    assert detect_function_drift(fn) == []


def test_flags_missing_docstring():
    code = "def greet(name: str) -> str:\n    return f'hi {name}'\n"
    fn = analyze_source(code, "greet.py")[0]
    issues = detect_function_drift(fn)

    assert len(issues) == 1
    assert issues[0].issue_type == "missing_docstring"


def test_flags_missing_and_extra_params():
    code = '''
def connect(host: str, port: int, retries: int = 3) -> None:
    """Open a network connection.

    Args:
        host: Target hostname.
        timeout: Seconds before aborting.
    """
    pass
'''
    fn = analyze_source(code, "net.py")[0]
    issues = detect_function_drift(fn)

    issue_map = {(i.issue_type, i.param_name) for i in issues}
    assert issue_map == {
        ("missing_param", "port"),
        ("missing_param", "retries"),
        ("extra_param", "timeout"),
    }


def test_handles_varargs_and_method_self():
    code = '''
class Logger:
    def log(self, level: str, *messages: str, **meta: str) -> None:
        """Write a log entry.

        Args:
            level: Severity level.
            *messages: Message fragments.
            **meta: Extra key-value metadata.
        """
        pass
'''
    fn = analyze_source(code, "log.py")[0]
    assert detect_function_drift(fn) == []