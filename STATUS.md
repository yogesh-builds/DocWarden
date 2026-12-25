# DocWarden Status

- **Env:** Python 3.14.3, `.venv` active, Ollama default `qwen2.5-coder:3b`
- **Done:**
  - Repo scaffold, `pyproject.toml`, Typer CLI entry point
  - Phase 1: `models.py`, `core/ast_analyzer.py`, `tests/test_ast_analyzer.py` (4/4 passing)
- **In Progress:** Phase 2 — Drift Detector (`core/drift_detector.py`) & `docwarden check`
- **Next:** Phase 3 — Ollama LLM engine + Validation/Retry layer