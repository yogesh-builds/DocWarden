import inspect
import re

import ollama

from docwarden.models import FunctionMeta

SYSTEM_PROMPT = (
    "You are a precise Python documentation generator. "
    "Write concise Google-style docstrings. "
    "Return ONLY the raw docstring text without triple quotes, markdown fences, or function code. "
    "Document ONLY the exact parameters listed in the function signature. Never invent parameters."
)


def clean_docstring_output(raw: str) -> str:
    """Strip markdown fences, echoed function headers, and surrounding triple quotes."""
    text = raw.strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    # If the local LLM echoed `def foo(...):` before the docstring, extract the inner block
    if re.match(r"^(?:async\s+)?def\s+", text):
        match = re.search(r'("""|\'\'\')(.*?)\1', text, flags=re.DOTALL)
        if match:
            return inspect.cleandoc(match.group(2))

    for quote in ('"""', "'''"):
        if text.startswith(quote) and text.endswith(quote) and len(text) >= 6:
            return inspect.cleandoc(text[3:-3])
    return text


def build_generation_prompt(fn: FunctionMeta, git_context: str | None = None) -> str:
    """Build the initial prompt using the function's AST signature, source, and optional Git context."""
    params_str = ", ".join(fn.documentable_param_names) or "(none)"
    return_str = fn.return_annotation or "unspecified"

    parts = [
        f"Write a Google-style Python docstring for `{fn.qualname}`.",
        f"Valid parameters (document ONLY these): {params_str}",
        f"Return annotation: {return_str}",
    ]
    if git_context:
        parts.append(f"Recent Git history context:\n{git_context}")

    parts.append(f"Function source:\n```python\n{fn.source}\n```")
    return "\n\n".join(parts)


def build_retry_prompt(
    fn: FunctionMeta,
    previous_docstring: str,
    hallucinated_params: list[str],
    git_context: str | None = None,
) -> str:
    """Build a targeted correction prompt naming the exact nonexistent parameters to remove."""
    valid_params = ", ".join(fn.documentable_param_names) or "(none)"
    bad_params = ", ".join(hallucinated_params)

    parts = [
        f"Your previous docstring for `{fn.qualname}` was REJECTED.",
        f"Reason: It documented nonexistent parameter(s): {bad_params}.",
        f"The ONLY valid parameters in the function signature are: {valid_params}.",
        f"Previous invalid docstring:\n{previous_docstring}",
    ]
    if git_context:
        parts.append(f"Recent Git history context:\n{git_context}")

    parts.append(
        f"Rewrite the Google-style docstring using ONLY the valid parameters.\n"
        f"Function source:\n```python\n{fn.source}\n```"
    )
    return "\n\n".join(parts)


class OllamaEngine:
    """Local Ollama client wrapper for generating and retrying docstrings."""

    def __init__(self, model: str = "qwen2.5-coder:3b", host: str | None = None) -> None:
        self.model = model
        self.client = ollama.Client(host=host) if host else ollama.Client()

    def _chat(self, prompt: str) -> str:
        response = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            options={"temperature": 0.1},
        )
        content = response["message"]["content"]
        return clean_docstring_output(content)

    def generate_docstring(self, fn: FunctionMeta, git_context: str | None = None) -> str:
        """Generate an initial docstring for a function."""
        return self._chat(build_generation_prompt(fn, git_context=git_context))

    def retry_docstring(
        self,
        fn: FunctionMeta,
        previous_docstring: str,
        hallucinated_params: list[str],
        git_context: str | None = None,
    ) -> str:
        """Retry docstring generation with explicit hallucination feedback."""
        prompt = build_retry_prompt(
            fn=fn,
            previous_docstring=previous_docstring,
            hallucinated_params=hallucinated_params,
            git_context=git_context,
        )
        return self._chat(prompt)